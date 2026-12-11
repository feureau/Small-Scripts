"""Unified CLI for speech_edit_engine (§7)."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from speech_edit_engine.align import run_align
from speech_edit_engine.audit import run_audit
from speech_edit_engine.export import export_all
from speech_edit_engine.extract import extract_from_manifest
from speech_edit_engine.probe import probe_inputs
from speech_edit_engine.reconstruct import reconstruct_dialogue
from speech_edit_engine.scenes import detect_video_scenes
from speech_edit_engine.seams import refine_seams
from speech_edit_engine.smoke_test import run_smoke_test
from speech_edit_engine.takes import apply_decisions, propose_takes
from speech_edit_engine.transcribe import transcribe_sources


def _print_json(obj: Any) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="speech-edit",
        description="Persistent local speech editing, mixed-rate timing, verification, and OTIO/EDL/XML export engine.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. smoke-test
    p_smoke = sub.add_parser("smoke-test", help="Run CUDA backend smoke tests (Faster Whisper & Parakeet TDT v3)")
    p_smoke.add_argument("--input", required=True, help="Input MKV/MP4/WAV path")
    p_smoke.add_argument("--duration", type=float, default=15.0, help="Slice duration in seconds")
    p_smoke.add_argument("--out", help="Optional output JSON report path")

    # 2. probe
    p_probe = sub.add_parser("probe", help="Probe media files, PTS offsets, and OBS audio channels")
    p_probe.add_argument("--inputs", nargs="+", required=True, help="Media files or directories")
    p_probe.add_argument("--out", required=True, help="Output probe_manifest.json path")
    p_probe.add_argument("--astats-sec", type=int, default=60, help="Seconds to sample for astats")
    p_probe.add_argument("--no-levels", action="store_true", help="Skip ffmpeg astats level measurement")

    # 3. extract
    p_ext = sub.add_parser("extract", help="Extract constant-gain 16 kHz ASR WAV and full-band edge WAV")
    p_ext.add_argument("--probe", help="probe_manifest.json path")
    p_ext.add_argument("--inputs", nargs="*", default=[], help="Direct media paths if --probe omitted")
    p_ext.add_argument("--out-dir", required=True, help="Output WAV directory")
    p_ext.add_argument("--out", required=True, help="Output extract_manifest.json path")
    p_ext.add_argument("--stream", type=int, default=None, help="0-based audio stream ordinal")
    p_ext.add_argument("--channel", type=int, default=None, help="0-based channel inside stream")
    p_ext.add_argument("--gain-db", type=float, default=None, help="Override linear gain in dB")

    # 4. transcribe
    p_tr = sub.add_parser("transcribe", help="Run RMS-chunked CUDA ASR and emit speech_evidence.json")
    p_tr.add_argument("--probe", required=True, help="probe_manifest.json path")
    p_tr.add_argument("--extract", required=True, help="extract_manifest.json path")
    p_tr.add_argument("--out", required=True, help="Output speech_evidence.json path")
    p_tr.add_argument("--legacy-cache", help="Optional whisper_words_cache.json adapter path")
    p_tr.add_argument("--model", default="deepdml/faster-whisper-large-v3-turbo-ct2", help="Faster Whisper model ID")
    p_tr.add_argument("--language", default="en", help="Language code")
    p_tr.add_argument("--fixes", help="Optional *_whisper_fixes.json path")

    # 5. align
    p_al = sub.add_parser("align", help="Monotonically align speech_evidence.json against monologue script")
    p_al.add_argument("--evidence", required=True, help="speech_evidence.json path")
    p_al.add_argument("--script", required=True, help="*monologue*.txt path")
    p_al.add_argument("--out", required=True, help="Output alignment JSON path")

    # 6. propose-takes
    p_pt = sub.add_parser("propose-takes", help="Cluster chronological retake candidates and scan anomalies")
    p_pt.add_argument("--evidence", required=True, help="speech_evidence.json path")
    p_pt.add_argument("--script", help="Optional *monologue*.txt path")
    p_pt.add_argument("--sidecars", nargs="*", default=[], help="Optional raw *-Rec.srt files")
    p_pt.add_argument("--out", required=True, help="Output take_candidates.json path")

    # 7. apply-decisions
    p_ad = sub.add_parser("apply-decisions", help="Apply take keep/reject decisions into canonical cutlist")
    p_ad.add_argument("--candidates", required=True, help="take_candidates.json path")
    p_ad.add_argument("--decisions", help="decisions.json path (optional; keeps undecided by default)")
    p_ad.add_argument("--evidence", required=True, help="speech_evidence.json path")
    p_ad.add_argument("--out", required=True, help="Output <stem>_cutlist.json path")
    p_ad.add_argument("--findings", help="Optional initial edit_findings.json path")

    # 8. refine-seams
    p_rs = sub.add_parser("refine-seams", help="Refine acoustic seams, coalesce <=1.20s pauses, and run 3f guard")
    p_rs.add_argument("--cutlist", required=True, help="Input cutlist JSON path")
    p_rs.add_argument("--out", required=True, help="Output refined cutlist JSON path")
    p_rs.add_argument("--max-coalesce-frames", type=int, default=29)
    p_rs.add_argument("--pre-roll", type=int, default=2)
    p_rs.add_argument("--post-roll", type=int, default=3)

    # 9. reconstruct-dialogue
    p_rd = sub.add_parser("reconstruct-dialogue", help="Reconstruct continuous dialogue, seam_audit.mp3, and 90s chunks")
    p_rd.add_argument("--cutlist", required=True, help="Cutlist JSON path")
    p_rd.add_argument("--out-dir", required=True, help="Output scratch directory")
    p_rd.add_argument("--chunk-sec", type=float, default=90.0)

    # 10. audit
    p_au = sub.add_parser("audit", help="Run structural invariant checks and Parakeet CUDA verification")
    p_au.add_argument("--cutlist", required=True, help="Cutlist JSON path")
    p_au.add_argument("--reconstruct", help="reconstruct_manifest.json path")
    p_au.add_argument("--findings", help="Existing edit_findings.json path")
    p_au.add_argument("--out", required=True, help="Output edit_findings.json path")
    p_au.add_argument("--no-parakeet", action="store_true", help="Skip Parakeet CUDA audit")

    # 11. export
    p_ex = sub.add_parser("export", help="Export Resolve_OTIO v1.0 .otio, .edl, .xml, edited_words.json, SRT, and report")
    p_ex.add_argument("--cutlist", required=True, help="Final cutlist JSON path")
    p_ex.add_argument("--project-dir", required=True, help="Project root directory")
    p_ex.add_argument("--stem", required=True, help="Deliverable filename stem")

    # 12. scenes
    p_sc = sub.add_parser("scenes", help="Detect shot boundaries via PySceneDetect")
    p_sc.add_argument("--video", required=True, help="Source video path")
    p_sc.add_argument("--out", required=True, help="Output scenes JSON path")
    p_sc.add_argument("--threshold", type=float, default=27.0)
    p_sc.add_argument("--min-scene-len", type=int, default=15)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "smoke-test":
        res = run_smoke_test(args.input, duration_sec=args.duration, out_path=args.out)
        _print_json(res)
    elif args.command == "probe":
        res = probe_inputs(
            args.inputs,
            out_path=args.out,
            astats_sec=args.astats_sec,
            measure_levels=not args.no_levels,
        )
        _print_json({"file_count": res["file_count"], "out": args.out})
    elif args.command == "extract":
        res = extract_from_manifest(
            args.probe,
            args.inputs,
            out_dir=args.out_dir,
            stream_ordinal=args.stream,
            channel_in_stream=args.channel,
            gain_db=args.gain_db,
            out_manifest=args.out,
        )
        _print_json({"extracted_count": len(res["extractions"]), "out": args.out})
    elif args.command == "transcribe":
        res = transcribe_sources(
            args.probe,
            args.extract,
            out_evidence_path=args.out,
            out_legacy_cache_path=args.legacy_cache,
            model_id=args.model,
            language=args.language,
            whisper_fixes_path=args.fixes,
        )
        _print_json({"word_count": len(res["words"]), "cache_key": res["cache_key"], "out": args.out})
    elif args.command == "align":
        res = run_align(args.evidence, args.script, out_path=args.out)
        _print_json({"script_recall": res["script_recall"], "matched_lines": res["matched_lines"], "out": args.out})
    elif args.command == "propose-takes":
        res = propose_takes(args.evidence, script_path=args.script, sidecar_srts=args.sidecars, out_path=args.out)
        _print_json({"take_count": res["take_count"], "cluster_count": len(res["retake_clusters"]), "out": args.out})
    elif args.command == "apply-decisions":
        res = apply_decisions(
            args.candidates,
            args.decisions,
            args.evidence,
            out_cutlist_path=args.out,
            out_findings_path=args.findings,
        )
        _print_json({"event_count": len(res["events"]), "revision_fingerprint": res["revision_fingerprint"], "out": args.out})
    elif args.command == "refine-seams":
        res = refine_seams(
            args.cutlist,
            out_cutlist_path=args.out,
            max_coalesce_frames=args.max_coalesce_frames,
            pre_roll_frames=args.pre_roll,
            post_roll_frames=args.post_roll,
        )
        _print_json({"event_count": len(res["events"]), "revision_fingerprint": res["revision_fingerprint"], "out": args.out})
    elif args.command == "reconstruct-dialogue":
        res = reconstruct_dialogue(args.cutlist, out_dir=args.out_dir, chunk_sec=args.chunk_sec)
        _print_json(res)
    elif args.command == "audit":
        res = run_audit(
            args.cutlist,
            reconstruct_manifest_path=args.reconstruct,
            existing_findings_path=args.findings,
            out_findings_path=args.out,
            run_parakeet=not args.no_parakeet,
        )
        _print_json({"hard_failure_count": res["hard_failure_count"], "listening_status": res["listening_status"], "out": args.out})
    elif args.command == "export":
        res = export_all(args.cutlist, args.project_dir, args.stem)
        _print_json(res)
    elif args.command == "scenes":
        res = detect_video_scenes(args.video, threshold=args.threshold, min_scene_len=args.min_scene_len, out_path=args.out)
        _print_json({"scene_count": res["scene_count"], "out": args.out})
    return 0


if __name__ == "__main__":
    sys.exit(main())
