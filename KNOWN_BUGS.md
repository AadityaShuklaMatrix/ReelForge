# ReelForge Known Bugs & Prioritized Roadmap (`KNOWN_BUGS.md`)

**Last audited:** 2026-12-27 via full codebase inspection and two live GitHub Actions `Generate Reel` runs on `"How headless Chrome browser works"`:
- Run #1 (`52166678377`): succeeded through planning, parallel TTS/transcription/screenshots, pre-flight, stills, and Vision QA (`9/10`), then crashed at `renderMedia` due to `--concurrency 6` on a 4-core runner.
- Run #2 (`52167438282`, after PR #1): completed end-to-end in `1m 49s` (`63.1s` pipeline), producing `headless_chrome_test.mp4` (`1080×1920`, `27.07s`, `5.1 MB`, stereo `48 kHz` AAC, Tech QA passed, Vision QA `9/10`, ~`$0.015` Gemini cost).

> **Note for agents:** Read `CONTEXT.md` and this file before changing rendering, QA, planning, media, or workflow code. Fix bugs in batch order (**Critical → High → Medium → Low**) and add deterministic unit tests in `tests/test_core.py` for each fix.

---

## Recently Resolved

- **Remotion 4-core `--concurrency` crash (PR #1, merged as `f222606`):** `remotion/render_all.mjs`, `runner/run_local.py` (`default_concurrency()`), and `.github/workflows/generate.yml` (`--concurrency "$(nproc)"`) now clamp Remotion worker concurrency to `[1, cpu_count]`. Covered by `test_default_concurrency_clamped()` in `tests/test_core.py`.
- **Missing hybrid local-render artifacts in GitHub Actions (PR #1, merged as `f222606`):** `.github/workflows/generate.yml` now uploads `work/*/render_props.json`, `work/*/audio/*.wav`, `work/cache/audio/*`, and `remotion/public/media/**` alongside the MP4, `stills_grid.jpg`, `result.json`, and `storyboard.json`.

---

## Critical — Fix First (Batch 1)

These bugs either fail valid runs outright or let clearly broken/misleading visuals ship in finished videos.

### 1. `--draft` mode always fails final Tech QA
- **Where:** `runner/preflight.py` (`check_final_mp4`), `runner/run_local.py` (`run_make`), `.github/workflows/generate.yml` (default `mode: draft`).
- **Problem:** `remotion/render_all.mjs --draft` renders at half resolution (`540×960`), but `check_final_mp4` strictly requires `1080×1920` and exits with code `1`. Because `generate.yml` defaults to `draft`, cloud runs fail out of the box unless switched to `full` or `stills-only`.
- **Planned fix:** Pass `draft: bool = False` into `check_final_mp4` so draft runs validate `540×960` and full runs validate `1080×1920`.
- **Verify:** Unit test `check_final_mp4` dimensions + run `--draft` end-to-end and confirm exit code `0`.

### 2. Parallel Audio + Media duration race aborts pre-flight
- **Where:** `runner/run_local.py` (`run_make`), `runner/media.py` (`prebake_video_clip`), `runner/preflight.py` (`check_pre_render`).
- **Problem:** To save time, media prep trims/bakes video clips using estimated durations (`est_scene_durs`) before TTS finishes. If the voice speaks slower than estimated, a staged video clip is shorter than its actual spoken scene and `check_pre_render` aborts (`Staged video ... shorter than scene`).
- **Planned fix:** Keep Audio + Media running in parallel, then right after both finish check every staged video clip against its real scene duration from `timeline["scenes"]` and re-bake/loop *only* clips that came up short.
- **Verify:** Unit test the short-clip detection/re-bake check with a scene longer than its clip.

### 3. Broken `404`, login, or CAPTCHA web screenshots pass validation
- **Where:** `remotion/capture_url.mjs`, `runner/proof.py` (`_is_non_blank_image`, `capture_web_screenshot`).
- **Observed live:** Run #1 Frame 4 (`proof`, `chromedevtools.github.io`) captured a GitHub Pages **404 error page**, passed `_is_non_blank_image`, and passed Vision QA (`9/10`).
- **Problem:** `capture_url.mjs` ignores main-document HTTP status codes and page title/body text; `_is_non_blank_image` only checks pixel standard deviation (`avg_std > 4.0`). Cookie banners are not dismissed either.
- **Planned fix:** Track main-document HTTP status via CDP `Network.responseReceived` and inspect `document.title` / visible text before screenshotting; reject `4xx`/`5xx`, `404`/`Not Found`, login walls, and Cloudflare/bot challenges; hide common cookie banners; fall back cleanly to another visual on rejection.
- **Verify:** Test against a real 404 URL (must return `None`/reject) and a normal page (must succeed).

### 4. Mismatched brand logos, inverted charts, and invented benchmark stats
- **Where:** `remotion/src/scenes/StatSplitScene.tsx` (`chart_mode`), `runner/plan.py` (`PLAN_SYSTEM_PROMPT`, `enforce_budget_and_consistency`).
- **Observed live:** Run #2 Frame 5 leaked a **Stripe `"S"` icon** (`chart_brand: "stripe"`) onto a `"RAM Consumption"` chart, drew an **upward-rising blue curve** for **`"-70%"`**, and invented an unsourced `"3X faster execution speed"` claim. Run #1 also set unrelated `brand_icon` values (`"github"`, `"x"`) in `storyboard.json`.
- **Problem:** `StatSplitScene.tsx` always renders a rising SaaS revenue curve in `chart_mode` (defaulting start value to `"$523"`), and the planner prompt does not strictly prohibit invented benchmarks or unrelated `brand_icon`/`chart_brand` values.
- **Planned fix:**
  1. Strip any `brand_icon` or `chart_brand` in `enforce_budget_and_consistency` unless the brand appears in the topic or scene narration.
  2. Route negative/reduction values (e.g. `"-70%"`) away from rising revenue charts (render a clean stat/bar or downward trend instead).
  3. Tighten `PLAN_SYSTEM_PROMPT` to forbid inventing unverified performance benchmarks (`"10X"`, `"3X"`, `"-70%"`) when the topic does not supply them.
- **Verify:** Unit tests in `tests/test_core.py` for brand stripping and negative-stat chart routing + re-render Frame 5 locally with `remotion/render_all.mjs`.

### 5. Pre-flight caption check contradicts `CaptionStyle` schema
- **Where:** `runner/preflight.py` (`check_pre_render`), `runner/models.py` (`CaptionStyle`), `runner/audio.py` (`build_caption_chunks`).
- **Problem:** `CaptionStyle.max_words_per_chunk` allows `1..4` words, and `build_caption_chunks` emits single standalone words longer than 24 characters, yet `check_pre_render` rejects any chunk over `3` words or `24` characters.
- **Planned fix:** Validate word count against `render_payload["captionStyle"]["max_words_per_chunk"]` (clamped/defaulted cleanly), and allow single-word chunks longer than 24 characters.
- **Verify:** Unit tests covering a 4-word chunk when `max_words_per_chunk=4` and a single 28-character technical word.

---

## High Priority — Visual Polish, QA Accuracy & Cloud Safety (Batch 2)

### 6. Vision QA prompt and auto-patch drift
- **Where:** `runner/qa.py` (`QA_SYSTEM_PROMPT`, `QAPatch`), `runner/run_local.py` (`run_make`).
- **Problem:**
  - `QA_SYSTEM_PROMPT` describes a `3×2` (6-frame) grid even though `remotion/render_all.mjs` generates a `3×3` (9-frame) grid when there are 7+ scenes.
  - Missed both the GitHub Pages `404` screenshot (Run #1) and the Stripe logo on `"RAM Consumption"` (Run #2), scoring both `9/10`.
  - `QAPatch.caption_style` omits `"integrated_serif"` and `"none"`, so auto-patching a `pure_black_cinema` documentary can overwrite its captions with pill boxes.
  - Headline auto-shortening (`sc["headline"][:29].rstrip() + "…"`) can slice right through `*highlighted*` markers, leaving raw asterisks on screen.
  - In `--stills-only` mode, patched props are written without re-rendering `stills_grid.jpg`.
- **Planned fix:** Pass the actual grid dimensions (`stillCount`, `tileLayout`) to Vision QA; explicitly check for `404`/error screenshots and wrong brand logos; add `"integrated_serif"` and `"none"` to `QAPatch` while guarding `pure_black_cinema`; shorten headlines without breaking `*...*` highlight pairs; re-render stills after patching in `--stills-only`.

### 7. Right-edge `120px` safe-zone violations
- **Where:** `remotion/src/components/CalloutBadge.tsx`, `remotion/src/components/CaptionsOverlay.tsx`, `remotion/src/scenes/EditorialCards.tsx`, `remotion/src/scenes/DocumentaryScenes.tsx`, `remotion/src/scenes/HookScene.tsx`, `remotion/src/scenes/MediaScene.tsx`, `remotion/src/scenes/CtaOutroScene.tsx`, `remotion/src/scenes/FramedShowcaseScene.tsx`.
- **Problem:** `AGENTS.md` mandates `top: 200px`, `bottom: 280px`, `right: 120px` safe zones for Reels/Shorts UI buttons, but overlays currently use `56px–112px` on the right edge.
- **Planned fix:** Centralize a single `SAFE_ZONE` layout constant in Remotion and apply it across all scenes, captions, and callout badges.

### 8. Explicit `--tts-provider edge` still requires `GEMINI_API_KEY`
- **Where:** `runner/audio.py` (`build_audio_and_timings`).
- **Problem:** Even when `--tts-provider edge` is passed explicitly, the function still calls `get_api_key()` and `gemini-transcribe-1` instead of using the free `WordBoundary` timestamps Edge TTS already returned.
- **Planned fix:** When `tts_provider == "edge"` (or `GEMINI_API_KEY` is absent after Edge synthesis succeeds), use `edge_words` directly with zero Gemini calls.

### 9. Sparse `motion_graphic` cards & repetitive web screenshot pages
- **Where:** `remotion/src/scenes/MediaScene.tsx`, `runner/plan.py`, `runner/media.py`.
- **Observed live:** In Run #2, Frame 3 (`point`: `"Rendering in memory buffers"`) rendered as a single small box on an otherwise empty dark background, and Frames 2 & 4 (`setup`, `proof`) both showed Puppeteer documentation pages with the same logo.
- **Planned fix:** Give text-only `MediaScene` cards richer visual hierarchy (subtle icon/visual frame, subtext, kicker structure), and deduplicate screenshot domains/pages across scenes inside planning/media prep.

### 10. GitHub Actions wipes `work/cache/` on every run (spend cap resets to `$0`)
- **Where:** `.github/workflows/generate.yml`, `.github/workflows/analyze.yml`, `runner/rate_limit.py`.
- **Problem:** `rate_limit.py` stores cooldowns and daily USD spend in `work/cache/rate_limits.json`, which vanishes on every ephemeral runner. Media/TTS caches are also discarded between cloud runs.
- **Planned fix:** Add `actions/cache@v4` for `work/cache` (keyed by date/run with restore-keys) in `generate.yml` and `analyze.yml` so daily spend caps, rate-limit cooldowns, and downloaded media persist across cloud runs.

---

## Medium Priority — Style Fidelity, Cost & Reliability (Batch 3)

### 11. Stale JSON schemas, missing `visual_grammar` in 4/5 templates, and half-wired Remotion grammar
- **Where:** `schemas/template.schema.json`, `schemas/storyboard.schema.json`, `templates/*.json`, `remotion/src/scenes/CtaOutroScene.tsx`, `remotion/src/scenes/EditorialCards.tsx`, `remotion/src/components/CaptionsOverlay.tsx`, `remotion/src/skins.ts`.
- **Problem:** Exported JSON schemas are outdated and missing `visual_grammar` and documentary scenes; only `cinema_tech_expose_v2.json` defines `visual_grammar` (the other 4 silently default to `dark_glass` + `karaoke_pill`); `CtaOutroScene.tsx` forgets to pass `canvasMode`/`visualGrammar` to `MotionBackdrop`; and `typography_pairing` / `photo_treatment` are largely unused outside `pure_black_cinema`.
- **Planned fix:** Re-run `python3 -m runner.models` to regenerate `schemas/*.json`, explicitly set `visual_grammar` on all 5 templates, and wire `visualGrammar` + `canvasMode` consistently through every scene and `skins.ts`.

### 12. High planner input tokens & unused fallback model on Gemini `429`
- **Where:** `runner/gemini_client.py` (`generate_structured`, `call_interactions_rest`).
- **Observed live:** In Run #2, `plan` alone consumed `12,651` input tokens (~52% of total run cost) because `generate_structured` pastes the full indented JSON Schema into every system prompt. Separately, `call_interactions_rest` only falls back to `gemini-4-hydrogen` on `503`/timeouts—never on `429` rate limits.
- **Planned fix:** Minify/compact the schema (or switch to native structured output where supported), and add a single fallback switch to `FALLBACK_LLM_MODEL` on `RPM`/`RPD` `429` (never bypassing `CREDIT_OR_BILLING` or `DAILY_SPEND_CAP`).

### 13. Portrait aspect-ratio checks & `SequenceMatcher` scene-cut drift
- **Where:** `runner/proof.py` (`fetch_entity_photo`), `runner/audio.py` (`align_words_to_scenes`).
- **Problem:** `fetch_entity_photo` picks the first Wikipedia/Wikimedia image with no face/aspect-ratio preference and silently falls back to unrelated stock media on misses. `align_words_to_scenes` can slip a cut by 1–2 words when TTS reads numbers/acronyms differently than written.
- **Planned fix:** Prefer portrait-oriented images with clear fallback logging in `fetch_entity_photo`, and normalize numbers/abbreviations better before `SequenceMatcher` alignment.

### 14. `music_mood` is unused without a music library
- **Where:** `runner/audio.py` (`mix_final_video`), `templates/*.json`.
- **Problem:** Templates declare `music_mood` (`tech`, `dramatic`, `chill`) and FFmpeg already supports sidechain ducking, but no background music loads unless `--music` is passed manually.
- **Planned fix:** Add a mood-tagged music track resolver (local folder or Cloudflare R2 in Phase 2) so `music_mood` auto-attaches a ducked bed track.

---

## Low Priority — Cleanup & Reproducibility (Batch 3)

### 15. Legacy paths, unpinned npm lockfile, unused font, and thin tests
- **Where:** `runner/proof.py`, `remotion/render_all.mjs`, `remotion/capture_url.mjs`, `remotion/package.json`, `remotion/public/fonts/Bangers-Regular.ttf`, `tests/test_core.py`.
- **Problem:** Hardcoded sibling `../smartfetch/` fallback paths remain in `proof.py`, `render_all.mjs`, and `capture_url.mjs`; `remotion/package-lock.json` is not committed despite floating `^4.0.0` dependencies; `Bangers-Regular.ttf` is unused; and `tests/test_core.py` (10 tests) does not yet cover pre-flight, word alignment, or screenshot validation.
- **Planned fix:** Remove `../smartfetch/` fallbacks, commit `remotion/package-lock.json` (and key CI cache on it), delete unused font assets if unreferenced, and expand `tests/test_core.py` alongside each fix above.

---

## Note on Remote / Hybrid Iteration (When Local `GEMINI_API_KEY` Is Absent)

1. Run `gh workflow run generate.yml --ref <branch> ...` so GitHub Actions executes Gemini steps using repository secrets.
2. Download the `reelforge-output-*` artifact (`gh run download <run_id>`), which since PR #1 includes `render_props.json`, `audio/*.wav`, `work/cache/audio/*`, and `remotion/public/media/**`.
3. Iterate on Remotion visuals, safe zones, charts, and FFmpeg mixing locally in seconds (`node remotion/render_all.mjs --props=... --out-dir=...`) with zero extra Gemini calls or pushes.
