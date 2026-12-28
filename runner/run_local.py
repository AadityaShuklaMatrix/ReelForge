"""
ReelForge Local End-to-End Orchestrator (Phase 1 CLI).
Also designed to be called directly by GitHub Actions in Phase 2!

Commands:
  python -m runner.run_local analyze --video <mp4> [--notes "..."] [--id <slug>]
  python -m runner.run_local make --template <tpl.json> --topic "..." [--clips a.mp4 b.mp4] [--max-ai-images 2] [--music track.mp3] [--draft] [--skip-qa]
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from runner.analyze import analyze_video_with_meta
from runner.audio import build_audio_and_timings, mix_final_video
from runner.download import download_reel
from runner.gemini_client import DEFAULT_LLM_MODEL, summarize_usage
from runner.media import prepare_all_media
from runner.models import StoryboardJSON, TemplateJSON
from runner.plan import plan_storyboard
from runner.preflight import check_final_mp4, check_pre_render
from runner.qa import run_contact_sheet_qa
from runner.rate_limit import (
    RateLimitExceededError,
    format_status_report,
    write_last_stop_file,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
WORK_DIR = REPO_ROOT / "work"
REMOTION_DIR = REPO_ROOT / "remotion"


def default_concurrency() -> int:
    cap = 10 if sys.platform == "win32" else 6
    return max(1, min(cap, os.cpu_count() or 4))


def build_render_payload(storyboard: StoryboardJSON, timeline: dict, media_manifest: dict) -> dict:
    """Merge StoryboardJSON + exact frame timings + staged media paths into Remotion's inputProps JSON."""
    t_by_id = {s["id"]: s for s in timeline["scenes"]}
    compiled_scenes = []
    for sc in storyboard.scenes:
        tm = t_by_id[sc.id]
        compiled_scenes.append(
            {
                **sc.model_dump(),
                "startFrame": tm["startFrame"],
                "durationFrames": tm["durationFrames"],
                "clipDurationSec": tm["clipDurationSec"],
                "calloutTriggerFrame": tm["calloutTriggerFrame"],
                "itemTriggerFrames": tm.get("itemTriggerFrames", []),
                "media": media_manifest.get(sc.id, {"kind": "none", "src": None, "blurSrc": None, "proofData": {}}),
            }
        )
    return {
        "jobId": storyboard.job_id,
        "title": storyboard.title,
        "topic": storyboard.topic,
        "skin": storyboard.skin,
        "canvasMode": storyboard.canvas_mode,
        "visualGrammar": storyboard.visual_grammar.model_dump(),
        "palette": storyboard.palette.model_dump(),
        "captionStyle": storyboard.caption_style.model_dump(),
        "transitionStyle": storyboard.transition_style,
        "fps": timeline["fps"],
        "totalFrames": timeline["totalFrames"],
        "scenes": compiled_scenes,
        "captionChunks": timeline["captionChunks"],
    }


def run_remotion_node(props_path: Path, out_dir: Path, stills_only: bool = False, with_stills: bool = False, draft: bool = False, concurrency: int = 4) -> None:
    eff_conc = max(1, min(int(concurrency), os.cpu_count() or 4))
    cmd = [
        "node",
        str(REMOTION_DIR / "render_all.mjs"),
        f"--props={props_path}",
        f"--out-dir={out_dir}",
        f"--concurrency={eff_conc}",
    ]
    if stills_only:
        cmd.append("--stills-only")
    elif with_stills:
        cmd.append("--with-stills")
    if draft:
        cmd.append("--draft")
    subprocess.run(cmd, cwd=str(REMOTION_DIR), check=True)


def run_make(args: argparse.Namespace) -> int:
    t0 = time.time()
    tpl_path = Path(args.template).resolve()
    template = TemplateJSON.model_validate_json(tpl_path.read_text(encoding="utf-8"))
    user_clips = [Path(c).resolve() for c in (args.clips or [])]

    # 1. Storyboard planning (or reuse existing work/<job_id>/storyboard.json for fast re-renders)
    usage_records: list[dict] = []
    existing_sb = (WORK_DIR / args.job_id / "storyboard.json") if args.job_id else None
    if args.reuse_storyboard and existing_sb and existing_sb.exists():
        print(f"  [plan] Reusing saved storyboard -> {existing_sb}", flush=True)
        sb = StoryboardJSON.model_validate_json(existing_sb.read_text(encoding="utf-8"))
        usage_records.append(summarize_usage("plan", DEFAULT_LLM_MODEL, {}, cached=True))
    else:
        sb, plan_usage = plan_storyboard(
            template=template,
            topic=args.topic,
            job_id=args.job_id,
            user_clips=user_clips,
            max_ai_images=args.max_ai_images,
            tweak_notes=args.tweak,
        )
        usage_records.append(summarize_usage("plan", DEFAULT_LLM_MODEL, plan_usage))
    job_dir = WORK_DIR / sb.job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    sb_path = job_dir / "storyboard.json"
    sb_path.write_text(sb.model_dump_json(indent=2), encoding="utf-8")

    # 2 & 3 IN PARALLEL: Audio TTS + Exact Word Timings + SFX  ||  Parallel Media/Portrait/Proof Prep!
    print("\n[Steps 2+3/5] Running Audio TTS + Media/Portrait Prep IN PARALLEL...", flush=True)
    est_scene_durs = {
        sc.id: max(7.5, round(len(sc.narration.split()) / 1.9 + 2.5, 1))
        for sc in sb.scenes
    }
    with ThreadPoolExecutor(max_workers=2) as wave_ex:
        fut_audio = wave_ex.submit(
            build_audio_and_timings,
            sb,
            job_dir,
            3,
            args.force_audio,
            args.cached_audio,
            getattr(args, "tts_provider", "auto"),
        )
        fut_media = wave_ex.submit(
            prepare_all_media,
            sb,
            est_scene_durs,
            user_clips,
            8,
        )
        timeline = fut_audio.result()
        media_manifest, media_usage = fut_media.result()

    usage_records.extend(timeline.get("usageRecords", []))
    usage_records.extend(media_usage)

    props_path = job_dir / "render_props.json"
    payload = build_render_payload(sb, timeline, media_manifest)
    props_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # 4. Layer-1 Pre-Flight Linter ($0)
    print("\n[Step 4/5] Layer-1 Pre-Flight Check...", flush=True)
    pre_errors = check_pre_render(payload, Path(timeline["voiceWav"]), Path(timeline["sfxWav"]))
    if pre_errors:
        print("PRE-FLIGHT FAILED:")
        for e in pre_errors:
            print("  -", e)
        return 2
    print("  [preflight] PASSED (0 errors)!", flush=True)

    # 5. Stills -> Optional Layer-2 Vision QA (with 1x auto-patch) -> Optional Full/Draft Render + FFmpeg Mix
    exports_dir = job_dir / "exports"
    exports_dir.mkdir(parents=True, exist_ok=True)
    stills_only = bool(getattr(args, "stills_only", False))

    qa_report = None
    needs_fresh_stills = args.skip_qa and not stills_only
    if not args.skip_qa or stills_only:
        print("\n[Step 5a] Rendering parallel QA contact sheet...", flush=True)
        run_remotion_node(props_path, exports_dir, stills_only=True, concurrency=args.concurrency)
        grid_jpg = exports_dir / "stills_grid.jpg"
        if not args.skip_qa:
            print("  [qa] Running Layer-2 Vision QA on contact sheet...", flush=True)
            qa_res, qa_usage = run_contact_sheet_qa(grid_jpg, topic=sb.topic, hook_pattern=template.hook_strategy.pattern)
            usage_records.append(summarize_usage("vision_qa", DEFAULT_LLM_MODEL, qa_usage))
            qa_report = qa_res.model_dump()
            print(f"  [qa] passed={qa_res.passed} score={qa_res.score}/10 | hook: {qa_res.hook_strength}", flush=True)
            if not qa_res.passed and qa_res.patch:
                print(f"  [qa] Hard issue detected ({qa_res.hard_issues}); applying 1x auto-patch...", flush=True)
                needs_fresh_stills = True
                if qa_res.patch.caption_position:
                    payload["captionStyle"]["position"] = qa_res.patch.caption_position
                if qa_res.patch.caption_style:
                    payload["captionStyle"]["style"] = qa_res.patch.caption_style
                if qa_res.patch.shorten_headlines:
                    for sc in payload["scenes"]:
                        if len(sc["headline"]) > 30:
                            sc["headline"] = sc["headline"][:29].rstrip() + "…"
                props_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    if stills_only:
        elapsed = round(time.time() - t0, 1)
        print("\n================ REELFORGE STILLS PREVIEW DONE ================")
        print(f"  QA Grid:  {exports_dir / 'stills_grid.jpg'}")
        if qa_report:
            print(f"  VisionQA: passed={qa_report['passed']} | score={qa_report['score']}/10")
        print(f"  Total:    {elapsed}s (skipped MP4 render via --stills-only)")
        return 0

    print("\n[Step 5b] Rendering Remotion video...", flush=True)
    run_remotion_node(props_path, exports_dir, stills_only=False, with_stills=needs_fresh_stills, draft=args.draft, concurrency=args.concurrency)

    silent_mp4 = exports_dir / ("draft_video_silent.mp4" if args.draft else "full_video_silent.mp4")
    final_mp4 = exports_dir / f"{sb.job_id}.mp4"
    music_p = Path(args.music).resolve() if args.music else None
    print("\n[Step 5c] Mixing Voice + SFX + Loudness (-14 LUFS) with FFmpeg...", flush=True)
    mix_final_video(
        silent_mp4=silent_mp4,
        voice_wav=Path(timeline["voiceWav"]),
        sfx_wav=Path(timeline["sfxWav"]),
        out_mp4=final_mp4,
        music_path=music_p,
    )

    tech_qa = check_final_mp4(final_mp4, expected_sec=timeline["totalDurationSec"])
    total_tokens = sum(r["total_tokens"] for r in usage_records)
    total_input = sum(r["input_tokens"] for r in usage_records)
    total_output = sum(r["output_tokens"] for r in usage_records)
    total_est_usd = round(sum(r["est_paid_usd"] for r in usage_records), 6)

    summary = {
        "job_id": sb.job_id,
        "template_id": sb.template_id,
        "topic": sb.topic,
        "title": sb.title,
        "post_caption": sb.post_caption,
        "hashtags": sb.hashtags,
        "final_mp4": str(final_mp4),
        "stills_grid": str(exports_dir / "stills_grid.jpg"),
        "usage_and_cost": {
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "total_tokens": total_tokens,
            "est_paid_usd": total_est_usd,
            "steps": usage_records,
        },
        "layer1_tech_qa": tech_qa,
        "layer2_vision_qa": qa_report,
        "elapsed_sec": round(time.time() - t0, 1),
    }
    (job_dir / "result.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n================ REELFORGE DONE ================")
    print(f"  MP4:      {final_mp4}")
    print(f"  QA Grid:  {exports_dir / 'stills_grid.jpg'}")
    print(f"  Tokens:   {total_tokens:,} ({total_input:,} in / {total_output:,} out) | Est. Paid Cost: ${total_est_usd:.4f}")
    print(f"  Tech QA:  passed={tech_qa['passed']} | {tech_qa.get('duration_sec')}s | {tech_qa.get('size_mb')} MB | {tech_qa.get('mean_volume_db')} dB")
    if qa_report:
        print(f"  VisionQA: passed={qa_report['passed']} | score={qa_report['score']}/10")
    print(f"  Caption:  {sb.post_caption}")
    print(f"  Tags:     {' '.join(sb.hashtags)}")
    print(f"  Total:    {summary['elapsed_sec']}s")
    return 0 if tech_qa["passed"] else 1


def run_remake(args: argparse.Namespace) -> int:
    """Download a reference Reel URL (or local MP4), extract its TemplateJSON + topic, and remake it end-to-end."""
    if args.reuse_template:
        tpl_path = Path(args.reuse_template).resolve()
        tpl = TemplateJSON.model_validate_json(tpl_path.read_text(encoding="utf-8"))
        meta_path = REPO_ROOT / "work" / "cache" / "analyze_meta" / f"{tpl.id}.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        print(f"\n[Step 0/5] Reusing analyzed template -> {tpl_path.name}", flush=True)
    else:
        vid_path = download_reel(args.url) if args.url else Path(args.video).resolve()
        print("\n[Step 0/5] Analyzing reference video (style + topic)...", flush=True)
        tpl, tpl_path, _an_usage, meta = analyze_video_with_meta(
            video_path=vid_path,
            notes=args.notes,
            template_id=args.template_id,
        )
    topic = args.topic.strip() if args.topic else meta.get("detected_topic", "").strip()
    if not topic:
        raise RuntimeError("Could not detect topic from reference video; pass --topic explicitly.")
    key_pts = meta.get("detected_key_points") or []
    tweak_parts = []
    if key_pts and not args.topic:
        tweak_parts.append(
            "Reference key facts to cover accurately in our own fresh voice: "
            + " | ".join(str(p) for p in key_pts[:7])
        )
    if args.tweak:
        tweak_parts.append(args.tweak.strip())
    combined_tweak = " ".join(tweak_parts)

    make_ns = argparse.Namespace(
        template=str(tpl_path),
        topic=topic,
        job_id=args.job_id or f"remake_{tpl.id}",
        clips=args.clips,
        max_ai_images=args.max_ai_images,
        tweak=combined_tweak,
        music=args.music,
        draft=args.draft,
        stills_only=args.stills_only,
        skip_qa=args.skip_qa,
        force_audio=args.force_audio,
        reuse_storyboard=args.reuse_storyboard,
        cached_audio=args.cached_audio,
        tts_provider=args.tts_provider,
        concurrency=args.concurrency,
    )
    print(f"  [remake] Template: {tpl_path.name} | Topic: {topic}", flush=True)
    return run_make(make_ns)


def main() -> int:
    parser = argparse.ArgumentParser(description="ReelForge Phase 1 Local CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_an = sub.add_parser("analyze", help="Analyze a reference Reel MP4 or URL into a TemplateJSON")
    an_src = p_an.add_mutually_exclusive_group(required=True)
    an_src.add_argument("--video", help="Path to local reference MP4")
    an_src.add_argument("--url", help="Instagram Reel or YouTube Short URL")
    p_an.add_argument("--notes", default="")
    p_an.add_argument("--id", default=None)

    p_mk = sub.add_parser("make", help="Generate a full Reel MP4 from a TemplateJSON + topic")
    p_mk.add_argument("--template", required=True)
    p_mk.add_argument("--topic", required=True)
    p_mk.add_argument("--job-id", default=None)
    p_mk.add_argument("--clips", nargs="*", default=[])
    p_mk.add_argument("--max-ai-images", type=int, default=2)
    p_mk.add_argument("--tweak", default="")
    p_mk.add_argument("--music", default=None)
    p_mk.add_argument("--draft", action="store_true", help="Ultrafast 0.5x playable MP4 (~20s) for rapid iteration")
    p_mk.add_argument("--stills-only", action="store_true", help="Stop after 9-frame contact sheet preview (~6s) without MP4 render")
    p_mk.add_argument("--skip-qa", action="store_true")
    p_mk.add_argument("--force-audio", action="store_true")
    p_mk.add_argument("--reuse-storyboard", action="store_true")
    p_mk.add_argument("--cached-audio", default=None)
    p_mk.add_argument("--tts-provider", choices=["auto", "gemini", "edge"], default="auto")
    p_mk.add_argument("--concurrency", type=int, default=default_concurrency())

    p_rm = sub.add_parser("remake", help="End-to-end blind remake from a reference URL or local MP4")
    rm_src = p_rm.add_mutually_exclusive_group(required=True)
    rm_src.add_argument("--url", help="Instagram Reel or YouTube Short URL")
    rm_src.add_argument("--video", help="Path to local reference MP4")
    rm_src.add_argument("--reuse-template", help="Reuse an already-analyzed TemplateJSON + analyze_meta sidecar")
    p_rm.add_argument("--notes", default="")
    p_rm.add_argument("--template-id", default=None)
    p_rm.add_argument("--topic", default="", help="Optional custom topic override (defaults to detected reference topic)")
    p_rm.add_argument("--job-id", default=None)
    p_rm.add_argument("--clips", nargs="*", default=[])
    p_rm.add_argument("--max-ai-images", type=int, default=2)
    p_rm.add_argument("--tweak", default="")
    p_rm.add_argument("--music", default=None)
    p_rm.add_argument("--draft", action="store_true", help="Ultrafast 0.5x playable MP4 (~20s) for rapid iteration")
    p_rm.add_argument("--stills-only", action="store_true", help="Stop after 9-frame contact sheet preview (~6s) without MP4 render")
    p_rm.add_argument("--skip-qa", action="store_true")
    p_rm.add_argument("--force-audio", action="store_true")
    p_rm.add_argument("--reuse-storyboard", action="store_true")
    p_rm.add_argument("--cached-audio", default=None)
    p_rm.add_argument("--tts-provider", choices=["auto", "gemini", "edge"], default="auto")
    p_rm.add_argument("--concurrency", type=int, default=default_concurrency())

    sub.add_parser("limits", help="Show active API rate-limit cooldowns, stock windows, and daily Gemini spend")

    args = parser.parse_args()
    try:
        if args.cmd == "limits":
            print(format_status_report())
            return 0
        if args.cmd == "analyze":
            vid_path = download_reel(args.url) if args.url else Path(args.video).resolve()
            analyze_video_with_meta(vid_path, notes=args.notes, template_id=args.id)
            return 0
        if args.cmd == "remake":
            return run_remake(args)
        return run_make(args)
    except RateLimitExceededError as rl_err:
        write_last_stop_file(rl_err)
        print(rl_err.format_banner(), file=sys.stderr, flush=True)
        return 42


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
