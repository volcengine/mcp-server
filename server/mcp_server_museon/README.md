# MuseOn Social Growth MCP Server

English | [简体中文](./README_zh.md)

Official hosted **Streamable HTTP** MCP server for **MuseOn Social Growth** (`https://mcp.museon.ai/mcp?toolset=ugc-ops`), enabling TRAE, Volcengine Ark, Cursor, Claude, and other MCP clients to run social media competitor & ad research, video hook breakdown, creator discovery, UGC brief creation, authorized social publishing, and campaign analytics across TikTok, Instagram, YouTube, and Xiaohongshu (**30 `ugc_*` tools** + **8 built-in playbook prompts**).

## Overview

| Item | Details |
|---|---|
| **Service Name** | MuseOn Social Growth (`mcp_server_museon`) |
| **Provider** | MuseOn AI (https://www.museon.ai) |
| **Type** | Remote MCP Server |
| **Transport** | `streamable-http` |
| **Endpoint** | `https://mcp.museon.ai/mcp?toolset=ugc-ops` |
| **Authentication** | OAuth 2.1 (RFC 9728 / RFC 8414 / RFC 7591 DCR + PKCE S256) or Bearer API Key |
| **Official MCP Registry** | `ai.museon.api/social-growth` |
| **Docs & Privacy** | [Integrations](https://www.museon.ai/integrations) · [Privacy Policy](https://www.museon.ai/privacy) |

## Quick Start (TRAE / Cursor / MCP Clients)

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

## Capabilities

- **Social & Ad Intelligence**: Research competitors, trends, creators, and buyer comments across TikTok, Instagram, YouTube, and Xiaohongshu (`ugc_research_search`, `ugc_research_ads`, both supporting `dry_run: true` credit estimates).
- **Video Hook & Format Breakdown**: Search video hooks and break down reference videos into scenes and shot lists (`ugc_formats_search`, `ugc_reverse_media`, `ugc_reverse_get`).
- **Creator Marketing & UGC Briefs**: Discover creators and generate shareable UGC briefs (`ugc_creators_search`, `ugc_brief_create`).
- **Authorized Publishing & Analytics**: Publish/schedule posts with two-step user confirmation (`ugc_publish`), diagnose UGC campaigns (`ugc_campaign_diagnose`), and generate shareable reports (`ugc_report_publish`).
