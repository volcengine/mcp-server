"""仅国内和国际/港澳台短信的多商品协议核对、提交及逐商品结果。"""

import hmac
import json
from itertools import combinations

from pydantic import ValidationError

from .client import failure
from .protocol import SmsAPIError
from .service_onboarding import (
    _ACTION,
    _ACTIVATE,
    _CATALOGS,
    _CONFIRM,
    _PENDING,
    _PRODUCT_LABELS,
    _SUBMITTABLE,
    _TERMINAL,
    AccountState,
    _service_view,
    _SubmissionReservation,
    _uncertain_write,
)


def _without_confirmation(view):
    return {key: value for key, value in view.items() if key != "confirmation"}


async def _snapshot(call, credentials):
    response = await call(_ACTION, {})
    try:
        account = AccountState.model_validate(response["result"])
    except ValidationError:
        raise SmsAPIError(failure(
            _ACTION, "service_state_unknown", "短信账号状态不完整，请到控制台核对",
            response["request_id"],
        )) from None
    views = []
    for product, config in _CATALOGS.items():
        matches = [item for item in account.list if item.product == product]
        if len(matches) == 1:
            view, _ = _service_view(account, matches[0], credentials, response)
        else:
            view = {"product": product, "status": "service_state_unknown", "protocols": [],
                    "consoleUrl": config["consoleUrl"], "pricingUrl": config["pricingUrl"]}
        views.append({**_without_confirmation(view), "productName": _PRODUCT_LABELS[product]})
    return account, views


def _aggregate(account, views, selected):
    rows = [view for view in views if view["product"] in (selected or [])]
    protocols = {item["id"]: item for view in rows for item in view["protocols"]}
    status = "selection_required"
    if rows:
        if all(row["status"] == "available" for row in rows):
            status = "available"
        elif all(row["status"] in _SUBMITTABLE for row in rows):
            status = "confirmation_required"
        else:
            status = "selection_unavailable"
    return {
        "product": "all", "status": status, "businessName": account.business_name,
        "products": selected or [], "items": views,
        "protocols": list(protocols.values()) if status == "confirmation_required" else [],
        "consoleUrl": _CATALOGS["sms"]["consoleUrl"],
    }


def _confirmation(view, account, credentials):
    selected = set(view["products"])
    scoped_view = {**view, "items": [row for row in view["items"] if row["product"] in selected]}
    selected_catalog = {item["id"] for product in selected for item in _CATALOGS[product]["protocols"]}
    ignored_documents = {
        doc_id for product in selected for doc_id in _CATALOGS[product]["otherProductProtocolIds"]
    } - selected_catalog
    documents = sorted({doc_id for doc_id in account.documents if doc_id not in ignored_documents})
    payload = json.dumps({
        "view": scoped_view, "accountStatus": account.status, "newAccount": account.new_account,
        "documents": documents,
        "states": [{"product": row.product, "status": row.status, "userStatus": row.user_status,
                    "isAllowed": row.allowed} for row in sorted(account.list, key=lambda item: item.product) if row.product in selected],
        "accessKey": credentials.access_key, "sessionToken": credentials.session_token,
    }, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hmac.digest(credentials.secret_key.encode(), b"sms-onboarding-all\0" + payload, "sha256").hex()


async def read_all_onboarding(call, credentials, onboarding, selected=None):
    reservations = {p: onboarding._unresolved.get(onboarding._scope(credentials, p)) for p in _CATALOGS}
    account, views = await _snapshot(call, credentials)
    views = [onboarding._overlay(credentials, row["product"], row, reservations[row["product"]]) for row in views]
    selected = sorted(selected) if selected is not None else None
    view = _aggregate(account, views, selected)
    if view["status"] == "confirmation_required":
        view["confirmation"] = _confirmation(view, account, credentials)
    if selected is None:
        # 仅两个商品，共三种选择；同一快照预签，切换商品即可展示协议，无额外核对动作。
        eligible = [row["product"] for row in views if row["status"] in _SUBMITTABLE]
        view["selectionOptions"] = []
        for size in range(1, len(eligible) + 1):
            for subset in combinations(eligible, size):
                option = _aggregate(account, views, sorted(subset))
                view["selectionOptions"].append({
                    "products": option["products"], "protocols": option["protocols"],
                    "confirmation": _confirmation(option, account, credentials),
                })
    return view


def _result_status(rows):
    states = {row["status"] for row in rows}
    if states == {"available"}:
        return "available"
    if "submission_outcome_unknown" in states:
        return "submission_outcome_unknown"
    if states & _PENDING:
        return "protocol_confirmation_pending" if states == {"protocol_confirmation_pending"} else "activation_pending"
    return "partially_available" if "available" in states else "selection_unavailable"


async def submit_all_onboarding(call, credentials, onboarding, confirmation, selected):
    if not selected:
        raise SmsAPIError(failure(_CONFIRM, "invalid_product_selection", "请先选择商品并核对协议"))
    selected = sorted(selected)
    onboarding._reserve(credentials, selected)
    started = False
    states = {}
    try:
        account, views = await _snapshot(call, credentials)
        current = _aggregate(account, views, selected)
        if current["status"] == "available":
            return current
        if current["status"] != "confirmation_required" or not hmac.compare_digest(
            confirmation, _confirmation(current, account, credentials)
        ):
            raise SmsAPIError(failure(
                _CONFIRM, "service_confirmation_changed", "商品选择、账号状态或协议清单已变化，请重新核对",
            ))
        started = True
        # 多商品使用控制台已有的账号级 sms 协议入口，公共协议只签一次。
        agreement = await call(_CONFIRM, {
            "product": "sms", "documents": [item["id"] for item in current["protocols"]],
        })
        if agreement["result"]["fail"]:
            return {**_without_confirmation(current), "status": "protocol_confirmation_failed", "requestId": agreement["request_id"],
                    "failedDocuments": agreement["result"]["fail"]}
        request_id = agreement["request_id"]
        states = {p: "protocol_confirmation_pending" for p in selected}
        activate = [row["product"] for row in views
                    if row["product"] in selected and row["status"] != "protocol_confirmation_required"]
        orders, activation_failure = {}, None
        if activate:
            try:
                submitted = await call(_ACTIVATE, {"product": activate})
                request_id = submitted["request_id"]
                orders = {row["product"]: row for row in submitted["result"]["list"]}
                states.update({p: "activation_pending" if orders[p]["orderStatus"] == 1
                               else "submission_outcome_unknown" for p in activate})
            except SmsAPIError as exc:
                activation_failure = exc.result
                request_id = exc.result["request_id"]
                states.update({p: "submission_outcome_unknown" if _uncertain_write(exc) else "activation_error"
                               for p in activate})
        refresh_failure = None
        try:
            _, latest = await _snapshot(call, credentials)
        except SmsAPIError as exc:
            latest, refresh_failure = views, exc.result
        results = []
        for row in latest:
            p = row["product"]
            if p not in selected:
                results.append(row)
                continue
            if not refresh_failure and row["status"] in _TERMINAL:
                states[p] = row["status"]
            result = {**row, "protocols": [], "status": states[p], "requestId": request_id}
            if p in orders:
                result.update({key: orders[p][key] for key in ("orderStatus", "orderDetail") if key in orders[p]})
            if p in activate and activation_failure:
                result["failure"] = activation_failure
            if refresh_failure:
                result["refreshFailure"] = refresh_failure
            results.append(result)
        return {**_without_confirmation(current), "status": _result_status([r for r in results if r["product"] in selected]),
                "protocols": [], "items": results, "requestId": request_id}
    except BaseException as exc:
        if started and (not isinstance(exc, SmsAPIError) or _uncertain_write(exc)):
            states = {p: "submission_outcome_unknown" for p in selected}
        raise
    finally:
        for p in selected:
            scope = onboarding._scope(credentials, p)
            if states.get(p) in _PENDING:
                onboarding._unresolved[scope] = _SubmissionReservation(states[p])
            else:
                onboarding._unresolved.pop(scope, None)
