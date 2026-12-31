"""Unified CLI for speech_edit_engine (§7)."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from speech_edit_engine.timing import record_rate
from speech_edit_engine.align import rank_script_candidates, run_align
from speech_edit_engine.audit import run_audit
from speech_edit_engine import broll as broll_mod
from speech_edit_engine.captions import check_rendered_captions
from speech_edit_engine.export import export_all
from speech_edit_engine.extract import extract_from_manifest
from speech_edit_engine.gate import gate_project
from speech_edit_engine.probe import probe_inputs
from speech_edit_engine.reconstruct import reconstruct_dialogue
from speech_edit_engine.ripple import bind_cues_to_words, inspect_gfx_gaps, ripple_cues
from speech_edit_engine.schemas import read_json
from speech_edit_engine.revise import rewrite_cutlist
from speech_edit_engine.scenes import detect_video_scenes
from speech_edit_engine.verify import verify_export
from speech_edit_engine.seams import refine_seams
from speech_edit_engine.smoke_test import run_smoke_test
from speech_edit_engine.takes import apply_decisions, propose_takes, scan_repeated_ngrams, scan_wide_repeated_ngrams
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
    p_probe.add_argument("--astats-sec", type=int, default=20, help="Seconds to sample for astats (default 20)")
    p_probe.add_argument("--workers", type=int, default=4, help="Parallel audio-stream probe workers (default 4)")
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
    p_tr.add_argument("--model", default="nvidia/parakeet-tdt-0.6b-v3", help="ASR model ID (default: nvidia/parakeet-tdt-0.6b-v3; or Faster Whisper ID)")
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
    p_ad.add_argument("--record-fps", help="Record clock e.g. 60 or 60000/1001 (default primary A-roll)")
    p_ad.add_argument("--output-fps", help="Delivery rate (default primary A-roll)")
    p_ad.add_argument("--primary-source-id", help="Presenter source ID (default longest retained duration)")
    p_ad.add_argument("--candidates", required=True, help="take_candidates.json path")
    p_ad.add_argument("--decisions", help="decisions.json path (optional; keeps undecided by default)")
    p_ad.add_argument("--evidence", required=True, help="speech_evidence.json path")
    p_ad.add_argument("--out", required=True, help="Output <stem>_cutlist.json path")
    p_ad.add_argument("--findings", help="Optional initial edit_findings.json path")

    # 8. refine-seams
    p_rs = sub.add_parser("refine-seams", help="Refine acoustic seams, coalesce <=1.20s pauses, and run 3f guard")
    p_rs.add_argument("--cutlist", required=True, help="Input cutlist JSON path")
    p_rs.add_argument("--out", required=True, help="Output refined cutlist JSON path")
    p_rs.add_argument("--max-coalesce-frames", type=int, default=None)
    p_rs.add_argument("--pre-roll", type=int, default=None)
    p_rs.add_argument("--post-roll", type=int, default=None)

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
    p_sc.add_argument("--min-scene-len", type=int, default=None)

    # 13. rewrite-cutlist
    p_rw = sub.add_parser("rewrite-cutlist", help="Apply declarative cutlist changes via engine code; recompute record intervals + fingerprint (never hand-edit cutlists)")
    p_rw.add_argument("--cutlist", required=True, help="Input cutlist JSON path")
    p_rw.add_argument("--changes", required=True, help="Changes JSON path: {remove_events:[...], set_ranges:{ev:{src_in,src_out}}, set_text:{ev:text}, removal_reason:str}")
    p_rw.add_argument("--out", required=True, help="Output cutlist JSON path")

    # 14. verify-export
    p_ve = sub.add_parser("verify-export", help="Read back OTIO/EDL/XML and cross-check every clip against the cutlist")
    p_ve.add_argument("--cutlist", required=True, help="Cutlist JSON path")
    p_ve.add_argument("--project-dir", required=True, help="Project root directory")
    p_ve.add_argument("--stem", required=True, help="Deliverable filename stem")
    p_ve.add_argument("--no-media", action="store_true", help="Skip media file availability checks")

    # 15. broll-mine
    p_bm = sub.add_parser("broll-mine", help="Mine a B-roll batch definition into validated, deduped cue records")
    p_bm.add_argument("--batch", required=True, help="Batch JSON: [{anchor, episode_code, src_in_sec, narration, justification, trigger_tag?}]")
    p_bm.add_argument("--edited-words", required=True, help="edited_words.json path (record-clock anchor search)")
    p_bm.add_argument("--library-index", required=True, help="B-roll library transcript index JSON (episode_code -> path/dur_ms)")
    p_bm.add_argument("--plan", help="Existing B-roll plan JSON (dedupe base; cues merged + renumbered)")
    p_bm.add_argument("--ceilings", help="Optional episode_ceilings.json path (end-card ceilings_sec)")
    p_bm.add_argument("--min-seconds")
    p_bm.add_argument("--min-frames", type=int, default=None, help="Minimum cutaway length in record frames")
    p_bm.add_argument("--out", required=True, help="Output new-cues JSON path")

    # 16. broll-qa
    p_bq = sub.add_parser("broll-qa", help="Extract 4-frame strips for every plan cue and report dark/black-frame cues")
    p_bq.add_argument("--plan", required=True, help="B-roll plan JSON path")
    p_bq.add_argument("--library-index", required=True, help="B-roll library transcript index JSON")
    p_bq.add_argument("--strips-dir", required=True, help="Directory for strip JPEGs")
    p_bq.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg executable path")
    p_bq.add_argument("--dark-threshold", type=float, default=broll_mod.DEFAULT_DARK_THRESHOLD, help="Mean luma below which a strip counts as black")
    p_bq.add_argument("--out", required=True, help="Output QA report JSON path")

    # 17. broll-fix
    p_bf = sub.add_parser("broll-fix", help="Shift dark cues' source windows to the brightest same-length sub-window")
    p_bf.add_argument("--plan", required=True, help="B-roll plan JSON path")
    p_bf.add_argument("--library-index", required=True, help="B-roll library transcript index JSON")
    p_bf.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg executable path")
    p_bf.add_argument("--probe-dir", help="Directory for probe frames (default: QA/broll_strips/probe next to plan)")
    p_bf.add_argument("--out", help="Optional output plan path (default: overwrite input plan)")

    # 18. broll-export
    p_be = sub.add_parser("broll-export", help="Export B-roll intercut OTIO+XML, run the read-back gate, render the spotting sheet")
    p_be.add_argument("--plan", required=True, help="B-roll plan JSON path")
    p_be.add_argument("--cutlist", required=True, help="Final cutlist JSON path")
    p_be.add_argument("--project-dir", required=True, help="Project root directory")
    p_be.add_argument("--stem", required=True, help="Deliverable filename stem")
    p_be.add_argument("--brief", help="Optional editorial appraisal brief .md to embed in the spotting sheet")
    p_be.add_argument("--strips-dir", help="Strip JPEG directory")
    p_be.add_argument("--sheets-dir", help="Optional directory for contact-sheet JPEGs (needs --strips-dir)")

    # 19. broll-pipeline
    p_bp = sub.add_parser("broll-pipeline", help="Mine -> QA -> fix -> export -> gate -> spotting sheet in one pass")
    p_bp.add_argument("--batch", required=True, help="Batch JSON definition")
    p_bp.add_argument("--edited-words", required=True, help="edited_words.json path")
    p_bp.add_argument("--library-index", required=True, help="B-roll library transcript index JSON")
    p_bp.add_argument("--cutlist", required=True, help="Final cutlist JSON path")
    p_bp.add_argument("--project-dir", required=True, help="Project root directory")
    p_bp.add_argument("--stem", required=True, help="Deliverable filename stem")
    p_bp.add_argument("--plan", help="Existing B-roll plan JSON (base cues)")
    p_bp.add_argument("--ceilings", help="Optional episode_ceilings.json path")
    p_bp.add_argument("--min-seconds")
    p_bp.add_argument("--min-frames", type=int, default=None)
    p_bp.add_argument("--ffmpeg", default="ffmpeg")
    p_bp.add_argument("--no-qa", action="store_true", help="Skip strip extraction / dark-frame QA")
    p_bp.add_argument("--no-fix", action="store_true", help="Skip dark-cue source-window repair")

    conform = sub.add_parser("reconform", help="Map native selects into a fresh cutlist revision")
    conform.add_argument("--cutlist", required=True)
    conform.add_argument("--record-fps", required=True)
    conform.add_argument("--output-fps", help="Override saved delivery rate")
    conform.add_argument("--out", required=True)
    check = sub.add_parser("check-render", help="Decode and verify a delivery clock")
    check.add_argument("--input", required=True)
    check.add_argument("--cutlist")
    check.add_argument("--fps")
    check.add_argument("--frames", type=int)

    # 22. assemble-resolve
    p_ar = sub.add_parser("assemble-resolve", help="Assemble cutlist (+ optional minimal B-roll / checkerboard / V9 gfx) in DaVinci Resolve")
    p_ar.add_argument("--project-dir", required=True, help="Project root directory")
    p_ar.add_argument("--cutlist", required=True, help="Final cutlist JSON path")
    p_ar.add_argument("--broll-plan", help="Optional minimal B-roll plan JSON path (V6/A3)")
    p_ar.add_argument("--checkerboard-plan", help="Optional 100%% checkerboard V1/A1 + V2/A2 B-roll plan JSON path")
    p_ar.add_argument("--gfx-manifest", help="Optional V9 motion graphics manifest JSON path")
    p_ar.add_argument("--drt", help="Optional override .drt template path")
    p_ar.add_argument("--sdr", action="store_true", help="Use SDR template instead of default HDR")
    p_ar.add_argument("--obs-channel", type=int, default=11, help="1-based OBS narration channel (default 11)")
    p_ar.add_argument("--broll-gain-db", type=float, default=0.0, help="B-roll A3 clip gain in dB (default 0.0)")

    # 22b. assemble-from-otio
    p_ao = sub.add_parser("assemble-from-otio", help="Import studio DRT template, rename Assembly->project, and place OTIO tracks")
    p_ao.add_argument("--project-dir", required=True, help="Project root directory")
    p_ao.add_argument("--otio", required=True, help="Master OTIO path")
    p_ao.add_argument("--drt", help="Optional override .drt template path")
    p_ao.add_argument("--sdr", action="store_true", help="Use SDR template instead of default HDR")
    p_ao.add_argument("--obs-channel", type=int, default=11, help="1-based OBS narration channel (default 11)")
    p_ao.add_argument("--broll-gain-db", type=float, default=0.0, help="B-roll A3 clip gain in dB (default 0.0)")
    p_ao.add_argument("--video-only-broll", action="store_true", help="Omit linked B-roll audio (opt-in only)")
    p_ao.add_argument("--checkerboard", action="store_true", default=None, help="Force alternating V1/A1 & V2/A2 (auto-enabled for gapless 100%% B-roll)")

    # 23. check-repeats
    p_cr = sub.add_parser("check-repeats", help="Scan edited_words.json for both local 3-gram stumbles and whole-video 6-gram repeats")
    p_cr.add_argument("--edited-words", required=True, help="edited_words.json path")
    p_cr.add_argument("--n", type=int, default=3, help="Local n-gram length (default 3)")
    p_cr.add_argument("--max-word-dist", type=int, default=20, help="Max word distance for local repeats (default 20)")
    p_cr.add_argument("--wide-n", type=int, default=6, help="Whole-timeline n-gram length (default 6; 0 to disable)")

    # 24. rank-scripts
    p_rks = sub.add_parser("rank-scripts", help="Rank 01_Docs/*.txt teleprompter scripts against speech_evidence.json")
    p_rks.add_argument("--evidence", required=True, help="speech_evidence.json or edited_words.json path")
    p_rks.add_argument("--docs-dir", required=True, help="Directory containing candidate *.txt scripts")

    # 25. check-captions
    p_cc = sub.add_parser("check-captions", help="Diff a rendered .srt against edited_words.json to catch dropped clauses")
    p_cc.add_argument("--rendered-srt", required=True, help="Rendered deliverable .srt path")
    p_cc.add_argument("--edited-words", required=True, help="edited_words.json path")
    p_cc.add_argument("--media", help="Optional rendered video/audio path for volumedetect across gaps")
    p_cc.add_argument("--gap-check-sec", type=float, default=2.5, help="Minimum SRT gap to inspect (default 2.5s)")

    # 26. bind-cues / ripple-cues / inspect-gfx-gaps
    p_bc = sub.add_parser("bind-cues", help="Anchor cues_manifest.json cues to nearest word_id in edited_words.json")
    p_bc.add_argument("--manifest", required=True, help="cues_manifest.json path")
    p_bc.add_argument("--edited-words", required=True, help="edited_words.json path")
    p_bc.add_argument("--out", help="Optional output manifest path (default: overwrite input)")

    p_rc = sub.add_parser("ripple-cues", help="Remap word-anchored cues onto revised edited_words.json without re-rendering")
    p_rc.add_argument("--manifest", required=True, help="cues_manifest.json path")
    p_rc.add_argument("--edited-words", required=True, help="Revised edited_words.json path")
    p_rc.add_argument("--out", help="Optional output manifest path (default: overwrite input)")
    p_rc.add_argument("--drop-orphaned", action="store_true", help="Drop cues whose anchor word was removed")

    p_ig = sub.add_parser("inspect-gfx-gaps", help="Report uncovered V9 stretches with spoken narration for LLM gap appraisal")
    p_ig.add_argument("--manifest", required=True, help="cues_manifest.json path")
    p_ig.add_argument("--edited-words", required=True, help="edited_words.json path")
    p_ig.add_argument("--min-stretch-sec", type=float, default=3.0, help="Minimum uncovered stretch to list (default 3.0s)")

    # 27. place-gfx / audit-resolve / gate-project
    p_pg = sub.add_parser("place-gfx", help="Purge bin cache, import .movs, set Straight alpha, place on V9, and save Resolve project")
    p_pg.add_argument("--project-name", required=True, help="DaVinci Resolve project name")
    p_pg.add_argument("--manifest", required=True, help="cues_manifest.json path")
    p_pg.add_argument("--track", type=int, default=9, help="Target video track (default 9)")
    p_pg.add_argument("--bin-name", default="Motion Graphics", help="Media Pool bin name")

    p_audr = sub.add_parser("audit-resolve", help="Read-only Resolve audit across all tracks (overhangs, V5/A5 sync, V9 alpha/overlaps)")
    p_audr.add_argument("--project-name", required=True, help="DaVinci Resolve project name")
    p_audr.add_argument("--cutlist", help="Optional canonical cutlist JSON path")
    p_audr.add_argument("--manifest", help="Optional cues_manifest.json path")
    p_audr.add_argument("--gfx-track", type=int, default=9, help="Graphics track index (default 9)")

    p_gp = sub.add_parser("gate-project", help="Run stage gate checks ('v5' before visuals, 'full' before delivery)")
    p_gp.add_argument("--project-dir", required=True, help="Project root directory")
    p_gp.add_argument("--stage", choices=["v5", "full"], default="v5", help="Gate stage (default v5)")
    p_gp.add_argument("--cutlist", help="Optional explicit cutlist path")
    p_gp.add_argument("--manifest", help="Optional explicit cues_manifest.json path")

    p_csd = sub.add_parser("check-script-diff", help="Diff edited_words.json against script and check rejected-word bleed")
    p_csd.add_argument("--edited-words", required=True, help="edited_words.json path")
    p_csd.add_argument("--script", required=True, help="Chosen teleprompter/manuscript .txt path")
    p_csd.add_argument("--cutlist", help="Optional canonical *_cutlist.json path for bleed overlap scan")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "reconform":
        from speech_edit_engine.clocks import reconform
        _print_json(reconform(args.cutlist, args.record_fps, args.out, args.output_fps))
    elif args.command == "check-render":
        from speech_edit_engine.clocks import check_render, delivery_plan
        if args.cutlist:
            if args.fps or args.frames is not None:
                parser.error("Choose --cutlist or --fps and --frames")
            plan = delivery_plan(read_json(args.cutlist))
            args.fps, args.frames = plan["output_fps"], plan["output_frames"]
        elif not args.fps or not args.frames:
            parser.error("Provide --cutlist or --fps and --frames")
        _print_json(check_render(args.input, args.fps, args.frames))
    elif args.command == "smoke-test":
        res = run_smoke_test(args.input, duration_sec=args.duration, out_path=args.out)
        _print_json(res)
    elif args.command == "probe":
        res = probe_inputs(
            args.inputs,
            out_path=args.out,
            astats_sec=args.astats_sec,
            measure_levels=not args.no_levels,
            workers=args.workers,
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
        payload = {
            "script_recall": res["script_recall"],
            "matched_lines": res["matched_lines"],
            "total_script_lines": res["total_script_lines"],
            "low_recall_flag": res["low_recall_flag"],
            "out": args.out,
        }
        if res["low_recall_flag"]:
            msg = (
                f"WARNING: low script recall ({res['matched_lines']}/{res['total_script_lines']} = "
                f"{res['script_recall']:.1%}). Verify the correct teleprompter/script file before editing!"
            )
            payload["warning"] = msg
            print(msg, file=sys.stderr)
        _print_json(payload)
    elif args.command == "propose-takes":
        res = propose_takes(args.evidence, script_path=args.script, sidecar_srts=args.sidecars, out_path=args.out)
        sa = res.get("script_alignment") or {}
        payload = {
            "take_count": res["take_count"],
            "cluster_count": len(res["retake_clusters"]),
            "paragraph_repeat_count": len(res.get("paragraph_repeat_flags", [])),
            "out": args.out,
        }
        if sa.get("low_recall_flag"):
            msg = (
                f"WARNING: low script recall ({sa.get('matched_lines')}/{sa.get('total_script_lines')} = "
                f"{sa.get('script_recall', 0.0):.1%}). Verify the correct teleprompter/script file before editing!"
            )
            payload["low_recall_flag"] = True
            payload["warning"] = msg
            print(msg, file=sys.stderr)
        _print_json(payload)
    elif args.command == "apply-decisions":
        res = apply_decisions(
            args.candidates,
            args.decisions,
            args.evidence,
            out_cutlist_path=args.out,
            out_findings_path=args.findings, record_fps=args.record_fps,
            output_fps=args.output_fps, primary_source_id=args.primary_source_id,
        )
        _print_json({"primary_source_id": res["primary_source_id"], "record_fps": res["record_fps"], "output_fps": res["output_fps"], "event_count": len(res["events"]), "revision_fingerprint": res["revision_fingerprint"], "out": args.out})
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
        _print_json({"speech_coverage": res["speech_coverage"], "hard_failure_count": res["hard_failure_count"], "listening_status": res["listening_status"], "out": args.out})
        if res["hard_failure_count"]:
            return 2
    elif args.command == "export":
        res = export_all(args.cutlist, args.project_dir, args.stem)
        _print_json(res)
    elif args.command == "scenes":
        res = detect_video_scenes(args.video, threshold=args.threshold, min_scene_len=args.min_scene_len, out_path=args.out)
        _print_json({"scene_count": res["scene_count"], "out": args.out})
    elif args.command == "rewrite-cutlist":
        changes = read_json(args.changes)
        res = rewrite_cutlist(args.cutlist, changes, args.out)
        _print_json(res)
    elif args.command == "verify-export":
        res = verify_export(args.cutlist, args.project_dir, args.stem, check_media=not args.no_media)
        _print_json(res)
        if not res["ok"]:
            return 2
    elif args.command == "broll-mine":
        from speech_edit_engine.schemas import write_json
        batch = read_json(args.batch)
        ew = read_json(args.edited_words)
        if args.min_seconds is not None:
            import math
            from fractions import Fraction
            if args.min_frames is not None:
                parser.error("Choose only one minimum duration unit")
            args.min_frames = math.ceil(Fraction(args.min_seconds) * record_rate(ew))
        if args.plan and read_json(args.plan).get("assembly_fingerprint") != ew.get("revision_fingerprint"):
            raise ValueError("B-roll base plan is from a different revision")
        lib = read_json(args.library_index)
        ceilings = read_json(args.ceilings)["ceilings_sec"] if args.ceilings else None
        base_cues = read_json(args.plan)["cues"] if args.plan else []
        new_cues, report = broll_mod.mine_broll_cues(batch, ew["words"], lib, base_cues, ceilings, args.min_frames, record_fps=record_rate(ew))
        merged = broll_mod.merge_cues(base_cues, new_cues)
        write_json(args.out, {"new_cues": new_cues, "merged_cues": merged, "report": report})
        _print_json({"new_cues": len(new_cues), "merged_total": len(merged),
                     "no_anchor": report["no_anchor"], "dropped_overlap": len(report["dropped_overlap"]),
                     "bound_problems": report["bound_problems"], "out": args.out})
    elif args.command == "broll-qa":
        from speech_edit_engine.schemas import write_json
        plan = read_json(args.plan)
        lib = read_json(args.library_index)
        res = broll_mod.qa_broll_cues(plan["cues"], lib, args.strips_dir, ffmpeg=args.ffmpeg, threshold=args.dark_threshold)
        write_json(args.out, res)
        _print_json({"qa_count": res["qa_count"], "dark_cues": [d["cue_idx"] for d in res["dark"]], "out": args.out})
    elif args.command == "broll-fix":
        from speech_edit_engine.schemas import write_json
        from pathlib import Path
        plan = read_json(args.plan)
        lib = read_json(args.library_index)
        strips = Path(args.plan).parent / "QA" / "broll_strips"
        dark = broll_mod.find_dark_cues(plan["cues"], strips) if strips.exists() else []
        probe = args.probe_dir or (Path(args.plan).parent / "QA" / "broll_strips" / "probe")
        res = broll_mod.fix_dark_cues(plan, lib, dark, ffmpeg=args.ffmpeg, probe_dir=probe)
        write_json(args.out or args.plan, plan)
        _print_json({"fixed": res["count"], "details": res["fixed"], "out": args.out or args.plan})
    elif args.command == "broll-export":
        from pathlib import Path
        from speech_edit_engine.export import export_broll_otio, export_broll_xml, xml_supported
        plan = read_json(args.plan)
        cutlist = read_json(args.cutlist)
        br_dir = Path(args.project_dir) / "04_Timelines" / "B-Roll"
        otio_path = br_dir / f"{args.stem}_broll.otio"
        xml_path = br_dir / f"{args.stem}_broll.xml"
        cutlist = broll_mod.resolve_cutlist_paths(cutlist, args.project_dir)
        export_broll_otio(plan, cutlist, otio_path, args.stem)
        if xml_supported(cutlist, plan["cues"]):
            export_broll_xml(plan, cutlist, xml_path, args.stem)
        else:
            xml_path = None
        gate = broll_mod.gate_broll_export(plan, cutlist, otio_path, xml_path)
        sheet = broll_mod.render_spotting_sheet(plan, br_dir / f"{args.stem}_minimal_broll_spotting_sheet.md", brief_path=args.brief)
        if args.sheets_dir and args.strips_dir:
            broll_mod.assemble_contact_sheets(plan["cues"], args.strips_dir, args.sheets_dir)
        _print_json({"gate_ok": gate["ok"], "gate_failures": gate["failures"], "cue_count": gate["cue_count"],
                     "otio": str(otio_path), "xml": str(xml_path) if xml_path else None, "xml_status": "written" if xml_path else "unsupported", "spotting_sheet": str(sheet)})
        if not gate["ok"]:
            return 2
    elif args.command == "broll-pipeline":
        batch = read_json(args.batch)
        ew = read_json(args.edited_words)
        if args.min_seconds is not None:
            import math
            from fractions import Fraction
            if args.min_frames is not None:
                parser.error("Choose only one minimum duration unit")
            args.min_frames = math.ceil(Fraction(args.min_seconds) * record_rate(ew))
        if args.plan and read_json(args.plan).get("assembly_fingerprint") != ew.get("revision_fingerprint"):
            raise ValueError("B-roll base plan is from a different revision")
        lib = read_json(args.library_index)
        cutlist = read_json(args.cutlist)
        ceilings = read_json(args.ceilings)["ceilings_sec"] if args.ceilings else None
        base_cues = read_json(args.plan)["cues"] if args.plan else []
        from speech_edit_engine.schemas import compute_revision_fingerprint
        if record_rate(ew) != record_rate(cutlist) or ew.get("revision_fingerprint") != compute_revision_fingerprint(cutlist):
            raise ValueError("Re-export edited words for the current cutlist")
        res = broll_mod.run_broll_pipeline(
            batch, ew["words"], lib, cutlist, args.stem, args.project_dir,
            base_cues=base_cues, ceilings_sec=ceilings, min_frames=args.min_frames,
            ffmpeg=args.ffmpeg, do_qa=not args.no_qa, do_fix=not args.no_fix,
        )
        _print_json(res)
        if not res["gate_ok"]:
            return 2
    elif args.command == "assemble-resolve":
        from speech_edit_engine.resolve_assembly import assemble_resolve_project
        res = assemble_resolve_project(
            args.project_dir,
            args.cutlist,
            broll_plan_path=args.broll_plan,
            checkerboard_plan_path=args.checkerboard_plan,
            gfx_manifest_path=args.gfx_manifest,
            drt_path=args.drt,
            hdr=not args.sdr,
            obs_channel=args.obs_channel,
            broll_gain_db=args.broll_gain_db,
        )
        _print_json(res)
    elif args.command == "assemble-from-otio":
        from speech_edit_engine.resolve_assembly import assemble_from_otio
        res = assemble_from_otio(
            args.project_dir,
            args.otio,
            drt_path=args.drt,
            hdr=not args.sdr,
            obs_channel=args.obs_channel,
            broll_gain_db=args.broll_gain_db,
            video_only_broll=args.video_only_broll,
            checkerboard=args.checkerboard,
        )
        _print_json(res)
    elif args.command == "check-repeats":
        ew = read_json(args.edited_words)
        fps = float(record_rate(ew)) if ew.get("record_fps") else 60.0
        local_hits = scan_repeated_ngrams(
            ew.get("words", []),
            n=args.n,
            max_word_dist=args.max_word_dist,
            record_fps=fps,
        )
        wide_hits = (
            scan_wide_repeated_ngrams(ew.get("words", []), n=args.wide_n, record_fps=fps)
            if args.wide_n > 0
            else []
        )
        _print_json({
            "repeat_count": len(local_hits),
            "wide_repeat_count": len(wide_hits),
            "hits": local_hits,
            "wide_hits": wide_hits,
        })
        if local_hits or wide_hits:
            return 2
    elif args.command == "rank-scripts":
        from pathlib import Path
        ev = read_json(args.evidence)
        cands = sorted(Path(args.docs_dir).glob("*.txt"))
        ranked = rank_script_candidates(ev.get("words", []), cands)
        _print_json({"candidate_count": len(ranked), "ranked": ranked})
    elif args.command == "check-captions":
        res = check_rendered_captions(
            args.rendered_srt,
            args.edited_words,
            media_path=args.media,
            gap_check_sec=args.gap_check_sec,
        )
        _print_json(res)
        if not res["ok"]:
            return 2
    elif args.command == "bind-cues":
        _print_json(bind_cues_to_words(args.manifest, args.edited_words, out_path=args.out))
    elif args.command == "ripple-cues":
        res = ripple_cues(args.manifest, args.edited_words, out_path=args.out, drop_orphaned=args.drop_orphaned)
        _print_json(res)
        if res["overlaps"]:
            return 2
    elif args.command == "inspect-gfx-gaps":
        _print_json(inspect_gfx_gaps(args.manifest, args.edited_words, min_stretch_sec=args.min_stretch_sec))
    elif args.command == "place-gfx":
        from speech_edit_engine.resolve_assembly import place_gfx_in_resolve
        res = place_gfx_in_resolve(args.project_name, args.manifest, track_index=args.track, bin_name=args.bin_name)
        _print_json(res)
        if not res["ok"]:
            return 2
    elif args.command == "audit-resolve":
        from speech_edit_engine.resolve_assembly import audit_resolve_project
        res = audit_resolve_project(
            args.project_name,
            cutlist_path=args.cutlist,
            gfx_manifest_path=args.manifest,
            gfx_track=args.gfx_track,
        )
        _print_json(res)
        if not res["ok"]:
            return 2
    elif args.command == "gate-project":
        res = gate_project(
            args.project_dir,
            stage=args.stage,
            cutlist_path=args.cutlist,
            gfx_manifest_path=args.manifest,
        )
        _print_json(res)
        if not res["ok"]:
            return 2
    elif args.command == "check-script-diff":
        from speech_edit_engine.takes import check_rejected_word_bleed, diff_words_against_script
        ew = read_json(args.edited_words)
        fps = float(record_rate(ew)) if ew.get("record_fps") else 60.0
        res = diff_words_against_script(ew.get("words", []), args.script, record_fps=fps)
        if args.cutlist:
            bleed = check_rejected_word_bleed(read_json(args.cutlist))
            res.update(bleed)
        _print_json(res)
        if res.get("dropped_script_spans") or res.get("bleed_overlaps"):
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
