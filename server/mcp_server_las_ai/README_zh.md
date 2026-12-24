# LAS AI 多模态算子 MCP Server

[English](./README.md) | 简体中文

火山引擎数据湖服务（LAS）官方推出的全量多模态 AI 算子 MCP Server，基于 Model Context Protocol（Streamable HTTP）向大模型客户端与智能体提供 **54 款 LAS 多模态算子** 及 **7 款账号授权、文件上传、价格预估与异步任务查询工具**（共 **61 个工具**），覆盖文档解析、图文理解、语音识别与合成、图像生成、视频理解、Seedance 视频生成、智能混剪包装、短漫剧剧本裂变与解说、多语种视频翻译配音、画质超分修复、合规脱敏以及具身智能数据标注质检等完整链路。

---

## 基本信息

| 项目 | 说明 |
|---|---|
| **服务名称** | LAS AI 多模态算子 MCP（`mcp_server_las_ai`） |
| **服务提供方** | 火山引擎 · 数据湖服务 LAS（一方服务） |
| **服务类型** | Remote MCP Server |
| **传输协议** | `streamable-http`（兼容 MCP `2024-11-05` 至 `2026-07-28` 协议版本） |
| **认证方式** | OAuth 2.1（动态客户端注册 DCR + PKCE 火山引擎登录）+ 按地域显式绑定用户 LAS API Key |
| **支持地域** | `cn-beijing`（默认）、`cn-shanghai`、`cn-guangzhou`、`ap-southeast-1` |
| **工具总数** | **61 个**（7 个辅助管理工具 + 9 个同步算子工具 + 45 个异步算子工具） |
| **产品文档与计费** | [数据湖服务 LAS 产品文档](https://www.volcengine.com/docs/6492/71642) ｜ [LAS 计费说明](https://www.volcengine.com/docs/6492/73245) |

---

## 前置准备

1. **开通火山引擎 LAS 服务**：登录 [火山引擎 LAS 控制台](https://console.volcengine.com/las) 完成实名认证并开通数据湖服务 LAS。
2. **创建 LAS API Key**：在目标地域（如华北 2 北京 `cn-beijing`）的 LAS 控制台创建 API Key，并确保各 Key 名称唯一（MCP 服务只展示名称供用户选择，不在客户端暴露真实密钥）。
3. **可选依赖（按算子需求）**：
   - 调用 `video_edit_enhance`、`video_seedance_replace`、`video_seedance_gen`、`seedance_enhanced` 涉及人物/素材库能力时，可先通过 `get_user_asset_status` 检查素材库开白状态，并在阅读协议后通过 `update_user_asset_status` 完成开白。
   - 调用 `video_prompt_generate`、`viral_reverse_prompt`、`embodied_caption`、`embodied_annotation_quality_check` 时，需额外准备有效的火山方舟 `ark_api_key`；具身采集预检与标注质检算子需开通对应白名单。

---

## 快速接入与标准工作流

### 1. 客户端配置（Streamable HTTP）

从火山引擎大模型生态广场本服务详情页复制 Remote 服务地址，在 Trae、Cursor、Claude Code 等支持 Streamable HTTP 与 MCP OAuth 的客户端中添加配置：

```json
{
  "mcpServers": {
    "las-ai-mcp": {
      "type": "streamable-http",
      "url": "https://<从大模型生态广场详情页获取的 Remote 地址>/mcp"
    }
  }
}
```

### 2. 标准调用流程

1. **OAuth 登录授权**：首次连接时客户端自动打开浏览器跳转火山引擎登录页，授权后签发当前连接专属的 MCP Token。
2. **选择地域 LAS API Key**：首次在某地域执行算子时，服务会提示选择该地域下的 API Key 名称；调用 `select_las_api_key` 绑定所选名称后即可复用。
3. **本地素材临时上传（可选）**：算子输入统一使用公网可下载的 `http(s)://` 或 `tos://bucket/key` 地址。若素材在本地，可先调用 `create_upload_url` 获取一次性上传链接，上传后将返回的 `tos_uri` 或 `file_url` 传入算子。
4. **执行前费用预估与确认**：所有收费算子执行前，均应先调用只读工具 `estimate_price` 查询计费模式与预估金额，向用户展示模型/档位、用量假设、币种与预估总价（预估不等于最终账单），取得用户明确确认后再提交任务。
5. **获取执行结果**：
   - **同步算子**（共 9 个，含流式合成聚合返回的 `tts`）：单次调用直接返回 `data` 结果。
   - **异步算子**（共 45 个）：提交后立即返回 `metadata.task_id`、`operator_id` 与 `region`，随后使用 `get_task` 轮询状态直至 `COMPLETED`（请勿通过重复调用提交工具来查询进度）。

---

## 工具总览（61 个）

| 分类 | 工具列表 |
|---|---|
| **一、账号授权、上传、估价与任务管理（7）** | `get_current_identity`、`select_las_api_key`、`get_user_asset_status`、`update_user_asset_status`、`create_upload_url`、`estimate_price`、`get_task` |
| **二、文档、图像与通用多模态模型（7）** | `parse_pdf`、`image_gen_seedream`、`image_resample`、`embedding_multimodal`、`seed_1_8`、`seed_2_0`、`vlm_video` |
| **三、语音识别、语音合成与音频处理（8）** | `asr`、`asr_pro`、`asr_seed-2-0-lite`、`tts`、`voice_forge`、`vocal_separation`、`audio_convert`、`audio_extract_and_split` |
| **四、视频理解、抽帧与空间/具身智能（8）** | `video_understanding`、`long_video_understand`、`video_scene_seg`、`video_frame_extract`、`spatial_perception`、`embodied_collection_precheck`、`embodied_caption`、`embodied_annotation_quality_check` |
| **五、视频生成、混剪、包装与智能编辑（16）** | `video_seedance_gen`、`seedance_enhanced`、`video_hypervideo`、`hypervideo_script_planner`、`video_storyboard_gen`、`storyboard_rewrite`、`video_prompt_generate`、`viral_reverse_prompt`、`edit_video`、`video_edit_enhance`、`video_seedance_replace`、`video_remix`、`video_fast_remix`、`video_packaging`、`video_audio_merge`、`video_merge_audio_rebuild` |
| **六、短漫剧剧本创作与影视解说（6）** | `short_drama_script_gen`、`short_drama_script_parse`、`short_drama_script_fission`、`short_drama_script_revision`、`short_drama_highlight_narration`、`viral_clip_gen` |
| **七、视频翻译、字幕擦除、画质增强与脱敏（9）** | `video_translate`、`video_subtitle_translate`、`subtitle_erase`、`video_inpaint_pro`、`video_super_resolution`、`video_interpolation`、`video_resize`、`face_blur`、`sensitive_blur` |

---

## Tools 详细描述、唤起 Prompt 示例与调试参数

> 说明：以下调试参数中 `tos://example-bucket/...`、`https://example.com/...` 与 `<YOUR_ARK_API_KEY>` 为示例占位值，实际调试时请替换为真实可访问的素材地址与有效凭据；`region` 省略时默认使用 `"cn-beijing"`。

---

### 一、 账号授权、上传、估价与任务管理（7 个）

#### 1. `get_current_identity`
- **功能描述**：查询当前 MCP 连接已授权的火山引擎账号身份，返回 `account_id`、`sub_account_id`、`username` 与 IAM `trn`（不返回任何密钥或 Token）。
- **调用方式**：同步辅助工具（无算子费用）
- **最容易被唤起的 Prompt 示例**：`查看我当前登录授权的火山引擎账号身份信息。`
- **调试参数**：
```json
{}
```

#### 2. `select_las_api_key`
- **功能描述**：列出或绑定当前连接在指定地域下的 LAS API Key。`api_key_name` 留空时仅返回该地域可用的 Key 名称列表；传入唯一名称时完成绑定。
- **调用方式**：同步辅助工具（无算子费用）
- **最容易被唤起的 Prompt 示例**：`列出我在 cn-beijing 地域下可用的 LAS API Key 名称，并选择名为 prod-las-key 的密钥。`
- **调试参数**：
```json
{
  "region": "cn-beijing",
  "api_key_name": "prod-las-key"
}
```

#### 3. `get_user_asset_status`
- **功能描述**：查询当前已授权火山引擎账号的 LAS 素材库开白状态（`GetUserAssetStatus`），未开白时返回需用户阅读确认的用户协议与链接。
- **调用方式**：同步辅助工具（无算子费用）
- **最容易被唤起的 Prompt 示例**：`检查我当前账号在北京地域是否已经开通 LAS 素材库白名单。`
- **调试参数**：
```json
{
  "region": "cn-beijing"
}
```

#### 4. `update_user_asset_status`
- **功能描述**：在用户完整阅读并明确同意素材库用户协议后，为当前账号完成 LAS 素材库开白（`UpdateUserAssetStatus`）。
- **调用方式**：同步辅助工具（须先取得用户明确同意）
- **最容易被唤起的 Prompt 示例**：`我已阅读并同意 LAS 素材库用户协议，请帮我在 cn-beijing 地域开通素材库权限。`
- **调试参数**：
```json
{
  "region": "cn-beijing",
  "agreement_type": "AIGC",
  "agreement_version": "v1"
}
```

#### 5. `create_upload_url`
- **功能描述**：生成一次性短期有效的临时文件上传链接，用于将本地文件上传为算子可读取的 `tos://` 或预签名 `http(s)://` 地址（不产生算子处理费用）。
- **调用方式**：同步辅助工具（无算子费用）
- **最容易被唤起的 Prompt 示例**：`我要上传一个本地视频 demo.mp4 给 LAS 算子处理，请生成一个北京地域的临时上传链接。`
- **调试参数**：
```json
{
  "filename": "demo.mp4",
  "region": "cn-beijing",
  "content_type": "video/mp4"
}
```

#### 6. `estimate_price`
- **功能描述**：离线查询 LAS 算子的计费字段定义（`describe=true`）或根据用量预估费用（不提交任务、不扣费；预估结果仅供参考，实际以火山引擎账单为准）。
- **调用方式**：同步只读工具（所有收费算子执行前必调）
- **最容易被唤起的 Prompt 示例**：`帮我预估一下使用 parse_pdf 标准模式解析 20 页 PDF 文档大概需要多少钱？`
- **调试参数**：
```json
{
  "operator_id": "las_pdf_parse_doubao",
  "platform": "volcengine",
  "describe": false,
  "usage": {
    "pages": 20
  }
}
```

#### 7. `get_task`
- **功能描述**：查询异步算子任务的状态与输出产物（支持 `fields` 按需筛选 `data` 顶层字段或 `compact=true` 精简返回）。
- **调用方式**：任务状态查询工具（无算子费用）
- **最容易被唤起的 Prompt 示例**：`查询北京地域算子 las_video_edit 任务 task-20261217001 的执行状态和输出剪辑链接。`
- **调试参数**：
```json
{
  "operator_id": "las_video_edit",
  "task_id": "task-20261217001",
  "region": "cn-beijing",
  "compact": false
}
```

---

### 二、 文档、图像与通用多模态模型（7 个）

#### 8. `parse_pdf`
- **功能描述**：使用豆包 AI 解析 PDF 或图片文档，提取结构化 Markdown、版面元素详情与内嵌图片产物，支持按页码范围及普通/精细模式解析。
- **调用方式**：异步（`operator_id`: `las_pdf_parse_doubao`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`帮我精细解析 https://example.com/report.pdf 的前 10 页，提取为 Markdown 内容。`
- **调试参数**：
```json
{
  "url": "https://example.com/report.pdf",
  "region": "cn-beijing",
  "start_page": 1,
  "num_pages": 10,
  "parse_mode": "detail"
}
```

#### 9. `image_gen_seedream`
- **功能描述**：基于豆包 Seedream 系列模型进行文生图或参考图生图，支持自定义尺寸、生成张数与水印开关。
- **调用方式**：同步（`operator_id`: `las_image_gen_seedream`）
- **最容易被唤起的 Prompt 示例**：`用 Seedream 4.5 模型生成一张极简现代风格的无线耳机产品展示海报，不加水印。`
- **调试参数**：
```json
{
  "prompt": "极简现代风格的银色无线降噪耳机产品展示图，柔和工作室灯光，高清商业摄影",
  "region": "cn-beijing",
  "model": "doubao-seedream-4-5-251128",
  "watermark": false
}
```

#### 10. `image_resample`
- **功能描述**：对输入图像进行尺寸缩放、DPI 调整、插值重采样与格式转换。
- **调用方式**：同步（`operator_id`: `las_image_resample`）
- **最容易被唤起的 Prompt 示例**：`把 tos://example-bucket/banner.png 重采样调整为 1920x1080 分辨率并输出为 jpg 格式。`
- **调试参数**：
```json
{
  "image": "tos://example-bucket/banner.png",
  "region": "cn-beijing",
  "target_size": [1920, 1080],
  "image_suffix": "jpg"
}
```

#### 11. `embedding_multimodal`
- **功能描述**：使用豆包多模态向量模型将文本或图片编码为稠密（及可选稀疏）特征向量，适用于多模态检索与聚类。
- **调用方式**：同步（`operator_id`: `las_embedding_multimodal`）
- **最容易被唤起的 Prompt 示例**：`用多模态向量模型把图片 https://example.com/shoe.jpg 和文本“白色跑步鞋”编码为向量。`
- **调试参数**：
```json
{
  "region": "cn-beijing",
  "model": "doubao-embedding-vision",
  "input": [
    {
      "type": "text",
      "text": "白色透气运动跑步鞋"
    },
    {
      "type": "image_url",
      "image_url": {
        "url": "https://example.com/shoe.jpg"
      }
    }
  ]
}
```

#### 12. `seed_1_8`
- **功能描述**：调用 `Doubao-seed-1.8` 多模态深度思考模型，支持图像、视频与文本联合推理，返回回复结果 `llm_result` 与思考过程 `reasoning_content`。
- **调用方式**：同步（`operator_id`: `las_seed_1_8`）
- **最容易被唤起的 Prompt 示例**：`用 seed_1_8 深度思考模型分析这张架构图 https://example.com/arch.png 中的核心数据流转步骤。`
- **调试参数**：
```json
{
  "region": "cn-beijing",
  "images": ["https://example.com/arch.png"],
  "texts": ["请分析这张系统架构图中的数据流转步骤与潜在性能瓶颈。"]
}
```

#### 13. `seed_2_0`
- **功能描述**：调用 `Doubao-seed-2.0` 多模态深度思考模型，支持图片、视频与文本复杂推理问答，返回 `llm_result` 与 `reasoning_content`。
- **调用方式**：同步（`operator_id`: `las_seed_2_0`）
- **最容易被唤起的 Prompt 示例**：`使用 seed_2_0 模型结合商品图 https://example.com/watch.png 提炼 3 个核心工业设计卖点。`
- **调试参数**：
```json
{
  "region": "cn-beijing",
  "images": ["https://example.com/watch.png"],
  "texts": ["请从材质、表盘设计与佩戴场景三个维度提炼该手表的核心卖点。"]
}
```

#### 14. `vlm_video`
- **功能描述**：使用视觉语言大模型对视频内容进行同步理解、描述与问答。
- **调用方式**：同步（`operator_id`: `las_vlm_video`）
- **最容易被唤起的 Prompt 示例**：`用视觉语言模型快速查看短视频 https://example.com/clip.mp4，总结画面里发生了什么。`
- **调试参数**：
```json
{
  "video_url": "https://example.com/clip.mp4",
  "text": "请简要总结这段视频中的人物动作和场景变化。",
  "region": "cn-beijing"
}
```

---

### 三、 语音识别、语音合成与音频处理（8 个）

#### 15. `asr`
- **功能描述**：豆包语音识别（ASR v2），将录音文件转写为文本，支持自动断句、标点恢复、顺滑口语及说话人分离。
- **调用方式**：异步（`operator_id`: `las_asr`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把录音文件 tos://example-bucket/meeting.wav 转成文字，并开启说话人分离和标点。`
- **调试参数**：
```json
{
  "audio_url": "tos://example-bucket/meeting.wav",
  "audio_format": "wav",
  "region": "cn-beijing",
  "enable_punc": true,
  "enable_speaker_info": true
}
```

#### 16. `asr_pro`
- **功能描述**：增强版语音识别，在标准转写基础上支持降噪预处理、声道分离、语速音量统计、语种识别与情绪/性别检测。
- **调用方式**：异步（`operator_id`: `las_asr_pro`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`使用增强语音识别转写嘈杂环境录音 tos://example-bucket/interview.mp3，开启降噪和情绪检测。`
- **调试参数**：
```json
{
  "audio_url": "tos://example-bucket/interview.mp3",
  "audio_format": "mp3",
  "region": "cn-beijing",
  "enable_denoise": true,
  "enable_punc": true,
  "enable_emotion_detection": true
}
```

#### 17. `asr_seed-2-0-lite`
- **功能描述**：基于 `Doubao-Seed-2.0-lite` 的多模态精修语音转写算子，支持多语种识别、说话人分离及热词上下文纠错。
- **调用方式**：异步（`operator_id`: `las_asr_seed-2-0-lite`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`用 Seed 2.0 Lite 增强 ASR 识别直播回放音频 tos://example-bucket/live.mp3，输出带说话人标记的精修文稿。`
- **调试参数**：
```json
{
  "audio_url": "tos://example-bucket/live.mp3",
  "audio_format": "mp3",
  "region": "cn-beijing",
  "enable_punc": true,
  "enable_speaker_info": true
}
```

#### 18. `tts`
- **功能描述**：文本转语音合成服务。`speaker` 留空时免费查询/搜索可用音色目录；传入 `speaker` 时合成音频并返回可下载链接 `audio_url`、`tos_uri` 及字幕分句信息。
- **调用方式**：同步（`operator_id`: `las_tts`）
- **最容易被唤起的 Prompt 示例**：`先查询可用的中文女声 TTS 音色，或使用指定音色把“欢迎体验火山引擎数据湖多模态服务”合成为 mp3 语音。`
- **调试参数**：
```json
{
  "text": "欢迎体验火山引擎数据湖多模态算子服务。",
  "region": "cn-beijing",
  "voice_query": "女声",
  "audio_format": "mp3"
}
```

#### 19. `voice_forge`
- **功能描述**：复刻与风格化语音合成，支持自然语言风格描述、参考音频音色复刻以及带转写文本的提示音频续写。
- **调用方式**：异步（`operator_id`: `las_voice_forge`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`使用 voice_forge 把文案“新品限时返场，点击下方链接抢购”合成为热情有活力的mp3口播音频。`
- **调试参数**：
```json
{
  "region": "cn-beijing",
  "req_params": {
    "text": "新品限时返场，点击下方链接立即抢购！",
    "audio_params": {
      "format": "mp3",
      "sample_rate": 24000
    }
  },
  "pending_timeout_minutes": 120
}
```

#### 20. `vocal_separation`
- **功能描述**：人声与伴奏分离，从输入音频或视频的首条音轨中分离出纯净人声与背景伴奏（输入视频时额外输出保留画面的人声版 MP4）。
- **调用方式**：异步（`operator_id`: `las_vocal_separation`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把视频 tos://example-bucket/promo.mp4 中的人声口播和背景音乐分离开。`
- **调试参数**：
```json
{
  "input_url": "tos://example-bucket/promo.mp4",
  "region": "cn-beijing",
  "output_format": "wav"
}
```

#### 21. `audio_convert`
- **功能描述**：在不同音频编码与容器格式（如 `wav`、`mp3`、`flac`、`aac` 等）之间同步转换音频文件。
- **调用方式**：同步（`operator_id`: `las_audio_convert`）
- **最容易被唤起的 Prompt 示例**：`将音频文件 tos://example-bucket/raw.wav 转换为 mp3 格式。`
- **调试参数**：
```json
{
  "input_path": "tos://example-bucket/raw.wav",
  "output_format": "mp3",
  "region": "cn-beijing"
}
```

#### 22. `audio_extract_and_split`
- **功能描述**：从视频文件中提取音轨，并按指定切片时长自动分割为多个音频片段保存至 TOS。
- **调用方式**：同步（`operator_id`: `las_audio_extract_and_split`）
- **最容易被唤起的 Prompt 示例**：`从视频 tos://example-bucket/course.mp4 中提取音频，按每 300 秒切成一段 wav 保存到 TOS。`
- **调试参数**：
```json
{
  "input_path": "tos://example-bucket/course.mp4",
  "output_path_template": "tos://example-bucket/audio_parts/part_%03d.wav",
  "split_duration": 300,
  "output_format": "wav",
  "region": "cn-beijing"
}
```

---

### 四、 视频理解、抽帧与空间/具身智能（8 个）

#### 23. `video_understanding`
- **功能描述**：通用视频精细理解算子，支持视频内容问答、章节摘要、音画联合分析、目标检测与时序动作标注。
- **调用方式**：异步（`operator_id`: `las_video_understanding`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`精细分析视频 tos://example-bucket/product-review.mp4，总结视频展示的核心功能演示时间点。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/product-review.mp4",
  "query": "请列出视频中每个产品功能演示的起止时间点和画面内容摘要。",
  "region": "cn-beijing"
}
```

#### 24. `long_video_understand`
- **功能描述**：面向小时级长视频的结构化深度理解、分段摘要与细节问答算子。
- **调用方式**：异步（`operator_id`: `las_long_video_understand`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`对 1 小时课程录像 tos://example-bucket/lecture.mp4 做长视频理解，输出结构化章节提纲。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/lecture.mp4",
  "query": "请按时间顺序整理本节课程的章节提纲与核心知识点。",
  "task_template": "general_video_captioning",
  "region": "cn-beijing"
}
```

#### 25. `video_scene_seg`
- **功能描述**：视频分镜切分与角色识别聚合，自动检测镜头切换点并输出分镜时间轴 `segments` 与角色表 `characters`。
- **调用方式**：异步（`operator_id`: `las_video_scene_seg`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`对视频 tos://example-bucket/drama-ep1.mp4 进行镜头切分和出场角色聚类分析。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/drama-ep1.mp4",
  "region": "cn-beijing",
  "min_segment_duration": 1.0
}
```

#### 26. `video_frame_extract`
- **功能描述**：按指定采样帧率（FPS）和最大帧数从视频中批量抽帧并输出图片序列至 TOS。
- **调用方式**：异步（`operator_id`: `las_video_frame_extract`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把视频 tos://example-bucket/sample.mp4 按每秒 1 帧抽取前 30 张图片保存到 TOS。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/sample.mp4",
  "output_path_template": "tos://example-bucket/frames/frame_%04d.jpg",
  "fps": 1,
  "max_frames": 30,
  "image_format": "jpg",
  "region": "cn-beijing"
}
```

#### 27. `spatial_perception`
- **功能描述**：3D/2D 空间视觉感知算子，支持图片或视频中的目标检测、实例分割、跨帧跟踪、手部姿态与世界坐标估计、机械臂与交互物品识别。
- **调用方式**：异步（`operator_id`: `las_spatial_perception`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`对机械臂操作视频 tos://example-bucket/robot-pick.mp4 进行空间感知分析，识别交互物体与运动轨迹。`
- **调试参数**：
```json
{
  "media": {
    "uri": "tos://example-bucket/robot-pick.mp4",
    "type": "video",
    "fps": 2
  },
  "region": "cn-beijing"
}
```

#### 28. `embodied_collection_precheck`
- **功能描述**：具身智能单路采集视频技术质量预检（画面清晰度、帧率稳定性、曝光与采集规范检查；白名单能力，无需方舟 Key）。
- **调用方式**：异步（`operator_id`: `las_embodied_collection_precheck`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`对具身采集原片 tos://example-bucket/raw-collect-01.mp4 运行采集技术质量预检。`
- **调试参数**：
```json
{
  "template_name": "video_precheck",
  "assets": [
    {
      "asset_id": "video",
      "kind": "video",
      "uri": "tos://example-bucket/raw-collect-01.mp4"
    }
  ],
  "inputs": {
    "video_asset_id": "video"
  },
  "region": "cn-beijing"
}
```

#### 29. `embodied_caption`
- **功能描述**：具身视频语义标注算子，自动识别机器人/人手交互物品、细粒度动作起止时序及候选任务描述（需提供方舟 `ark_api_key`）。
- **调用方式**：异步（`operator_id`: `las_embodied_caption`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`为具身操作视频 tos://example-bucket/tabletop-task.mp4 生成交互物品识别和动作时间线辅助标注。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/tabletop-task.mp4",
  "ark_api_key": "<YOUR_ARK_API_KEY>",
  "model_name": "doubao-seed-2-0-lite-260428",
  "region": "cn-beijing"
}
```

#### 30. `embodied_annotation_quality_check`
- **功能描述**：具身数据标注质量核验算子，支持视频级标注、片段描述、动作时间线核验及批次质检报告生成（白名单能力，需提供方舟 `ark_api_key`）。
- **调用方式**：异步（`operator_id`: `las_embodied_annotation_quality_check`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`核验具身操作视频 tos://example-bucket/tabletop-task.mp4 的动作时间线标注数据是否准确。`
- **调试参数**：
```json
{
  "template_name": "video_annotation",
  "ark_api_key": "<YOUR_ARK_API_KEY>",
  "assets": [
    {
      "asset_id": "video",
      "kind": "video",
      "uri": "tos://example-bucket/tabletop-task.mp4"
    }
  ],
  "inputs": {
    "video_asset_id": "video",
    "annotation_format": "json",
    "annotation": {
      "task": "pick up the cup and place it on the coaster"
    }
  },
  "region": "cn-beijing"
}
```

---

### 五、 视频生成、混剪、包装与智能编辑（16 个）

#### 31. `video_seedance_gen`
- **功能描述**：基于豆包 Seedance 1.x 系列模型根据文本提示词或首帧/参考图片生成高质量视频。
- **调用方式**：异步（`operator_id`: `las_video_seedance_gen`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`用 Seedance 生成一段 5 秒 16:9 视频：阳光穿过森林薄雾，溪水缓缓流淌。`
- **调试参数**：
```json
{
  "region": "cn-beijing",
  "model": "doubao-seedance-1-5-pro-251215",
  "duration": 5,
  "ratio": "16:9",
  "content": [
    {
      "type": "text",
      "text": "清晨阳光穿过森林薄雾，清澈溪水缓缓流过青苔岩石，电影级自然光影"
    }
  ]
}
```

#### 32. `seedance_enhanced`
- **功能描述**：基于豆包 Seedance 2.x 系列模型进行文生视频、多模态多图/音视频参考生视频、视频局部编辑与视频延长（需显式选择模型版本）。
- **调用方式**：异步（`operator_id`: `las_seedance_enhanced`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`使用 Seedance 2.5 模型生成一段宇航员在霓虹城市街头漫步的 5 秒高清视频。`
- **调试参数**：
```json
{
  "region": "cn-beijing",
  "model": "doubao-seedance-2-5-260628",
  "duration": 5,
  "resolution": "720p",
  "ratio": "16:9",
  "content": [
    {
      "type": "text",
      "text": "身穿白色宇航服的旅人在雨夜霓虹街道慢步前行，地面倒影清晰，镜头平稳跟拍"
    }
  ]
}
```

#### 33. `hypervideo_script_planner`
- **功能描述**：结合创作主题与图片、PDF、视频等参考资料，自动规划教育微课或营销讲解视频的分幕脚本与生产方案 JSON（不直接渲染视频）。
- **调用方式**：异步（`operator_id`: `las_hypervideo_script_planner`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`围绕“勾股定理的几何证明”规划一份 60 秒横屏初中数学讲解视频脚本方案。`
- **调试参数**：
```json
{
  "prompt": "面向初中生讲解勾股定理的几何面积割补证明过程，逻辑清晰、步骤分明",
  "total_duration_sec": 60,
  "aspect_ratio": "16:9",
  "region": "cn-beijing"
}
```

#### 34. `video_hypervideo`
- **功能描述**：根据文本主题、教学/展示要求与 HTTP(S) 参考素材直接渲染生成动效图文讲解视频（HyperFrames）。
- **调用方式**：异步（`operator_id`: `las_video_hypervideo`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`生成一段 15 秒 1080p 横屏 HyperFrames 动效讲解视频，主题为“二分查找算法的核心步骤”。`
- **调试参数**：
```json
{
  "prompt": "用清晰的分步动画演示有序数组中二分查找算法的左右指针移动过程",
  "render_config": {
    "duration": 15,
    "ratio": "16:9",
    "resolution": "1080p",
    "fps": 30
  },
  "region": "cn-beijing"
}
```

#### 35. `video_storyboard_gen`
- **功能描述**：结合参考爆款视频与商品实拍图，自动拆解并生成多套电商营销口播文案与标准分镜脚本包（`storyboard_bundle`）。
- **调用方式**：异步（`operator_id`: `las_video_storyboard_gen`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`参考投流视频 tos://example-bucket/ref-ad.mp4 和商品图 tos://example-bucket/mug.jpg，生成一套 30 秒保温杯带货分镜脚本。`
- **调试参数**：
```json
{
  "video_urls": ["tos://example-bucket/ref-ad.mp4"],
  "product_image_urls": ["tos://example-bucket/mug.jpg"],
  "user_prompt": "突出 12 小时恒温与单手弹盖卖点，适合短视频信息流投放",
  "target_duration_sec": 30,
  "region": "cn-beijing"
}
```

#### 36. `storyboard_rewrite`
- **功能描述**：将原始剧本（及可选的人物、道具、场景资产表）或营销口播文案改写转换为标准化可拍摄分镜包 `storyboard_bundle`。
- **调用方式**：异步（`operator_id`: `las_storyboard_rewrite`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把这段咖啡机口播文案转换成每镜 3 到 6 秒的标准视频分镜脚本。`
- **调试参数**：
```json
{
  "source_text": "早起一分钟就能喝到油脂丰富的意式浓缩！这台便携咖啡机支持冷萃热萃双模式，出差旅行随手装进背包。",
  "min_shot_duration": 3,
  "max_shot_duration": 6,
  "region": "cn-beijing"
}
```

#### 37. `video_prompt_generate`
- **功能描述**：根据通用视频创作需求或单条口播分镜描述，生成结构化高质量视频生成 Prompt（需提供方舟 `ark_api_key`）。
- **调用方式**：异步（`operator_id`: `las_video_prompt_generate`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`帮我把“清晨露营冲泡手冲咖啡的特写镜头”扩写为专业的 AI 视频生成 Prompt。`
- **调试参数**：
```json
{
  "parameters": {
    "requirements": "清晨山野露营场景，热水缓缓注入手冲咖啡滤杯，蒸汽升腾，浅景深微距特写",
    "locale": "zh-CN"
  },
  "ark_api_key": "<YOUR_ARK_API_KEY>",
  "region": "cn-beijing"
}
```

#### 38. `viral_reverse_prompt`
- **功能描述**：对源视频及分镜片段逐段逆向反推画面构图、运镜与光影生成提示词 Prompt（需提供方舟 `ark_api_key`）。
- **调用方式**：异步（`operator_id`: `las_viral_reverse_prompt`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`逆向分析样片 tos://example-bucket/viral-sample.mp4 每个分镜的视频生成 Prompt。`
- **调试参数**：
```json
{
  "source_video_url": "tos://example-bucket/viral-sample.mp4",
  "ark_api_key": "<YOUR_ARK_API_KEY>",
  "output_language": "zh-CN",
  "region": "cn-beijing"
}
```

#### 39. `edit_video`
- **功能描述**：按自然语言指令从长视频中智能检索并剪辑提取高光时刻、特定人物、目标物品或关键事件片段。
- **调用方式**：异步（`operator_id`: `las_video_edit`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`从比赛视频 https://example.com/match.mp4 中剪出所有精彩进球片段，最多提取 5 段。`
- **调试参数**：
```json
{
  "video_url": "https://example.com/match.mp4",
  "task_description": "提取所有精彩射门与进球庆祝片段",
  "max_clip_count": 5,
  "region": "cn-beijing"
}
```

#### 40. `video_edit_enhance`
- **功能描述**：视频编辑增强版 2.0，基于业务模板（`basic`、`general`、`replace/person_replace`、`replace/subject_replace`、`style_transfer/general`）完成人物/商品替换、关键帧编辑与全局风格迁移。
- **调用方式**：异步（`operator_id`: `las_video_edit_enhance`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`用参考图 tos://example-bucket/new-bottle.png 替换视频 tos://example-bucket/desk.mp4 桌面上的水杯，保留原有手部动作与背景。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/desk.mp4",
  "template": {
    "id": "replace/subject_replace"
  },
  "image_urls": ["tos://example-bucket/new-bottle.png"],
  "user_prompt": "将桌面上的玻璃水杯替换为参考图中的保温杯，保持桌面背景与镜头运动不变",
  "region": "cn-beijing"
}
```

#### 41. `video_seedance_replace`
- **功能描述**：基于 Seedance 能力的视频元素替换算子，支持结合 1–9 张参考图对 2–15 秒短视频进行场景替换（`scene_replace`）、物体替换（`object_replace`）或人物替换（`person_replace`）。
- **调用方式**：异步（`operator_id`: `las_video_seedance_replace`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`将短视频 tos://example-bucket/model-walk.mp4 的背景场景替换为参考图 tos://example-bucket/beach.jpg 中的海边日落场景。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/model-walk.mp4",
  "image_urls": ["tos://example-bucket/beach.jpg"],
  "task_type": "scene_replace",
  "user_prompt": "保持主体动作不变，将背景替换为参考图中的海滩日落环境",
  "region": "cn-beijing"
}
```

#### 42. `video_remix`
- **功能描述**：视频智能混剪算子，根据多段散素材与口播脚本自动生成匹配剪辑方案并可完成 TTS 配音、字幕、智能包装与成片渲染（支持 `visual_match`、`speech_match`、`marketing_headtalk`、`live_slicing` 等模式）。
- **调用方式**：异步（`operator_id`: `las_video_remix`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`用素材库里的两段实拍视频按脚本“轻薄机身，超长续航，随时随地高效办公”按画面语义混剪出一条投流成片。`
- **调试参数**：
```json
{
  "mode": "visual_match",
  "video_urls": [
    "tos://example-bucket/laptop-shot1.mp4",
    "tos://example-bucket/laptop-shot2.mp4"
  ],
  "script": "轻薄金属机身搭配全天候超长续航，让你随时随地开启高效移动办公。",
  "render_video": true,
  "region": "cn-beijing"
}
```

#### 43. `video_fast_remix`
- **功能描述**：批量快速混剪算子，支持按分幕配置或 AI 自动分章将多段散素材快速拼装为定长成片，并同步输出独立 SRT 字幕与可编辑工程方案。
- **调用方式**：异步（`operator_id`: `las_video_fast_remix`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把这两段探店素材快速混剪成一条 20 秒的短视频并渲染输出。`
- **调试参数**：
```json
{
  "video_urls": [
    "tos://example-bucket/shop-1.mp4",
    "tos://example-bucket/shop-2.mp4"
  ],
  "script": "周末探店必打卡，招牌手作甜品一口惊艳！",
  "target_duration_sec": 20,
  "render_video": true,
  "region": "cn-beijing"
}
```

#### 44. `video_packaging`
- **功能描述**：竖屏短视频智能包装算子，支持自动添加花字、动态字幕、音效、BGM、商品/人设信息卡、封面提取及多片段顺序拼接包装。
- **调用方式**：异步（`operator_id`: `las_video_packaging`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`给口播视频 tos://example-bucket/talking-head.mp4 自动加上竖屏字幕、重点花字和背景音乐智能包装。`
- **调试参数**：
```json
{
  "mode": "package",
  "video_urls": "tos://example-bucket/talking-head.mp4",
  "instruction": "添加活力电商风格花字、自动字幕与轻快背景音乐",
  "render_video": true,
  "region": "cn-beijing"
}
```

#### 45. `video_audio_merge`
- **功能描述**：多段视频与多段音频按顺序拼接并自动对齐时长，输出合并后的完整视频与时间轴映射文件。
- **调用方式**：异步（`operator_id`: `las_video_audio_merge`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把画面片段 shot1.mp4、shot2.mp4 与配音 voice1.mp3、voice2.mp3 按顺序对齐合并成完整视频。`
- **调试参数**：
```json
{
  "video_urls": [
    "tos://example-bucket/shot1.mp4",
    "tos://example-bucket/shot2.mp4"
  ],
  "audio_urls": [
    "tos://example-bucket/voice1.mp3",
    "tos://example-bucket/voice2.mp3"
  ],
  "region": "cn-beijing"
}
```

#### 46. `video_merge_audio_rebuild`
- **功能描述**：按序合并无声/多段视频并基于画面与声音提示词重建完整环境音、音效及旁白音轨，或根据声音描述直接生成纯音频。
- **调用方式**：异步（`operator_id`: `las_video_merge_audio_rebuild`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`合并两段海边航拍无声视频并为它们重建自然海浪海鸥环境音效。`
- **调试参数**：
```json
{
  "segments": [
    {
      "video_url": "tos://example-bucket/coast-1.mp4",
      "prompt": "轻柔的海浪拍打沙滩声与远处海鸥鸣叫"
    },
    {
      "video_url": "tos://example-bucket/coast-2.mp4",
      "prompt": "微风吹拂与温暖舒缓的原声吉他背景音乐"
    }
  ],
  "region": "cn-beijing"
}
```

---

### 六、 短漫剧剧本创作与影视解说（6 个）

#### 47. `short_drama_script_gen`
- **功能描述**：基于视觉语言模型观看多集短剧成片，逆向提取出场角色、梳理人物关系并输出标准化分镜剧本与角色资产表。
- **调用方式**：异步（`operator_id`: `las_short_drama_script_gen`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`根据短剧前两集视频 ep01.mp4 和 ep02.mp4 反推提取完整分镜剧本与角色设定表。`
- **调试参数**：
```json
{
  "video_urls": [
    "tos://example-bucket/ep01.mp4",
    "tos://example-bucket/ep02.mp4"
  ],
  "region": "cn-beijing"
}
```

#### 48. `short_drama_script_parse`
- **功能描述**：从多语种文本剧本文件中自动解析提取人物、服装道具、核心场景资产，输出标准化分集剧本与全局资产表。
- **调用方式**：异步（`operator_id`: `las_short_drama_script_parse`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`解析剧本文件 tos://example-bucket/drama-script.docx，提取所有角色、道具和场景资产清单。`
- **调试参数**：
```json
{
  "script_urls": ["tos://example-bucket/drama-script.docx"],
  "region": "cn-beijing"
}
```

#### 49. `short_drama_script_fission`
- **功能描述**：短剧剧本跨文化/跨题材裂变改写，在保留核心人物关系与戏剧冲突骨架的前提下，按目标发行地域（`Chinese` / `American` / `Thai` / `Indonesia`）和题材定向本土化改写。
- **调用方式**：异步（`operator_id`: `las_short_drama_script_fission`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把目录 tos://example-bucket/scripts/ 下的中文都市短剧剧本裂变改写为面向北美市场的职场商战题材剧本。`
- **调试参数**：
```json
{
  "target_region": "American",
  "target_genre": "corporate_workplace",
  "episodes_script_dir": "tos://example-bucket/scripts/",
  "region": "cn-beijing"
}
```

#### 50. `short_drama_script_revision`
- **功能描述**：对已有结构化短剧剧本工程按自然语言修改意见进行局部定向修订，自动同步更新全局资产表与关联分集剧本。
- **调用方式**：异步（`operator_id`: `las_short_drama_script_revision`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`修订 tos://example-bucket/script_project/ 中的剧本，将男主角职业统一改为建筑设计师并调整第三集对白。`
- **调试参数**：
```json
{
  "input_tos_path": "tos://example-bucket/script_project/",
  "instruction": "将男主角林川的职业统一调整为青年建筑设计师，并把第 3 集开场争执戏改为在施工现场讨论图纸。",
  "region": "cn-beijing"
}
```

#### 51. `short_drama_highlight_narration`
- **功能描述**：短剧与影视解说智作算子，自动理解多集短剧或长片剧情脉络，挑选高光冲突片段、撰写解说词并合成中/英文 AI 配音解说成片。
- **调用方式**：异步（`operator_id`: `las_short_drama_highlight_narration`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把这三集短剧自动剪辑并配音生成一条 90 秒的中文悬疑风高光解说视频。`
- **调试参数**：
```json
{
  "input_videos": [
    "tos://example-bucket/drama-01.mp4",
    "tos://example-bucket/drama-02.mp4",
    "tos://example-bucket/drama-03.mp4"
  ],
  "source_content_type": "short_drama",
  "narration_language": "zh",
  "target_narration_duration": 90,
  "pending_timeout_minutes": 120,
  "region": "cn-beijing"
}
```

#### 52. `viral_clip_gen`
- **功能描述**：短剧投流爆款素材批量剪辑，基于多集正片自动完成镜头检测、情绪冲突高光分析、钩子编排与批量引流切片合成。
- **调用方式**：异步（`operator_id`: `las_viral_clip_gen`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`基于前两集短剧正片批量剪出 3 条 15 到 45 秒的高冲突投流引流视频。`
- **调试参数**：
```json
{
  "video_urls": [
    "tos://example-bucket/ep01.mp4",
    "tos://example-bucket/ep02.mp4"
  ],
  "min_clip_duration": 15,
  "max_clip_duration": 45,
  "max_clip_count": 3,
  "region": "cn-beijing"
}
```

---

### 七、 视频翻译、字幕擦除、画质增强与合规脱敏（9 个）

#### 53. `video_translate`
- **功能描述**：端到端多语种视频出海翻译，将源语言视频自动转写、翻译并合成为一种或多种目标语言的配音视频与双语/目标语字幕文件。
- **调用方式**：异步（`operator_id`: `las_video_translate`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把中文产品介绍视频 tos://example-bucket/intro-zh.mp4 翻译并配音为英文版视频。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/intro-zh.mp4",
  "audio_language": "zh-CN",
  "output_languages": ["en-US"],
  "burn_translated_subtitles": true,
  "region": "cn-beijing"
}
```

#### 54. `video_subtitle_translate`
- **功能描述**：视频字幕提取与多语种翻译，支持通过高精度 OCR（硬字幕）或 ASR（语音识别）提取原片字幕并翻译输出目标语种字幕文件。
- **调用方式**：异步（`operator_id`: `las_video_subtitle_translate`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`通过高精度语音识别提取视频 tos://example-bucket/course-zh.mp4 的中文字幕，并翻译成英文和日文字幕。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/course-zh.mp4",
  "caption_source": "asr_high_precision",
  "audio_language": "zh-CN",
  "output_language": ["en-US", "ja-JP"],
  "region": "cn-beijing"
}
```

#### 55. `subtitle_erase`
- **功能描述**：自动检测并无痕擦除视频画面中的内嵌硬字幕，输出干净无字幕视频以便重新压制多语字幕。
- **调用方式**：异步（`operator_id`: `las_subtitle_erase`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把视频 tos://example-bucket/subtitled-clip.mp4 底部的内嵌硬字幕擦除干净。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/subtitled-clip.mp4",
  "region": "cn-beijing"
}
```

#### 56. `video_inpaint_pro`
- **功能描述**：视频智能画面修复算子（支持 `lite` 极速版与 `pro` 专业版），自动或按指定区域修复擦除固定/滚动字幕、文字贴纸、角标或剧集信息。
- **调用方式**：异步（`operator_id`: `las_video_inpaint_pro`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`使用专业版视频智能修复擦除 tos://example-bucket/drama-raw.mp4 画面中的滚动文字和角标。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/drama-raw.mp4",
  "model_level": "pro",
  "region": "cn-beijing"
}
```

#### 57. `video_super_resolution`
- **功能描述**：AI 视频超分辨率增强，提升低清视频的画面清晰度、细节锐度与目标分辨率宽度。
- **调用方式**：异步（`operator_id`: `las_video_super_resolution`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`将老旧低清视频 tos://example-bucket/old-720p.mp4 超分增强到 1080p 宽度。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/old-720p.mp4",
  "target_width": 1920,
  "region": "cn-beijing"
}
```

#### 58. `video_interpolation`
- **功能描述**：AI 视频智能插帧，在相邻帧间合成平滑过渡中间帧，将低帧率视频提升至高帧率（如 60 FPS）。
- **调用方式**：异步（`operator_id`: `las_video_interpolation`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`对 24 帧运动视频 tos://example-bucket/sport-24fps.mp4 进行智能插帧提升到 60 帧。`
- **调试参数**：
```json
{
  "video_url": "tos://example-bucket/sport-24fps.mp4",
  "target_fps": 60,
  "region": "cn-beijing"
}
```

#### 59. `video_resize`
- **功能描述**：按目标宽高区间与宽高比策略调整视频画面分辨率并重新编码输出至指定文件名。
- **调用方式**：异步（`operator_id`: `las_video_resize`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`把视频 tos://example-bucket/input-4k.mp4 缩放调整到 1280x720 尺寸并保存为 output-720p.mp4。`
- **调试参数**：
```json
{
  "video_path": "tos://example-bucket/input-4k.mp4",
  "output_file_name": "output-720p.mp4",
  "min_width": 1280,
  "max_width": 1280,
  "min_height": 720,
  "max_height": 720,
  "region": "cn-beijing"
}
```

#### 60. `face_blur`
- **功能描述**：视频人脸隐私脱敏算子，自动检测并跟踪视频画面中的人脸区域进行模糊打码处理，输出脱敏后的合规视频。
- **调用方式**：异步（`operator_id`: `las_face_blur`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`对街采视频 tos://example-bucket/street-interview.mp4 中的路人人脸自动进行模糊隐私脱敏。`
- **调试参数**：
```json
{
  "url": "tos://example-bucket/street-interview.mp4",
  "region": "cn-beijing"
}
```

#### 61. `sensitive_blur`
- **功能描述**：图片与视频敏感内容智能打码算子，自动检测画面中的车牌、证件、隐私文字等敏感区域进行马赛克/模糊处理，并支持视频敏感语音消音，同时输出处理后媒体与检测 JSON。
- **调用方式**：异步（`operator_id`: `las_sensitive_blur`，通过 `get_task` 查询）
- **最容易被唤起的 Prompt 示例**：`检测户外实拍视频 tos://example-bucket/outdoor-drive.mp4 中的敏感文字和标识并用马赛克打码。`
- **调试参数**：
```json
{
  "url": "tos://example-bucket/outdoor-drive.mp4",
  "media_type": "video",
  "mask_mode": "mosaic",
  "region": "cn-beijing"
}
```

---

## 安全与使用约定

- **幂等与重试保护**：所有算子工具均支持可选 `idempotency_key`（建议使用 UUID），同一账号、算子、地域及幂等键在 24 小时内自动复用提交结果，防止网络抖动导致重复计费。
- **凭据安全隔离**：用户的 LAS API Key 仅保存在服务端加密会话状态中，不会写入工具返回值、Token Claims 或日志。请勿在对话正文中明文粘贴火山引擎 AK/SK 或登录密码。
- **合规与版权要求**：请确保提交处理的音视频、图片、剧本及人像/声纹素材均已获得合法授权，生成与编辑产物须遵守法律法规与平台AI内容标识规范。

---

## License

volcengine/mcp-server is licensed under the [MIT License](https://github.com/volcengine/mcp-server/blob/main/LICENSE).

