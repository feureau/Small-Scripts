"""Validation at CFR media and edit revision boundaries."""
import json
import subprocess
from fractions import Fraction
from pathlib import Path

from speech_edit_engine.schemas import compute_revision_fingerprint, read_json, write_json
from speech_edit_engine.timing import frame_pair, map_cutlist_record_intervals, parse_rate, record_rate, round_half_up


def scan_video(path, rate, time_base):
    """Decode in presentation order. Allow one container tick of timestamp jitter."""
    step = 1 / (parse_rate(rate) * Fraction(time_base))
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_frames",
           "-show_entries", "frame=best_effort_timestamp", "-of", "csv=p=0", str(path)]
    first = previous = None
    count = 0
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) as proc:
        try:
            for row in proc.stdout:
                field = row.split(",", 1)[0].strip()
                if not field:
                    continue
                pts = int(field)
                if first is None:
                    first = pts
                if ((previous is not None and pts <= previous) or
                        abs((pts-first)*step.denominator - count*step.numerator) > step.denominator):
                    raise ValueError(f"Variable or discontinuous timestamps at frame {count} in {path}. "
                                     "Use a verified time-mapped CFR intermediate.")
                previous = pts
                count += 1
        except Exception:
            proc.kill()
            raise
    if proc.returncode or not count:
        raise ValueError(f"Cannot verify decoded frames in {path}")
    return dict(total_src_frames=count, first_pts=first, last_pts=previous, cadence="CFR")


def check_render(path, rate, frames):
    expected = parse_rate(rate)
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]))["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    if parse_rate(video["avg_frame_rate"]) != expected:
        raise ValueError("Encoded rate differs from requested delivery")
    stats = scan_video(path, expected, video["time_base"])
    if stats["total_src_frames"] != frames:
        raise ValueError("Delivery frame count mismatch")
    for stream in streams:
        if stream["codec_type"] == "audio" and "duration" in stream:
            if abs(Fraction(stream["duration"]) - frames / expected) > 1 / expected:
                raise ValueError("Audio duration differs by more than a frame")
    return dict(stats, fps=str(expected), codec=video["codec_name"])


def delivery_plan(doc):
    """Whole-timeline render, with delivery rounding applied once."""
    record = record_rate(doc)
    output = parse_rate(doc.get("output_fps", record))
    frames = doc["events"][-1]["rec_out"]
    return dict(record_fps=frame_pair(record), output_fps=frame_pair(output),
                record_frames=frames, output_frames=round_half_up(frames * output / record),
                primary_source_id=doc.get("primary_source_id"),
                revision_fingerprint=compute_revision_fingerprint(doc))


def reconform(path, rate, output, output_fps=None):
    if Path(output).exists() or Path(output).resolve() == Path(path).resolve():
        raise FileExistsError("Use a fresh output path for reconform")
    doc = read_json(path)
    if not doc.get("events") or any(not e.get("src_rate") for e in doc["events"]):
        raise ValueError("Verified native source rates required")
    parent = compute_revision_fingerprint(doc)
    doc["timing_version"] = 2
    doc["record_fps"] = frame_pair(rate)
    if output_fps is not None:
        doc["output_fps"] = frame_pair(output_fps)
    doc["events"] = map_cutlist_record_intervals(doc["events"], record_rate(doc))
    for key in ("verification", "bridge_audit", "record_origin"):
        doc.pop(key, None)
    doc.setdefault("revision_history", []).append(dict(parent=parent, record_fps=doc["record_fps"]))
    doc["revision_fingerprint"] = compute_revision_fingerprint(doc)
    write_json(output, doc)
    return dict(out=str(output), record_fps=doc["record_fps"], frames=doc["events"][-1]["rec_out"])


def validate_edit(doc, plan=None):
    rate = record_rate(doc)
    if doc.get("timing_version", 1) >= 2:
        if any("src_rate" not in e for e in doc["events"]):
            raise ValueError("Missing source clock")
        if doc.get("revision_fingerprint") not in (None, compute_revision_fingerprint(doc)):
            raise ValueError("Stale cutlist fingerprint")
    if any(Fraction(str(e.get("playback_speed", 1))) != 1 for e in doc["events"]):
        raise ValueError("Bake intentional speed changes with synchronized audio before interchange")
    events = map_cutlist_record_intervals(doc["events"], rate)
    for old, new in zip(doc["events"], events):
        if any(old.get(k) != new[k] for k in ("rec_in", "rec_out")):
            raise ValueError("Stale record positions. Reconform before export.")
    if plan is not None:
        if record_rate(plan) != rate or plan.get("assembly_fingerprint") != compute_revision_fingerprint(doc):
            raise ValueError("B-roll plan belongs to another revision")
        cursor = 0
        for cue in plan["cues"]:
            if not cursor <= cue["rec_in"] < cue["rec_out"] <= events[-1]["rec_out"]:
                raise ValueError("B-roll overlap or out of range")
            if record_rate(cue) != rate:
                raise ValueError("Stale cue rate")
            source = parse_rate(cue.get("src_rate", 24))
            span = (cue["rec_out"]-cue["rec_in"]) * source / rate
            if not 0 <= cue["src_out"] - cue["src_in"] - span < 1:
                raise ValueError("Inconsistent B-roll source coverage")
            if cue["src_in"] < 0 or cue["src_out"] > cue.get("total_src_frames", cue["src_out"]):
                raise ValueError("B-roll source outside native bounds")
            cursor = cue["rec_out"]
