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
- `runner/run_local.py` — Unified CLI (`analyze`, `make`, `remake`, `limits`) with CPU-clamped `default_concurrency()`, parallel Audio + Media, `--stills-only`, `--draft`, `--reuse-storyboard`, `--reuse-template`.
- `remotion/` — Dual-world Remotion engine (Editorial Card + Cinema Documentary scenes, OFL `Anton` + `EBGaramond-Italic` fonts, cached Webpack bundle, CPU-clamped concurrency).
- `.github/workflows/` — Cloud workflows (`ci.yml`, `analyze.yml`, `generate.yml`) for remote testing & rendering on `ubuntu-latest`; `generate.yml` uploads hybrid local-render artifacts (`render_props.json`, audio WAVs, audio cache, staged media).
- `KNOWN_BUGS.md` — Prioritized bug tracker (15 issues: Critical #1–#5 → High #6–#10 → Medium #11–#14 → Low #15) with exact files, live findings, and planned fixes.

## Verified Live Results
- **Editorial Case-Study:** `cursor_dir_v2.mp4` (`43.37s`, Vision QA `9/10`).
- **Cinema Documentary:** `ig_DhZJfjgTyS6_v2.mp4` (`56.0s`, `1080×1920`, `27.5 fps` render in `61s`, Vision QA `9/10`).
- **GitHub Actions End-to-End (PR #1):** `headless_chrome_test.mp4` (`27.07s`, `1080×1920`, `5.1 MB`, `1m 49s` cold run / `63.1s` pipeline, `~$0.015`, Tech QA passed, Vision QA `9/10`; run `52167438282`).
- **10/10 core unit tests + Remotion TypeScript check passing.**

## Next Steps
- Fix `KNOWN_BUGS.md` **Batch 1 (Critical #1–#5)**: `--draft` QA resolution check, Audio/Media duration safety, 404/bot screenshot guard, Stripe/chart/stat hallucinations, and caption pre-flight limits.
- Fix **Batch 2 (High #6–#10)**: Vision QA grid/patch drift, `120px` right safe zones, zero-Gemini `--tts-provider edge`, richer `MediaScene` cards, and `work/cache/` persistence in GitHub Actions.
- Fix **Batch 3 (Medium/Low #11–#15)**: regenerate stale schemas + template `visual_grammar` + Remotion wiring, planner token reduction, alignment/portrait checks, and cleanup.
- Phase 2: add `runner/storage.py` (Cloudflare R2 upload), Cloudflare Worker + D1 + R2 + Telegram Bot, mood-tagged music library, and auto-publish loop.
