"""Canonical cutlist revision: declarative changes applied through engine functions only (§4).

Hand-editing cutlist JSON is forbidden: every revision flows through here (or
apply-decisions / refine-seams) so record intervals and the revision fingerprint
are always recomputed canonically by map_cutlist_record_intervals.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from speech_edit_engine.timing import record_rate
from speech_edit_engine.schemas import compute_revision_fingerprint, read_json, write_json
from speech_edit_engine.timing import map_cutlist_record_intervals, validate_source_bounds


def rewrite_cutlist(
    cutlist_path: str | Path,
    changes: dict[str, Any],
    out_path: str | Path,
) -> dict[str, Any]:
    """Apply declarative changes, remap canonical record intervals, refingerprint, and write.

    Supported change keys (all optional):
      remove_events:  [event_id, ...]  - drop events; they move to rejected_takes
      removal_reason: str              - reason recorded for removed events
      set_ranges:     {event_id: {"src_in": int, "src_out": int}}  - retime kept events
      set_text:       {event_id: str} - replace event text
    """
    cutlist = read_json(cutlist_path)
    events: list[dict[str, Any]] = list(cutlist.get("events", []))
    rejected: list[dict[str, Any]] = list(cutlist.get("rejected_takes", []))

    remove_ids = set(changes.get("remove_events", []))
    set_ranges: dict[str, dict[str, Any]] = changes.get("set_ranges", {}) or {}
    set_text: dict[str, str] = changes.get("set_text", {}) or {}

    known = {ev.get("event_id") for ev in events}
    unknown = (remove_ids | set(set_ranges.keys()) | set(set_text.keys())) - known
    if unknown:
        raise ValueError(f"Changes reference unknown event_ids: {sorted(unknown)}")

    kept: list[dict[str, Any]] = []
    removed_count = 0
    retimed_count = 0
    for ev in events:
        eid = ev.get("event_id")
        if eid in remove_ids:
            rejected.append(
                {
                    "take_id": ev.get("take_id"),
                    "source_id": ev.get("source_id"),
                    "src_in": ev.get("src_in"),
                    "src_out": ev.get("src_out"),
                    "text": ev.get("text"),
                    "kind": "removed_by_revision",
                    "reason": changes.get("removal_reason", "removed via rewrite-cutlist"),
                }
            )
            removed_count += 1
            continue
        new_ev = dict(ev)
        if eid in set_ranges:
            rng = set_ranges[eid]
            if "src_in" in rng:
                new_ev["src_in"] = int(rng["src_in"])
            if "src_out" in rng:
                new_ev["src_out"] = int(rng["src_out"])
            validate_source_bounds(new_ev["src_in"], new_ev["src_out"], new_ev.get("total_src_frames"))
            retimed_count += 1
        if eid in set_text:
            new_ev["text"] = set_text[eid]
        kept.append(new_ev)

    # Canonical remap: recomputed record intervals + rate provenance, never inherited.
    mapped = map_cutlist_record_intervals(kept, record_rate(cutlist))

    cutlist["events"] = mapped
    cutlist["rejected_takes"] = rejected
    history = list(cutlist.get("revision_history", []))
    history.append({"changes": changes})
    cutlist["revision_history"] = history
    cutlist["revision_fingerprint"] = compute_revision_fingerprint(cutlist)
    write_json(out_path, cutlist)

    return {
        "event_count": len(mapped),
        "removed_count": removed_count,
        "retimed_count": retimed_count,
        "total_rec_frames": mapped[-1]["rec_out"] if mapped else 0,
        "revision_fingerprint": cutlist["revision_fingerprint"],
        "out": str(out_path),
    }
