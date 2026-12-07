"""双商品开通的工具契约、协议合并、逐商品回查与重叠提交保护。"""

import asyncio

import pytest
from test_form_parity import form_api, private

from mcp_server_sms.auth import Credentials
from mcp_server_sms.client import failure
from mcp_server_sms.configuration import FORM_CONFIG
from mcp_server_sms.protocol import SmsAPIError
from mcp_server_sms.service_onboarding import ServiceOnboarding

PRODUCTS = ["sms", "sms_intl"]
DOCUMENTS = [68938, 67343, 67416, 66708, 136520]


def account(statuses=None, documents=None):
    statuses = statuses or {p: 0 for p in PRODUCTS}
    return {"status": 1, "isNewAccount": False, "businessName": "示例主体",
            "documents": documents or [], "list": [
                {"product": p, "status": status, "userStatus": int(status == 2), "isAllowed": True}
                for p, status in statuses.items()
            ]}


def test_open_and_listing_never_write_or_preselect_other_products():
    value = account({**{p: 0 for p in PRODUCTS}, "Video_Message": 0})
    with form_api(lambda *_: value) as (call, calls):
        opened = call("open_sms_service_onboarding", {"product": "all"})
        assert opened["_meta"]["sms/form"]["prefill"] == {"product": "all"}
        assert not calls
        view = private(call("get_sms_service_onboarding", {"product": "all"}))
        assert [row["product"] for row in view["items"]] == PRODUCTS
        assert view["products"] == [] and view["protocols"] == []
        assert "confirmation" not in view
        assert len(calls) == 1


@pytest.mark.parametrize("args", [
    {"product": "all", "products": []},
    {"product": "all", "products": ["sms", "sms"]},
    {"product": "all", "products": ["Video_Message"]},
    {"product": "all", "products": PRODUCTS + ["sms"]},
    {"product": "sms", "products": ["sms"]},
])
def test_invalid_selections_fail_before_business_api(args):
    with form_api(lambda *_: account()) as (call, calls):
        assert call("get_sms_service_onboarding", args)["isError"]
        assert not calls


def test_all_activation_deduplicates_protocols_and_checks_each_product():
    active = False

    def respond(action, params):
        nonlocal active
        if action == "ListAllSmsProduct":
            return account({p: 2 if active else 0 for p in PRODUCTS})
        if action == "ConfirmProtocolDocument":
            assert params == {"product": "sms", "documents": DOCUMENTS}
            return {"success": DOCUMENTS, "fail": []}
        assert action == "ActivateSmsProductInOneStep"
        assert params == {"product": PRODUCTS}
        active = True
        # Response ordering need not match selection ordering.
        return {"list": [{"product": p, "orderStatus": 1} for p in reversed(PRODUCTS)]}

    with form_api(respond) as (call, calls):
        view = private(call("get_sms_service_onboarding", {"product": "all", "products": PRODUCTS}))
        assert [p["id"] for p in view["protocols"]] == DOCUMENTS
        result = private(call("submit_sms_service_onboarding", {
            "product": "all", "products": list(reversed(PRODUCTS)), "confirmation": view["confirmation"],
        }))
        assert result["status"] == "available"
        assert [row["status"] for row in result["items"]] == ["available", "available"]
        assert "confirmation" not in result
        assert [action for action, _ in calls] == [
            "ListAllSmsProduct", "ListAllSmsProduct", "ConfirmProtocolDocument",
            "ActivateSmsProductInOneStep", "ListAllSmsProduct",
        ]


@pytest.mark.parametrize("change", ["selection", "identity", "documents", "status"])
def test_confirmation_binds_selection_identity_and_snapshot(change):
    value = account()
    with form_api(lambda *_: value) as (call, calls):
        view = private(call("get_sms_service_onboarding", {"product": "all", "products": PRODUCTS}))
        if change == "documents":
            value["documents"] = [68938]
        if change == "status":
            value["list"][0]["status"] = 5
        result = call("submit_sms_service_onboarding", {
            "product": "all", "products": ["sms"] if change == "selection" else PRODUCTS,
            "confirmation": view["confirmation"],
        }, identity="other" if change == "identity" else "one")
        assert result["structuredContent"]["error"]["code"] == "service_confirmation_changed"
        assert all(action == "ListAllSmsProduct" for action, _ in calls)


def test_unselected_product_state_and_protocol_changes_do_not_invalidate_confirmation():
    value = account({"sms": 0, "sms_intl": 0}, [])
    activated = False

    def respond(action, params):
        nonlocal activated
        if action == "ListAllSmsProduct":
            return account({"sms": 2 if activated else 0, "sms_intl": value["list"][1]["status"]}, value["documents"])
        if action == "ConfirmProtocolDocument":
            assert params == {"product": "sms", "documents": [68938, 67343, 67416, 66708]}
            return {"success": params["documents"], "fail": []}
        assert action == "ActivateSmsProductInOneStep" and params == {"product": ["sms"]}
        activated = True
        return {"list": [{"product": "sms", "orderStatus": 1}]}

    with form_api(respond) as (call, calls):
        overview = private(call("get_sms_service_onboarding", {"product": "all"}))
        sms_option = next(opt for opt in overview["selectionOptions"] if opt["products"] == ["sms"])
        # 提交前未勾选的国际商品状态及国际专属协议发生变化，不应阻断只开通国内短信。
        value["list"][1]["status"] = 2
        value["documents"] = [136520]
        result = private(call("submit_sms_service_onboarding", {
            "product": "all", "products": ["sms"], "confirmation": sms_option["confirmation"],
        }))
        assert result["status"] == "available"
        assert [action for action, _ in calls] == [
            "ListAllSmsProduct", "ListAllSmsProduct", "ConfirmProtocolDocument",
            "ActivateSmsProductInOneStep", "ListAllSmsProduct",
        ]


def test_all_confirmation_cannot_submit_single_product():
    with form_api(lambda *_: account()) as (call, calls):
        view = private(call("get_sms_service_onboarding", {"product": "all", "products": ["sms"]}))
        result = call("submit_sms_service_onboarding", {"confirmation": view["confirmation"]})
        assert result["structuredContent"]["error"]["code"] == "service_confirmation_changed"
        assert all(action == "ListAllSmsProduct" for action, _ in calls)


def test_partial_protocol_signing_never_activates():
    def respond(action, params):
        if action == "ListAllSmsProduct":
            return account()
        assert action == "ConfirmProtocolDocument"
        return {"success": params["documents"][:-1], "fail": params["documents"][-1:]}

    with form_api(respond) as (call, calls):
        view = private(call("get_sms_service_onboarding", {"product": "all", "products": PRODUCTS}))
        result = private(call("submit_sms_service_onboarding", {
            "product": "all", "products": PRODUCTS, "confirmation": view["confirmation"],
        }))
        assert result["status"] == "protocol_confirmation_failed"
        assert result["failedDocuments"] == [136520] and "confirmation" not in result
        assert not any(action == "ActivateSmsProductInOneStep" for action, _ in calls)


@pytest.mark.parametrize("renewal_only", [False, True])
def test_protocol_renewal_only_activates_products_that_need_activation(renewal_only):
    value = account({"sms": 2, "sms_intl": 2 if renewal_only else 0}, [66708, 136520])
    signed = False

    def respond(action, params):
        nonlocal signed
        if action == "ListAllSmsProduct":
            return value
        if action == "ConfirmProtocolDocument":
            signed = True
            value["documents"] = []
            return {"success": params["documents"], "fail": []}
        assert signed and not renewal_only
        assert params == {"product": ["sms_intl"]}
        value["list"][1].update(status=2, userStatus=1)
        return {"list": [{"product": "sms_intl", "orderStatus": 1}]}

    with form_api(respond) as (call, calls):
        view = private(call("get_sms_service_onboarding", {"product": "all", "products": PRODUCTS}))
        if renewal_only:
            assert [p["id"] for p in view["protocols"]] == [66708, 136520]
        result = private(call("submit_sms_service_onboarding", {
            "product": "all", "products": PRODUCTS, "confirmation": view["confirmation"],
        }))
        assert result["status"] == "available"
        assert sum(action == "ActivateSmsProductInOneStep" for action, _ in calls) == int(not renewal_only)


@pytest.mark.parametrize("blocked", [3, 4, 1])
def test_closed_or_pending_products_cannot_be_selected(blocked):
    with form_api(lambda *_: account({"sms": 0, "sms_intl": blocked})) as (call, _):
        view = private(call("get_sms_service_onboarding", {"product": "all", "products": PRODUCTS}))
        assert view["status"] == "selection_unavailable" and "confirmation" not in view
        eligible = private(call("get_sms_service_onboarding", {"product": "all", "products": ["sms"]}))
        assert eligible["status"] == "confirmation_required"


async def test_partial_activation_preserves_order_detail_and_locks_only_unresolved_product():
    value, onboarding, credentials = account(), ServiceOnboarding(), Credentials("ak", "sk")
    calls = []

    async def call(action, params):
        calls.append((action, params))
        result = value
        if action == "ConfirmProtocolDocument":
            result = {"success": params["documents"], "fail": []}
        if action == "ActivateSmsProductInOneStep":
            value["list"][0].update(status=2, userStatus=1)
            result = {"list": [{"product": "sms", "orderStatus": 1},
                               {"product": "sms_intl", "orderStatus": 2, "orderDetail": "原始订单说明"}]}
        return {"success": True, "result": result, "request_id": "req"}

    preview = await onboarding.read(call, credentials, "all", PRODUCTS)
    result = await onboarding.submit(call, credentials, preview["confirmation"], "all", PRODUCTS)
    assert result["status"] == "submission_outcome_unknown"
    assert result["items"][0]["status"] == "available"
    assert result["items"][1]["orderDetail"] == "原始订单说明"
    assert (await onboarding.read(call, credentials, "sms_intl"))["status"] == "submission_outcome_unknown"
    with pytest.raises(SmsAPIError):
        await onboarding.submit(call, credentials, preview["confirmation"], "sms_intl")
    value["list"][1].update(status=2, userStatus=1)
    assert (await onboarding.read(call, credentials, "all"))["items"][1]["status"] == "available"
    assert len([action for action, _ in calls if action == "ActivateSmsProductInOneStep"]) == 1


@pytest.mark.parametrize("stage", ["ConfirmProtocolDocument", "ActivateSmsProductInOneStep"])
async def test_unknown_writes_remain_locked_across_single_and_all_views(stage):
    onboarding, credentials = ServiceOnboarding(), Credentials("ak", "sk")

    async def call(action, params):
        if action == stage:
            raise SmsAPIError(failure(action, "ReadTimeout", "原始网络错误", source="transport", outcome_unknown=None))
        result = account() if action == "ListAllSmsProduct" else {"success": params["documents"], "fail": []}
        return {"success": True, "result": result, "request_id": "req"}

    preview = await onboarding.read(call, credentials, "all", PRODUCTS)
    if stage == "ConfirmProtocolDocument":
        with pytest.raises(SmsAPIError):
            await onboarding.submit(call, credentials, preview["confirmation"], "all", PRODUCTS)
    else:
        result = await onboarding.submit(call, credentials, preview["confirmation"], "all", PRODUCTS)
        assert result["items"][0]["failure"]["error"]["message"] == "原始网络错误"
    for product in PRODUCTS:
        assert (await onboarding.read(call, credentials, product))["status"] == "submission_outcome_unknown"


@pytest.mark.parametrize("first", ["all", "sms"])
async def test_overlapping_single_and_all_submissions_reserve_before_read(first):
    onboarding, credentials = ServiceOnboarding(), Credentials("ak", "sk")
    entered, release = asyncio.Event(), asyncio.Event()

    async def call(action, params):
        if action == "ConfirmProtocolDocument":
            entered.set()
            await release.wait()
            result = {"success": params["documents"], "fail": []}
        elif action == "ActivateSmsProductInOneStep":
            result = {"list": [{"product": p, "orderStatus": 1} for p in params["product"]]}
        else:
            result = account()
        return {"success": True, "result": result, "request_id": "req"}

    selected = PRODUCTS if first == "all" else None
    preview = await onboarding.read(call, credentials, first, selected)
    submission = asyncio.create_task(onboarding.submit(call, credentials, preview["confirmation"], first, selected))
    await asyncio.wait_for(entered.wait(), 2)
    try:
        for product, products in [("sms", None), ("all", PRODUCTS)]:
            with pytest.raises(SmsAPIError) as caught:
                await onboarding.submit(call, credentials, preview["confirmation"], product, products)
            assert caught.value.result["error"]["code"] == "service_submission_pending"
        during = await onboarding.read(call, credentials, "all")
        assert during["items"][0]["status"] == "submission_in_progress"
    finally:
        release.set()
        await submission


def test_malformed_multi_order_response_is_not_retried():
    activated = False

    def respond(action, params):
        nonlocal activated
        if action == "ListAllSmsProduct":
            return account()
        if action == "ConfirmProtocolDocument":
            return {"success": params["documents"], "fail": []}
        activated = True
        return {"list": [{"product": "sms", "orderStatus": 1}]}

    with form_api(respond) as (call, _):
        view = private(call("get_sms_service_onboarding", {"product": "all", "products": PRODUCTS}))
        result = private(call("submit_sms_service_onboarding", {
            "product": "all", "products": PRODUCTS, "confirmation": view["confirmation"],
        }))
        assert activated and result["status"] == "submission_outcome_unknown"
        assert result["items"][1]["failure"]["error"]["code"] == "invalid_response"
        blocked = call("submit_sms_service_onboarding", {"product": "sms", "confirmation": view["confirmation"]})
        assert blocked["structuredContent"]["error"]["code"] == "service_submission_pending"


async def test_late_all_read_cannot_release_new_single_submission():
    import copy

    onboarding, credentials = ServiceOnboarding(), Credentials("ak", "sk")
    value = account({p: 2 for p in PRODUCTS}, [66708])
    entered, release = asyncio.Event(), asyncio.Event()

    async def call(action, params):
        result = value if action == "ListAllSmsProduct" else {"success": params["documents"], "fail": []}
        return {"success": True, "result": result, "request_id": "req"}

    async def delayed(action, params):
        assert action == "ListAllSmsProduct"
        snapshot = copy.deepcopy(value)
        entered.set()
        await release.wait()
        return {"success": True, "result": snapshot, "request_id": "old"}

    first = await onboarding.read(call, credentials, "all", ["sms"])
    await onboarding.submit(call, credentials, first["confirmation"], "all", ["sms"])
    value["documents"] = []
    late = asyncio.create_task(onboarding.read(delayed, credentials, "all"))
    await asyncio.wait_for(entered.wait(), 2)
    try:
        assert (await onboarding.read(call, credentials, "sms"))["status"] == "available"
        value["documents"] = [68938]
        second = await onboarding.read(call, credentials, "sms")
        await onboarding.submit(call, credentials, second["confirmation"], "sms")
    finally:
        release.set()
    result = await late
    assert result["items"][0]["status"] == "protocol_confirmation_pending"
    with pytest.raises(SmsAPIError):
        await onboarding.submit(call, credentials, second["confirmation"], "sms")


@pytest.mark.parametrize("problem", ["missing", "duplicate", "not_allowed", "forced_closed", "unknown_protocol", "account_disabled"])
def test_unavailable_account_or_product_never_receives_confirmation(problem):
    value = account()
    if problem == "missing":
        value["list"] = value["list"][:1]
    elif problem == "duplicate":
        value["list"].append(value["list"][1])
    elif problem == "not_allowed":
        value["list"][1]["isAllowed"] = False
    elif problem == "forced_closed":
        value["list"][1]["userStatus"] = 2
    elif problem == "unknown_protocol":
        value["documents"] = [999999]
    else:
        value["status"] = 2
    with form_api(lambda *_: value) as (call, _):
        preview = private(call("get_sms_service_onboarding", {"product": "all", "products": PRODUCTS}))
        assert preview["status"] == "selection_unavailable"
        assert "confirmation" not in preview


async def test_activation_error_retains_raw_failure_and_partial_success():
    onboarding, credentials, value = ServiceOnboarding(), Credentials("ak", "sk"), account()
    original = failure("ActivateSmsProductInOneStep", "1999", " 后端错误原文 ", "failed-request", outcome_unknown=None)

    async def call(action, params):
        if action == "ActivateSmsProductInOneStep":
            value["list"][0].update(status=2, userStatus=1)
            raise SmsAPIError(original)
        result = value if action == "ListAllSmsProduct" else {"success": params["documents"], "fail": []}
        return {"success": True, "result": result, "request_id": "req"}

    preview = await onboarding.read(call, credentials, "all", PRODUCTS)
    result = await onboarding.submit(call, credentials, preview["confirmation"], "all", PRODUCTS)
    assert result["status"] == "partially_available"
    assert result["items"][0]["status"] == "available"
    assert result["items"][1]["status"] == "activation_error"
    assert result["items"][1]["failure"] == original


def test_account_product_order_does_not_invalidate_confirmation():
    value = account()
    with form_api(lambda *_: value) as (call, calls):
        first = private(call("get_sms_service_onboarding", {"product": "all", "products": PRODUCTS}))
        value["list"].reverse()
        second = private(call("get_sms_service_onboarding", {"product": "all", "products": PRODUCTS}))
        assert first["confirmation"] == second["confirmation"]
        assert len(calls) == 2


@pytest.mark.parametrize("selected", [["sms"], ["sms_intl"], PRODUCTS])
def test_initial_listing_signs_choices_for_direct_submission_without_extra_review(selected):
    active = set()

    def respond(action, params):
        if action == "ListAllSmsProduct":
            return account({p: 2 if p in active else 0 for p in PRODUCTS})
        if action == "ConfirmProtocolDocument":
            return {"success": params["documents"], "fail": []}
        assert action == "ActivateSmsProductInOneStep"
        assert params["product"] == selected
        active.update(selected)
        return {"list": [{"product": p, "orderStatus": 1} for p in selected]}

    with form_api(respond) as (call, calls):
        result = call("get_sms_service_onboarding", {"product": "all"})
        assert "selectionOptions" not in result["structuredContent"]
        view = private(result)
        assert len(view["selectionOptions"]) == 3
        choice = next(option for option in view["selectionOptions"] if option["products"] == selected)
        assert len(choice["protocols"]) == (5 if len(selected) == 2 else 4)
        assert len(calls) == 1
        submitted = private(call("submit_sms_service_onboarding", {
            "product": "all", "products": selected, "confirmation": choice["confirmation"],
        }))
        assert submitted["status"] == "available"
        assert sum(action == "ListAllSmsProduct" for action, _ in calls) == 3


def test_initial_choices_do_not_authorize_closed_or_unresolved_products():
    with form_api(lambda *_: account({"sms": 0, "sms_intl": 3})) as (call, _):
        view = private(call("get_sms_service_onboarding", {"product": "all"}))
        assert [option["products"] for option in view["selectionOptions"]] == [["sms"]]
        assert view["products"] == []


@pytest.mark.parametrize("product,config_key,sla", [
    ("sms", "smsOnboarding", (66708, "短信服务等级协议", "https://www.volcengine.com/docs/6361/66708")),
    ("sms_intl", "smsIntlOnboarding", (136520, "短信服务等级协议（国际及港澳台短信）", "https://www.volcengine.com/docs/6361/136520")),
])
def test_onboarding_agreements_match_volcano_console_not_isv(product, config_key, sla):
    # vconsole-sms-v2/src/utils/sms-const.ts: 普通火山控制台不使用 ISV 计费结算规则。
    expected = [
        (68938, "产品和服务协议", "https://www.volcengine.com/docs/6256/68938"),
        (67343, "短信服务专用条款", "https://www.volcengine.com/docs/6361/67343"),
        (67416, "短信信息管理规范", "https://www.volcengine.com/docs/6361/67416"),
        sla,
    ]
    configured = FORM_CONFIG[config_key]["protocols"]
    assert [(row["id"], row["title"], row["url"]) for row in configured] == expected
    with form_api(lambda *_: account()) as (call, _):
        view = private(call("get_sms_service_onboarding", {"product": product}))
        assert view["protocols"] == configured
        all_view = private(call("get_sms_service_onboarding", {"product": "all"}))
        option = next(row for row in all_view["selectionOptions"] if row["products"] == [product])
        assert option["protocols"] == configured
        both = next(row for row in all_view["selectionOptions"] if row["products"] == PRODUCTS)
        assert [row["id"] for row in both["protocols"]] == DOCUMENTS
        assert 128837 not in [row["id"] for row in both["protocols"]]
