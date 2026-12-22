"""Independent verification & structural invariant audit (§5)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from rapidfuzz import fuzz

from speech_edit_engine.align import normalize_token
from speech_edit_engine.asr_backends import ParakeetBackend
from speech_edit_engine.schemas import SCHEMA_VERSION, compute_revision_fingerprint, read_json, write_json
from speech_edit_engine.takes import (
    detect_hallucination_or_empty_take,
    detect_tail_to_head_overlaps,
)
from speech_edit_engine.timing import parse_rate, validate_source_bounds


def audit_timeline_items(
    items: list[dict[str, Any]],
    words_by_file: dict[str, list[dict[str, Any]]],
    script_text: str | None = None,
    sidecar_srt_sizes: dict[str, int] | None = None,
    fps: float = 24.0,
) -> dict[str, Any]:
    """Audit live or cutlist timeline items for gaps, hallucinations, repeats, and k=1 stutters."""
    gaps: list[dict[str, Any]] = []
    hallucinations: list[dict[str, Any]] = []
    script_text_norm = (
        " ".join(normalize_token(t) for t in script_text.split() if normalize_token(t))
        if script_text is not None
        else None
    )
    script_4grams: set[tuple[str, ...]] = set()
    if script_text_norm:
        stoks = script_text_norm.split()
        script_4grams = {tuple(stoks[i : i + 4]) for i in range(max(0, len(stoks) - 3))}

    synthetic_takes: list[dict[str, Any]] = []
    for idx, it in enumerate(items):
        if idx > 0 and int(it["start"]) != int(items[idx - 1]["end"]):
            gaps.append(
                {
                    "index": idx,
                    "prev_end": int(items[idx - 1]["end"]),
                    "cur_start": int(it["start"]),
                }
            )
        fn = Path(str(it.get("name", ""))).name
        lo = int(it.get("left_offset", it.get("src_in", 0)))
        dur = int(it.get("duration", int(it.get("end", 0)) - int(it.get("start", 0))))
        t0 = lo / fps - 0.05
        t1 = (lo + dur) / fps + 0.05
        ws = [w for w in words_by_file.get(fn, []) if t0 <= float(w.get("start", w.get("start_sec", 0.0))) <= t1]
        toks = [
            nt
            for w in ws
            for nt in (normalize_token(t) for t in str(w.get("word", w.get("raw_text", ""))).split())
            if nt
        ]
        anchor_hits = (
            sum(1 for j in range(max(0, len(toks) - 3)) if tuple(toks[j : j + 4]) in script_4grams)
            if script_4grams
            else None
        )
        tk = {
            "take_id": f"CLIP_{idx:04d}",
            "source_id": fn,
            "start_sec": lo / fps,
            "end_sec": (lo + dur) / fps,
            "norm_text": " ".join(toks),
            "word_count": len(toks),
        }
        synthetic_takes.append(tk)
        srt_sz = sidecar_srt_sizes.get(fn) if sidecar_srt_sizes else None
        h_reasons = detect_hallucination_or_empty_take(
            tk,
            words=ws,
            sidecar_srt_size=srt_sz,
            script_anchor_hits=anchor_hits,
        )
        if h_reasons:
            hallucinations.append({"index": idx, "name": fn, "start": int(it["start"]), "reasons": h_reasons})

    overlaps = detect_tail_to_head_overlaps(
        synthetic_takes,
        min_overlap_words=4,
        window_words=100,
        script_text_norm=script_text_norm,
    )
    repeats = [o for o in overlaps if o["type"] == "multi_word_tail_to_head_repeat"]
    stutters = [o for o in overlaps if o["type"] == "boundary_word_stutter"]
    return {
        "item_count": len(items),
        "gaps": gaps,
        "hallucinations": hallucinations,
        "cross_clip_repeats": repeats,
        "boundary_stutters": stutters,
        "clean": not (gaps or hallucinations or repeats or stutters),
    }


def check_structural_invariants(cutlist: dict[str, Any]) -> list[dict[str, Any]]:
    """Verify hard structural invariants: routing, source bounds, record continuity, and fingerprint."""
    hard_failures: list[dict[str, Any]] = []
    events = cutlist.get("events", [])
    expected_fp = compute_revision_fingerprint(cutlist)
    if cutlist.get("revision_fingerprint") and cutlist["revision_fingerprint"] != expected_fp:
        hard_failures.append(
            {
                "type": "stale_revision_fingerprint",
                "expected": expected_fp,
                "actual": cutlist.get("revision_fingerprint"),
            }
        )

    if cutlist.get("timing_version", 1) >= 2:
        from speech_edit_engine.clocks import validate_edit
        try:
            validate_edit(cutlist)
        except (ValueError, KeyError) as exc:
            hard_failures.append({"type": "invalid_timing", "detail": str(exc)})
    prev_rec_out = 0
    for idx, ev in enumerate(events):
        try:
            validate_source_bounds(
                int(ev["src_in"]),
                int(ev["src_out"]),
                int(ev["total_src_frames"]) if ev.get("total_src_frames") is not None else None,
            )
        except Exception as exc:
            hard_failures.append({"type": "illegal_source_bounds", "event_id": ev.get("event_id"), "error": str(exc)})

        rec_in = int(ev.get("rec_in", -1))
        rec_out = int(ev.get("rec_out", -1))
        if rec_in != prev_rec_out or rec_out <= rec_in:
            hard_failures.append(
                {
                    "type": "broken_record_continuity",
                    "event_id": ev.get("event_id"),
                    "expected_rec_in": prev_rec_out,
                    "actual_rec_in": rec_in,
                    "actual_rec_out": rec_out,
                }
            )
        prev_rec_out = rec_out

        if ev.get("a5_channel") is None or ev.get("a5_stream_ordinal") is None:
            hard_failures.append({"type": "invalid_audio_routing", "event_id": ev.get("event_id")})

        # Verify parse_rate succeeds
        parse_rate(ev.get("src_rate", "24000/1001"))

    return hard_failures


def run_audit(
    cutlist_path: str | Path,
    reconstruct_manifest_path: str | Path | None = None,
    existing_findings_path: str | Path | None = None,
    out_findings_path: str | Path | None = None,
    run_parakeet: bool = True,
) -> dict[str, Any]:
    """Run structural invariants and optional Parakeet CUDA verification on reconstructed dialogue."""
    cutlist = read_json(cutlist_path)
    from speech_edit_engine.speech_review import review
    hard_failures = check_structural_invariants(cutlist)
    _, _, pending = review(cutlist)
    hard_failures.extend({"type": "unresolved_speech", "event_id": r.get("take_id"), "details": r} for r in pending)

    findings: list[dict[str, Any]] = []
    if existing_findings_path and Path(existing_findings_path).exists():
        prev = read_json(existing_findings_path)
        findings.extend(prev.get("findings", []))

    for hf in hard_failures:
        findings.append(
            {
                "finding_id": f"F_{len(findings) + 1:04d}",
                "disposition": "unresolved",
                "cue": hf.get("event_id", "CUTLIST"),
                "evidence": hf,
            }
        )

    parakeet_summary: dict[str, Any] | None = None
    if run_parakeet and reconstruct_manifest_path and Path(reconstruct_manifest_path).exists():
        rec_manifest = read_json(reconstruct_manifest_path)
        rec_wav = rec_manifest.get("reconstructed_wav")
        if rec_wav and Path(rec_wav).exists():
            pk = ParakeetBackend(local_files_only=True)
            try:
                pk_res = pk.transcribe_wav_windows(rec_wav, window_sec=25.0, stride_sec=20.0)
            finally:
                pk.unload()

            planned_text = " ".join(ev.get("text", "") for ev in cutlist.get("events", [])).strip()
            heard_text = " ".join(w.get("text", "") for w in pk_res.get("windows", [])).strip()
            sim = round(fuzz.ratio(planned_text.lower(), heard_text.lower()), 2)
            parakeet_summary = {
                "model_id": pk_res["model_id"],
                "dtype": pk_res["dtype"],
                "vram_stats": pk_res["vram_stats"],
                "window_count": len(pk_res["windows"]),
                "planned_vs_heard_similarity": sim,
                "heard_text_preview": heard_text[:400],
            }
            if sim < 80.0:
                findings.append(
                    {
                        "finding_id": f"F_{len(findings) + 1:04d}",
                        "disposition": "listening_pending",
                        "cue": "CONTINUOUS_DIALOGUE",
                        "evidence": {
                            "type": "parakeet_vs_planned_divergence",
                            "similarity": sim,
                        },
                    }
                )

    report = {
        "schema_version": SCHEMA_VERSION,
        "revision_fingerprint": cutlist.get("revision_fingerprint"),
        "hard_failure_count": len(hard_failures),
        "hard_failures": hard_failures,
        "speech_coverage": "unverified" if not cutlist.get("speech_inventory") else ("review" if pending else "accounted"),
        "parakeet_audit": parakeet_summary,
        "listening_status": "machine_reviewed_listening_pending",
        "findings": findings,
    }
    if out_findings_path is not None:
        write_json(out_findings_path, report)
    return report
