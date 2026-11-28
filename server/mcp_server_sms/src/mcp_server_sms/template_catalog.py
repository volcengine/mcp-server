# Copyright (c) 2026 Beijing Volcano Engine Technology Co., Ltd. and/or its affiliates.
# Licensed under the Apache License, Version 2.0 (the "License").
"""火山 CN 国际模板目录的查询参数、结果范围和正式模板判定。"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

PUBLIC_FILTER_PAGES = 20
PLACEHOLDER_RE = re.compile(r"\$\{([A-Za-z0-9_]+)\}")


class TemplateCatalogError(ValueError):
    def __init__(self, message: str, code: str = "argument_error"):
        super().__init__(message)
        self.code = code


def catalog_query(
    *, public: bool, sub_accounts: Sequence[str] | None, signatures: Sequence[str] | None,
    template_id: str | None, name: str | None, channel_type: str | None, page: int, page_size: int,
) -> dict[str, Any]:
    """按目录生成 CN 实际支持的筛选条件。公共模板类型只在返回后筛选。"""
    if template_id is not None and not template_id.strip():
        raise TemplateCatalogError("模板编号不能为空")
    if name is not None and not name.strip():
        raise TemplateCatalogError("模板名称不能为空")
    if signatures:
        raise TemplateCatalogError("国际模板查询无需国内签名")
    params = {"area": "overseas"}
    if template_id is not None:
        params["templateId"] = template_id
    if name is not None:
        params["name"] = name
    if public:
        if sub_accounts:
            raise TemplateCatalogError("公共模板按账号查询，请省略消息组")
        return {**params, "pageIndex": page, "pageSize": page_size}
    if not sub_accounts or len(sub_accounts) != 1 or not sub_accounts[0].strip():
        raise TemplateCatalogError("查询国际自定义模板需要一个消息组 ID")
    if page != 1:
        raise TemplateCatalogError("国际自定义模板只支持单次查询，可按模板编号或名称缩小范围")
    params["subAccount"] = sub_accounts[0]
    if channel_type is not None:
        params["channelType"] = channel_type
    return params


def catalog_requests(params: dict, *, public: bool, filtered: bool, max_page: int):
    """按原生接口生成读请求。公共模板与白名单独立分页，精确读未命中时按可见目录补查。"""
    if not public:
        yield params
        return
    first = params["pageIndex"]
    if not 1 <= first <= max_page:
        raise TemplateCatalogError("国际公共模板页码超出可查询范围")
    if "templateId" in params:
        if first == 1:
            yield params
        params = {k: v for k, v in params.items() if k != "templateId"}
        filtered = True
    last = min(first + (PUBLIC_FILTER_PAGES if filtered else 1) - 1, max_page)
    for page in range(first, last + 1):
        yield {**params, "pageIndex": page}


def catalog_rows(result: Any) -> list[Mapping]:
    rows = result.get("list") if isinstance(result, Mapping) else None
    if not isinstance(rows, list) or any(not isinstance(row, Mapping) for row in rows):
        raise TemplateCatalogError("国际模板查询未返回有效的记录列表", "invalid_response")
    return rows


def catalog_search(
    *, public: bool, recommend: bool, sub_accounts: Sequence[str] | None,
    signatures: Sequence[str] | None, template_id: str | None, name: str | None,
    channel_type: str | None, variables: Sequence[str] | None, keywords: Sequence[str],
    page: int, page_size: int, max_page: int,
) -> Iterator[tuple[bool, str, dict]]:
    """推荐按来源顺序惰性生成查询；调用方取得适用候选即返回，列表只访问指定目录。"""
    if recommend and not channel_type:
        raise TemplateCatalogError("推荐国际模板需要已确定的短信类型")
    if recommend and not 1 <= page <= max_page:
        raise TemplateCatalogError("国际模板推荐页码超出可查询范围")
    if variables is not None:
        if not recommend:
            raise TemplateCatalogError("variables 仅适用于国际模板推荐")
        if any(not re.fullmatch(r"[A-Za-z0-9_]+", key) for key in variables):
            raise TemplateCatalogError("变量名仅支持英文字母、数字和下划线")
    # 推荐的后续自建页仅查看先前没展示的候选；公共回退一定从公共目录第一页开始。
    catalogs = (False, True) if recommend and not public and page == 1 else (public,)
    for is_public in catalogs:
        # 只有从自建回退时移除消息组；显式公共目录仍校验调用方传入的所有参数。
        groups = None if is_public and not public else sub_accounts
        params = catalog_query(
            public=is_public, sub_accounts=groups, signatures=signatures, template_id=template_id,
            name=name, channel_type=channel_type, page=1 if recommend and not is_public else page, page_size=page_size,
        )
        action = "GetPublicTemplateList" if is_public else "GetSmsTemplateList"
        pages = catalog_requests(params, public=is_public, filtered=bool(channel_type or keywords), max_page=max_page)
        for query in pages:
            yield is_public, action, query


def _approved_custom(row: Mapping) -> bool:
    return row.get("isOrder") is False and type(row.get("status")) is int and row["status"] in (3, 5)


def _recommendable(row: Mapping, public: bool, variables: set[str] | None) -> bool:
    if not public and not _approved_custom(row):
        return False
    status = row.get("status") if row.get("status") is not None else row.get("reviewStatus")
    if public and status is not None and (type(status) is not int or status not in (3, 5)):
        return False
    template_id = row.get("templateId")
    content = row.get("content")
    if not isinstance(template_id, str) or not template_id.strip():
        return False
    if not isinstance(content, str) or not content.strip():
        return False
    if "${" in PLACEHOLDER_RE.sub("", content):
        return False
    return variables is None or set(PLACEHOLDER_RE.findall(content)) == variables


def catalog_view(
    result: Any, *, public: bool, template_id: str | None, channel_type: str | None,
    keywords: Sequence[str], page: int, page_size: int, max_page: int,
    recommend: bool = False, variables: Sequence[str] | None = None,
) -> dict[str, Any]:
    """区分国际自定义模板的单次命中与公共模板页内可见数。"""
    rows = catalog_rows(result)
    matched = []
    required = set(variables) if variables is not None else None
    for row in rows:
        if template_id is not None and row.get("templateId") != template_id:
            continue
        if channel_type is not None and row.get("channelType") != channel_type:
            continue
        if keywords:
            fields = (row.get(k) or "" for k in ("name", "content", "desc", "templateId"))
            text = " ".join(str(value) for value in fields).lower()
            if not any(word.lower() in text for word in keywords):
                continue
        if recommend and not _recommendable(row, public, required):
            continue
        # 公共目录已按请求账号过滤。保留模板的门槛，同时给出本次查询已核实的账号事实。
        if public and row.get("needWhitelist") is True:
            row = {**row, "currentAccountInWhitelist": True}
        matched.append(row)
    if not public:
        if recommend and matched:
            formal = Counter(
                row["templateId"] for row in rows if _approved_custom(row) and isinstance(row.get("templateId"), str)
            )
            matched = [row for row in matched if formal[row["templateId"]] == 1]
            if not matched:
                raise TemplateCatalogError("同一模板编号返回多条正式记录，无法确定推荐正文", "invalid_response")
        # 上游对模板和申请单分别只读第一页。展示数量不能当作目录总数或续页依据。
        if recommend:
            start = (page - 1) * page_size
            end = start + page_size
            view = {"list": matched[start:end], "matchedCount": len(matched), "totalKnown": False, "pageIndex": page}
            if end < len(matched):
                view["nextPageIndex"] = page + 1
            return view
        return {"list": matched[:page_size], "matchedCount": len(matched), "totalKnown": False}
    # 白名单在分页后过滤，空页也可能还有后续可见记录。
    more = page < max_page and not (template_id is not None and matched)
    return {
        "list": matched, "pageIndex": page, "pageVisibleCount": len(rows),
        "pageMatchedCount": len(matched), "totalIsPageCountOnly": True,
        "mayHaveMore": more, "nextPageIndex": page + 1 if more else None,
    }


def recommendation_result(view: dict, *, public: bool, fallback: bool, custom_request_id: str | None) -> dict:
    """一条匹配直接交付；多条保留正文供选择。仅无匹配时需要续查位置。"""
    source = "public" if public else "custom"
    result = {"source": source}
    if fallback:
        result["customQuery"] = {"matchedCount": 0, "totalKnown": False, "requestId": custom_request_id}
    if not view["list"]:
        return {**view, **result}
    # 真有未展示的自建候选时提供后续位置，避免首个展示页正文不合就误用公共模板。
    next_custom_page = None if public else view.get("nextPageIndex")
    result["complete"] = next_custom_page is None
    if next_custom_page is not None:
        result["continuation"] = {"source": "custom", "nextPageIndex": next_custom_page}
    candidates = [
        {**row, "variableNames": list(dict.fromkeys(PLACEHOLDER_RE.findall(row["content"])))}
        for row in view["list"]
    ]
    count = view["pageMatchedCount"] if public else view["matchedCount"]
    if count == 1:
        result["template"] = candidates[0]
    else:
        result.update(candidates=candidates, matchedCount=count)
    if public:
        result["summary"] = "单条推荐查询已结束。以下模板对当前账号可见，使用其编号、正文和变量直接答复。"
        result["pageIndex"] = view["pageIndex"]
    else:
        result["summary"] = "已命中本组正式自建模板。选用正文适合的一条答复编号和变量，即完成推荐。"
    return result


def custom_template_for_send(rows: Sequence[Mapping], template_id: str) -> Mapping | None:
    """同一编号可同时命中工单和模板；发送正文只取唯一的正式、已通过记录。"""
    matches = [row for row in rows if row.get("templateId") == template_id]
    if not matches:
        return None
    approved = [row for row in matches if _approved_custom(row)]
    if not approved:
        raise TemplateCatalogError("该模板尚未查到可发送的正式记录", "template_not_approved")
    if len(approved) != 1:
        raise TemplateCatalogError("同一模板编号返回多条正式记录，无法确定预览正文", "invalid_response")
    return approved[0]
