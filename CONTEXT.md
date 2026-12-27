# Project Memory (`projects/reelforge/CONTEXT.md`)

## What ReelForge Does
Low-cost, low-token automated Instagram Reels & YouTube Shorts factory: extracts a reusable `TemplateJSON` once from any reference Reel, plans a topic-specific `StoryboardJSON`, and renders deterministic 9:16 `1080×1920` MP4s with Remotion LEGO scene primitives + FFmpeg.

## Key Files (Phase 1 — Verified Working)
- `runner/models.py` + `schemas/` — Pydantic v2 & JSON Schema contracts (`TemplateJSON`, `StoryboardJSON`).
- `runner/gemini_client.py` — Interactions API (`v1beta`) helper (`gemini-3.5-flash-lite` default with `gemini-4-hydrogen` fallback, fast-fail on `limit: 0`, smart 429 backoff).
- `runner/analyze.py` — Shrinks reference MP4 to lightweight 480p proxy (~2 MB), extracts compact `TemplateJSON` (~800 tokens), deletes Gemini uploaded file.
- `runner/plan.py` — Generates `StoryboardJSON` from `TemplateJSON` + topic + optional user clips; deterministically enforces smart AI-image cap.
- `runner/media.py` — Parallel media prep for `user_clip`, `stock_video` (Pexels), `ai_image` (with graceful Free-Tier fallback), and `motion_graphic`, plus pre-baked `270×480` blurred backdrops & short-GOP (`-g 15`) clips.
- `runner/audio.py` — Single-call cached `gemini-3.8-flash-lite-tts` + `gemini-transcribe-1` word timings + `SequenceMatcher` scene alignment + procedural 48 kHz stereo SFX + FFmpeg `-14 LUFS` sidechain music ducking mixer.
- `runner/preflight.py` & `runner/qa.py` — Layer-1 technical linter (\$0) + Layer-2 6-frame contact sheet Vision QA (~\$0.002) with 1× auto-patch.
- `runner/run_local.py` — Unified CLI (`analyze` and `make`) ready for GitHub Actions in Phase 2.
- `remotion/` — Unified 9:16 LEGO engine (`HookScene`, `MediaScene`, `FramedShowcaseScene`, `StatSplitScene`, `CtaOutroScene`), 4 Theme Skins (`editorial`, `bold_viral`, `comic_arcade`, `sleek_promo`), 4 caption styles, kinetic transitions, and `render_all.mjs` (auto-discovers offline Chromium, `--gl=angle` on Windows / `swangle` on Linux).

## Current Setup & Verified Results
- Default LLM switched to `gemini-3.5-flash-lite` (2.6s response, lowest token cost).
- Single-call TTS + Transcribe avoids Free-Tier 3 RPM rate limits and gives natural continuous vocal pacing.
- Note: `gemini-3.1-flash-lite-image` returns `limit: 0` on Free Tier; `media.py` falls back cleanly until paid credits are enabled in AI Studio.
- Verified live on 2 full renders: `why_nvidia_crushed_intel_515e30.mp4` (`22.63s`, Editorial) and `3_hidden_browser_tricks__9510cc.mp4` (`22.8s`, Comic-Arcade + user clip + ducked music, `10/10` Vision QA).

## Next Steps
- **Phase 2:** Add `.github/workflows/analyze.yml` and `generate.yml` (`ubuntu-latest`), verify headless Linux Remotion render + `yt-dlp` download + Cloudflare R2 upload.
- **Phase 3:** Build Cloudflare Worker + D1 + R2 + Telegram Bot (`/learn` URL or MP4 forward, `/templates`, `/make`, Approve/Regenerate/Tweak buttons).
- **Phase 4–5:** Expand specialized LEGO primitives + add YouTube Shorts / Instagram Reels auto-publish & performance metrics loop.
