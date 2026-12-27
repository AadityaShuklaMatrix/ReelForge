# Project Memory (`projects/reelforge/CONTEXT.md`)

## What ReelForge Does
Low-cost, low-token automated Instagram Reels & YouTube Shorts factory: extracts a reusable `TemplateJSON` once from any reference Reel, plans a topic-specific `StoryboardJSON`, and renders deterministic 9:16 `1080×1920` MP4s with Remotion LEGO scene primitives + FFmpeg.

## Key Files (Phase 1 + Polish — Verified Working)
- `runner/models.py` + `schemas/` — Pydantic v2 & JSON Schema contracts (`TemplateJSON`, `StoryboardJSON`).
- `runner/gemini_client.py` — Interactions API (`v1beta`) helper (`gemini-3.5-flash-lite` default, `summarize_usage()` exact token & paid USD cost logger).
- `runner/analyze.py` — Shrinks reference MP4 to 480p proxy (~2 MB), extracts compact `TemplateJSON` (~800 tokens), cleans up uploaded file.
- `runner/plan.py` — Generates `StoryboardJSON` with first-word callout trigger rules, AI-image cap, and non-repeating clip enforcement.
- `runner/media.py` — Parallel media prep: smart `-ss` non-overlapping `user_clip` slicing, **4-tier Pexels-free stock waterfall** (Pixabay Video → Coverr Video → **keyless Openverse** → **keyless Wikimedia Commons**), cached `ai_image` fallback, and pre-baked blurred backdrops.
- `runner/audio.py` — Single-call cached `gemini-3.8-flash-lite-tts` + `gemini-transcribe-1` word timings + early-lead callout triggers + procedural 48 kHz stereo SFX + FFmpeg `-14 LUFS` sidechain music ducking mixer.
- `runner/preflight.py` & `runner/qa.py` — Layer-1 technical linter (\$0) + Layer-2 6-frame contact sheet Vision QA (~\$0.0012) with 1× auto-patch.
- `runner/run_local.py` — Unified CLI (`analyze`, `make`) saving exact `usage_and_cost` into `result.json`.
- `remotion/` — 9:16 LEGO engine (`HookScene`, `MediaScene`, `FramedShowcaseScene`, `StatSplitScene`, `CtaOutroScene`), 4 skins with dynamic `bgIsLight` contrast, center-stage `CalloutBadge` (auto-renders 3D keyboard keycaps like `CTRL + SHIFT + T`), and `render_all.mjs` with persistent `.bundle_cache/` (`0.03s` cache hit).

## Current Setup & Verified Results
- Verified live on `browser_tricks_v2.mp4` (`20.43s`, `1080×1920`, `48 kHz` stereo, **10,185 exact tokens**, **\$0.0116 est. paid cost**, **69.1s** end-to-end with cached bundle vs. `181.1s` before, 5/5 core unit tests pass).
- Works out of the box with zero Pexels/stock keys via Openverse + Wikimedia; optional `PIXABAY_API_KEY` / `COVERR_API_KEY` unlock HD stock video loops.

## Next Steps
- **Phase 2:** Add `.github/workflows/analyze.yml` and `generate.yml` (`ubuntu-latest`), verify headless Linux Remotion render + `yt-dlp` download + Cloudflare R2 upload.
- **Phase 3:** Build Cloudflare Worker + D1 + R2 + Telegram Bot (`/learn` URL or MP4 forward, `/templates`, `/make`, Approve/Regenerate/Tweak buttons).
- **Phase 4–5:** Expand modular visual primitives (e.g., 3D voxel/terminal scenes, FFmpeg fast-lane) + auto-publish & performance metrics loop.
