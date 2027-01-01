# Local AI (RK3566) and media automation design

Research date 2027-01-01.  No device test, model download or package installation is
claimed.  This page separates verified upstream facts from design choices.

## RK3566 local-AI reality

The RK3566 has a 0.8 TOPS-class RKNPU supported through Rockchip's RKNN2 stack.
RKLLM/rknn-llm officially targets RK3588/RK3576/RK3562/RV1126B, **not RK3566**.
`rk-llama.cpp` has only an RK3566 placeholder config; `ggml-rknpu2` claims RK3566
support but has no published RK3566 validation and only helps prompt batching
(decode stays on CPU, weights expand in RAM).  Do not make the product depend on
NPU LLM acceleration.

Recommended architecture for NEXUS:

- **LLM default: llama.cpp on the 4× Cortex-A55 CPU**, Qwen3-0.6B or
  Qwen2.5-0.5B-Instruct GGUF Q4/Q8 (about 0.4–0.7 GB), 2–4K context, one model
  loaded, unload after idle.  Community RK3566 CPU figures report roughly 6–10
  tok/s decode for Qwen3-0.6B Q4/Q8.
- **NPU path for ASR/vision (RKNN2)**: streaming Zipformer ASR (official
  RKNN model-zoo table RTF ≈0.18 on RK3566) and YOLO/MobileNet vision
  (YOLOv8n ≈35 FPS INT8 in the model-zoo table) are realistic; Whisper-base RKNN
  is slower than realtime (RTF ≈1.2), so use whisper.cpp CPU fallback only.
- **Runtime**: Rust `nexus-ai-daemon` (system service) with a thin Android/Kotlin
  client; local OpenAI-compatible loopback API (`/v1/chat/completions`,
  `/v1/audio/transcriptions`) plus provider router: `local_only` default,
  `local_then_remote`, explicit-consent remote/custom API.  API keys stay in
  Android Keystore; bind localhost with a per-client token; cap daemon RSS and
  unload/serialize models during media playback.
- **Driver/runtime**: pinned `develop-6.1` rknpu source declares 0.9.8; RKNN
  Runtime 2.5.0 expects ≥0.9.8 (development guide ≥0.9.2).  The hardware
  diagnostic log printed a confusing `rknpu 4.9.8` string — verify
  `/sys/kernel/debug/rknpu/version`, `/dev/rknpu` and SELinux access on the unit
  before relying on NPU.  `librknnrt`/RKNN SDK are proprietary binaries with
  Rockchip licence terms; GPL kernel driver, separate userspace licence review.

## Media manager / HomeDock-like app

- **HomeDock OS is not an automatic movie downloader**; it is a self-hosted
  desktop/Docker app store under **PolyForm Strict**, source-visible but not OSI
  open source.  Do not embed/fork it.  Learn its UX only.
- **Compliant NEXUS Media design (Rust core + TV UI)**:
  - Read-only local/USB/NAS/WebDAV/SMB library index (media via MediaStore/SAF;
    SQLite WAL + FTS5 metadata search; thumbnail cache capped ~200–300 MB).
  - Optional **Jellyfin API** playback/continue-watching and deep links to the
    user's own Seerr/Radarr/Sonarr installations; no bundled indexers, trackers,
    magnets, usenet clients or automatic grabbing (copyright/secondary-liability
    and product-policy risk).
  - LLM assistant emits structured tool calls (`search_library`, `get_details`,
    `play_item`, `recommend_from_library`) validated by the media daemon; never
    raw shell/path/network downloads.
  - Low-storage defaults: prune DB/caches, metadata-only unless requested, no
    transcoding on RK3566; direct play through Media3/ExoPlayer.
- **Reference projects** (links/research): HomeDockOS
  https://github.com/BansheeTech/HomeDockOS (PolyForm Strict), Streamline
  https://github.com/DataHearth/streamline (GPL-3.0, young; not bundled), Jellyfin
  https://github.com/jellyfin/jellyfin (GPL-2.0), Seerr
  https://github.com/seerr-team/seerr (MIT), Radarr/Sonarr GPL-3.0 services.

## Next validation steps

1. Verify RKNPU driver/runtime version and permissions on the unit; run a small
   RKNN model with RKNN Runtime 2.5.0.
2. Benchmark Qwen3-0.6B Q4/Q8 on CPU under sustained load/thermal limits; measure
   memory, playback interference and boot integration.
3. Prototype `nexus-ai-daemon` and `nexus-media` local API contracts before
   building the TV UI; add opt-in ggml-rknpu2 experiment only if upstream publishes
   RK3566 evidence.
