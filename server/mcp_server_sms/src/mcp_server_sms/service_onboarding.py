"""国内及国际/港澳台短信表单的协议预览、授权提交和只读核对。"""

import hashlib
import hmac
import json
from dataclasses import dataclass
from typing import Annotated

from pydantic import Field, ValidationError

from .auth import Credentials
from .client import failure
from .configuration import FORM_CONFIG
from .models import SmsOnboardingProduct, SmsProduct
from .observability import observe_call
from .protocol import SmsAPIError
from .responses import ApiResult

_ACTION = "ListAllSmsProduct"
_CONFIRM = "ConfirmProtocolDocument"
_ACTIVATE = "ActivateSmsProductInOneStep"
_CATALOGS = {
    "sms": FORM_CONFIG["smsOnboarding"],
    "sms_intl": FORM_CONFIG["smsIntlOnboarding"],
}
_PRODUCT_LABELS = {
    "sms": "国内短信",
    "sms_intl": "国际/港澳台短信",
}
_SUBMITTABLE = {"activation_required", "reopening_required", "protocol_confirmation_required"}
_PENDING = {"activation_pending", "protocol_confirmation_pending", "submission_outcome_unknown"}
_TERMINAL = {"available", "product_forced_closed", "account_disabled", "arrears_closed", "expired_closed"}
_MAX_UNRESOLVED = 1024
ServiceConfirmation = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class ProductState(ApiResult):
    product: str
    status: int
    user_status: int = Field(alias="userStatus")
    allowed: bool = Field(alias="isAllowed")


class AccountState(ApiResult):
    status: int
    new_account: bool = Field(alias="isNewAccount")
    business_name: str | None = Field(None, alias="businessName")
    documents: list[int]
    list: list[ProductState]


def _status(account: AccountState, product: ProductState, pending: list, unknown: set) -> str:
    if not product.allowed:
        return "product_not_allowed"
    if product.user_status == 2:
        return "product_forced_closed"
    if not account.new_account and account.status != 1:
        return "account_disabled" if account.status in (2, 3) else "service_state_unknown"
    if product.user_status not in (0, 1):
        return "service_state_unknown"
    if unknown:
        return "protocol_state_unknown"
    if product.status == 2 and product.user_status == 1 and not account.new_account:
        return "protocol_confirmation_required" if pending else "available"
    return {
        0: "activation_required", 1: "activation_pending", 3: "arrears_closed",
        4: "expired_closed", 5: "reopening_required",
    }.get(product.status, "service_state_unknown")


def _confirmation(view: dict, account: AccountState, product: ProductState, credentials) -> str:
    # 同一账号状态、商品类型和协议清单才可确认。结果不携带凭据、服务端会话或持久化草稿。
    payload = json.dumps({
        "view": view, "accountStatus": account.status, "newAccount": account.new_account,
        "product": product.product, "productStatus": product.status,
        "userStatus": product.user_status,
        "documents": sorted(set(account.documents)), "accessKey": credentials.access_key,
        "sessionToken": credentials.session_token,
    }, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hmac.digest(credentials.secret_key.encode(), b"sms-onboarding\0" + payload, "sha256").hex()


def _legacy_domestic_confirmation(
    view: dict, account: AccountState, product: ProductState, credentials
) -> str:
    # 兼容滚动升级期间旧副本（不含 product 字段）签发的国内短信开通确认票据。
    legacy_view = {key: value for key, value in view.items() if key != "product"}
    payload = json.dumps({
        "view": legacy_view, "accountStatus": account.status, "newAccount": account.new_account,
        "productStatus": product.status, "userStatus": product.user_status,
        "documents": sorted(set(account.documents)), "accessKey": credentials.access_key,
        "sessionToken": credentials.session_token,
    }, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hmac.digest(credentials.secret_key.encode(), b"sms-onboarding\0" + payload, "sha256").hex()


async def _read_service_onboarding_with_confirmations(
    call, credentials: Credentials, product: SmsProduct = "sms"
) -> tuple[dict, tuple[str, ...]]:
    """按实际账号状态和商品类型生成预览，以及本次提交允许核验的确认票据集合。"""
    if product not in _CATALOGS:
        raise SmsAPIError(failure(
            _ACTION, "unsupported_product", "不支持的短信商品类型，仅支持 sms 或 sms_intl",
        ))
    label = _PRODUCT_LABELS[product]
    result = await call(_ACTION, {})
    try:
        account = AccountState.model_validate(result["result"])
        sms, = [item for item in account.list if item.product == product]
    except (ValidationError, ValueError):
        raise SmsAPIError(failure(
            _ACTION, "service_state_unknown", f"账号或{label}商品状态不完整，请到短信控制台核对",
            result["request_id"],
        )) from None
    view, confirmations = _service_view(account, sms, credentials, result)
    return view, confirmations


def _service_view(
    account: AccountState, sms: ProductState, credentials: Credentials, response: dict,
):
    """从同一账号快照生成单商品视图，供单商品和全商品页面共用。"""
    product = sms.product
    catalog_config = _CATALOGS[product]
    catalog = catalog_config["protocols"]
    pending = [item for item in catalog if item["id"] in account.documents]
    known = {item["id"] for item in catalog} | set(catalog_config["otherProductProtocolIds"])
    unknown = set(account.documents) - known
    status = _status(account, sms, pending, unknown)
    with observe_call("form", "service", path=f"{product}:{status}" if product != "sms" else status) as observation:
        protocols = []
        if status in _SUBMITTABLE:
            protocols = pending if status == "protocol_confirmation_required" else catalog
        view = {
            "product": product,
            "status": status, "businessName": account.business_name, "protocols": protocols,
            "consoleUrl": catalog_config["consoleUrl"], "pricingUrl": catalog_config["pricingUrl"],
        }
        valid_confirmations: tuple[str, ...] = ()
        if protocols:
            current = _confirmation(view, account, sms, credentials)
            valid_confirmations = (
                (current, _legacy_domestic_confirmation(view, account, sms, credentials))
                if product == "sms"
                else (current,)
            )
            view["confirmation"] = current
        observation.record(response)
        return view, valid_confirmations


async def read_service_onboarding(
    call, credentials: Credentials, product: SmsProduct = "sms"
) -> dict:
    """read_service_onboarding 按实际账号状态和商品类型生成当前要确认的短信协议。"""
    view, _ = await _read_service_onboarding_with_confirmations(call, credentials, product=product)
    return view


async def _submit_service_onboarding(
    call, credentials: Credentials, current: dict, product: SmsProduct = "sms"
) -> dict:
    status = current["status"]
    path = f"{product}:submit_{status}" if product != "sms" else "submit_" + status
    with observe_call("form", "service", path=path) as observation:
        agreement = await call(_CONFIRM, {
            "product": product, "documents": [item["id"] for item in current["protocols"]],
        })
        if agreement["result"]["fail"]:
            observation.result_class = "partial"
            observation.request_id = agreement["request_id"]
            return {
                **{key: value for key, value in current.items() if key != "confirmation"},
                "status": "protocol_confirmation_failed", "requestId": agreement["request_id"],
                "failedDocuments": agreement["result"]["fail"],
            }

        submitted = agreement
        pending = "protocol_confirmation_pending"
        if status != "protocol_confirmation_required":
            try:
                submitted = await call(_ACTIVATE, {"product": [product]})
            except SmsAPIError as exc:
                if _uncertain_write(exc):
                    raise
                observation.record(exc.result)
                return {
                    **{key: value for key, value in current.items() if key != "confirmation"},
                    "status": "activation_error", "requestId": exc.result["request_id"],
                    "errorCode": exc.result["error"]["code"],
                    "failure": exc.result,
                }
            order = submitted["result"]["list"][0]
            # 上游下单调用异常也可能返回非受理状态，只有回查能明确最终结果。
            pending = "activation_pending" if order["orderStatus"] == 1 else "submission_outcome_unknown"

        try:
            latest = await read_service_onboarding(call, credentials, product=product)
        except SmsAPIError as exc:
            latest = {**current, "failure": exc.result}
        if latest["status"] in _TERMINAL:
            pending = latest["status"]
        observation.result_class = "success" if pending == "available" else "partial"
        observation.request_id = submitted["request_id"]
        return {
            **{key: value for key, value in latest.items() if key != "confirmation"},
            "status": pending, "requestId": submitted["request_id"],
        }


def _uncertain_write(exc: SmsAPIError) -> bool:
    error = exc.result["error"]
    return bool(error.get("outcome_unknown") or error.get("source") == "transport"
                or error.get("code") == "invalid_response")


def _validate_selection(product, products):
    if product not in (*_CATALOGS, "all") or (
        products is not None and (
            product != "all" or not products or len(products) > 2
            or len(set(products)) != len(products) or any(p not in _CATALOGS for p in products)
        )
    ):
        raise SmsAPIError(failure(
            _ACTION, "invalid_product_selection", "全商品页面仅可选择国内和国际/港澳台短信，且不能重复选择",
        ))


@dataclass(frozen=True)
class _SubmissionReservation:
    status: str


class ServiceOnboarding:
    """ServiceOnboarding 防止同实例中同一登录凭据与商品重复提交尚未核清的开通操作。"""

    def __init__(self):
        self._unresolved: dict[bytes, _SubmissionReservation] = {}

    @staticmethod
    def _scope(credentials: Credentials, product: SmsProduct = "sms") -> bytes:
        return hashlib.sha256(f"{credentials.access_key}\0{product}".encode()).digest()

    def _reserve(self, credentials: Credentials, products: list[str]):
        scopes = [self._scope(credentials, product) for product in products]
        if any(scope in self._unresolved for scope in scopes):
            raise SmsAPIError(failure(
                _CONFIRM, "service_submission_pending", "上次提交待核对，请刷新状态，勿重复提交",
                outcome_unknown=True,
            ))
        if len(self._unresolved) + len(scopes) > _MAX_UNRESOLVED:
            raise SmsAPIError(failure(
                _CONFIRM, "service_onboarding_busy", "待核对的开通操作较多，请到短信控制台查看"
            ))
        for scope in scopes:
            self._unresolved[scope] = _SubmissionReservation("submission_in_progress")

    async def read(
        self, call, credentials: Credentials, product: SmsOnboardingProduct = "sms",
        products: list[SmsProduct] | None = None,
    ) -> dict:
        _validate_selection(product, products)
        if product == "all":
            from .all_service_onboarding import read_all_onboarding
            return await read_all_onboarding(call, credentials, self, products)
        scope = self._scope(credentials, product)
        reservation_at_start = self._unresolved.get(scope)
        view = await read_service_onboarding(call, credentials, product=product)
        return self._overlay(credentials, product, view, reservation_at_start)

    def _overlay(self, credentials, product, view, reservation_at_start):
        scope = self._scope(credentials, product)
        unresolved = self._unresolved.get(scope)
        if unresolved is None:
            return view
        status = view["status"]
        if (
            status in _TERMINAL and unresolved is reservation_at_start
            and unresolved.status != "submission_in_progress"
        ):
            self._unresolved.pop(scope, None)
            return view
        # 只允许本次回查解除它开始时的待核实占位。旧回查迟到时保留后来提交的状态。
        if status in _SUBMITTABLE or status in _TERMINAL:
            path = f"{product}:{unresolved.status}" if product != "sms" else unresolved.status
            with observe_call("form", "service", path=path) as observation:
                observation.result_class = "partial"
                return {
                    **{key: value for key, value in view.items() if key != "confirmation"},
                    "status": unresolved.status,
                }
        return view

    async def submit(
        self, call, credentials: Credentials, confirmation: str,
        product: SmsOnboardingProduct = "sms", products: list[SmsProduct] | None = None,
    ) -> dict:
        """submit 重新核对协议，原子占位后签署或开通，明确终态才释放占位。"""
        _validate_selection(product, products)
        if product == "all":
            from .all_service_onboarding import submit_all_onboarding
            return await submit_all_onboarding(call, credentials, self, confirmation, products)
        scope = self._scope(credentials, product)
        self._reserve(credentials, [product])
        write_started = False
        try:
            view, valid_confirmations = await _read_service_onboarding_with_confirmations(
                call, credentials, product=product
            )
            if view["status"] != "available":
                if not any(hmac.compare_digest(confirmation, expected) for expected in valid_confirmations):
                    raise SmsAPIError(failure(
                        _CONFIRM, "service_confirmation_changed",
                        "账号状态或协议清单已变化，请刷新后重新确认",
                    ))
                write_started = True
                view = await _submit_service_onboarding(call, credentials, view, product=product)
        except SmsAPIError as exc:
            if write_started and _uncertain_write(exc):
                self._unresolved[scope] = _SubmissionReservation("submission_outcome_unknown")
            else:
                self._unresolved.pop(scope, None)
            raise
        except BaseException:
            # 宿主断开或任务取消时，也不能据此断言上游没有处理请求。
            if write_started:
                self._unresolved[scope] = _SubmissionReservation("submission_outcome_unknown")
            else:
                self._unresolved.pop(scope, None)
            raise
        if view["status"] in _PENDING:
            self._unresolved[scope] = _SubmissionReservation(view["status"])
        else:
            self._unresolved.pop(scope, None)
        return view
