# ReelForge Agent Rules (`AGENTS.md`)

Read `CONTEXT.md` and `KNOWN_BUGS.md` first at the start of every session to understand the current architecture, verified results, open bugs, and next milestone. Keep `CONTEXT.md` short (<60 lines) and updated after every finished milestone.

## 1. Communication & Engineering Principles
- **Plain English first:** Explain plans, changes, why a plan is good, and tradeoffs in everyday language (put technical names in parentheses only where helpful).
- **Simplicity first:** Prove one core piece alone first before combining subsystems. Cut instead of stacking workarounds.
- **Git safety:** Commit after every small, verified, working milestone. Never commit `.env`, API keys, or heavy rendered `.mp4`/media files.

## 2. Core ReelForge Architecture Guardrails
- **Analyze Once → Store as JSON → Render Deterministically:** Never re-upload reference videos during `make`, and never use LLM tokens to draw video frames.
- **Visual Grammar Fidelity:** Always respect `template.visual_grammar` (`surface_style`, `typography_pairing`, `photo_treatment`, `caption_mode`). Never leak SaaS browser chrome or Starter Story cards into a `pure_black_cinema` documentary template.
- **Real People = Real Photos:** Route named public figures, founders, and historical groups to `media_source='entity_photo'` (free Wikipedia/Wikimedia fetcher in `runner/proof.py`).
- **Valid Gemini Models Only:** Use `gemini-3.5-flash-lite` (fallback `gemini-4-hydrogen`), `gemini-3.8-flash-lite-tts`, `gemini-transcribe-1`, and `gemini-3.1-flash-lite-image`. Never use deprecated `gemini-2.5-*`, `gemini-2.0-*`, or `gemini-1.5-*` models, and never use Pexels (discontinued).
- **Fail-Fast Rate Limits:** Always route network API calls through `runner/rate_limit.py`. Never add blind retry loops on HTTP `429`/`402`, and never silently bypass `CREDIT_OR_BILLING` or `DAILY_SPEND_CAP`. Free Microsoft Edge Neural TTS (`runner/edge_tts_ws.py`) is only an automatic fallback for Gemini TTS rate limits (`RPM`/`RPD`/`ZERO_QUOTA`).
- **No `aiohttp` or `asyncio.run` on Windows:** Keep `runner/edge_tts_ws.py` pure synchronous `websockets.sync.client` so it works identically on Linux CI and Windows Python 3.14+.

## 3. Fast Iteration & Video Quality Rules
- **Iterate fast:** Use `--stills-only` (~6–28s for a 9-frame QA contact sheet) and `--draft --reuse-storyboard` (~20s) before rendering a full `1080×1920` MP4.
- **Respect 9:16 Safe Zones:** Keep core overlays inside `top: 200px`, `bottom: 280px`, `right: 120px`.
- **No live CSS `filter: blur()`** on `<OffthreadVideo>` (pre-bake `270×480` backdrops in FFmpeg) and no CSS `preserve-3d` + `rotateY` on overlapping cards in headless Chromium.
- **Audio Mix Standard:** Always mux voice + SFX (+ optional ducked music) with FFmpeg `-c:v copy`, `48 kHz` stereo AAC, `-14 LUFS` (`loudnorm` followed by explicit `aresample=48000`).
- **Verify Every Change:** Always run `python tests/test_core.py` and `cd remotion && npx tsc --noEmit` (plus a live stills/render check when changing visuals) before committing.
