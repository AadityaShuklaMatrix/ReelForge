# Project Memory (`CONTEXT.md`)

## What ReelForge Does
Low-cost, low-token automated Instagram Reels & YouTube Shorts factory: watches a reference Reel once with an **Observe-First Analyzer**, extracts a reusable 4-axis **Visual Grammar + TemplateJSON**, plans a topic-specific `StoryboardJSON`, fetches real portraits & proof in parallel, and renders deterministic 9:16 `1080×1920` MP4s with Remotion + FFmpeg.

## Key Files (Phase 1 + Remote/Cloud CI Ready)
- `runner/models.py` + `schemas/` — Pydantic v2 contracts: 4-axis `VisualGrammar`, `TemplateJSON`, `StoryboardJSON`, and 16 LEGO/documentary scene primitives.
- `runner/proof.py` + `remotion/capture_url.mjs` — Smart Proof & Real Entity Photo Fetcher (\$0, cached): Wikipedia/Wikimedia real portraits (`fetch_entity_photo`), headless Chromium live web screenshots, Algolia Hacker News rows, `yt-dlp` YouTube thumbnails, brand logos & avatars.
- `runner/analyze.py` — Observe-First `420p@4fps` Analyzer: logs `shot_log` before compiling `VisualGrammar` + `TemplateJSON` + `missing_capabilities`.
- `runner/plan.py` — Template-locked `StoryboardJSON` planner (respects `VisualGrammar`, routes real people to `entity_photo`).
- `runner/media.py` — 8-worker parallel media prep (`entity_photo`, `portrait_trio`, Smart Proof, `user_clip` slicing, 4-tier Pexels-free stock waterfall).
- `runner/audio.py` + `runner/edge_tts_ws.py` — Cached `gemini-3.8-flash-lite-tts` + verified synchronous \$0 Edge Neural backup (`5/5` voices) + `gemini-transcribe-1` + word-locked triggers + procedural SFX + FFmpeg `-14 LUFS` mixer.
- `runner/rate_limit.py` — Fail-fast quota, RPM/RPD, stock-window, and daily spend guard (exit `42`).
- `runner/run_local.py` — Unified CLI (`analyze`, `make`, `remake`, `limits`) with parallel Audio + Media, `--stills-only`, `--draft`, `--reuse-storyboard`, `--reuse-template`.
- `remotion/` — Dual-world Remotion engine (Editorial Card + Cinema Documentary scenes, OFL `Anton` + `EBGaramond-Italic` fonts, cached Webpack bundle).
- `.github/workflows/` — Cloud workflows (`ci.yml`, `analyze.yml`, `generate.yml`) for remote testing & rendering on `ubuntu-latest`.

## Verified Live Results
- **Editorial Case-Study:** `cursor_dir_v2.mp4` (`43.37s`, Vision QA `9/10`).
- **Cinema Documentary:** `ig_DhZJfjgTyS6_v2.mp4` (`56.0s`, `1080×1920`, `27.5 fps` render in `61s`, real portraits + ticker + lit article + mystery reveal, Vision QA `9/10`).
- **Core unit tests + Remotion TypeScript check passing.**

## Next Steps
- Push to GitHub remote so the repo can be developed & tested remotely from Antigravity mobile and GitHub Actions.
- Add `runner/storage.py` (Cloudflare R2 upload) so GitHub Actions publishes public/signed MP4 URLs.
- Build Cloudflare Worker + D1 + R2 + Telegram Bot (`/learn`, `/templates`, `/make`, Approve/Regenerate/Tweak buttons).
- Add mood-tagged music library in R2 + auto-publish (YouTube Shorts & Instagram Reels) + D1 performance loop.
