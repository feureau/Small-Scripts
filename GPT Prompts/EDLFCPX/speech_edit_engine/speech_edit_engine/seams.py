"""Acoustic seam refinement, mid-take coalescing, valley-seeking drop bounds, and 3f guard (§3)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np

from speech_edit_engine.timing import record_rate, nominal
from speech_edit_engine.bridges import audit_bridges
from speech_edit_engine.audio_utils import WINDOW_SEC, compute_rms_envelope_5ms, compute_thresholds
from speech_edit_engine.schemas import compute_revision_fingerprint, read_json, write_json
from speech_edit_engine.timing import map_cutlist_record_intervals, parse_rate


def _frame_max_rms(rms_db: np.ndarray, frame_idx: int, fps: float) -> float:
    t0 = frame_idx / fps
    t1 = (frame_idx + 1) / fps
    w0 = max(0, int(math.floor(t0 / WINDOW_SEC)))
    w1 = min(len(rms_db), max(w0 + 1, int(math.ceil(t1 / WINDOW_SEC))))
    if w1 <= w0:
        return -120.0
    return float(np.max(rms_db[w0:w1]))


def _find_deepest_valley_frame(rms_db: np.ndarray, f_start: int, f_end: int, fps: float) -> int:
    if f_end <= f_start:
        return f_start
    best_f = f_start
    best_val = 1e9
    for f in range(f_start, f_end + 1):
        val = _frame_max_rms(rms_db, f, fps)
        if val < best_val:
            best_val = val
            best_f = f
    return best_f


def _walk_to_floor(
    rms_db: np.ndarray,
    start_frame: int,
    direction: int,
    max_walk_frames: int,
    min_f: int,
    max_f: int,
    th_floor: float,
    fps: float,
) -> int:
    """Walk outward from a Whisper word boundary until 5ms RMS drops to room floor."""
    cur = start_frame
    for _ in range(max_walk_frames):
        nxt = cur + direction
        if nxt < min_f or nxt > max_f:
            break
        if _frame_max_rms(rms_db, nxt, fps) <= th_floor + 4.0:
            return nxt
        cur = nxt
    return cur


def refine_seams(
    cutlist_path: str | Path,
    out_cutlist_path: str | Path | None = None,
    max_coalesce_frames: int | None = None,
    pre_roll_frames: int | None = None,
    post_roll_frames: int | None = None,
    sentence_end_post_roll_frames: int | None = None,
) -> dict[str, Any]:
    """Refine cut boundaries using 5 ms full-band RMS, coalesce <=1.20s pauses, and run 3f guard."""
    overrides = pre_roll_frames, post_roll_frames, sentence_end_post_roll_frames
    cutlist = read_json(cutlist_path)
    events = list(cutlist.get("events", []))
    rejected = cutlist.get("rejected_takes", [])
    ext_by_src = {e["source_id"]: e for e in cutlist.get("extractions", [])}

    rms_cache: dict[str, tuple[np.ndarray, dict[str, float]]] = {}
    for src_id, ext in ext_by_src.items():
        fb_wav = ext.get("fullband_wav")
        if fb_wav and Path(fb_wav).exists():
            rms_db, _, _ = compute_rms_envelope_5ms(fb_wav)
            rms_cache[src_id] = (rms_db, compute_thresholds(rms_db))

    # Index rejected intervals per source
    rej_by_src: dict[str, list[tuple[int, int]]] = {}
    for r in rejected:
        rej_by_src.setdefault(r["source_id"], []).append((int(r["src_in"]), int(r["src_out"])))

    # 1. Refine individual event in/out with pre/post handles and valley-seeking drop bounds
    refined: list[dict[str, Any]] = []
    seam_flags: list[dict[str, Any]] = []

    for index, ev in enumerate(events):
        ev = dict(ev)
        src_id = ev["source_id"]
        fps = float(parse_rate(ev.get("src_rate", "24000/1001")))
        def scale(n):
            return max(1, int(n * fps / 24 + .5))
        pre_roll_frames, post_roll_frames, sentence_end_post_roll_frames = (
            n if n is not None else scale(base) for n, base in zip(overrides, (2, 3, 6))
        )
        total_frames = ev.get("total_src_frames")
        src_in = int(ev["src_in"])
        src_out = int(ev["src_out"])

        rej_guard = scale(3)
        valley_win = scale(16)
        rej_overlap = scale(4)
        rejs = rej_by_src.get(src_id, [])
        drop_before = max((r[1] for r in rejs if r[1] <= src_in + rej_overlap), default=None)
        drop_after = min((r[0] for r in rejs if r[0] >= src_out - rej_overlap), default=None)

        is_sentence_end = str(ev.get("text", "")).strip().endswith((".", "?", "!"))
        active_post_roll = sentence_end_post_roll_frames if is_sentence_end else post_roll_frames

        if src_id in rms_cache:
            rms_db, th = rms_cache[src_id]
            th_floor = max(-65.0, th["th_floor_db"])

            # Pre-roll: walk outward past leading consonant onset, then add pre_roll_frames
            min_allowed_in = min(max(src_in, drop_before + 1), drop_before + rej_guard) if drop_before is not None else 0
            onset_in = _walk_to_floor(rms_db, src_in, -1, scale(4), min_allowed_in, src_in, th_floor, fps)
            # Keep the outer recording handle separate from internal pacing.
            lead = pre_roll_frames if index else max(scale(4), pre_roll_frames)
            target_in = max(min_allowed_in, onset_in - lead)
            if drop_before is not None and (src_in - drop_before) <= valley_win and min_allowed_in <= src_in:
                valley_in = _find_deepest_valley_frame(rms_db, min(src_in, drop_before + 2), src_in, fps)
                target_in = max(target_in, valley_in)

            # Post-roll: walk outward past trailing consonant decay, then add sentence/mid post-roll
            max_allowed_out = max(src_in + 1, drop_after - rej_guard) if drop_after is not None else (
                int(total_frames) if total_frames is not None else src_out + active_post_roll
            )
            tail_out = _walk_to_floor(rms_db, src_out, 1, scale(4), src_out, max(src_out, max_allowed_out), th_floor, fps)
            target_out = min(max_allowed_out, tail_out + active_post_roll)
            if drop_after is not None and (drop_after - src_out) <= valley_win and src_out <= max_allowed_out:
                valley_out = _find_deepest_valley_frame(rms_db, src_out, max(src_out, drop_after - 2), fps)
                target_out = min(target_out, valley_out)

            # 3-frame outside-boundary energy guard
            for check_f in range(max(min_allowed_in, target_in - scale(3)), target_in):
                if _frame_max_rms(rms_db, check_f, fps) > (th_floor + 6.0):
                    if drop_before is None or (check_f - drop_before) > rej_guard:
                        target_in = min(target_in, check_f)
                        seam_flags.append(
                            {
                                "event_id": ev["event_id"],
                                "side": "in",
                                "note": "3f_outside_energy_guard_expanded_in",
                                "new_src_in": target_in,
                            }
                        )
                        break

            upper_guard = min(max_allowed_out, target_out + scale(3))
            for check_f in range(target_out, upper_guard):
                if _frame_max_rms(rms_db, check_f, fps) > (th_floor + 6.0):
                    if drop_after is None or (drop_after - check_f) > rej_guard:
                        target_out = max(target_out, check_f + 1)
                        seam_flags.append(
                            {
                                "event_id": ev["event_id"],
                                "side": "out",
                                "note": "3f_outside_energy_guard_expanded_out",
                                "new_src_out": target_out,
                            }
                        )

            src_in = max(0, target_in)
            src_out = max(src_in + 1, target_out)
        else:
            min_fb = min(src_in, drop_before + rej_guard) if drop_before is not None else 0
            src_in = max(min_fb, src_in - pre_roll_frames)
            if total_frames is not None:
                src_out = min(int(total_frames), src_out + active_post_roll)
            else:
                src_out = src_out + active_post_roll

            if drop_after is not None:
                src_out = min(src_out, max(int(ev["src_out"]), drop_after - rej_guard))

        ev["src_in"] = src_in
        ev["src_out"] = src_out
        refined.append(ev)

    from speech_edit_engine.speech_review import protected
    # 2. Coalesce uninterrupted valid spans with <= 29 frames (<= 1.20s) gap
    coalesced: list[dict[str, Any]] = []
    for idx, ev in enumerate(refined):
        if not coalesced:
            coalesced.append(ev)
            continue
        prev = coalesced[-1]
        same_src = prev["source_id"] == ev["source_id"]
        gap_frames = ev["src_in"] - prev["src_out"]
        rejs = rej_by_src.get(ev["source_id"], [])
        raw_prev_out = int(events[idx - 1]["src_out"])
        raw_cur_in = int(events[idx]["src_in"])
        tol = max(1, int(4 * float(parse_rate(ev.get("src_rate", "24000/1001"))) / 24 + 0.5))
        drop_between = any(
            (r[0] >= raw_prev_out - tol and r[1] <= raw_cur_in + tol)
            or (prev["src_out"] <= r[0] < ev["src_in"])
            for r in rejs
        )

        preserve_boundary = protected(prev) or protected(ev)
        if same_src and preserve_boundary and gap_frames < 0:
            # Separate CTA handles may share room tone. Keep each frame only once.
            lo = max(events[idx - 1]["src_out"], ev["src_in"])
            hi = min(events[idx]["src_in"], prev["src_out"])
            if lo > hi:
                raise ValueError("Review overlapping protected speech before seam refinement")
            split = (lo + hi) // 2
            if prev["src_in"] < split < ev["src_out"]:
                prev["src_out"] = ev["src_in"] = split
        limit = max_coalesce_frames
        if limit is None:
            rate = parse_rate(ev.get("src_rate", "24000/1001"))
            limit = 29 if cutlist.get("timing_version", 1) == 1 and nominal(rate) == 24 else int(rate * 6 / 5)

        bridged_speech_gap = False
        if same_src and not drop_between and not preserve_boundary and gap_frames > limit:
            sid = ev["source_id"]
            if sid in rms_cache:
                rate_f = float(parse_rate(ev.get("src_rate", "24000/1001")))
                if 0 < gap_frames <= int(rate_f * 6):
                    rms_db, th = rms_cache[sid]
                    active_f = sum(
                        1 for f in range(prev["src_out"], ev["src_in"])
                        if _frame_max_rms(rms_db, f, rate_f) > (th["th_core_db"] + 6.0)
                    )
                    if active_f >= max(1, int(6 * rate_f / 24 + 0.5)):
                        bridged_speech_gap = True
                        seam_flags.append(
                            {
                                "event_id": prev["event_id"],
                                "side": "bridge",
                                "note": "bridged_untranscribed_speech_gap",
                                "gap_frames": gap_frames,
                            }
                        )

        if same_src and (gap_frames <= limit or bridged_speech_gap) and not drop_between and not preserve_boundary:
            prev["src_out"] = max(prev["src_out"], ev["src_out"])
            prev["text"] = f"{prev['text']} {ev['text']}".strip()
            prev["word_ids"] = list(prev.get("word_ids", [])) + list(ev.get("word_ids", []))
            prev["words"] = list(prev.get("words", [])) + list(ev.get("words", []))
        else:
            coalesced.append(ev)

    for idx, ev in enumerate(coalesced, start=1):
        ev["event_id"] = f"EV_{idx:04d}"

    mapped = map_cutlist_record_intervals(coalesced, record_rate(cutlist))
    cutlist["events"] = mapped
    cutlist["bridge_audit"] = audit_bridges(cutlist)
    cutlist["seam_refinement_flags"] = seam_flags
    cutlist["revision_fingerprint"] = compute_revision_fingerprint(cutlist)

    if out_cutlist_path is not None:
        write_json(out_cutlist_path, cutlist)
    return cutlist
