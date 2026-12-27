# Project Memory (`projects/reelforge/CONTEXT.md`)

## What ReelForge Does
Low-cost, low-token automated Instagram Reels & YouTube Shorts factory: watches a reference Reel once with an **Observe-First Analyzer**, extracts a reusable 4-axis **Visual Grammar + TemplateJSON**, plans a topic-specific `StoryboardJSON`, fetches real portraits & proof in parallel, and renders deterministic 9:16 `1080×1920` MP4s with Remotion + FFmpeg.

## Key Files (Phase 1 + Visual Grammar & Documentary Engine — Verified Working)
- `runner/models.py` + `schemas/` — Pydantic v2 contracts: 4-axis `VisualGrammar` (`surface_style`, `typography_pairing`, `photo_treatment`, `caption_mode`), `TemplateJSON`, `StoryboardJSON`, and 16 LEGO/documentary scene primitives.
- `runner/proof.py` + `remotion/capture_url.mjs` — **Smart Proof & Real Entity Photo Fetcher (\$0, keyless, cached)**: Wikipedia/Wikimedia real portraits & group photos (`fetch_entity_photo`), headless Chromium CDP live web screenshots, Algolia Hacker News rows, `yt-dlp` YouTube thumbnails, Simple Icons / favicons, and founder avatars.
- `runner/analyze.py` — **Observe-First 420p@4fps Analyzer**: logs real shots (`shot_log`) before compiling `VisualGrammar` + `TemplateJSON` + `missing_capabilities` gap detector.
- `runner/plan.py` — Template-locked `StoryboardJSON` planner (respects `VisualGrammar` strictly, auto-routes real people to `entity_photo`).
- `runner/media.py` — 8-worker parallel media prep (`entity_photo`, `portrait_trio`, Smart Proof, `user_clip` slicing, 4-tier Pexels-free stock waterfall with 24h cache).
- `runner/audio.py` + `runner/edge_tts_ws.py` — Cached `gemini-3.8-flash-lite-tts` + verified synchronous \$0 Microsoft Edge Neural backup (`5/5` voices verified live) + `gemini-transcribe-1` + word-locked triggers + procedural SFX + FFmpeg `-14 LUFS` mixer.
- `runner/rate_limit.py` — Fail-fast quota, RPM/RPD, stock-window, and daily spend guard (exit `42`, never hangs).
- `runner/run_local.py` — Unified CLI (`analyze`, `make`, `remake`, `limits`) with **parallel Audio + Media execution**, `--stills-only` (~6–28s preview), `--draft` (~20s playable MP4), `--reuse-storyboard`, and `--reuse-template`.
- `remotion/` — Dual-world Remotion engine (Editorial Card Engine + **Cinema Documentary Engine**: `PortraitFlankScene`, `EditorialSplitScene`, `NewsHighlightScene`, `PortraitTrioScene`, ticker/bar `StatSplitScene`, `integrated_serif` / `none` captions, OFL `Anton` condensed + `EBGaramond-Italic` fonts, cached Webpack bundling).

## Verified Live Results
- **Editorial Case-Study style:** `work/cursor_dir_v2/exports/cursor_dir_v2.mp4` (`43.37s`, Vision QA `9/10`).
- **Cinema Documentary style:** `work/ig_DhZJfjgTyS6_v2/exports/ig_DhZJfjgTyS6_v2.mp4` (`56.0s`, `1080×1920`, `27.5 fps` render in `61s`, real Tim Cook / Peter Thiel / Sam Altman photos, ticker tape, lit Gawker article, `$140M` bar, 3-panel mystery reveal, Layer-1 PASSED, Vision QA `9/10`).
- **9/9 core unit tests passing** (`python tests/test_core.py`).

## Next Steps
- **Phase 2:** Add `.github/workflows/analyze.yml` & `generate.yml` (`ubuntu-latest`) + `runner/storage.py` (Cloudflare R2 upload) + standalone `requirements.txt`.
- **Phase 3:** Build Cloudflare Worker + D1 + R2 + Telegram Bot (`/learn`, `/templates`, `/make`, Approve/Regenerate/Tweak buttons).
- **Phase 4–5:** Mood-tagged music library in R2 + auto-publish (YouTube Shorts + Instagram Reels) & D1 performance loop.
