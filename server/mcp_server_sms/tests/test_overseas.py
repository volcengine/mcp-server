"""国际/港澳台短信服务开通、只读查询、模板申请、单发与统计排障测试。"""

import hmac
import json

import httpx
import pytest
from conftest import auth_header
from test_form_parity import form_api, private

from mcp_server_sms.auth import Credentials
from mcp_server_sms.configuration import FORM_CONFIG


def test_sms_intl_onboarding_isolated_from_domestic():
    catalog = FORM_CONFIG["smsIntlOnboarding"]
    all_ids = [item["id"] for item in catalog["protocols"]]
    assert all_ids == [68938, 67343, 67416, 136520]
    activated = False

    def respond(action, params):
        nonlocal activated
        if action == "ListAllSmsProduct":
            return {
                "status": 1,
                "isNewAccount": False,
                "businessName": "海外测试主体",
                "documents": [66708],  # 国内待签协议不阻塞国际开通
                "list": [
                    {"product": "sms", "status": 2, "userStatus": 1, "isAllowed": True},
                    {
                        "product": "sms_intl",
                        "status": 2 if activated else 0,
                        "userStatus": 1 if activated else 0,
                        "isAllowed": True,
                    },
                ],
            }
        if action == "ConfirmProtocolDocument":
            assert params == {"product": "sms_intl", "documents": all_ids}
            return {"success": all_ids, "fail": []}
        assert action == "ActivateSmsProductInOneStep"
        assert params == {"product": ["sms_intl"]}
        activated = True
        return {"list": [{"product": "sms_intl", "orderStatus": 1}]}

    with form_api(respond) as (call, calls):
        opened = call("open_sms_service_onboarding", {"product": "sms_intl"})
        assert opened["structuredContent"]["form"] == "service"
        assert opened["_meta"]["sms/form"]["prefill"] == {"product": "sms_intl"}
        assert calls == []

        status_view = private(call("get_sms_service_onboarding", {"product": "sms_intl"}))
        assert status_view["product"] == "sms_intl"
        assert status_view["status"] == "activation_required"
        assert [item["id"] for item in status_view["protocols"]] == all_ids

        # 国际确认凭据不能用于提交国内商品
        wrong_product = call(
            "submit_sms_service_onboarding",
            {"confirmation": status_view["confirmation"], "product": "sms"},
        )
        assert wrong_product["isError"]
        assert wrong_product["structuredContent"]["error"]["code"] == "service_confirmation_changed"

        submitted = private(
            call(
                "submit_sms_service_onboarding",
                {"confirmation": status_view["confirmation"], "product": "sms_intl"},
            )
        )
        assert submitted["status"] == "available"
        assert submitted["product"] == "sms_intl"
        assert [action for action, _ in calls].count("ActivateSmsProductInOneStep") == 1


def test_legacy_domestic_onboarding_confirmation_accepted_only_for_sms():
    catalog = FORM_CONFIG["smsOnboarding"]
    all_ids = [item["id"] for item in catalog["protocols"]]
    activated = False

    def respond(action, params):
        nonlocal activated
        if action == "ListAllSmsProduct":
            return {
                "status": 1,
                "isNewAccount": False,
                "businessName": "国内升级兼容主体",
                "documents": [],
                "list": [
                    {
                        "product": "sms",
                        "status": 2 if activated else 0,
                        "userStatus": 1 if activated else 0,
                        "isAllowed": True,
                    },
                    {"product": "sms_intl", "status": 0, "userStatus": 0, "isAllowed": True},
                ],
            }
        if action == "ConfirmProtocolDocument":
            assert params == {"product": "sms", "documents": all_ids}
            return {"success": all_ids, "fail": []}
        assert action == "ActivateSmsProductInOneStep"
        assert params == {"product": ["sms"]}
        activated = True
        return {"list": [{"product": "sms", "orderStatus": 1}]}

    creds = Credentials.from_headers({"authorization": auth_header("one")})
    legacy_view = {
        "status": "activation_required",
        "businessName": "国内升级兼容主体",
        "protocols": catalog["protocols"],
        "consoleUrl": catalog["consoleUrl"],
        "pricingUrl": catalog["pricingUrl"],
    }
    legacy_payload = json.dumps({
        "view": legacy_view,
        "accountStatus": 1,
        "newAccount": False,
        "productStatus": 0,
        "userStatus": 0,
        "documents": [],
        "accessKey": creds.access_key,
        "sessionToken": creds.session_token,
    }, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    legacy_token = hmac.digest(creds.secret_key.encode(), b"sms-onboarding\0" + legacy_payload, "sha256").hex()

    with form_api(respond) as (call, calls):
        # 旧版国内确认凭据不得跨商品用于国际开通
        rejected = call(
            "submit_sms_service_onboarding",
            {"confirmation": legacy_token, "product": "sms_intl"},
        )
        assert rejected["isError"]
        assert rejected["structuredContent"]["error"]["code"] == "service_confirmation_changed"

        # 滚动升级期间，旧副本签发的国内开通凭据可在新副本顺利完成国内提交
        submitted = private(call("submit_sms_service_onboarding", {"confirmation": legacy_token}))
        assert submitted["status"] == "available"
        assert submitted["product"] == "sms"
        assert [action for action, _ in calls].count("ActivateSmsProductInOneStep") == 1


def test_only_shared_list_templates_exposes_international_catalogs():
    def respond(action, params):
        assert action == "GetSmsTemplateList"
        assert params == {"Action": action, "Version": "2026-01-01", "area": "overseas", "subAccount": "intl-grp", "name": "otp"}
        return {"list": [{"templateId": "A", "status": 1, "isOrder": True},
                         {"templateId": "B", "status": 3, "isOrder": False, "content": "Code ${pin}"}]}

    with form_api(respond) as (call, calls):
        for action in ("GetSmsTemplateList", "GetPublicTemplateList", "ApplySmsTemplate"):
            assert call("query_sms_resources", {"request": {"action": action, "params": {}}})["isError"]
        for params in ({"sub_accounts": ["a", "b"]}, {"sub_accounts": [""]}, {"sub_accounts": ["grp"], "signatures": ["s"]}):
            assert call("list_templates", {"area": "overseas", **params})["isError"]
        assert not calls
        got = call("list_templates", {"area": "overseas", "sub_accounts": ["intl-grp"],
                                      "name": "otp", "page_size": 1})
        assert not got.get("isError"), got
        result = got["structuredContent"]["result"]
        assert result == {
            "list": [{
                "templateId": "B", "status": 3, "isOrder": False, "content": "Code ${pin}",
                "source": "custom", "variableNames": ["pin"],
            }],
            "matchedCount": 1, "pageIndex": 1, "mayHaveMore": True, "nextPageIndex": 2, "totalKnown": False,
        }


def test_custom_candidates_do_not_depend_on_public_catalog_availability():
    def respond(action, params):
        if action == "GetPublicTemplateList":
            return httpx.Response(429, json={"ResponseMetadata": {"Error": {"Code": "TooManyRequests", "Message": "limit"}}})
        assert action == "GetSmsTemplateList" and params["subAccount"] == "grp"
        rows = [
            {"templateId": "pending", "isOrder": True, "status": 1, "content": "Pending ${code}"},
            {"templateId": "owned", "isOrder": False, "status": 3, "content": "Use ${pin}"},
        ]
        return {"list": [{"channelType": "I18N_OTP", **r} for r in rows]}

    with form_api(respond) as (call, calls):
        args = {"area": "overseas", "channel_type": "I18N_OTP"}
        got = call("list_templates", {**args, "sub_accounts": ["grp"]})
        assert not got.get("isError"), got
        items = got["structuredContent"]["result"]["list"]
        assert [(r["templateId"], r["source"], r["variableNames"]) for r in items] == [
            ("owned", "custom", ["pin"]), ("pending", "custom", ["code"]),
        ]
        assert [action for action, _ in calls] == ["GetSmsTemplateList"]
        assert call("list_templates", args)["isError"]
        assert [action for action, _ in calls] == ["GetSmsTemplateList", "GetPublicTemplateList"]


def test_application_review_keeps_a_missing_receipt_in_its_own_group():
    records = []
    def respond(action, params):
        assert action == "GetSmsTemplateList" and params["subAccount"] == "grp"
        assert params["templateId"] == "new-id" and "custom_only" not in params
        return {"list": records}

    with form_api(respond) as (call, calls):
        args = {"area": "overseas", "template_id": "new-id", "custom_only": True}
        assert call("list_templates", args)["isError"]
        assert call("list_templates", {**args, "area": "cn", "sub_accounts": ["grp"]})["isError"]
        assert not calls
        args["sub_accounts"] = ["grp"]
        empty = call("list_templates", args)["structuredContent"]["result"]
        assert empty["list"] == [] and empty["nextPageIndex"] is None
        records.append({"templateId": "new-id", "isOrder": True, "status": 1})
        found = call("list_templates", args)["structuredContent"]["result"]
        assert found["list"] == [{**records[0], "source": "custom"}]
        assert [action for action, _ in calls] == ["GetSmsTemplateList", "GetSmsTemplateList"]


def test_overseas_unified_catalog_id_lookup_short_circuits_custom_and_falls_back_to_public():
    def respond(action, params):
        if action == "GetSmsTemplateList":
            if params.get("templateId") == "ST_1":
                return {"list": [
                    {"templateId": "ST_1", "isOrder": True, "status": 1, "content": "Code ${code}"},
                    {"templateId": "ST_1", "isOrder": False, "status": 3, "content": "Code ${code}"},
                ]}
            return {"list": []}
        assert action == "GetPublicTemplateList"
        return {"list": [{"templateId": "SPT_1", "channelType": "I18N_OTP", "content": "Use ${auth}", "needWhitelist": True}]}

    with form_api(respond) as (call, calls):
        custom = call("list_templates", {"area": "overseas", "sub_accounts": ["grp"], "template_id": "ST_1"})
        assert not custom.get("isError"), custom
        res = custom["structuredContent"]["result"]
        assert [r["isOrder"] for r in res["list"]] == [True, False]
        assert res["matchedCount"] == 2 and res["mayHaveMore"] is False and res["nextPageIndex"] is None
        assert [a for a, _ in calls] == ["GetSmsTemplateList"]

        calls.clear()
        public = call("list_templates", {"area": "overseas", "sub_accounts": ["grp"], "template_id": "SPT_1"})
        assert not public.get("isError"), public
        pub_res = public["structuredContent"]["result"]
        assert pub_res["list"][0]["templateId"] == "SPT_1"
        assert pub_res["list"][0]["source"] == "public"
        assert pub_res["list"][0]["variableNames"] == ["auth"]
        assert pub_res["mayHaveMore"] is False and pub_res["nextPageIndex"] is None
        assert [a for a, _ in calls] == ["GetSmsTemplateList", "GetPublicTemplateList"]


def test_unified_pagination_keeps_each_source_on_its_own_page():
    row = {"channelType": "I18N_OTP", "isOrder": False, "status": 3}

    def respond(action, params):
        if action == "GetSmsTemplateList":
            assert "pageIndex" not in params
            rows = [{**row, "templateId": f"pay-{i}", "content": "Payment ${pin}"} for i in range(100)]
            rows.append({**row, "templateId": "login", "content": "Login ${pin}"})
        else:
            page = int(params["pageIndex"])
            if page < 9:
                return {"list": []}
            content = "Payment ${pin}" if page == 9 else "Login ${pin}"
            rows = [{**row, "templateId": f"pub-{page}", "content": content}]
        return {"list": rows}

    with form_api(respond) as (call, calls):
        base = {"area": "overseas", "channel_type": "I18N_OTP"}
        # 101 条自建（page_size=100）：第 1 页仅返回前 100 条自建，不触发公共请求
        first = call("list_templates", {**base, "sub_accounts": ["grp"], "page_size": 100})["structuredContent"]["result"]
        assert len(first["list"]) == 100 and first["mayHaveMore"] is True and first["nextPageIndex"] == 2
        assert [a for a, _ in calls] == ["GetSmsTemplateList"]
        # 第 2 页仅返回第 101 条自建模板。
        second = call("list_templates", {**base, "sub_accounts": ["grp"], "page_size": 100, "page": first["nextPageIndex"]})["structuredContent"]["result"]
        assert [x["templateId"] for x in second["list"]] == ["login"]
        assert (second["pageIndex"], second["nextPageIndex"], second["nextSource"]) == (2, 3, "public")
        assert [a for a, _ in calls] == ["GetSmsTemplateList", "GetSmsTemplateList"]
        third = call("list_templates", {**base, "sub_accounts": ["grp"], "page_size": 100,
                                        "page": second["nextPageIndex"]})["structuredContent"]["result"]
        assert [x["templateId"] for x in third["list"]] == ["pub-9"]
        assert (third["pageIndex"], third["nextPageIndex"]) == (11, 12)
        replay = call("list_templates", {**base, "sub_accounts": ["grp"], "page_size": 100,
                                         "page": third["pageIndex"]})["structuredContent"]["result"]
        assert replay == third
        calls.clear()
        visible = call("list_templates", {**base, "page_size": 1})["structuredContent"]["result"]
        assert visible["list"][0]["templateId"] == "pub-9" and visible["pageIndex"] == 9 and visible["nextPageIndex"] == 10
        replay = call("list_templates", {**base, "page_size": 1, "page": visible["pageIndex"]})
        assert replay["structuredContent"]["result"] == visible
        later = call("list_templates", {**base, "page_size": 1, "page": visible["nextPageIndex"]})["structuredContent"]["result"]
        assert later["list"][0]["templateId"] == "pub-10" and later["pageIndex"] == 10


def test_domestic_list_keeps_its_original_request_and_rejects_overseas_only_options():
    def respond(action, params):
        assert action == "ListSmsTemplateForAgent"
        assert params == {
            "TemplateId": "domestic", "Signatures": ["签名"], "SubAccounts": ["grp"], "Page": 2, "PageSize": 5,
        }
        return {"List": [{"TemplateId": "domestic"}], "Total": 9}

    args = {"template_id": "domestic", "signatures": ["签名"], "sub_accounts": ["grp"], "page": 2, "page_size": 5}
    with form_api(respond) as (call, calls):
        for scope in ({}, {"area": "cn"}):
            assert call("list_templates", {**scope, "channel_type": "I18N_OTP"})["isError"]
            assert call("list_templates", {**scope, "name": "Login"})["isError"]
            got = call("list_templates", {**scope, **args})
            assert got["structuredContent"]["result"] == {"List": [{"TemplateId": "domestic"}], "Total": 9}
        assert [a for a, _ in calls] == ["ListSmsTemplateForAgent"] * 2


@pytest.mark.parametrize(("reply", "code", "unknown"), [
    (httpx.ReadTimeout("read timed out"), "ReadTimeout", True),
    (httpx.WriteTimeout("write timed out"), "WriteTimeout", True),
    (httpx.ConnectTimeout("not connected"), "ConnectTimeout", False),
    (httpx.PoolTimeout("no connection"), "PoolTimeout", False),
    (httpx.Response(504, text="gateway timeout"), "http_504", True),
    (httpx.Response(200, json={"Result": {}}), "invalid_response", True),
    *[(httpx.Response(200, json={"ResponseMetadata": {"RequestId": "ticket-request", "Error": {
        "Code": business_code, "Message": "原始报错",
    }}}), business_code, uncertain) for business_code, uncertain in ((1999, True), ("SY:0500", True), (1007, False))],
])
def test_template_submission_reports_the_outcome_of_the_physical_write(reply, code, unknown):
    request = {"subAccount": "g", "name": "OTP", "channelType": "I18N_OTP", "content": "Welcome"}

    def respond(action, _params):
        if action == "GetSubAccountDetail":
            return {"subAccountId": "g"}
        assert action == "ApplySmsTemplate"
        if isinstance(reply, Exception):
            raise reply
        return reply

    with form_api(respond) as (call, calls):
        view = private(call("preview_overseas_template", {"request": request}))
        got = call("submit_overseas_template", {"request": request, "confirmation": view["confirmation"]})
        error = got["structuredContent"]["error"]
        assert got["isError"] and error["code"] == code and error["outcome_unknown"] is unknown
        if isinstance(reply, httpx.Response) and code in (1999, "SY:0500", 1007):
            assert error["message"] == "原始报错" and error["backend_response"] == reply.json()
            assert got["structuredContent"]["request_id"] == "ticket-request"
        assert [a for a, _ in calls] == ["GetSubAccountDetail", "GetSubAccountDetail", "ApplySmsTemplate"]


def test_reconcile_uses_exact_name_before_limiting_the_returned_catalog():
    def respond(action, params):
        assert action == "GetSmsTemplateList"
        assert params["name"] == "Login" and params["subAccount"] == "g" and "exact_name" not in params
        rows = [{"name": f"Login {i}", "channelType": "I18N_OTP", "id": i} for i in range(20)]
        rows.append({"name": "Login", "channelType": "I18N_MKT", "id": 45})
        rows.extend({"name": "Login", "channelType": "I18N_OTP", "id": i} for i in (55, 56))
        return {"list": rows}

    args = {"area": "overseas", "sub_accounts": ["g"], "name": "Login", "channel_type": "I18N_OTP"}
    with form_api(respond) as (call, calls):
        ordinary = call("list_templates", {**args, "page_size": 1})["structuredContent"]["result"]
        assert ordinary["list"][0]["name"] == "Login 0"
        exact = call("list_templates", {**args, "exact_name": True, "page_size": 1})["structuredContent"]["result"]
        assert [row["id"] for row in exact["list"]] == [55] and exact["matchedCount"] == 2
        for invalid in ({"area": "cn"}, {"name": None}, {"sub_accounts": None}):
            assert call("list_templates", {**args, **invalid, "exact_name": True})["isError"]
        assert [act for act, _ in calls] == ["GetSmsTemplateList", "GetSmsTemplateList"]


def test_template_precheck_timeout_has_no_write_to_reconcile():
    def respond(action, _params):
        assert action == "GetSubAccountDetail"
        raise httpx.ReadTimeout("could not read group")
    with form_api(respond) as (call, calls):
        got = call("submit_overseas_template", {
            "request": {"subAccount": "g", "name": "OTP", "channelType": "I18N_OTP", "content": "Welcome"},
            "confirmation": {"signature": "a" * 64, "expires_at": 4000000000},
        })
        assert got["isError"] and got["structuredContent"]["action"] == "GetSubAccountDetail"
        assert not got["structuredContent"]["error"].get("outcome_unknown")
        assert [a for a, _ in calls] == ["GetSubAccountDetail"]


def test_overseas_template_preview_submit_and_expiry(monkeypatch):
    now = [2000000000]
    for module in ("overseas_checks", "server"):
        monkeypatch.setattr(f"mcp_server_sms.{module}.time", lambda: now[0])

    def respond(action, params):
        if action == "GetSubAccountDetail":
            assert params["subAccount"] == "intl-grp"
            return {"subAccountId": "intl-grp", "status": 1}
        assert action == "ApplySmsTemplate"
        assert params == {
            "subAccount": "intl-grp",
            "name": "Login OTP",
            "channelType": "I18N_OTP",
            "content": "Your code is ${code}.",
            "area": "overseas",
            "desc": "User login verification",
        }
        return {"templateId": "ST_intl_new", "status": 1}

    request = {
        "subAccount": "intl-grp",
        "name": "Login OTP",
        "channelType": "I18N_OTP",
        "content": "Your code is ${code}.",
        "desc": "User login verification",
    }
    with form_api(respond) as (call, calls):
        opened = call("open_overseas_template_form", {"prefill": request})
        assert opened["structuredContent"]["form"] == "overseas_template"
        assert opened["_meta"]["sms/form"]["prefill"] == request
        assert calls == []

        bad_short = call(
            "preview_overseas_template",
            {"request": {**request, "shortUrlConfig": {"isEnabled": "1"}}},
        )
        assert bad_short["isError"]
        assert bad_short["structuredContent"]["error"]["code"] == "invalid_short_link"

        preview = private(call("preview_overseas_template", {"request": request}))
        assert preview["area"] == "overseas"
        assert preview["variables"] == ["code"]
        assert preview["signatureRequired"] is False
        assert "billingEstimate" not in preview
        assert [name for name, _ in calls] == ["GetSubAccountDetail"]

        tampered = call(
            "submit_overseas_template",
            {"request": {**request, "name": "Changed"}, "confirmation": preview["confirmation"]},
        )
        assert tampered["isError"]
        assert tampered["structuredContent"]["error"]["code"] == "overseas_template_confirmation_changed"

        submitted = call(
            "submit_overseas_template",
            {"request": request, "confirmation": preview["confirmation"]},
        )
        assert not submitted.get("isError")
        assert submitted["structuredContent"]["result"]["templateId"] == "ST_intl_new"

        now[0] += 300
        expired = call(
            "submit_overseas_template",
            {"request": request, "confirmation": preview["confirmation"]},
        )
        assert expired["isError"]
        assert expired["structuredContent"]["error"]["code"] == "overseas_template_confirmation_expired"
        assert [name for name, _ in calls].count("ApplySmsTemplate") == 1


def test_overseas_send_preview_content_estimate_confirmation_and_message_id():
    test_body = "Welcome to the app."

    def respond(action, params):
        if action == "GetSmsTemplateList":
            assert params["area"] == "overseas"
            assert params["subAccount"] == "intl-grp"
            return {
                "list": [{
                    "templateId": "ST_intl_otp", "isOrder": False,
                    "channelType": "I18N_OTP",
                    "status": 3,
                    "content": "${body}",
                }],
                "total": 1,
            }
        assert action == "SendSms"
        assert params == {
            "SmsAccount": "intl-grp",
            "TemplateID": "ST_intl_otp",
            "PhoneNumbers": "+60123456789,+6591234567",
            "TemplateParam": json.dumps({"body": test_body}, separators=(",", ":")),
            "From": "VolcBrand",
            "Sign": "BrandSign",
        }
        # 对齐 SendSms 响应契约的 MessageID 键名
        return {"MessageID": ["intl-msg-1", "intl-msg-2"]}

    request = {
        "subAccount": "intl-grp",
        "templateId": "ST_intl_otp",
        "mobiles": ["0060123456789", "+6591234567"],
        "templateParams": {"body": test_body},
        "from": "VolcBrand",
        "sign": "BrandSign",
    }
    with form_api(respond) as (call, calls):
        domestic = call(
            "preview_overseas_sms_send",
            {"request": {**request, "mobiles": ["+8613800138000"]}},
        )
        assert domestic["isError"]
        dup = call(
            "preview_overseas_sms_send",
            {"request": {**request, "mobiles": ["0060123456789", "+60123456789"]}},
        )
        assert dup["isError"]
        assert calls == []

        preview_res = call("preview_overseas_sms_send", {"request": request})
        assert not preview_res.get("isError")
        view = preview_res["structuredContent"]["result"]
        assert view["recipientCount"] == 2
        assert view["maskedRecipients"] == ["+601****6789", "+659****4567"]
        assert "billingEstimate" not in view and "estimatedSegments" not in view
        assert [name for name, _ in calls] == ["GetSmsTemplateList"]
        assert "123456789" not in json.dumps(view)

        sent = call(
            "send_overseas_sms",
            {"request": request, "confirmation": view["confirmation"]},
        )
        assert not sent.get("isError")
        assert sent["structuredContent"]["result"]["MessageID"] == ["intl-msg-1", "intl-msg-2"]
        assert [name for name, _ in calls] == ["GetSmsTemplateList", "GetSmsTemplateList", "SendSms"]


def test_shared_send_logs_and_overseas_statistics(monkeypatch):
    monkeypatch.setattr("mcp_server_sms.server.time", lambda: 2000000000)

    def respond(action, params):
        if action == "ListSmsSendLogForAgent":
            assert params == {"SubAccount": "grp", "Page": 2, "PageSize": 2,
                              "FromTime": 2000000000 - 86400, "ToTime": 2000000000}
            return {"List": [
                {"MessageId": "intl-msg-1", "ChannelType": "I18N_OTP", "ReceiptTime": 1999995000123,
                 "Mobile": "+6591234567", "Content": "private content"},
                {"MessageId": "cn-msg-2", "ChannelType": "CN_NTC"},
            ], "Total": 7}
        assert action == "GetTotalSendCountStatV4ForAgent"
        assert params["IsDomestic"] == 2
        assert params["ChannelType"] == ["I18N_OTP"]
        assert params["IsoCode"] == ["SG", "MY"]
        # 对齐统计查询接口契约：Carrier 必须是单个字符串而非数组
        assert params["Carrier"] == "Singtel"
        assert params["IsoCodeGroup"] == 1
        assert params["CarrierGroup"] == 1
        return {"DataPoints": [], "TotalAllSendCount": 10}

    with form_api(respond) as (call, calls):
        logs = call("list_send_logs", {"sub_account": "grp", "from_time": None, "page": 2, "page_size": 2})
        assert not logs.get("isError")
        assert logs["structuredContent"]["result"] == {"List": [
            {"MessageId": "intl-msg-1", "ChannelType": "I18N_OTP", "ReceiptTime": 1999995000123},
            {"MessageId": "cn-msg-2", "ChannelType": "CN_NTC"},
        ], "Total": 7}

        for unsupported in ("iso_code", "carrier", "status", "error_code", "tpl_type"):
            assert call("list_send_logs", {unsupported: "invalid"})["isError"]
        for invalid in ({"from_time": True}, {"to_time": False}, {"from_time": "100"},
                        {"from_time": "null"}, {"to_time": "null"}, {"mobile": "null"},
                        {"from_time": 0}, {"to_time": 0}, {"from_time": -10}, {"to_time": -1}):
            assert call("list_send_logs", invalid)["isError"]
        assert call("list_send_logs", {"from_time": 200, "to_time": 100})["isError"]
        assert len(calls) == 1

        bad_stat = call(
            "get_send_statistics",
            {"start_time": 100, "end_time": 200, "is_domestic": 2, "channel_type": "CN_OTP"},
        )
        assert bad_stat["isError"]

        bad_carrier_type = call(
            "get_send_statistics",
            {"start_time": 100, "end_time": 200, "is_domestic": 2, "carrier": ["Singtel"]},
        )
        assert bad_carrier_type["isError"]

        stat = call(
            "get_send_statistics",
            {
                "start_time": 100,
                "end_time": 200,
                "is_domestic": 2,
                "channel_type": "I18N_OTP",
                "iso_code": ["SG", "MY"],
                "carrier": "Singtel",
                "iso_code_group": 1,
                "carrier_group": 1,
            },
        )
        assert not stat.get("isError")
        assert stat["structuredContent"]["result"]["TotalAllSendCount"] == 10


@pytest.mark.parametrize(("mobile", "wire_mobile"), [
    ("13800000000", "13800000000"),
    ("+85291234567", "+85291234567"),
    ("0085291234567", "+85291234567"),
])
def test_shared_send_logs_filter_by_recipient(mobile, wire_mobile):
    def respond(action, params):
        assert action == "ListSmsSendLogForAgent"
        assert params == {"Mobile": wire_mobile, "MessageId": "null", "FromTime": 100, "ToTime": 200,
                          "Page": 1, "PageSize": 20}
        return {"List": [], "Total": 0}

    with form_api(respond) as (call, _):
        result = call("list_send_logs", {"mobile": mobile, "message_id": "null", "from_time": 100, "to_time": 200})
        assert result["structuredContent"]["result"] == {"List": [], "Total": 0}


def test_public_template_filter_scans_next_page_when_first_page_has_zero_matches():
    def respond(action, params):
        assert action == "GetPublicTemplateList"
        assert "channelType" not in params
        page = params["pageIndex"]
        if page == "1":
            return {"list": [{"templateId": "PUB_mkt_1", "channelType": "I18N_MKT"}], "total": 1}
        if page == "2":
            return {"list": [{"templateId": "PUB_otp_2", "channelType": "I18N_OTP"}], "total": 1}
        return {"list": [], "total": 0}

    with form_api(respond) as (call, calls):
        res = call("list_templates", {"area": "overseas", "channel_type": "I18N_OTP",
                                      "page": 1, "page_size": 1})
        assert not res.get("isError")
        result = res["structuredContent"]["result"]
        assert [item["templateId"] for item in result["list"]] == ["PUB_otp_2"]
        assert result["list"][0]["source"] == "public"
        assert result["pageIndex"] == 2
        assert result["matchedCount"] == 1
        assert result["totalKnown"] is False
        assert result["mayHaveMore"] is True
        assert result["nextPageIndex"] == 3
        assert len(calls) == 2


def test_public_template_hidden_pages_and_scan_limit_preserve_next_unread_page():
    def respond(action, params):
        assert action == "GetPublicTemplateList"
        page = int(params["pageIndex"])
        if page in (1, 20):
            return {"list": [], "total": 0}
        kind = "I18N_OTP" if page == 21 else "I18N_MKT"
        return {"list": [{"templateId": str(page), "channelType": kind}], "total": 1}

    def query(call, **params):
        envelope = call("list_templates", {"area": "overseas", "page_size": 1, **params})
        assert not envelope.get("isError")
        return envelope["structuredContent"]["result"]

    with form_api(respond) as (call, calls):
        hidden = query(call, page=1)
        assert (hidden["list"], hidden["mayHaveMore"], hidden["nextPageIndex"]) == ([], True, 2)
        calls.clear()
        first = query(call, page=1, channel_type="I18N_OTP")
        assert [int(params["pageIndex"]) for _, params in calls] == list(range(1, 21))
        assert (first["pageIndex"], first["nextPageIndex"], first["mayHaveMore"]) == (1, 21, True)
        second = query(call, page=first["nextPageIndex"], channel_type="I18N_OTP")
        assert second["list"] == [{"templateId": "21", "channelType": "I18N_OTP", "source": "public"}]
        calls.clear()
        last = query(call, page=2147483647, channel_type="I18N_OTP")
        assert len(calls) == 1
        assert (last["pageIndex"], last["mayHaveMore"], last["nextPageIndex"]) == (2147483647, False, None)


@pytest.mark.parametrize("visible", [True, False])
def test_public_preview_rechecks_catalog_pages(visible):
    target = {"templateId": "SPT_1", "channelType": "I18N_OTP", "content": "fixture"}
    def respond(action, params):
        if action == "GetSmsTemplateList":
            return {"list": []}
        assert action == "GetPublicTemplateList" and params["pageSize"] == "100"
        if params.get("templateId"):
            return {"list": [{**target, "templateId": "SPT_10"}], "total": 1}
        return {"list": [target] if visible and params["pageIndex"] == "2" else []}

    with form_api(respond) as (call, calls):
        got = call("preview_overseas_sms_send", {"request": {
            "subAccount": "g", "templateId": "SPT_1", "mobiles": ["+12025550123"], "templateParams": {},
        }})
        pages = [params for action, params in calls if action == "GetPublicTemplateList"]
        if visible:
            assert not got.get("isError"), got
            assert got["structuredContent"]["result"]["renderedContent"] == "fixture"
            assert [x["pageIndex"] for x in pages] == ["1","1","2"]
        else:
            assert got["structuredContent"]["error"]["code"] == "template_catalog_incomplete"
            assert [int(x["pageIndex"]) for x in pages[1:]] == list(range(1, 21))


@pytest.mark.parametrize("invalid", [
    {"status": 1, "isOrder": True}, {"status": 3, "isOrder": True}, {"status": 3}, {"isOrder": False},
])
def test_send_preview_requires_a_formal_approved_custom_record(invalid):
    def respond(action, params):
        assert action == "GetSmsTemplateList"
        assert params == {"Action": action, "Version": "2026-01-01", "subAccount": "grp", "area": "overseas", "templateId": "ST_1"}
        return {"list": [{"templateId": "ST_1", "content": "fixture", "channelType": "I18N_OTP", **invalid}]}

    with form_api(respond) as (call, calls):
        failed = call("preview_overseas_sms_send", {"request": {
            "subAccount": "grp", "templateId": "ST_1", "mobiles": ["+12025550123"], "templateParams": {},
        }})
        assert failed["isError"]
        assert failed["structuredContent"]["error"]["code"] == "template_not_approved"
        assert [action for action, _ in calls] == ["GetSmsTemplateList"]


@pytest.mark.parametrize("bad_sender", ["   ", "Brand\nID", "Brand\tID", " LeadSpace", "TrailSpace "])
def test_overseas_send_rejects_control_or_blank_sender_id(bad_sender):
    with form_api(lambda _a, _p: {}) as (call, calls):
        res = call("preview_overseas_sms_send", {"request": {
            "subAccount": "grp", "templateId": "ST_1", "mobiles": ["+6591234567"],
            "templateParams": {}, "from": bad_sender,
        }})
        assert res["isError"]
        assert not calls


def test_overseas_mobile_masking_and_public_template_non_int_status():
    from mcp_server_sms.overseas_checks import mask_overseas_mobile

    assert mask_overseas_mobile("+85212345") == "+8****45"
    assert mask_overseas_mobile("+651234567") == "+6****67"
    assert mask_overseas_mobile("+6591234567") == "+659****4567"

    def respond(action, params):
        if action == "GetSmsTemplateList":
            return {"list": []}
        assert action == "GetPublicTemplateList"
        return {"list": [{"templateId": "SPT_bad", "channelType": "I18N_OTP", "content": "Hi", "status": "1"}]}

    with form_api(respond) as (call, _):
        failed = call("preview_overseas_sms_send", {"request": {
            "subAccount": "grp", "templateId": "SPT_bad", "mobiles": ["+12025550123"], "templateParams": {},
        }})
        assert failed["isError"]
        assert failed["structuredContent"]["error"]["code"] == "template_not_approved"


@pytest.mark.parametrize("content", ["Code ${volc_sms_url_token}", "${a}${volc_sms_url_token}${b}"])
def test_overseas_template_reserved_variable_rejected_before_resource_query(content):
    with form_api(lambda *_: pytest.fail("不应调用业务接口")) as (call, calls):
        result = call("preview_overseas_template", {"request": {
            "subAccount": "g", "name": "OTP", "channelType": "I18N_OTP", "content": content,
        }})
        assert result["structuredContent"]["error"]["code"] == "reserved_template_variable"
        assert not calls


@pytest.mark.parametrize("detail,code", [
    ({"subAccountId": "g", "status": 2}, "sub_account_disabled"),
    ({"subAccountId": "other", "status": 1}, "invalid_response"),
    ({"status": 1}, "invalid_response"),
    ({"subAccountId": "g", "status": "1"}, "invalid_response"),
    ({"subAccountId": "g", "status": True}, "invalid_response"),
    ({"subAccountId": "g", "status": 9}, "invalid_response"),
])
def test_overseas_template_group_identity_and_status_fail_closed(detail, code):
    def respond(action, params):
        assert action == "GetSubAccountDetail" and params["subAccount"] == "g"
        return detail

    with form_api(respond) as (call, calls):
        result = call("preview_overseas_template", {"request": {
            "subAccount": "g", "name": "OTP", "channelType": "I18N_OTP", "content": "Welcome",
        }})
        assert result["structuredContent"]["error"]["code"] == code
        assert [a for a, _ in calls] == ["GetSubAccountDetail"]


def test_overseas_template_group_disabled_between_precheck_and_submit_never_writes():
    disabled = False

    def respond(action, params):
        assert action == "GetSubAccountDetail"
        return {"subAccountId": "g", "status": 2 if disabled else 1}

    request = {"subAccount": "g", "name": "OTP", "channelType": "I18N_OTP", "content": "Welcome"}
    with form_api(respond) as (call, calls):
        checked = private(call("preview_overseas_template", {"request": request}))
        disabled = True
        result = call("submit_overseas_template", {"request": request, "confirmation": checked["confirmation"]})
        assert result["structuredContent"]["error"]["code"] == "sub_account_disabled"
        assert [a for a, _ in calls] == ["GetSubAccountDetail", "GetSubAccountDetail"]
