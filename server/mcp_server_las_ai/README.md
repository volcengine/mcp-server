# LAS AI Multimodal Operators MCP Server

English | [简体中文](./README_zh.md)

The official Volcengine Lake Analytics Service (LAS) full-featured Multimodal AI Operators MCP Server. Built on the Model Context Protocol (`streamable-http`), it exposes **54 LAS multimodal AI operators** plus **7 identity, upload, price estimation, and async task polling utilities** (**61 tools** in total) for LLM clients and AI agents—covering PDF parsing, vision-language reasoning, speech recognition & synthesis, image generation, video understanding, Seedance video generation, smart video remixing & packaging, short-drama script fission & narration, multilingual video translation & dubbing, super-resolution & inpainting, privacy blurring, and embodied AI dataset quality inspection.

---

## Basic Information

| Item | Details |
|---|---|
| **Service Name** | LAS AI Multimodal Operators MCP (`mcp_server_las_ai`) |
| **Provider** | Volcengine · Lake Analytics Service (LAS, First-Party) |
| **Service Type** | Remote MCP Server |
| **Transport** | `streamable-http` (compatible with MCP protocol versions `2024-11-05` through `2026-07-28`) |
| **Authentication** | OAuth 2.1 (Dynamic Client Registration + PKCE via Volcengine Signin) + explicit per-region LAS API Key selection |
| **Supported Regions** | `cn-beijing` (default), `cn-shanghai`, `cn-guangzhou`, `ap-southeast-1` |
| **Total Tools** | **61** (7 utility/management tools + 9 synchronous operator tools + 45 asynchronous operator tools) |
| **Product & Pricing Docs** | [LAS Product Documentation](https://www.volcengine.com/docs/6492/71642) ｜ [LAS Billing Guide](https://www.volcengine.com/docs/6492/73245) |

---

## Prerequisites

1. **Activate Volcengine LAS**: Log in to the [Volcengine LAS Console](https://console.volcengine.com/las), complete real-name verification, and activate Lake Analytics Service (LAS).
2. **Create a LAS API Key**: Create an API Key with a unique name in your target region (e.g., `cn-beijing`) in the LAS Console. The MCP server lists key names for user confirmation and never exposes raw secret values to the client.
3. **Optional Dependencies (Operator-Specific)**:
   - For asset-library features in `video_edit_enhance`, `video_seedance_replace`, `video_seedance_gen`, or `seedance_enhanced`, check whitelist status via `get_user_asset_status` and accept the agreement via `update_user_asset_status` after explicit user consent.
   - For `video_prompt_generate`, `viral_reverse_prompt`, `embodied_caption`, and `embodied_annotation_quality_check`, a valid Volcengine Ark `ark_api_key` is required. Embodied collection precheck and annotation quality check also require upstream whitelist activation.

---

## Quick Start & Standard Workflow

### 1. Client Configuration (`streamable-http`)

Copy the Remote URL from this service's detail page on the Volcengine MCP Marketplace, and configure it in any Streamable HTTP + OAuth compatible MCP client (such as Trae, Cursor, or Claude Code):

```json
{
  "mcpServers": {
    "las-ai-mcp": {
      "type": "streamable-http",
      "url": "https://<REMOTE_ENDPOINT_FROM_MCP_MARKETPLACE>/mcp"
    }
  }
}
```

### 2. Standard Invocation Workflow

1. **OAuth Login**: On first connection, your MCP client opens the browser to complete Volcengine OAuth login and receives a session-bound MCP token.
2. **Bind a Regional LAS API Key**: On the first operator call in a region, select your desired key name using `select_las_api_key`.
3. **Temporary Local File Upload (Optional)**: Operators accept downloadable `http(s)://` URLs or `tos://bucket/key` URIs. If a file is stored locally, call `create_upload_url` to obtain a one-time upload URL and pass the resulting `tos_uri` or `file_url` to the operator.
4. **Pre-Execution Price Estimation & Confirmation**: Before submitting any billable operator task, call `estimate_price` to inspect billing fields and estimated cost, present the model/tier, usage assumptions, currency, and estimated total to the user (estimates do not replace final billing), and proceed only after explicit user confirmation.
5. **Retrieve Results**:
   - **Synchronous operators (9 tools, including aggregated streaming `tts`)**: Return `data` directly in the response.
   - **Asynchronous operators (45 tools)**: Return `metadata.task_id`, `operator_id`, and `region` immediately; poll progress and final output via `get_task` until `COMPLETED` (do not re-submit tasks to check status).

---

## Tool Catalog Overview (61 Tools)

| Category | Tools |
|---|---|
| **1. Auth, Upload, Pricing & Task Management (7)** | `get_current_identity`, `select_las_api_key`, `get_user_asset_status`, `update_user_asset_status`, `create_upload_url`, `estimate_price`, `get_task` |
| **2. Document, Image & Multimodal Models (7)** | `parse_pdf`, `image_gen_seedream`, `image_resample`, `embedding_multimodal`, `seed_1_8`, `seed_2_0`, `vlm_video` |
| **3. Speech Recognition, TTS & Audio Processing (8)** | `asr`, `asr_pro`, `asr_seed-2-0-lite`, `tts`, `voice_forge`, `vocal_separation`, `audio_convert`, `audio_extract_and_split` |
| **4. Video Understanding, Frame Sampling & Embodied AI (8)** | `video_understanding`, `long_video_understand`, `video_scene_seg`, `video_frame_extract`, `spatial_perception`, `embodied_collection_precheck`, `embodied_caption`, `embodied_annotation_quality_check` |
| **5. Video Generation, Remixing, Packaging & Editing (16)** | `video_seedance_gen`, `seedance_enhanced`, `video_hypervideo`, `hypervideo_script_planner`, `video_storyboard_gen`, `storyboard_rewrite`, `video_prompt_generate`, `viral_reverse_prompt`, `edit_video`, `video_edit_enhance`, `video_seedance_replace`, `video_remix`, `video_fast_remix`, `video_packaging`, `video_audio_merge`, `video_merge_audio_rebuild` |
| **6. Short-Drama Script Creation & Narration (6)** | `short_drama_script_gen`, `short_drama_script_parse`, `short_drama_script_fission`, `short_drama_script_revision`, `short_drama_highlight_narration`, `viral_clip_gen` |
| **7. Video Translation, Inpainting, Enhancement & Privacy (9)** | `video_translate`, `video_subtitle_translate`, `subtitle_erase`, `video_inpaint_pro`, `video_super_resolution`, `video_interpolation`, `video_resize`, `face_blur`, `sensitive_blur` |

---

## Detailed Tool Reference, Prompt Examples & Debug Parameters

> Note: `tos://example-bucket/...`, `https://example.com/...`, and `<YOUR_ARK_API_KEY>` below are sample placeholders. Replace them with accessible media URLs and valid credentials during testing. When omitted, `region` defaults to `"cn-beijing"`.

---

### 1. Auth, Upload, Pricing & Task Management (7 Tools)

#### 1. `get_current_identity`
- **Description**: Query the authorized Volcengine account identity for the current MCP session, returning `account_id`, `sub_account_id`, `username`, and IAM `trn` without exposing credentials.
- **Mode**: Synchronous utility (free)
- **Prompt Example**: `Show my currently authorized Volcengine account identity.`
- **Debug Parameters**:
```json
{}
```

#### 2. `select_las_api_key`
- **Description**: List available LAS API Key names in a region (when `api_key_name` is omitted) or bind a uniquely named LAS API Key to the current MCP connection.
- **Mode**: Synchronous utility (free)
- **Prompt Example**: `List my LAS API keys in cn-beijing and bind the key named prod-las-key.`
- **Debug Parameters**:
```json
{
  "region": "cn-beijing",
  "api_key_name": "prod-las-key"
}
```

#### 3. `get_user_asset_status`
- **Description**: Check whether the current Volcengine account has whitelisted the LAS Asset Library (`GetUserAssetStatus`), returning the user agreement links if not yet enabled.
- **Mode**: Synchronous utility (free)
- **Prompt Example**: `Check if my account has activated the LAS Asset Library in cn-beijing.`
- **Debug Parameters**:
```json
{
  "region": "cn-beijing"
}
```

#### 4. `update_user_asset_status`
- **Description**: Accept the LAS Asset Library agreement and activate asset library access (`UpdateUserAssetStatus`) after the user has explicitly reviewed and agreed to all terms.
- **Mode**: Synchronous utility (requires explicit user consent)
- **Prompt Example**: `I have read and agree to the LAS Asset Library terms. Please activate it in cn-beijing.`
- **Debug Parameters**:
```json
{
  "region": "cn-beijing",
  "agreement_type": "AIGC",
  "agreement_version": "v1"
}
```

#### 5. `create_upload_url`
- **Description**: Generate a single-use, short-lived temporary upload URL so local files can be uploaded and passed as `tos://` or `http(s)://` inputs to LAS operators.
- **Mode**: Synchronous utility (free)
- **Prompt Example**: `Generate a temporary upload URL in cn-beijing so I can upload my local file demo.mp4.`
- **Debug Parameters**:
```json
{
  "filename": "demo.mp4",
  "region": "cn-beijing",
  "content_type": "video/mp4"
}
```

#### 6. `estimate_price`
- **Description**: Query billing schema (`describe=true`) or estimate operator cost offline before submitting billable tasks (does not submit tasks or incur charges).
- **Mode**: Synchronous read-only utility
- **Prompt Example**: `Estimate how much it costs to parse a 20-page PDF document using parse_pdf.`
- **Debug Parameters**:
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
- **Description**: Poll the execution status and output payload of an asynchronous LAS operator task using its `operator_id` and `task_id`.
- **Mode**: Task polling utility (free)
- **Prompt Example**: `Check the status and result of task task-20261217001 for operator las_video_edit in cn-beijing.`
- **Debug Parameters**:
```json
{
  "operator_id": "las_video_edit",
  "task_id": "task-20261217001",
  "region": "cn-beijing",
  "compact": false
}
```

---

### 2. Document, Image & Multimodal Models (7 Tools)

#### 8. `parse_pdf`
- **Description**: Parse PDF or image documents with Doubao AI to extract structured Markdown, page layout details, and embedded image artifacts.
- **Mode**: Asynchronous (`operator_id`: `las_pdf_parse_doubao`, poll with `get_task`)
- **Prompt Example**: `Parse the first 10 pages of https://example.com/report.pdf in detail mode and extract Markdown.`
- **Debug Parameters**:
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
- **Description**: Generate images from text prompts or reference images using Doubao Seedream models.
- **Mode**: Synchronous (`operator_id`: `las_image_gen_seedream`)
- **Prompt Example**: `Generate a minimalist studio product photo of silver wireless headphones using Seedream 4.5 without watermark.`
- **Debug Parameters**:
```json
{
  "prompt": "Minimalist studio product photography of silver wireless noise-canceling headphones, soft lighting, 4k",
  "region": "cn-beijing",
  "model": "doubao-seedream-4-5-251128",
  "watermark": false
}
```

#### 10. `image_resample`
- **Description**: Resize, adjust DPI, resample, and convert image formats synchronously.
- **Mode**: Synchronous (`operator_id`: `las_image_resample`)
- **Prompt Example**: `Resample tos://example-bucket/banner.png to 1920x1080 and output as jpg.`
- **Debug Parameters**:
```json
{
  "image": "tos://example-bucket/banner.png",
  "region": "cn-beijing",
  "target_size": [1920, 1080],
  "image_suffix": "jpg"
}
```

#### 11. `embedding_multimodal`
- **Description**: Encode text and images into multimodal embedding vectors using Doubao vision-embedding models.
- **Mode**: Synchronous (`operator_id`: `las_embedding_multimodal`)
- **Prompt Example**: `Generate multimodal embeddings for the text "white running shoes" and image https://example.com/shoe.jpg.`
- **Debug Parameters**:
```json
{
  "region": "cn-beijing",
  "model": "doubao-embedding-vision",
  "input": [
    {
      "type": "text",
      "text": "white breathable running shoes"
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
- **Description**: Run multimodal deep-thinking reasoning over images, videos, and text with `Doubao-seed-1.8`, returning `llm_result` and `reasoning_content`.
- **Mode**: Synchronous (`operator_id`: `las_seed_1_8`)
- **Prompt Example**: `Analyze the data flow and potential bottlenecks in https://example.com/arch.png using seed_1_8.`
- **Debug Parameters**:
```json
{
  "region": "cn-beijing",
  "images": ["https://example.com/arch.png"],
  "texts": ["Explain the core data flow steps and potential bottlenecks in this architecture diagram."]
}
```

#### 13. `seed_2_0`
- **Description**: Run multimodal deep-thinking reasoning over images, videos, and text with `Doubao-seed-2.0`, returning `llm_result` and `reasoning_content`.
- **Mode**: Synchronous (`operator_id`: `las_seed_2_0`)
- **Prompt Example**: `Use seed_2_0 to summarize three key industrial design highlights from https://example.com/watch.png.`
- **Debug Parameters**:
```json
{
  "region": "cn-beijing",
  "images": ["https://example.com/watch.png"],
  "texts": ["Summarize three key industrial design selling points of this watch based on the image."]
}
```

#### 14. `vlm_video`
- **Description**: Synchronously analyze and answer questions about a short video clip using a Vision-Language Model.
- **Mode**: Synchronous (`operator_id`: `las_vlm_video`)
- **Prompt Example**: `Quickly summarize the actions and scene changes in https://example.com/clip.mp4 using vlm_video.`
- **Debug Parameters**:
```json
{
  "video_url": "https://example.com/clip.mp4",
  "text": "Briefly summarize the human actions and scene transitions in this clip.",
  "region": "cn-beijing"
}
```

---

### 3. Speech Recognition, TTS & Audio Processing (8 Tools)

#### 15. `asr`
- **Description**: Transcribe audio recordings into text using Doubao Speech ASR v2 with punctuation restoration and speaker diarization.
- **Mode**: Asynchronous (`operator_id`: `las_asr`, poll with `get_task`)
- **Prompt Example**: `Transcribe tos://example-bucket/meeting.wav with punctuation and speaker separation enabled.`
- **Debug Parameters**:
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
- **Description**: Enhanced speech recognition supporting audio denoising, channel splitting, speech-rate/volume stats, language ID, and emotion/gender detection.
- **Mode**: Asynchronous (`operator_id`: `las_asr_pro`, poll with `get_task`)
- **Prompt Example**: `Run enhanced ASR with denoising and emotion detection on tos://example-bucket/interview.mp3.`
- **Debug Parameters**:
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
- **Description**: Enhanced multimodal-refined speech transcription powered by `Doubao-Seed-2.0-lite`, supporting multilingual recognition, speaker separation, and hotword context.
- **Mode**: Asynchronous (`operator_id`: `las_asr_seed-2-0-lite`, poll with `get_task`)
- **Prompt Example**: `Transcribe livestream audio tos://example-bucket/live.mp3 with Seed 2.0 Lite ASR and speaker labels.`
- **Debug Parameters**:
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
- **Description**: Text-to-speech synthesis. Omit `speaker` to browse/search available voice catalogs for free; set `speaker` to synthesize audio and obtain `audio_url`, `tos_uri`, and sentence timestamps.
- **Mode**: Synchronous (`operator_id`: `las_tts`)
- **Prompt Example**: `Search available female TTS voices, or synthesize "Welcome to Volcengine LAS" into MP3 audio.`
- **Debug Parameters**:
```json
{
  "text": "Welcome to Volcengine Lake Analytics multimodal services.",
  "region": "cn-beijing",
  "voice_query": "female",
  "audio_format": "mp3"
}
```

#### 19. `voice_forge`
- **Description**: Cloned and expressive speech synthesis supporting style instructions, reference voice cloning, and prompt-audio continuation.
- **Mode**: Asynchronous (`operator_id`: `las_voice_forge`, poll with `get_task`)
- **Prompt Example**: `Synthesize an energetic promotional voiceover in MP3 format using voice_forge.`
- **Debug Parameters**:
```json
{
  "region": "cn-beijing",
  "req_params": {
    "text": "Limited-time launch offer! Click the link below to order now.",
    "audio_params": {
      "format": "mp3",
      "sample_rate": 24000
    }
  },
  "pending_timeout_minutes": 120
}
```

#### 20. `vocal_separation`
- **Description**: Separate clean vocals and background accompaniment from an audio or video file's primary audio track.
- **Mode**: Asynchronous (`operator_id`: `las_vocal_separation`, poll with `get_task`)
- **Prompt Example**: `Separate the spoken voiceover from the background music in tos://example-bucket/promo.mp4.`
- **Debug Parameters**:
```json
{
  "input_url": "tos://example-bucket/promo.mp4",
  "region": "cn-beijing",
  "output_format": "wav"
}
```

#### 21. `audio_convert`
- **Description**: Convert audio files between formats (such as `wav`, `mp3`, `flac`, `aac`) synchronously.
- **Mode**: Synchronous (`operator_id`: `las_audio_convert`)
- **Prompt Example**: `Convert audio file tos://example-bucket/raw.wav into mp3 format.`
- **Debug Parameters**:
```json
{
  "input_path": "tos://example-bucket/raw.wav",
  "output_format": "mp3",
  "region": "cn-beijing"
}
```

#### 22. `audio_extract_and_split`
- **Description**: Extract the audio track from a video and split it into fixed-duration audio segments in TOS.
- **Mode**: Synchronous (`operator_id`: `las_audio_extract_and_split`)
- **Prompt Example**: `Extract audio from tos://example-bucket/course.mp4 and split it into 300-second WAV chunks.`
- **Debug Parameters**:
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

### 4. Video Understanding, Frame Sampling & Embodied AI (8 Tools)

#### 23. `video_understanding`
- **Description**: Fine-grained video understanding for Q&A, summarization, joint audio-visual analysis, object detection, and temporal action annotation.
- **Mode**: Asynchronous (`operator_id`: `las_video_understanding`, poll with `get_task`)
- **Prompt Example**: `Analyze tos://example-bucket/product-review.mp4 and list the timestamps of each product feature demo.`
- **Debug Parameters**:
```json
{
  "video_url": "tos://example-bucket/product-review.mp4",
  "query": "List the start/end timestamps and visual summary of every feature demonstration.",
  "region": "cn-beijing"
}
```

#### 24. `long_video_understand`
- **Description**: Structured comprehension, chapter summarization, and Q&A tailored for hour-long videos.
- **Mode**: Asynchronous (`operator_id`: `las_long_video_understand`, poll with `get_task`)
- **Prompt Example**: `Generate a structured chapter outline for the one-hour lecture video tos://example-bucket/lecture.mp4.`
- **Debug Parameters**:
```json
{
  "video_url": "tos://example-bucket/lecture.mp4",
  "query": "Produce a chronological chapter outline and key takeaways for this lecture.",
  "task_template": "general_video_captioning",
  "region": "cn-beijing"
}
```

#### 25. `video_scene_seg`
- **Description**: Segment videos into shots/scenes and cluster recurring characters, outputting `segments` and `characters`.
- **Mode**: Asynchronous (`operator_id`: `las_video_scene_seg`, poll with `get_task`)
- **Prompt Example**: `Run shot segmentation and character clustering on tos://example-bucket/drama-ep1.mp4.`
- **Debug Parameters**:
```json
{
  "video_url": "tos://example-bucket/drama-ep1.mp4",
  "region": "cn-beijing",
  "min_segment_duration": 1.0
}
```

#### 26. `video_frame_extract`
- **Description**: Sample frames from a video at a specified frame rate (FPS) and save extracted images to TOS.
- **Mode**: Asynchronous (`operator_id`: `las_video_frame_extract`, poll with `get_task`)
- **Prompt Example**: `Extract up to 30 frames at 1 FPS from tos://example-bucket/sample.mp4 into TOS.`
- **Debug Parameters**:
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
- **Description**: Spatial vision perception for images and videos, including object detection, instance segmentation, cross-frame tracking, hand pose/world coordinates, and robotic arm interaction analysis.
- **Mode**: Asynchronous (`operator_id`: `las_spatial_perception`, poll with `get_task`)
- **Prompt Example**: `Run spatial perception on robotic manipulation video tos://example-bucket/robot-pick.mp4 at 2 FPS.`
- **Debug Parameters**:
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
- **Description**: Technical quality precheck for single-camera embodied AI collection videos (whitelist feature; no Ark API Key required).
- **Mode**: Asynchronous (`operator_id`: `las_embodied_collection_precheck`, poll with `get_task`)
- **Prompt Example**: `Run embodied video collection quality precheck on tos://example-bucket/raw-collect-01.mp4.`
- **Debug Parameters**:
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
- **Description**: Embodied video semantic captioning for interacted object recognition, fine-grained action timelines, and candidate task annotations (requires `ark_api_key`).
- **Mode**: Asynchronous (`operator_id`: `las_embodied_caption`, poll with `get_task`)
- **Prompt Example**: `Generate interacted object and action-timeline captions for tos://example-bucket/tabletop-task.mp4.`
- **Debug Parameters**:
```json
{
  "video_url": "tos://example-bucket/tabletop-task.mp4",
  "ark_api_key": "<YOUR_ARK_API_KEY>",
  "model_name": "doubao-seed-2-0-lite-260428",
  "region": "cn-beijing"
}
```

#### 30. `embodied_annotation_quality_check`
- **Description**: Audit embodied video annotations across video-level, segment-level, action-timeline, and batch quality reports (whitelist feature; requires `ark_api_key`).
- **Mode**: Asynchronous (`operator_id`: `las_embodied_annotation_quality_check`, poll with `get_task`)
- **Prompt Example**: `Audit the video annotation quality for embodied task video tos://example-bucket/tabletop-task.mp4.`
- **Debug Parameters**:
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

### 5. Video Generation, Remixing, Packaging & Editing (16 Tools)

#### 31. `video_seedance_gen`
- **Description**: Generate videos from text prompts or first-frame/reference images using Doubao Seedance 1.x models.
- **Mode**: Asynchronous (`operator_id`: `las_video_seedance_gen`, poll with `get_task`)
- **Prompt Example**: `Generate a 5-second 16:9 video of morning sunlight shining through a misty forest stream with Seedance.`
- **Debug Parameters**:
```json
{
  "region": "cn-beijing",
  "model": "doubao-seedance-1-5-pro-251215",
  "duration": 5,
  "ratio": "16:9",
  "content": [
    {
      "type": "text",
      "text": "Morning sunlight beams through misty forest trees over a clear mossy stream, cinematic lighting"
    }
  ]
}
```

#### 32. `seedance_enhanced`
- **Description**: Generate, edit, or extend videos with multimodal text/image/video/audio references using Doubao Seedance 2.x models.
- **Mode**: Asynchronous (`operator_id`: `las_seedance_enhanced`, poll with `get_task`)
- **Prompt Example**: `Generate a 5-second 720p video of an astronaut walking down a rainy neon street using Seedance 2.5.`
- **Debug Parameters**:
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
      "text": "A traveler in a white spacesuit walking slowly along a rainy neon street with crisp reflections"
    }
  ]
}
```

#### 33. `hypervideo_script_planner`
- **Description**: Plan structured educational micro-lesson or marketing video production scripts (JSON) from creative prompts and reference images/PDFs/videos.
- **Mode**: Asynchronous (`operator_id`: `las_hypervideo_script_planner`, poll with `get_task`)
- **Prompt Example**: `Create a 60-second 16:9 educational video production plan explaining the geometric proof of the Pythagorean theorem.`
- **Debug Parameters**:
```json
{
  "prompt": "Step-by-step geometric area proof of the Pythagorean theorem for middle-school students",
  "total_duration_sec": 60,
  "aspect_ratio": "16:9",
  "region": "cn-beijing"
}
```

#### 34. `video_hypervideo`
- **Description**: Render animated HyperFrames explainer videos directly from text prompts and HTTP(S) reference assets.
- **Mode**: Asynchronous (`operator_id`: `las_video_hypervideo`, poll with `get_task`)
- **Prompt Example**: `Render a 15-second 1080p HyperFrames explainer video illustrating binary search pointer movement.`
- **Debug Parameters**:
```json
{
  "prompt": "Animated step-by-step visualization of left and right pointers during binary search on a sorted array",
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
- **Description**: Generate e-commerce voiceover scripts and standardized `storyboard_bundle` packages by combining reference videos and product images.
- **Mode**: Asynchronous (`operator_id`: `las_video_storyboard_gen`, poll with `get_task`)
- **Prompt Example**: `Generate a 30-second ad storyboard for tos://example-bucket/mug.jpg inspired by tos://example-bucket/ref-ad.mp4.`
- **Debug Parameters**:
```json
{
  "video_urls": ["tos://example-bucket/ref-ad.mp4"],
  "product_image_urls": ["tos://example-bucket/mug.jpg"],
  "user_prompt": "Highlight 12-hour thermal insulation and one-hand lid opening for short-form social ads",
  "target_duration_sec": 30,
  "region": "cn-beijing"
}
```

#### 36. `storyboard_rewrite`
- **Description**: Convert narrative scripts (with optional character/prop/scene registries) or marketing copy into standardized `storyboard_bundle` shot lists.
- **Mode**: Asynchronous (`operator_id`: `las_storyboard_rewrite`, poll with `get_task`)
- **Prompt Example**: `Convert this portable espresso maker ad copy into a storyboard with 3-to-6-second shots.`
- **Debug Parameters**:
```json
{
  "source_text": "Brew rich espresso in one minute anywhere! This portable coffee maker supports both hot and cold extraction for travel.",
  "min_shot_duration": 3,
  "max_shot_duration": 6,
  "region": "cn-beijing"
}
```

#### 37. `video_prompt_generate`
- **Description**: Expand general creative requirements or single-shot voiceover descriptions into detailed video generation prompts (requires `ark_api_key`).
- **Mode**: Asynchronous (`operator_id`: `las_video_prompt_generate`, poll with `get_task`)
- **Prompt Example**: `Generate a detailed AI video prompt for a macro shot of pour-over coffee brewing at a misty campsite.`
- **Debug Parameters**:
```json
{
  "parameters": {
    "requirements": "Morning mountain campsite, hot water pouring into a pour-over coffee dripper, rising steam, shallow depth of field",
    "locale": "en-US"
  },
  "ark_api_key": "<YOUR_ARK_API_KEY>",
  "region": "cn-beijing"
}
```

#### 38. `viral_reverse_prompt`
- **Description**: Reverse-engineer shot-by-shot visual and camera prompts from an existing source video (requires `ark_api_key`).
- **Mode**: Asynchronous (`operator_id`: `las_viral_reverse_prompt`, poll with `get_task`)
- **Prompt Example**: `Reverse-engineer shot-level video generation prompts from tos://example-bucket/viral-sample.mp4.`
- **Debug Parameters**:
```json
{
  "source_video_url": "tos://example-bucket/viral-sample.mp4",
  "ark_api_key": "<YOUR_ARK_API_KEY>",
  "output_language": "en-US",
  "region": "cn-beijing"
}
```

#### 39. `edit_video`
- **Description**: Extract highlight clips, specific people, objects, or events from a video based on natural-language instructions.
- **Mode**: Asynchronous (`operator_id`: `las_video_edit`, poll with `get_task`)
- **Prompt Example**: `Extract up to 5 goal-scoring highlight clips from https://example.com/match.mp4.`
- **Debug Parameters**:
```json
{
  "video_url": "https://example.com/match.mp4",
  "task_description": "Extract all goal-scoring shots and celebration highlights",
  "max_clip_count": 5,
  "region": "cn-beijing"
}
```

#### 40. `video_edit_enhance`
- **Description**: Video Edit Enhance 2.0 supporting template-driven person/subject replacement, keyframe editing, and global style transfer.
- **Mode**: Asynchronous (`operator_id`: `las_video_edit_enhance`, poll with `get_task`)
- **Prompt Example**: `Replace the glass cup on the desk in tos://example-bucket/desk.mp4 with tos://example-bucket/new-bottle.png.`
- **Debug Parameters**:
```json
{
  "video_url": "tos://example-bucket/desk.mp4",
  "template": {
    "id": "replace/subject_replace"
  },
  "image_urls": ["tos://example-bucket/new-bottle.png"],
  "user_prompt": "Replace the glass cup on the desk with the insulated bottle from the reference image while preserving motion and background",
  "region": "cn-beijing"
}
```

#### 41. `video_seedance_replace`
- **Description**: Replace scenes (`scene_replace`), objects (`object_replace`), or people (`person_replace`) in 2–15s clips using 1–9 reference images.
- **Mode**: Asynchronous (`operator_id`: `las_video_seedance_replace`, poll with `get_task`)
- **Prompt Example**: `Replace the background scene of tos://example-bucket/model-walk.mp4 with the sunset beach in tos://example-bucket/beach.jpg.`
- **Debug Parameters**:
```json
{
  "video_url": "tos://example-bucket/model-walk.mp4",
  "image_urls": ["tos://example-bucket/beach.jpg"],
  "task_type": "scene_replace",
  "user_prompt": "Keep the foreground subject motion unchanged and replace the background with the sunset beach",
  "region": "cn-beijing"
}
```

#### 42. `video_remix`
- **Description**: Smart video remixing that matches raw footage to scripts (`visual_match`, `speech_match`, `marketing_headtalk`, `live_slicing`, `repackage`) with optional TTS, subtitles, packaging, and rendering.
- **Mode**: Asynchronous (`operator_id`: `las_video_remix`, poll with `get_task`)
- **Prompt Example**: `Remix two laptop footage clips with a marketing script using visual matching and render the final video.`
- **Debug Parameters**:
```json
{
  "mode": "visual_match",
  "video_urls": [
    "tos://example-bucket/laptop-shot1.mp4",
    "tos://example-bucket/laptop-shot2.mp4"
  ],
  "script": "Ultra-light aluminum body with all-day battery life for effortless productivity anywhere.",
  "render_video": true,
  "region": "cn-beijing"
}
```

#### 43. `video_fast_remix`
- **Description**: Fast batch video remixing using act definitions or AI auto-chaptering to produce fixed-duration videos alongside standalone SRT subtitles and editable project files.
- **Mode**: Asynchronous (`operator_id`: `las_video_fast_remix`, poll with `get_task`)
- **Prompt Example**: `Quickly remix two store-visit clips into a 20-second short video and render the output.`
- **Debug Parameters**:
```json
{
  "video_urls": [
    "tos://example-bucket/shop-1.mp4",
    "tos://example-bucket/shop-2.mp4"
  ],
  "script": "Weekend cafe tour! Handcrafted desserts you cannot miss.",
  "target_duration_sec": 20,
  "render_video": true,
  "region": "cn-beijing"
}
```

#### 44. `video_packaging`
- **Description**: Vertical short-video smart packaging adding stylized captions, callout graphics, sound effects, BGM, info cards, and sequential concatenation.
- **Mode**: Asynchronous (`operator_id`: `las_video_packaging`, poll with `get_task`)
- **Prompt Example**: `Package talking-head video tos://example-bucket/talking-head.mp4 with dynamic subtitles, keyword callouts, and upbeat BGM.`
- **Debug Parameters**:
```json
{
  "mode": "package",
  "video_urls": "tos://example-bucket/talking-head.mp4",
  "instruction": "Add vibrant e-commerce callout titles, subtitles, and upbeat background music",
  "render_video": true,
  "region": "cn-beijing"
}
```

#### 45. `video_audio_merge`
- **Description**: Sequentially concatenate multiple video and audio segments with automatic duration alignment.
- **Mode**: Asynchronous (`operator_id`: `las_video_audio_merge`, poll with `get_task`)
- **Prompt Example**: `Merge video clips shot1.mp4 and shot2.mp4 with voiceovers voice1.mp3 and voice2.mp3 in order.`
- **Debug Parameters**:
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
- **Description**: Merge video segments in order and rebuild a cohesive soundtrack (ambient audio, sound effects, and voiceover) or generate standalone audio from descriptive prompts.
- **Mode**: Asynchronous (`operator_id`: `las_video_merge_audio_rebuild`, poll with `get_task`)
- **Prompt Example**: `Merge two silent coastal drone clips and rebuild natural ocean wave and seagull soundtracks.`
- **Debug Parameters**:
```json
{
  "segments": [
    {
      "video_url": "tos://example-bucket/coast-1.mp4",
      "prompt": "Gentle ocean waves breaking on sandy shore with distant seagulls"
    },
    {
      "video_url": "tos://example-bucket/coast-2.mp4",
      "prompt": "Soft coastal breeze with warm acoustic guitar background music"
    }
  ],
  "region": "cn-beijing"
}
```

---

### 6. Short-Drama Script Creation & Narration (6 Tools)

#### 47. `short_drama_script_gen`
- **Description**: Reverse-extract characters, character relationships, and structured shot-by-shot scripts from multi-episode short-drama videos using VLMs.
- **Mode**: Asynchronous (`operator_id`: `las_short_drama_script_gen`, poll with `get_task`)
- **Prompt Example**: `Reverse-extract the screenplay and character sheet from episodes ep01.mp4 and ep02.mp4.`
- **Debug Parameters**:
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
- **Description**: Parse multilingual screenplay documents into standardized episode scripts and character/prop/scene asset registries.
- **Mode**: Asynchronous (`operator_id`: `las_short_drama_script_parse`, poll with `get_task`)
- **Prompt Example**: `Parse screenplay tos://example-bucket/drama-script.docx into character, prop, and scene asset tables.`
- **Debug Parameters**:
```json
{
  "script_urls": ["tos://example-bucket/drama-script.docx"],
  "region": "cn-beijing"
}
```

#### 49. `short_drama_script_fission`
- **Description**: Adapt and localize multi-episode short-drama scripts across target markets (`Chinese`, `American`, `Thai`, `Indonesia`) and genres while preserving core plot arcs.
- **Mode**: Asynchronous (`operator_id`: `las_short_drama_script_fission`, poll with `get_task`)
- **Prompt Example**: `Adapt the episodic scripts in tos://example-bucket/scripts/ for the American corporate drama market.`
- **Debug Parameters**:
```json
{
  "target_region": "American",
  "target_genre": "corporate_workplace",
  "episodes_script_dir": "tos://example-bucket/scripts/",
  "region": "cn-beijing"
}
```

#### 50. `short_drama_script_revision`
- **Description**: Apply targeted natural-language revisions to a parsed short-drama project while keeping global asset tables and episode scripts synchronized.
- **Mode**: Asynchronous (`operator_id`: `las_short_drama_script_revision`, poll with `get_task`)
- **Prompt Example**: `Revise the script project in tos://example-bucket/script_project/ so the male lead's profession becomes an architect.`
- **Debug Parameters**:
```json
{
  "input_tos_path": "tos://example-bucket/script_project/",
  "instruction": "Change the male lead's occupation to an architect across the asset registry and update Episode 3's opening dialogue accordingly.",
  "region": "cn-beijing"
}
```

#### 51. `short_drama_highlight_narration`
- **Description**: Analyze multi-episode short dramas or movies, select dramatic highlights, and produce dubbed Chinese or English narration recap videos.
- **Mode**: Asynchronous (`operator_id`: `las_short_drama_highlight_narration`, poll with `get_task`)
- **Prompt Example**: `Create a 90-second English narrated recap video from the first three episodes of this short drama.`
- **Debug Parameters**:
```json
{
  "input_videos": [
    "tos://example-bucket/drama-01.mp4",
    "tos://example-bucket/drama-02.mp4",
    "tos://example-bucket/drama-03.mp4"
  ],
  "source_content_type": "short_drama",
  "narration_language": "en",
  "target_narration_duration": 90,
  "pending_timeout_minutes": 120,
  "region": "cn-beijing"
}
```

#### 52. `viral_clip_gen`
- **Description**: Batch-generate promotional teaser clips from multi-episode short dramas via automated scene detection, hook selection, and synthesis.
- **Mode**: Asynchronous (`operator_id`: `las_viral_clip_gen`, poll with `get_task`)
- **Prompt Example**: `Generate 3 high-hook promotional clips (15–45 seconds each) from ep01.mp4 and ep02.mp4.`
- **Debug Parameters**:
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

### 7. Video Translation, Inpainting, Enhancement & Privacy (9 Tools)

#### 53. `video_translate`
- **Description**: End-to-end multilingual video translation producing dubbed videos and translated subtitle files in one or more target languages.
- **Mode**: Asynchronous (`operator_id`: `las_video_translate`, poll with `get_task`)
- **Prompt Example**: `Translate and dub Chinese product video tos://example-bucket/intro-zh.mp4 into English with burned-in subtitles.`
- **Debug Parameters**:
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
- **Description**: Extract video subtitles via OCR or ASR and translate them into target-language subtitle files.
- **Mode**: Asynchronous (`operator_id`: `las_video_subtitle_translate`, poll with `get_task`)
- **Prompt Example**: `Extract Chinese speech captions via high-precision ASR from tos://example-bucket/course-zh.mp4 and translate to English and Japanese.`
- **Debug Parameters**:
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
- **Description**: Automatically detect and erase hardcoded burned-in subtitles from video frames.
- **Mode**: Asynchronous (`operator_id`: `las_subtitle_erase`, poll with `get_task`)
- **Prompt Example**: `Erase the hardcoded bottom subtitles from tos://example-bucket/subtitled-clip.mp4.`
- **Debug Parameters**:
```json
{
  "video_url": "tos://example-bucket/subtitled-clip.mp4",
  "region": "cn-beijing"
}
```

#### 56. `video_inpaint_pro`
- **Description**: Smart video inpainting (`lite` or `pro`) to cleanly remove fixed/scrolling subtitles, text overlays, corner badges, or episode labels.
- **Mode**: Asynchronous (`operator_id`: `las_video_inpaint_pro`, poll with `get_task`)
- **Prompt Example**: `Use pro-level video inpainting to remove scrolling text overlays from tos://example-bucket/drama-raw.mp4.`
- **Debug Parameters**:
```json
{
  "video_url": "tos://example-bucket/drama-raw.mp4",
  "model_level": "pro",
  "region": "cn-beijing"
}
```

#### 57. `video_super_resolution`
- **Description**: Upscale video clarity and resolution using AI super-resolution models.
- **Mode**: Asynchronous (`operator_id`: `las_video_super_resolution`, poll with `get_task`)
- **Prompt Example**: `Upscale low-resolution video tos://example-bucket/old-720p.mp4 to a target width of 1920 pixels.`
- **Debug Parameters**:
```json
{
  "video_url": "tos://example-bucket/old-720p.mp4",
  "target_width": 1920,
  "region": "cn-beijing"
}
```

#### 58. `video_interpolation`
- **Description**: Synthesize intermediate video frames to boost frame rate and motion smoothness (e.g., up to 60 FPS).
- **Mode**: Asynchronous (`operator_id`: `las_video_interpolation`, poll with `get_task`)
- **Prompt Example**: `Interpolate 24 FPS sports clip tos://example-bucket/sport-24fps.mp4 up to 60 FPS.`
- **Debug Parameters**:
```json
{
  "video_url": "tos://example-bucket/sport-24fps.mp4",
  "target_fps": 60,
  "region": "cn-beijing"
}
```

#### 59. `video_resize`
- **Description**: Resize video dimensions within specified width/height bounds and encode to a target output file name.
- **Mode**: Asynchronous (`operator_id`: `las_video_resize`, poll with `get_task`)
- **Prompt Example**: `Resize tos://example-bucket/input-4k.mp4 to 1280x720 and save as output-720p.mp4.`
- **Debug Parameters**:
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
- **Description**: Automatically detect and blur human faces in videos for privacy protection and compliance.
- **Mode**: Asynchronous (`operator_id`: `las_face_blur`, poll with `get_task`)
- **Prompt Example**: `Blur bystanders' faces in street interview video tos://example-bucket/street-interview.mp4.`
- **Debug Parameters**:
```json
{
  "url": "tos://example-bucket/street-interview.mp4",
  "region": "cn-beijing"
}
```

#### 61. `sensitive_blur`
- **Description**: Detect and mask sensitive visual text/objects (mosaic or blur) and optionally mute sensitive speech in images or videos, outputting masked media plus detection JSON.
- **Mode**: Asynchronous (`operator_id`: `las_sensitive_blur`, poll with `get_task`)
- **Prompt Example**: `Detect and mosaic-blur sensitive text and license plates in tos://example-bucket/outdoor-drive.mp4.`
- **Debug Parameters**:
```json
{
  "url": "tos://example-bucket/outdoor-drive.mp4",
  "media_type": "video",
  "mask_mode": "mosaic",
  "region": "cn-beijing"
}
```

---

## Security & Usage Guidelines

- **Idempotency Protection**: All operator tools accept an optional `idempotency_key` (UUID recommended). Requests sharing the same account, operator, region, and key within 24 hours reuse the existing submission to prevent duplicate charges during network retries.
- **Credential Isolation**: User LAS API Keys are stored solely in server-side session state and are never returned in tool responses, token claims, or logs. Never paste Volcengine AK/SK or passwords into chat prompts.
- **Compliance & Authorization**: Ensure you hold valid authorization for all uploaded media, scripts, portraits, and voice samples, and retain required AI-generated content disclosures in accordance with applicable regulations.

---

## License

volcengine/mcp-server is licensed under the [MIT License](https://github.com/volcengine/mcp-server/blob/main/LICENSE).

