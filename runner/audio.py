"""
Milestone 1B (Part 3) — Parallel Cached Audio, Exact Word Timings, Procedural SFX & FFmpeg Mixer.
Generates:
  - Parallel cached Gemini 3.8 Flash Lite TTS voiceover per scene
  - Parallel cached gemini-transcribe-1 exact word timestamps
  - Word-locked caption chunks (1-3 words, <= 20 chars, zero overlaps, zero scene bleed)
  - Word-locked callout trigger frames
  - Procedural 48 kHz stereo SFX track (whooshes, pops, impact hits)
  - Instant FFmpeg final mux (-c:v copy, -14 LUFS, optional auto-ducked music, 48 kHz stereo AAC)
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import soundfile as sf

from runner.gemini_client import (
    DEFAULT_TRANSCRIBE_MODEL,
    DEFAULT_TTS_MODEL,
    call_interactions_rest,
    get_api_key,
)
from runner.models import StoryboardJSON

FPS = 30
SAMPLE_RATE = 48000
GAP_BETWEEN_SEC = 0.14
TAIL_END_SEC = 0.45

REPO_ROOT = Path(__file__).resolve().parents[1]
AUDIO_CACHE_DIR = REPO_ROOT / "work" / "cache" / "audio"


def sha16(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def probe_duration(path: Path) -> float:
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(res.stdout.strip())


def prepare_trimmed_wav(raw_wav: Path, out_wav: Path, tempo: float) -> float:
    tempo_filter = f"atempo={tempo:.3f}," if abs(tempo - 1.0) > 0.01 else ""
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_wav),
            "-af",
            "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-42dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.06:start_threshold=-42dB,areverse,"
            f"{tempo_filter}aresample={SAMPLE_RATE}",
            "-ac", "1", "-c:a", "pcm_s16le", str(out_wav),
        ],
        check=True,
    )
    return probe_duration(out_wav)


def parse_offset_sec(val) -> float:
    if isinstance(val, (int, float)):
        return float(val)
    return float(str(val).strip().rstrip("s"))


def tts_scene(
    api_key: str,
    scene_id: str,
    text: str,
    style: str,
    voice: str,
    tempo: float,
    force: bool = False,
) -> tuple[str, Path, str, float, bool]:
    AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    sig = sha16(f"tts|{DEFAULT_TTS_MODEL}|{voice}|{tempo:.3f}|{style}|{text}")
    trimmed = AUDIO_CACHE_DIR / f"{sig}.wav"
    if not force and trimmed.exists() and trimmed.stat().st_size > 2000:
        return scene_id, trimmed, sig, probe_duration(trimmed), True

    payload = {
        "model": DEFAULT_TTS_MODEL,
        "input": [
            {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": text,
                        "annotations": [{"type": "speech_metadata", "style": style}],
                    }
                ],
            }
        ],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": voice}]},
        "store": False,
    }
    res = call_interactions_rest(payload, api_key=api_key, timeout_sec=60)
    audio_b64 = None
    for step in res.get("steps", []):
        if step.get("type") == "model_output":
            for item in step.get("content", []):
                if item.get("type") == "audio" and item.get("data"):
                    audio_b64 = item["data"]
    if not audio_b64:
        raise RuntimeError(f"No TTS audio returned for {scene_id}: {str(res)[:300]}")

    raw_wav = AUDIO_CACHE_DIR / f"{sig}_raw.wav"
    raw_wav.write_bytes(base64.b64decode(audio_b64))
    dur = prepare_trimmed_wav(raw_wav, trimmed, tempo=tempo)
    raw_wav.unlink(missing_ok=True)
    return scene_id, trimmed, sig, dur, False


def transcribe_scene(
    api_key: str,
    scene_id: str,
    wav_path: Path,
    wav_sig: str,
    force: bool = False,
) -> tuple[str, list[dict], bool]:
    tx_cache = AUDIO_CACHE_DIR / f"{wav_sig}_words.json"
    if not force and tx_cache.exists():
        return scene_id, json.loads(tx_cache.read_text(encoding="utf-8")), True

    b64 = base64.b64encode(wav_path.read_bytes()).decode("utf-8")
    res = call_interactions_rest(
        {
            "model": DEFAULT_TRANSCRIBE_MODEL,
            "input": [{"type": "audio", "data": b64, "mime_type": "audio/wav"}],
            "generation_config": {
                "transcription_config": {
                    "mode": {"type": "verbatim", "timestamp_granularities": ["word"]},
                    "language_codes": ["en-US"],
                }
            },
            "store": False,
        },
        api_key=api_key,
        timeout_sec=60,
    )
    words: list[dict] = []
    for step in res.get("steps", []):
        if step.get("type") != "model_output":
            continue
        for item in step.get("content", []):
            for ann in item.get("annotations", []) or []:
                if ann.get("type") != "word_info":
                    continue
                txt = str(ann.get("text", "")).strip()
                if not txt:
                    continue
                s_sec = parse_offset_sec(ann.get("start_offset", 0.0))
                e_sec = parse_offset_sec(ann.get("end_offset", s_sec + 0.06))
                words.append(
                    {"text": txt, "startSec": round(s_sec, 4), "endSec": round(max(e_sec, s_sec + 0.05), 4)}
                )
    tx_cache.write_text(json.dumps(words, indent=2), encoding="utf-8")
    return scene_id, words, False


def build_caption_chunks(
    scenes_meta: list[dict],
    words_by_scene: dict[str, list[dict]],
    max_words: int = 3,
    max_chars: int = 20,
) -> list[dict]:
    chunks: list[dict] = []
    for sm in scenes_meta:
        sid = sm["id"]
        s0 = sm["startFrame"]
        s_end = s0 + sm["durationFrames"] - 1
        fwords = []
        prev_ef = s0 - 1
        for w in words_by_scene.get(sid, []):
            txt = w["text"].strip().rstrip(",;:")
            if not txt:
                continue
            sf = max(s0, prev_ef + 1, min(s_end - 1, s0 + int(round(w["startSec"] * FPS))))
            ef = max(sf + 1, min(s_end, s0 + int(round(w["endSec"] * FPS))))
            prev_ef = ef
            fwords.append({"text": txt, "startFrame": sf, "endFrame": ef})

        groups: list[list[dict]] = []
        buf: list[dict] = []
        chars = 0
        for fw in fwords:
            t = fw["text"]
            next_c = chars + (1 if buf else 0) + len(t)
            if buf and (len(buf) >= max_words or next_c > max_chars):
                groups.append(buf)
                buf = []
                chars = 0
            buf.append(fw)
            chars += (1 if len(buf) > 1 else 0) + len(t)
            if re.search(r"[.?!]$", t):
                groups.append(buf)
                buf = []
                chars = 0
        if buf:
            groups.append(buf)

        for gi, g in enumerate(groups):
            cf0 = g[0]["startFrame"]
            last_ef = g[-1]["endFrame"]
            if gi < len(groups) - 1:
                cf1 = max(cf0, min(s_end, groups[gi + 1][0]["startFrame"] - 1, last_ef + 8))
            else:
                cf1 = min(s_end, last_ef + 8)
            chunks.append({"sceneId": sid, "startFrame": cf0, "endFrame": cf1, "words": g})
    return chunks


def concat_voice_wavs(records: list[tuple[str, Path, int]], out_path: Path, total_frames: int) -> None:
    inputs, filters, labels = [], [], []
    for i, (_sid, wav_path, dur_frames) in enumerate(records):
        inputs.extend(["-i", str(wav_path)])
        tsec = dur_frames / FPS
        filters.append(
            f"[{i}:a]aresample={SAMPLE_RATE},aformat=sample_fmts=fltp:channel_layouts=mono,"
            f"apad=pad_dur={tsec + 1.0:.4f},atrim=0:{tsec:.6f},asetpts=PTS-STARTPTS[a{i}]"
        )
        labels.append(f"[a{i}]")
    fc = ";".join(filters) + ";" + "".join(labels) + f"concat=n={len(records)}:v=0:a=1[out]"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", *inputs,
            "-filter_complex", fc, "-map", "[out]",
            "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le",
            "-t", f"{total_frames / FPS:.6f}", str(out_path),
        ],
        check=True,
    )


# --- Procedural Stereo 48 kHz SFX ---
def _add_stereo(buf: np.ndarray, sig: np.ndarray, start_s: float, pan: float = 0.0) -> None:
    idx = int(round(start_s * SAMPLE_RATE))
    if idx < 0 or idx >= buf.shape[0]:
        return
    n = min(buf.shape[0] - idx, sig.shape[0])
    if n <= 0:
        return
    ang = (pan + 1.0) * (np.pi / 4.0)
    buf[idx : idx + n, 0] += sig[:n] * np.cos(ang)
    buf[idx : idx + n, 1] += sig[:n] * np.sin(ang)


def _pop(f0: float = 520.0, f1: float = 1150.0, gain: float = 0.30) -> np.ndarray:
    n = int(round(0.075 * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    f = f0 + (f1 - f0) * (1.0 - np.exp(-t * 48.0))
    return np.sin(2.0 * np.pi * np.cumsum(f) / SAMPLE_RATE) * np.exp(-t * 44.0) * (1.0 - np.exp(-t * 2600.0)) * gain


def _whoosh(gain: float = 0.36) -> np.ndarray:
    n = int(round(0.16 * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    noise = np.random.default_rng(77).standard_normal(n)
    w = np.convolve(noise, np.ones(12) / 12.0, mode="same") * np.sin(np.pi * t / 0.16) ** 1.3 * 0.48
    sub = np.sin(2.0 * np.pi * np.cumsum(210.0 * np.exp(-t * 24.0) + 58.0) / SAMPLE_RATE) * np.exp(-t * 34.0) * 0.62
    return (w + sub) * gain


def _impact(gain: float = 0.48) -> np.ndarray:
    n = int(round(0.20 * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    snap = np.random.default_rng(19).standard_normal(n) * np.exp(-t * 90.0) * 0.45
    sub = np.sin(2.0 * np.pi * np.cumsum(240.0 * np.exp(-t * 26.0) + 52.0) / SAMPLE_RATE) * np.exp(-t * 22.0) * 0.85
    return (snap + sub) * gain


def build_sfx_track(scenes_meta: list[dict], total_frames: int, intensity: str, out_path: Path) -> None:
    scale = {"subtle": 0.55, "punchy": 0.90, "arcade": 1.15}.get(intensity, 0.85)
    buf = np.zeros((int(round((total_frames / FPS) * SAMPLE_RATE)), 2), dtype=np.float64)

    for idx, sm in enumerate(scenes_meta):
        sf_start = sm["startFrame"]
        if idx == 0:
            _add_stereo(buf, _impact(0.45 * scale), 2 / FPS, 0.0)
        else:
            _add_stereo(buf, _whoosh(0.38 * scale), max(0.0, (sf_start - 2) / FPS), 0.0)
            if sm["type"] == "stat_split":
                _add_stereo(buf, _impact(0.42 * scale), (sf_start + 5) / FPS, 0.0)
            else:
                _add_stereo(buf, _pop(540.0, 1180.0, 0.28 * scale), (sf_start + 4) / FPS, 0.0)
        if sm.get("calloutTriggerFrame") is not None:
            _add_stereo(buf, _pop(620.0, 1340.0, 0.30 * scale), (sf_start + sm["calloutTriggerFrame"]) / FPS, 0.14)

    peak = float(np.max(np.abs(buf)))
    if peak > 1e-8:
        target_db = -11.5 if intensity == "subtle" else -9.5
        buf *= (10.0 ** (target_db / 20.0)) / peak
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), buf.astype(np.float32), SAMPLE_RATE, subtype="PCM_16")


def build_audio_and_timings(
    storyboard: StoryboardJSON,
    job_dir: Path,
    workers: int = 3,
    force: bool = False,
) -> dict:
    """Generate voiceover, exact word timings, captions, SFX, and return timeline metadata."""
    api_key = get_api_key()
    voice = storyboard.audio.voice_name
    tempo = storyboard.audio.voice_tempo
    default_style = storyboard.audio.voice_style

    # 1. Parallel TTS
    tts_results: dict[str, tuple[Path, str, float]] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [
            ex.submit(
                tts_scene,
                api_key,
                sc.id,
                sc.narration,
                sc.voice_style or default_style,
                voice,
                tempo,
                force,
            )
            for sc in storyboard.scenes
        ]
        for fut in as_completed(futs):
            sid, wav_p, sig, dur, hit = fut.result()
            tts_results[sid] = (wav_p, sig, dur)
            print(f"  [audio] TTS {'[CACHE]' if hit else '[NEW]  '} {sid} ({dur:.2f}s)", flush=True)

    # 2. Parallel Transcription
    words_by_scene: dict[str, list[dict]] = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [
            ex.submit(transcribe_scene, api_key, sc.id, tts_results[sc.id][0], tts_results[sc.id][1], force)
            for sc in storyboard.scenes
        ]
        for fut in as_completed(futs):
            sid, words, hit = fut.result()
            words_by_scene[sid] = words
            print(f"  [audio] TX  {'[CACHE]' if hit else '[NEW]  '} {sid} ({len(words)} words)", flush=True)

    # 3. Compute exact frame timeline + word-locked callouts
    cur = 0
    scenes_meta: list[dict] = []
    concat_records: list[tuple[str, Path, int]] = []
    for idx, sc in enumerate(storyboard.scenes):
        wav_p, _sig, dur = tts_results[sc.id]
        pad = TAIL_END_SEC if idx == len(storyboard.scenes) - 1 else GAP_BETWEEN_SEC
        dur_frames = max(36, int(math.ceil((dur + pad) * FPS)))

        callout_frame = None
        if sc.callout:
            kw = re.sub(r"[^a-z0-9]", "", sc.callout.trigger_keyword.lower())
            for w in words_by_scene.get(sc.id, []):
                tok = re.sub(r"[^a-z0-9]", "", w["text"].lower())
                if kw and (kw == tok or kw in tok):
                    callout_frame = max(10, min(dur_frames - 24, int(round(w["startSec"] * FPS))))
                    break
            if callout_frame is None:
                callout_frame = max(12, int(dur_frames * 0.35))

        scenes_meta.append(
            {
                "id": sc.id,
                "type": sc.type,
                "startFrame": cur,
                "durationFrames": dur_frames,
                "clipDurationSec": round(dur, 4),
                "calloutTriggerFrame": callout_frame,
            }
        )
        concat_records.append((sc.id, wav_p, dur_frames))
        cur += dur_frames

    chunks = build_caption_chunks(
        scenes_meta,
        words_by_scene,
        max_words=storyboard.caption_style.max_words_per_chunk,
    )

    audio_dir = job_dir / "audio"
    voice_wav = audio_dir / "full_voice.wav"
    sfx_wav = audio_dir / "full_sfx.wav"
    concat_voice_wavs(concat_records, voice_wav, cur)
    build_sfx_track(scenes_meta, cur, storyboard.audio.sfx_intensity, sfx_wav)

    return {
        "fps": FPS,
        "totalFrames": cur,
        "totalDurationSec": round(cur / FPS, 3),
        "scenes": scenes_meta,
        "captionChunks": chunks,
        "voiceWav": str(voice_wav),
        "sfxWav": str(sfx_wav),
    }


def mix_final_video(
    silent_mp4: Path,
    voice_wav: Path,
    sfx_wav: Path,
    out_mp4: Path,
    music_path: Path | None = None,
) -> Path:
    """Instant FFmpeg mux (-c:v copy) with -14 LUFS loudness norm, 48 kHz stereo AAC, and optional music ducking."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if music_path and music_path.exists():
        # Auto-duck music under voice using sidechaincompress
        fc = (
            "[1:a]aformat=channel_layouts=stereo,aresample=48000,asplit=2[v_main][v_sc];"
            "[2:a]aformat=channel_layouts=stereo,aresample=48000,volume=0.85[sfx];"
            "[3:a]aformat=channel_layouts=stereo,aresample=48000,volume=0.18[mus];"
            "[mus][v_sc]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=250[mus_duck];"
            "[v_main][sfx][mus_duck]amix=inputs=3:duration=first:normalize=0,"
            "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[aout]"
        )
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(silent_mp4),
            "-i", str(voice_wav),
            "-i", str(sfx_wav),
            "-stream_loop", "-1", "-i", str(music_path),
            "-filter_complex", fc,
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ]
    else:
        fc = (
            "[1:a]aformat=channel_layouts=stereo,aresample=48000[v];"
            "[2:a]aformat=channel_layouts=stereo,aresample=48000,volume=0.88[s];"
            "[v][s]amix=inputs=2:duration=first:normalize=0,"
            "loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[aout]"
        )
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(silent_mp4),
            "-i", str(voice_wav),
            "-i", str(sfx_wav),
            "-filter_complex", fc,
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ]
    subprocess.run(cmd, check=True)
    return out_mp4
