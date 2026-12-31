"""Word-anchored motion graphics cue binding, ripple remapping, and presentation gap inspection."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from speech_edit_engine.schemas import read_json, write_json
from speech_edit_engine.timing import record_rate


def _word_rec_in_frame(w: dict[str, Any], fps: float) -> int:
    if "rec_in" in w:
        return int(w["rec_in"])
    return int(round(float(w.get("rec_start_sec", 0.0)) * fps))


def _word_rec_sec(w: dict[str, Any], fps: float) -> tuple[float, float]:
    s = float(w["rec_start_sec"]) if "rec_start_sec" in w else float(w.get("rec_in", 0)) / fps
    e = float(w["rec_end_sec"]) if "rec_end_sec" in w else float(w.get("rec_out", 0)) / fps
    return s, e


def bind_cues_to_words(
    manifest_path: str | Path,
    edited_words_path: str | Path,
    out_path: str | Path | None = None,
) -> dict[str, Any]:
    """Attach nearest `word_id` + frame offset and `assembly_fingerprint` to every cue in `cues_manifest.json`."""
    manifest = read_json(manifest_path)
    ew = read_json(edited_words_path)
    fps = float(manifest.get("fps") or (record_rate(ew) if ew.get("record_fps") else 60))
    words = ew.get("words", [])
    if not words:
        raise ValueError("edited_words.json has no words to anchor cues")

    word_frames = [_word_rec_in_frame(w, fps) for w in words]
    bound_cues: list[dict[str, Any]] = []
    for cue in manifest.get("cues", []):
        c = dict(cue)
        rec_in = int(c.get("rec_in", round(float(c.get("startSec", 0.0)) * fps)))
        best_idx = min(range(len(words)), key=lambda i: abs(word_frames[i] - rec_in))
        w = words[best_idx]
        c["anchor_word_id"] = w["word_id"]
        if w.get("event_id"):
            c["anchor_event_id"] = w["event_id"]
        c["anchor_offset_frames"] = rec_in - word_frames[best_idx]
        bound_cues.append(c)

    out = dict(manifest)
    out["assembly_fingerprint"] = ew.get("revision_fingerprint")
    out["cues"] = bound_cues
    write_json(out_path or manifest_path, out)
    return {"bound_count": len(bound_cues), "assembly_fingerprint": out["assembly_fingerprint"], "out": str(out_path or manifest_path)}


def ripple_cues(
    manifest_path: str | Path,
    new_edited_words_path: str | Path,
    out_path: str | Path | None = None,
    *,
    drop_orphaned: bool = False,
) -> dict[str, Any]:
    """Remap word-anchored cues onto a revised `edited_words.json` without re-rendering `.mov` files."""
    manifest = read_json(manifest_path)
    ew = read_json(new_edited_words_path)
    fps = float(manifest.get("fps") or (record_rate(ew) if ew.get("record_fps") else 60))
    words = ew.get("words", [])

    by_id: dict[str, dict[str, Any]] = {}
    for w in words:
        wid = w.get("word_id")
        if wid and wid not in by_id:
            by_id[wid] = w

    updated: list[dict[str, Any]] = []
    orphaned: list[dict[str, Any]] = []
    shifted = 0
    unchanged = 0

    for cue in manifest.get("cues", []):
        c = dict(cue)
        wid = c.get("anchor_word_id")
        if not wid:
            raise ValueError(f"Cue {c.get('id')} is missing anchor_word_id; run bind-cues first")
        w = by_id.get(wid)
        if w is None:
            orphaned.append({"id": c.get("id"), "anchor_word_id": wid, "old_rec_in": c.get("rec_in")})
            if not drop_orphaned:
                c["orphaned"] = True
                updated.append(c)
            continue

        c.pop("orphaned", None)
        old_rec_in = int(c.get("rec_in", 0))
        dur = int(c.get("duration_frames") or max(1, int(c.get("rec_out", 0)) - old_rec_in))
        new_rec_in = max(0, _word_rec_in_frame(w, fps) + int(c.get("anchor_offset_frames", 0)))
        if new_rec_in != old_rec_in:
            shifted += 1
        else:
            unchanged += 1
        c["rec_in"] = new_rec_in
        c["rec_out"] = new_rec_in + dur
        c["duration_frames"] = dur
        c["startSec"] = round(new_rec_in / fps, 3)
        c["endSec"] = round((new_rec_in + dur) / fps, 3)
        updated.append(c)

    updated.sort(key=lambda x: int(x.get("rec_in", 0)))
    overlaps = [
        {"left": updated[i]["id"], "left_out": updated[i]["rec_out"], "right": updated[i + 1]["id"], "right_in": updated[i + 1]["rec_in"]}
        for i in range(len(updated) - 1)
        if int(updated[i]["rec_out"]) > int(updated[i + 1]["rec_in"])
    ]

    out = dict(manifest)
    out["assembly_fingerprint"] = ew.get("revision_fingerprint")
    out["cues"] = updated
    write_json(out_path or manifest_path, out)
    return {
        "total_cues": len(updated),
        "shifted_count": shifted,
        "unchanged_count": unchanged,
        "orphaned_cues": orphaned,
        "overlaps": overlaps,
        "assembly_fingerprint": out["assembly_fingerprint"],
    }


def inspect_gfx_gaps(
    manifest_path: str | Path,
    edited_words_path: str | Path,
    *,
    min_stretch_sec: float = 3.0,
    total_duration_sec: float | None = None,
) -> dict[str, Any]:
    """Report every uncovered timeline stretch paired with its spoken narration for LLM gap appraisal."""
    manifest = read_json(manifest_path)
    ew = read_json(edited_words_path)
    fps = float(manifest.get("fps") or (record_rate(ew) if ew.get("record_fps") else 60))
    words = ew.get("words", [])
    cues = sorted(
        [c for c in manifest.get("cues", []) if not c.get("orphaned")],
        key=lambda x: int(x.get("rec_in", round(float(x.get("startSec", 0.0)) * fps))),
    )

    word_spans = [(_word_rec_sec(w, fps)[0], _word_rec_sec(w, fps)[1], str(w.get("raw_text", ""))) for w in words]
    end_sec = total_duration_sec if total_duration_sec is not None else (word_spans[-1][1] if word_spans else 0.0)

    intervals: list[tuple[str | None, str | None, float, float]] = []
    if not cues:
        if end_sec >= min_stretch_sec:
            intervals.append((None, None, 0.0, end_sec))
    else:
        first_in = float(cues[0].get("rec_in", round(float(cues[0].get("startSec", 0.0)) * fps))) / fps
        if first_in >= min_stretch_sec:
            intervals.append((None, cues[0]["id"], 0.0, first_in))
        for i in range(len(cues) - 1):
            g0 = float(cues[i].get("rec_out", round(float(cues[i].get("endSec", 0.0)) * fps))) / fps
            g1 = float(cues[i + 1].get("rec_in", round(float(cues[i + 1].get("startSec", 0.0)) * fps))) / fps
            if g1 - g0 >= min_stretch_sec:
                intervals.append((cues[i]["id"], cues[i + 1]["id"], g0, g1))
        last_out = float(cues[-1].get("rec_out", round(float(cues[-1].get("endSec", 0.0)) * fps))) / fps
        if end_sec - last_out >= min_stretch_sec:
            intervals.append((cues[-1]["id"], None, last_out, end_sec))

    stretches: list[dict[str, Any]] = []
    for prev_id, next_id, g0, g1 in intervals:
        spoken = [ws[2] for ws in word_spans if ws[1] >= g0 and ws[0] <= g1]
        text = " ".join(spoken).strip()
        stretches.append(
            {
                "prev_cue": prev_id,
                "next_cue": next_id,
                "start_sec": round(g0, 2),
                "end_sec": round(g1, 2),
                "duration_sec": round(g1 - g0, 2),
                "word_count": len(spoken),
                "has_digits": any(ch.isdigit() for ch in text),
                "spoken_text": text,
            }
        )

    stretches_by_len = sorted(stretches, key=lambda s: s["duration_sec"], reverse=True)
    return {
        "cue_count": len(cues),
        "stretch_count": len(stretches),
        "max_stretch_sec": stretches_by_len[0]["duration_sec"] if stretches_by_len else 0.0,
        "stretches": stretches,
    }
