# MuseOn 社媒增长 MCP Server

[English](./README.md) | 简体中文

MuseOn 社媒增长官方远程 MCP Server（`streamable-http`），面向 **TRAE / 火山方舟 / Cursor / Claude / Codex** 等 MCP 客户端，提供跨平台（TikTok、Instagram、YouTube、小红书）社媒调研、广告素材洞察、爆款视频开场拆解、达人发现与 UGC Brief 生成、授权社媒发布及 Campaign 数据复盘能力（共 **30 个 `ugc_*` 工具** + **8 套内置运营 Playbook Prompts**）。

## 基础信息

| 项目 | 说明 |
|---|---|
| **服务名称** | MuseOn 社媒增长（MuseOn Social Growth） |
| **服务提供方** | MuseOn AI（https://www.museon.ai） |
| **部署模式** | Remote MCP Server（托管远程服务，GCP 香港低延迟节点直连） |
| **传输协议** | `streamable-http`（兼容 MCP `2025-06-18` / `2025-03-26`） |
| **远程地址** | `https://mcp.museon.ai/mcp?toolset=ugc-ops` |
| **鉴权方式** | OAuth 2.1（RFC 9728 / RFC 8414 / RFC 7591 DCR + PKCE S256），另支持组织级 Bearer API Key Header |
| **官方注册表 ID** | `ai.museon.api/social-growth`（Official MCP Registry） |
| **隐私政策** | https://www.museon.ai/privacy |

## 快速接入（TRAE / 火山方舟 / Cursor）

### 方式一：Streamable HTTP 直连（推荐，OAuth 2.1 自动授权）

```json
{
  "mcpServers": {
    "museon": {
      "type": "http",
      "url": "https://mcp.museon.ai/mcp?toolset=ugc-ops",
      "headers": {
        "X-Museon-Toolset": "ugc-ops",
        "X-Museon-Client": "trae-cn"
      }
    }
  }
}
```

### 方式二：通过 `mcp-remote` 桥接（适用于暂不支持远程 OAuth 弹窗的客户端）

```json
{
  "mcpServers": {
    "museon": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "https://mcp.museon.ai/mcp?toolset=ugc-ops",
        "--header",
        "X-Museon-Toolset: ugc-ops",
        "--header",
        "X-Museon-Client: trae-cn"
      ]
    }
  }
}
```

## 核心工具能力（30 Tools）

- **品牌档案（3）**：`ugc_brand_list`、`ugc_brand_get`、`ugc_brand_upsert`
- **跨平台社媒与广告调研（2）**：`ugc_research_search`（TikTok / Instagram / YouTube / 小红书竞品、趋势、达人与评论痛点调研，支持 `dry_run: true` 额度预估）、`ugc_research_ads`（Meta & TikTok 广告素材洞察）
- **爆款拆解（2）**：`ugc_reverse_media`、`ugc_reverse_get`
- **创意形式与达人库（2）**：`ugc_formats_search`、`ugc_creators_search`
- **UGC 拍摄 Brief（3）**：`ugc_brief_create`、`ugc_brief_list`、`ugc_brief_get`
- **Campaign 运营诊断（4）**：`ugc_campaign_list`、`ugc_campaign_create`、`ugc_campaign_track`、`ugc_campaign_diagnose`
- **一方社媒账号与 Auto DM（7）**：`ugc_account_list`、`ugc_account_connect`、`ugc_account_connect_status`、`ugc_account_data`、`ugc_account_check`、`ugc_account_disconnect`、`ugc_auto_dm_config`
- **合规发布与数据报告（2）**：`ugc_publish`（官方 API 发布，需两步 `confirmation_token` 确认）、`ugc_report_publish`
- **哨兵监控与额度（5）**：`ugc_watch_create`、`ugc_watch_list`、`ugc_events_pull`、`ugc_credits_summary`、`ugc_telemetry_summary`

## 安全与合规

- **按组织隔离**：每次 OAuth 授权仅绑定单个 MuseOn 组织，可随时在 https://www.museon.ai/settings/connected-apps 撤销授权。
- **写操作两步确认**：所有变更/发布操作首次调用仅返回预览与 `confirmation_token`，经用户确认后方可执行。
- **用量可控**：调研类计费工具均支持 `dry_run: true` 预估积分与 `max_credits` 上限控制。
