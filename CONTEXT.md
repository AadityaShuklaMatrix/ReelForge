# Project Memory (`projects/reelforge/CONTEXT.md`)

## What ReelForge Does
Low-cost, low-token automated Instagram Reels & YouTube Shorts factory: extracts a reusable `TemplateJSON` once from any reference Reel, plans a topic-specific `StoryboardJSON`, pulls real proof & media in parallel, and renders deterministic 9:16 `1080×1920` MP4s with Remotion LEGO scene primitives + FFmpeg.

## Key Files (Phase 1 + Editorial Proof Engine — Verified Working)
- `runner/models.py` + `schemas/` — Pydantic v2 & JSON Schema contracts (`TemplateJSON`, `StoryboardJSON`, `canvas_mode`, 12 LEGO scene primitives).
- `runner/proof.py` + `remotion/capture_url.mjs` — **Smart Proof & Logo Fetcher (\$0, cached)**: zero-dependency headless Chromium CDP live website screenshots, keyless Algolia Hacker News API (`hn.algolia.com`), `yt-dlp` YouTube coverage thumbnails, Simple Icons / domain favicons, and founder avatars.
- `runner/rate_limit.py` — Fail-fast rate-limit, quota & spend guard (`work/cache/rate_limits.json`): parses Gemini `QuotaFailure`/`RetryInfo`/`Retry-After` (midnight PT for RPD, exact retryDelay for RPM/TPM, billing/zero-quota stops immediately with exit code `42`), tracks Pixabay (`100/60s` + `X-RateLimit-*` + 24h search cache) & Coverr (`50/hr` + 24h cache), and enforces optional daily USD cap (`REELFORGE_DAILY_USD_CAP`).
- `runner/download.py` — `yt-dlp` Reel/Short downloader (`--merge-output-format mp4`, optional `IG_COOKIES_FILE`).
- `runner/gemini_client.py` — Interactions API (`v1beta`) helper (`gemini-3.5-flash-lite`, `summarize_usage()` exact token & paid USD cost logger, fail-fast on rate/credit limits).
- `runner/analyze.py` — Extracts compact reusable `TemplateJSON` (plus local `analyze_meta` detected topic for blind `remake`).
- `runner/plan.py` — Generates fast-paced 8–12 beat `StoryboardJSON` with `*inline highlighted*` titles, real proof routing, and deterministic caps/fallbacks.
- `runner/media.py` — Parallel media prep: Smart Proof + `user_clip` non-overlapping slicing + 4-tier Pexels-free stock waterfall (Pixabay Video → Coverr Video → Openverse → Wikimedia) with 24h search caching & rate-limit awareness.
- `runner/audio.py` — Single-call cached `gemini-3.8-flash-lite-tts` (with automatic `\$0` `edge-tts` neural backup + `WordBoundary` fallback when Gemini TTS hits RPM/RPD) + `gemini-transcribe-1` + word-locked `calloutTriggerFrame` & progressive `itemTriggerFrames` + procedural SFX + FFmpeg `-14 LUFS` mixer.
- `runner/preflight.py` & `runner/qa.py` — Layer-1 technical linter (\$0) + tightened Layer-2 Vision QA on 6-frame contact sheet.
- `runner/run_local.py` — Unified CLI (`analyze`, `make`, `remake`, `limits`, `--reuse-storyboard`, `--cached-audio`).
- `remotion/` — Editorial Card Engine (`HookScene`, `MediaScene`, `FramedShowcaseScene`, `StatSplitScene` with animated Stripe chart & stacked blocks, `ChecklistScene`, `SocialPostScene`, `HackerNewsScene`, `YouTubeProofScene`, `StepperScene`, `ContrastPivotScene`, `SearchCtaScene`, `CtaOutroScene`), `BrandIcons`, `RichHeadline`, bundled Inter/EB Garamond/JetBrains Mono fonts, and cached Webpack bundling (`remotion/.bundle_cache/`).

## Current Setup & Verified Results
- Verified live on `work/cursor_dir_v2/exports/cursor_dir_v2.mp4` (`43.37s`, `1080×1920`, `48 kHz` stereo, 12 scenes with live `cursor.directory` screenshots, real HN rows, real YouTube thumbnails, real `@pontusab` avatar, real X/Y/Stripe/YouTube logos, jet-black pivot, typing search CTA, Layer-1 PASSED, Vision QA `9/10`, 6/6 core unit tests pass).
- `.env` holds `PIXABAY_API_KEY` and `COVERR_API_KEY` (gitignored); `GEMINI_API_KEY` inherited from workspace `.env`.

## Next Steps
- **Phase 2:** Add `.github/workflows/analyze.yml` and `generate.yml` (`ubuntu-latest`), verify headless Linux Remotion render + `yt-dlp` download + Cloudflare R2 upload.
- **Phase 3:** Build Cloudflare Worker + D1 + R2 + Telegram Bot (`/learn` URL or MP4 forward, `/templates`, `/make`, Approve/Regenerate/Tweak buttons).
- **Phase 4–5:** Expand mood-tagged music library + auto-publish (YouTube Shorts + Instagram Reels) & D1 performance loop.
