# ReelForge

Low-cost, low-token automated **Instagram Reels & YouTube Shorts** factory built on **Analyze Once → Store as JSON → Render Deterministically** with Python, Remotion, and FFmpeg.

## How It Works
1. **Observe-First Style Analyzer (`runner/analyze.py`):** Shrinks a reference Reel to `420p @ 4fps` (~1 MB), uploads it to Gemini *once*, logs real shots (`shot_log`), compiles a reusable topic-free `TemplateJSON` with a 4-axis `VisualGrammar` (`templates/<id>.json`), flags any `missing_capabilities`, and immediately deletes the uploaded video.
2. **Template-Locked Storyboard Planner (`runner/plan.py`):** Reads only the compact `TemplateJSON` (~800 tokens) + your new topic to produce a 9–13 scene `StoryboardJSON` mapped onto 16 Remotion primitives (Editorial Card Engine + Cinema Documentary Engine).
3. **Parallel Audio + 8-Worker Media (`runner/audio.py`, `runner/media.py`, `runner/proof.py`):**
   - **Audio:** Single-call cached `gemini-3.8-flash-lite-tts` (with automatic \$0 Microsoft Edge Neural backup via `runner/edge_tts_ws.py`), exact word timings (`gemini-transcribe-1`), word-locked pop/reveal triggers, and procedural 48 kHz stereo SFX.
   - **Media (\$0):** Keyless Wikipedia/Wikimedia real portraits (`entity_photo`), headless Chromium live web screenshots, Algolia Hacker News proof, `yt-dlp` YouTube thumbnails, brand logos, and a Pexels-free 4-tier stock waterfall (Pixabay → Coverr → Openverse → Wikimedia).
4. **3-Layer QA & Deterministic Render (`runner/preflight.py`, `runner/qa.py`, `remotion/render_all.mjs`):**
   - Layer 1: Pure-Python pre-flight linter & `ffprobe` final check (\$0).
   - Layer 2: Gemini Vision QA on a single 9-frame contact sheet (`stills_grid.jpg`, ~\$0.001) with 1× auto-patch.
   - Cached-bundle Remotion `1080×1920` 30fps render + instant FFmpeg `-c:v copy` `-14 LUFS` audio mix.
5. **Fail-Fast Rate-Limit Guard (`runner/rate_limit.py`):** Tracks Gemini, Pixabay (`95/60s`), and Coverr (`48/hr`) limits plus daily USD spend in `work/cache/rate_limits.json`. Stops immediately (exit code `42`) with exact reset times instead of hanging.

## Quick Setup (Linux / macOS / Windows)
```bash
pip install -r requirements.txt
cd remotion && npm install && npx remotion browser ensure && cd ..
cp .env.example .env   # add your GEMINI_API_KEY
python tests/test_core.py
```

## Quick Commands
```bash
# Check API rate-limit cooldowns & daily spend
python -m runner.run_local limits

# 1. Learn a style ONCE from any Reel/Short URL or local MP4
python -m runner.run_local analyze --url "https://www.instagram.com/reel/..." --notes "learn pacing, typography, hook"

# 2. Fast 9-frame layout + Vision QA preview (~6-28s, skips MP4 render)
python -m runner.run_local make --template templates/cinema_tech_expose_v2.json --topic "Your topic" --stills-only

# 3. Ultrafast 0.5x playable draft (~20s)
python -m runner.run_local make --template templates/cinema_tech_expose_v2.json --topic "Your topic" --draft --reuse-storyboard

# 4. Full 1080x1920 production MP4
python -m runner.run_local make --template templates/cinema_tech_expose_v2.json --topic "Your topic" --reuse-storyboard
```

## Remote Workflows (Phone + GitHub Actions)
This repository is ready for **Google Antigravity Remote Agents** (develop & test from your phone via **From GitHub repo…**) and **GitHub Actions** (`.github/workflows/`):
- **CI (`ci.yml`):** Auto-runs Python unit tests and Remotion TypeScript checks on every push.
- **Analyze Reel (`analyze.yml`):** Run from the GitHub app/web to extract a new `TemplateJSON` from any URL.
- **Generate Reel (`generate.yml`):** Run from the GitHub app/web in `stills-only`, `draft`, or `full` mode. Concurrency is automatically clamped to the runner's CPU core count (`--concurrency "$(nproc)"`, PR #1). Artifacts (`reelforge-output-*`) include the rendered `stills_grid.jpg` and MP4 plus hybrid re-render inputs (`render_props.json`, `audio/*.wav`, `work/cache/audio/*`, and `remotion/public/media/**`) so you can tweak visuals and re-render locally without re-calling Gemini.

> **Known Issues & Roadmap:** See [`KNOWN_BUGS.md`](KNOWN_BUGS.md) for the prioritized list of open bugs (Critical #1–#5 through Low #15), root causes, live test findings, and planned fixes.

### Required GitHub Repository Secrets
Add these under **Settings → Secrets and variables → Actions**:
- `GEMINI_API_KEY` *(required)*
- `PIXABAY_API_KEY` *(optional)*
- `COVERR_API_KEY` *(optional)*
- `IG_COOKIES` *(optional — paste Netscape cookies.txt contents if Instagram rate-limits cloud IPs)*
