"""国际/港澳台短信模板申请与单发预检及确认票据。"""

import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from time import time
from typing import Any

from .auth import Credentials
from .client import failure
from .configuration import FORM_CONFIG
from .models import OverseasSmsSendRequest, OverseasTemplateApplication
from .observability import observe_call
from .protocol import SmsAPIError
from .queries import MAX_PUBLIC_TEMPLATE_PAGE
from .template_catalog import (
    TemplateCatalogError,
    catalog_rows,
    custom_catalog_page,
    custom_query_params,
    custom_template_for_send,
    filter_catalog_rows,
    public_catalog_page,
    public_query_requests,
    validate_overseas_query,
)

OVERSEAS_AREA = "overseas"
OVERSEAS_CHANNELS = {"I18N_OTP", "I18N_MKT"}
_APPROVED_TEMPLATE_STATUSES = {3, 5}
_VARIABLE = re.compile(r"\$\{([^{}]*)\}")
_VARIABLE_NAME = re.compile(r"[A-Za-z0-9_]+")
_E164_OVERSEAS = re.compile(r"^(?:\+|00)[1-9][0-9]{5,14}$")

def _reject(code: str, message: str, action: str):
    raise SmsAPIError(failure(action, code, message))


def normalize_overseas_mobile(raw: str) -> str:
    """校验并规范化 E.164 国际/港澳台手机号（拒绝 +86 中国大陆号码）。"""
    if not isinstance(raw, str) or not _E164_OVERSEAS.fullmatch(raw):
        _reject(
            "invalid_overseas_mobile",
            "国际/港澳台手机号必须使用带国际区号的 E.164 格式（例如 +85291234567）",
            "SendSms",
        )
    normalized = "+" + raw[2:] if raw.startswith("00") else raw
    if normalized.startswith("+86"):
        _reject(
            "domestic_mobile_in_overseas_send",
            "检测到 +86 中国大陆号码，请使用国内短信发送流程",
            "SendSms",
        )
    return normalized


def mask_overseas_mobile(mobile: str) -> str:
    """对国际手机号脱敏，短号保留前 2 后 2 位，长号保留前 4 后 4 位。"""
    if len(mobile) <= 10:
        return f"{mobile[:2]}****{mobile[-2:]}"
    return f"{mobile[:4]}****{mobile[-4:]}"


def extract_overseas_variables(content: str, action: str = "ApplySmsTemplate") -> list[str]:
    """按出现顺序提取国际模板变量，仅允许英文、数字和下划线。"""
    names = [match[1] for match in _VARIABLE.finditer(content)]
    if "${" in _VARIABLE.sub("", content) or any(_VARIABLE_NAME.fullmatch(name) is None for name in names):
        _reject(
            "invalid_template_variables",
            "请使用完整的 ${变量名}，名称仅含英文、数字或下划线",
            action,
        )
    unique: list[str] = []
    seen: set[str] = set()
    for name in names:
        if name not in seen:
            seen.add(name)
            unique.append(name)
    return unique


def validate_overseas_template(request: OverseasTemplateApplication) -> list[str]:
    """校验国际/港澳台模板申请参数，不改写或截断正文。"""
    with observe_call("form", "overseas_template", path="validate") as observation:
        try:
            for value, maximum in ((request.name, 50), (request.description or "", 300)):
                try:
                    units = len(value.encode("utf-16-le")) // 2
                except UnicodeEncodeError:
                    _reject("invalid_template_text", "模板名称或用途包含无法编码的字符", "ApplySmsTemplate")
                if units > maximum:
                    _reject(
                        "invalid_template_length",
                        "模板名称最多 50 字符，用途最多 300 字符",
                        "ApplySmsTemplate",
                    )
            if len(request.name.encode("utf-8")) > 100:
                _reject("invalid_template_length", "模板名称不能超过 100 个字节", "ApplySmsTemplate")
            variables = extract_overseas_variables(request.content, action="ApplySmsTemplate")
            if "volc_sms_url_token" in variables:
                _reject("reserved_template_variable", '不能使用变量名"volc_sms_url_token"，请修改变量名', "ApplySmsTemplate")
            if (
                request.short_url_config
                and request.short_url_config.is_enabled == "1"
                and request.channel_type != "I18N_MKT"
            ):
                _reject(
                    "invalid_short_link",
                    "仅国际营销短信（I18N_MKT）支持启用短链配置",
                    "ApplySmsTemplate",
                )
        except SmsAPIError as exc:
            observation.record(exc.result)
            raise
        observation.record({"success": True})
        return variables


async def prepare_overseas_template_application(
    call,
    request: OverseasTemplateApplication,
    credentials: Credentials,
    *,
    expires_at: int | None = None,
) -> dict[str, Any]:
    """核对消息组与国际模板申请参数，生成仅给页面的确认预览。"""
    with observe_call("form", "overseas_template", path="prepare") as observation:
        try:
            variables = validate_overseas_template(request)
            group = await call("GetSubAccountDetail", {"subAccount": request.sub_account})
            if not isinstance(group.get("result"), Mapping):
                _reject("invalid_response", "消息组详情返回不完整，请确认消息组是否有效", "GetSubAccountDetail")
            detail = group["result"]
            if detail.get("subAccountId") != request.sub_account:
                _reject("invalid_response", "消息组详情与当前申请不一致", "GetSubAccountDetail")
            if detail.get("status") == 2:
                _reject("sub_account_disabled", "消息组已禁用，无法新增模版", "GetSubAccountDetail")
            if "status" in detail and (type(detail["status"]) is not int or detail["status"] != 1):
                _reject("invalid_response", "消息组状态无法确认，请核实后再提交", "GetSubAccountDetail")
            body = request.payload()
            view: dict[str, Any] = {
                "area": OVERSEAS_AREA,
                "request": body,
                "variables": variables,
                "signatureRequired": False,
            }
            if expires_at is None:
                expires_at = int(time()) + FORM_CONFIG["previewConfirmationTtlSeconds"]
            encoded = json.dumps(
                {
                    "view": view,
                    "accessKey": credentials.access_key,
                    "sessionToken": credentials.session_token,
                    "expiresAt": expires_at,
                },
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
            signature = hmac.digest(
                credentials.secret_key.encode(),
                b"sms-overseas-template\0" + encoded,
                "sha256",
            ).hex()
            view["confirmation"] = {"expires_at": expires_at, "signature": signature}
        except SmsAPIError as exc:
            observation.record(exc.result)
            raise
        observation.record({"success": True})
        return view


def _value(item: Mapping[str, Any], *names: str) -> Any:
    return next((item[name] for name in names if name in item), None)


async def list_overseas_templates(
    call, *, sub_accounts: list[str] | None, signatures: list[str] | None,
    template_id: str | None, name: str | None, channel_type: str | None, page: int, page_size: int,
    exact_name: bool = False, custom_only: bool = False,
) -> dict[str, Any]:
    """统一查询国际自建与公共模板目录，自建优先、公共兜底并保持单一返回结构。"""
    action = "GetSmsTemplateList" if sub_accounts else "GetPublicTemplateList"
    request_id = None
    try:
        sub_account = validate_overseas_query(
            sub_accounts=sub_accounts, signatures=signatures, template_id=template_id,
            name=name, page=page, max_page=MAX_PUBLIC_TEMPLATE_PAGE, exact_name=exact_name, custom_only=custom_only,
        )
        custom_pages = 0
        if sub_account is not None:
            action = "GetSmsTemplateList"
            envelope = await call(
                action,
                custom_query_params(
                    sub_account=sub_account, template_id=template_id,
                    name=name, channel_type=channel_type,
                ),
            )
            request_id = envelope.get("request_id")
            custom_rows = filter_catalog_rows(
                envelope.get("result"), source="custom", template_id=template_id,
                channel_type=channel_type, keywords=(), exact_name=name if exact_name else None,
            )
            custom_pages, result = custom_catalog_page(
                custom_rows, page=page, page_size=page_size, max_page=MAX_PUBLIC_TEMPLATE_PAGE,
                template_id=template_id, custom_only=custom_only or exact_name,
            )
            if result is not None:
                return {**envelope, "result": result}
        action = "GetPublicTemplateList"
        for params in public_query_requests(
            template_id=template_id, name=name, page=page - custom_pages, page_size=page_size,
            filtered=bool(channel_type), max_page=MAX_PUBLIC_TEMPLATE_PAGE - custom_pages,
        ):
            envelope = await call(action, params)
            request_id = envelope.get("request_id")
            rows = filter_catalog_rows(
                envelope.get("result"), source="public", template_id=template_id,
                channel_type=channel_type, keywords=(),
            )
            if rows:
                break
        result = public_catalog_page(
            rows, page=page, page_size=page_size, last_page=custom_pages + params["pageIndex"],
            max_page=MAX_PUBLIC_TEMPLATE_PAGE, template_id=template_id,
        )
        return {**envelope, "result": result}
    except TemplateCatalogError as exc:
        raise SmsAPIError(failure(action, exc.code, str(exc), request_id)) from exc


async def _find_overseas_template(
    call, sub_account: str, template_id: str
) -> Mapping[str, Any]:
    action = "GetSmsTemplateList"
    request_id = None
    try:
        custom = await call(action, {"subAccount": sub_account, "area": OVERSEAS_AREA, "templateId": template_id})
        request_id = custom.get("request_id")
        record = custom_template_for_send(catalog_rows(custom.get("result")), template_id)
        if record is None:
            action = "GetPublicTemplateList"
            public = await list_overseas_templates(
                call, sub_accounts=None, signatures=None, template_id=template_id,
                name=None, channel_type=None, page=1, page_size=100,
            )
            request_id = public.get("request_id")
            record = next(iter(public["result"]["list"]), None)
    except TemplateCatalogError as exc:
        raise SmsAPIError(failure(action, exc.code, str(exc), request_id)) from exc
    if record is None:
        raise SmsAPIError(failure(
            action, "template_catalog_incomplete", f"本次可见目录范围内未核实模板 {template_id}，无法生成试发预览", request_id,
        ))
    channel_type = str(_value(record, "channelType", "ChannelType") or "")
    if channel_type not in OVERSEAS_CHANNELS:
        _reject(
            "template_area_mismatch",
            f"模板 {template_id} 的类型为 {channel_type}，不是国际/港澳台模板",
            action,
        )
    status = _value(record, "status", "reviewStatus", "Status", "ReviewStatus")
    if status is not None and (type(status) is not int or status not in _APPROVED_TEMPLATE_STATUSES):
        _reject(
            "template_not_approved",
            f"国际模板 {template_id} 当前状态为 {status}，尚未审核通过",
            action,
        )
    return record


async def prepare_overseas_sms_send(
    call,
    request: OverseasSmsSendRequest,
    credentials: Credentials,
    *,
    expires_at: int | None = None,
) -> dict[str, Any]:
    """重新读取国际模板并渲染正文，生成绑定本次请求的确认票据。"""
    normalized_mobiles = [normalize_overseas_mobile(item) for item in request.mobiles]
    if len(set(normalized_mobiles)) != len(normalized_mobiles):
        _reject("duplicate_mobile", "收件人列表中存在重复手机号", "SendSms")

    record = await _find_overseas_template(call, request.sub_account, request.template_id)
    content = _value(record, "content", "Content", "TemplateContent")
    if not isinstance(content, str) or not content:
        _reject("invalid_response", "国际模板缺少正文内容，无法预览", "GetSmsTemplateList")
    channel_type = str(_value(record, "channelType", "ChannelType") or "")
    expected = extract_overseas_variables(content, action="SendSms")
    if set(request.template_params) != set(expected):
        _reject("template_variables_mismatch", "变量值必须与国际模板变量逐一对应", "SendSms")
    rendered = _VARIABLE.sub(
        lambda match: request.template_params[match.group(1)],
        content,
    )
    if expires_at is None:
        expires_at = int(time()) + FORM_CONFIG["previewConfirmationTtlSeconds"]
    canonical = {
        "area": OVERSEAS_AREA,
        "request": request.payload(),
        "normalizedMobiles": normalized_mobiles,
        "templateId": request.template_id,
        "channelType": channel_type,
        "renderedContentSha256": hashlib.sha256(rendered.encode()).hexdigest(),
        "accessKey": credentials.access_key,
        "sessionToken": credentials.session_token,
        "expiresAt": expires_at,
    }
    encoded = json.dumps(
        canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    confirmation = hmac.digest(
        credentials.secret_key.encode(),
        b"sms-overseas-send\0" + encoded,
        "sha256",
    ).hex()
    return {
        "area": OVERSEAS_AREA,
        "subAccount": request.sub_account,
        "templateId": request.template_id,
        "channelType": channel_type,
        "recipientCount": len(normalized_mobiles),
        "maskedRecipients": [mask_overseas_mobile(mobile) for mobile in normalized_mobiles],
        "from": request.from_sender,
        "sign": request.signature,
        "variableNames": sorted(expected),
        "renderedContent": rendered,
        "confirmation": {"expires_at": expires_at, "signature": confirmation},
    }
