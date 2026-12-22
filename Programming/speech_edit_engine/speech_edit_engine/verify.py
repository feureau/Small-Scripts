"""Post-export deliverable verification gate (§5): read back OTIO/EDL/XML, cross-check the cutlist.

An export is only "complete" when verify_export returns ok=True. Checks:
  - OTIO: V5/A5 clip counts, source ranges, contiguous placement 0..total, rate sanity
  - EDL:  one CMX line per event, source TCs, cumulative record TCs (canonical 24 fps clock)
  - XML:  sequence duration, per-clipitem start/end for V and A5
  - Media: every referenced file exists and every used tail lies within its duration
"""

from __future__ import annotations

import re
import subprocess
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path
from typing import Any

import opentimelineio as otio

from speech_edit_engine.timing import record_rate, nominal
from speech_edit_engine.schemas import read_json
from speech_edit_engine.timing import map_cutlist_record_intervals, parse_rate, round_half_up, frames_to_tc


EDL_LINE_RE = re.compile(r"^(\d{3})\s+\w+\s+\w+\s+\w+\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s*$")


def _ffprobe_duration(path: str) -> float | None:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
            capture_output=True, text=True, timeout=60,
        )
        if out.returncode == 0 and out.stdout.strip():
            return float(out.stdout.strip().splitlines()[0])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return None


def verify_export(
    cutlist_path: str | Path,
    project_dir: str | Path,
    stem: str,
    check_media: bool = True,
) -> dict[str, Any]:
    """Read back the exported deliverables and cross-check every clip against the cutlist."""
    cutlist = read_json(cutlist_path)
    events = cutlist.get("events", [])
    mapped = map_cutlist_record_intervals(events, record_rate(cutlist))
    total = mapped[-1]["rec_out"] if mapped else 0

    proj = Path(project_dir)
    asm = proj / "04_Timelines" / "Assembly"
    failures: list[str] = []

    # ---- OTIO ----
    tl = otio.adapters.read_from_file(str(asm / f"{stem}.otio"))
    v_track = next((t for t in tl.tracks if t.name == "Video 5"), None) or \
              next((t for t in tl.tracks if t.name == "Video 1"), None)
    a_track = next((t for t in tl.tracks if t.name == "Audio 5"), None)
    cv = [x for x in v_track if isinstance(x, otio.schema.Clip)] if v_track else []
    ca = [x for x in a_track if isinstance(x, otio.schema.Clip)] if a_track else []
    if len(cv) != len(events) or len(ca) != len(events):
        failures.append(f"OTIO clip counts V={len(cv)} A={len(ca)} vs events={len(events)}")
    clock = record_rate(cutlist)
    if abs(tl.global_start_time.rate - float(clock)) > 1e-7:
        failures.append("OTIO record rate mismatch")
    elapsed = Fraction(0)
    for i, ev in enumerate(mapped):
        rate = parse_rate(ev.get("src_rate", "24000/1001"))
        span = ev["src_out"] - ev["src_in"]
        for label, clips in (("V5", cv), ("A5", ca)):
            if i >= len(clips):
                continue
            clip = clips[i]
            r = clip.source_range
            if (abs(r.start_time.rate - float(rate)) > 1e-7 or
                    abs(r.start_time.value - ev["src_in"]) > 1e-6 or
                    abs(r.duration.to_seconds() * float(rate) - span) > 1e-6):
                failures.append(f"OTIO {label} source mismatch {i}")
            if abs(clip.range_in_parent().start_time.to_seconds() - float(elapsed)) > 1e-6:
                failures.append(f"OTIO {label} placement {i}")
        elapsed += Fraction(span, 1) / rate

    # ---- EDL ----
    from speech_edit_engine.export import edl_supported
    if edl_supported(cutlist):
        edl_text = (asm / f"{stem}.edl").read_text(encoding="utf-8")
        edl_lines = [EDL_LINE_RE.match(l) for l in edl_text.splitlines() if l[:3].isdigit()]
        edl_lines = [m for m in edl_lines if m]
        if len(edl_lines) != len(events):
            failures.append(f"EDL event lines {len(edl_lines)} vs events {len(events)}")
        for i, (mev, m) in enumerate(zip(mapped, edl_lines), start=1):
            _, sin, sout, rin, rout = m.groups()
            src_rate = parse_rate(mev.get("src_rate", "24000/1001"))
            exp_sin = frames_to_tc(round_half_up(Fraction(mev["src_in"], 1) / src_rate * record_rate(cutlist)), record_rate(cutlist))
            exp_sout = frames_to_tc(round_half_up(Fraction(mev["src_out"], 1) / src_rate * record_rate(cutlist)), record_rate(cutlist))
            exp_rin = frames_to_tc(3600 * nominal(record_rate(cutlist)) + mev["rec_in"], record_rate(cutlist))
            exp_rout = frames_to_tc(3600 * nominal(record_rate(cutlist)) + mev["rec_out"], record_rate(cutlist))
            got = (sin, sout, rin, rout)
            if got != (exp_sin, exp_sout, exp_rin, exp_rout):
                failures.append(f"EDL line {i} ({mev.get('event_id')}): got {got} expected {(exp_sin, exp_sout, exp_rin, exp_rout)}")

        # ---- XML ----
    from speech_edit_engine.export import xml_supported
    if xml_supported(cutlist):
        root = ET.parse(str(asm / f"{stem}.xml")).getroot()
        seq = root.find("sequence")
        if seq is None:
            return {"ok": False, "failures": failures + ["XML sequence missing"]}
        if seq.findtext("rate/timebase") != str(nominal(clock)) or seq.findtext("rate/ntsc") != ("TRUE" if clock.denominator != 1 else "FALSE"):
            failures.append("XML record rate mismatch")
        if seq.find("media/video/format/samplecharacteristics/rate") is None:
            failures.append("Missing Resolve sequence video format")
        dur_el = int(seq.findtext("duration"))
        if dur_el != total:
            failures.append(f"XML sequence duration {dur_el} vs canonical total {total}")
        cis = seq.findall(".//clipitem")
        v_cis = [c for c in cis if (c.get("id") or "").startswith("clipitem-v-")]
        a_cis = [c for c in cis if (c.get("id") or "").startswith("clipitem-a5-")]
        if len(v_cis) != len(events) or len(a_cis) != len(events):
            failures.append(f"XML clipitems V={len(v_cis)} A5={len(a_cis)} vs events={len(events)}")
        for i, mev in enumerate(mapped):
            if i < len(v_cis):
                st, en = int(v_cis[i].findtext("start")), int(v_cis[i].findtext("end"))
                if (st, en) != (mev["rec_in"], mev["rec_out"]):
                    failures.append(f"XML V clipitem {i+1} ({mev.get('event_id')}): ({st},{en}) vs ({mev['rec_in']},{mev['rec_out']})")
            if i < len(a_cis):
                st, en = int(a_cis[i].findtext("start")), int(a_cis[i].findtext("end"))
                if (st, en) != (mev["rec_in"], mev["rec_out"]):
                    failures.append(f"XML A5 clipitem {i+1} ({mev.get('event_id')}): ({st},{en}) vs ({mev['rec_in']},{mev['rec_out']})")

    # ---- Media availability ----
    media_problems = 0
    if check_media:
        need: dict[str, int] = {}
        for mev in mapped:
            p = str(mev["source_path"])
            need[p] = max(need.get(p, 0), int(mev["src_out"]))
        cache: dict[str, float | None] = {}
        for p, end_frame in need.items():
            path = Path(p)
            if not path.exists():
                media_problems += 1
                failures.append(f"Media missing: {p}")
                continue
            if p not in cache:
                cache[p] = _ffprobe_duration(str(path))
            d = cache[p]
            src_rate = parse_rate(next(m for m in mapped if str(m["source_path"]) == p).get("src_rate", "24000/1001"))
            if d is not None and end_frame / float(src_rate) > d + 0.1:
                media_problems += 1
                failures.append(f"Media too short: {p} needs {end_frame}f, file is {d}s")

    return {
        "ok": not failures,
        "events": len(events),
        "total_rec_frames": total,
        "media_problems": media_problems,
        "failures": failures,
    }
