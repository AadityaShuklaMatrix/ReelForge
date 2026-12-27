# ReelForge (Phase 1 — Local Core Engine)

Low-cost, low-token automated Instagram Reels & YouTube Shorts factory built on **Analyze Once → Store as JSON → Render Deterministically with Remotion + FFmpeg**.

## Current Milestone (Phase 1)
- `runner/models.py` + `schemas/` — Strict `TemplateJSON` & `StoryboardJSON` contracts.
- `runner/analyze.py` — Extracts a reusable `TemplateJSON` from any reference Reel MP4 using Gemini (`gemini-helium`).
- `runner/plan.py` — Generates a topic-specific `StoryboardJSON` using our unified LEGO scene library (smart AI-image cap enforced).
- `runner/media.py` — Fetches free stock B-roll (Pexels), generates capped AI hero images (`gemini-3.1-flash-lite-image`), or stages your own user clips, pre-baked for fast Remotion rendering.
- `runner/audio.py` — Parallel cached Gemini TTS (`gemini-3.8-flash-lite-tts`) + word timings (`gemini-transcribe-1`) + procedural SFX + FFmpeg loudness/ducking mix.
- `remotion/` — Unified 9:16 LEGO Scene Engine (`HookScene`, `MediaScene`, `FramedShowcaseScene`, `StatSplitScene`, `CtaOutroScene`) + 4 Theme Skins + 4 Caption Styles + single-bundle 6-still QA & fast MP4 renderer.
- `runner/preflight.py` & `runner/qa.py` — Layer-1 deterministic technical checks (\$0) + Layer-2 6-frame contact sheet Vision QA (~\$0.002).

## Quick Commands (Local)
```powershell
# 1. Analyze a reference Reel once -> saves templates/<id>.json
python -m runner.analyze --video ../../references/ref_bISqBFg7das.mp4 --notes "punchy hook, fast cuts"

# 2. Generate a complete Reel on any topic
python -m runner.run_local make --template templates/<id>.json --topic "Why Nvidia beat Intel"
```
