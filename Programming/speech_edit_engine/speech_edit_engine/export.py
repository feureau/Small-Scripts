"""Export Resolve_OTIO v1.0 .otio, CMX 3600 .edl, FCP7 xmeml v5 .xml, edited_words.json, SRT, and report (§4, §6)."""

from __future__ import annotations

import urllib.parse
import copy
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path
from typing import Any
from xml.dom import minidom

import opentimelineio as otio

from speech_edit_engine.timing import record_rate, frame_pair, nominal
from speech_edit_engine.schemas import SCHEMA_VERSION, compute_revision_fingerprint, read_json, write_json
from speech_edit_engine.timing import (
    frames_to_tc,
    map_cutlist_record_intervals,
    map_word_to_record,
    parse_rate,
    round_half_up,
    sec_to_srt_tc,
)


def _resolve_xml(root, cutlist, cues=()):
    """Resolve FCP7 uses sequence frames for clipitems, native frames for file metadata."""
    clock = record_rate(cutlist)
    seq = root.find("sequence")
    canvas = cutlist.get("canvas", {})
    fmt = ET.SubElement(seq.find("media/video"), "format")
    spec = ET.SubElement(fmt, "samplecharacteristics")
    ET.SubElement(spec, "width").text = str(canvas.get("width", 1920))
    ET.SubElement(spec, "height").text = str(canvas.get("height", 1080))
    ET.SubElement(spec, "pixelaspectratio").text = "square"
    spec.append(copy.deepcopy(seq.find("rate")))
    presenter = 1 if len(seq.findall("media/video/track")) == 1 else 5
    for kind, number, entries in (("video", presenter, cutlist["events"]), ("audio", 5, cutlist["events"]),
                                  ("video", 6, cues), ("audio", 3, cues)):
        items = seq.findall(f"media/{kind}/track[{number}]/clipitem")
        for ci, event in zip(items, entries):
            src = parse_rate(event.get("src_rate", 24))
            total = event.get("total_src_frames") or event["src_out"]
            native = ci.find("file")
            if native.find("rate") is not None:
                ET.SubElement(native, "duration").text = str(total)
                ET.SubElement(native.find("media/video"), "duration").text = str(total)
                tc = ET.SubElement(native, "timecode")
                ET.SubElement(tc, "string").text = event.get("source_timecode", "00:00:00:00")
                ET.SubElement(tc, "displayformat").text = "NDF"
                tc.append(copy.deepcopy(native.find("rate")))
            ci.find("rate/timebase").text = str(nominal(clock))
            ci.find("rate/ntsc").text = _ntsc(clock)
            start = round_half_up(event["src_in"] * clock / src)
            ci.find("in").text = str(start)
            ci.find("out").text = str(start + event["rec_out"] - event["rec_in"])
            ET.SubElement(ci, "enabled").text = "TRUE"
            if ci.find("duration") is None:
                ET.SubElement(ci, "duration")
            ci.find("duration").text = str(round_half_up(total * clock / src))


def xml_supported(cutlist, cues=()):
    rates = [record_rate(cutlist)]
    rates.extend(parse_rate(e.get("src_rate", "24000/1001")) for e in cutlist["events"])
    rates.extend(parse_rate(c.get("src_rate", 24)) for c in cues)
    return all(r.denominator == 1 or r == Fraction(nominal(r)*1000, 1001) for r in rates)


def _ntsc(rate):
    if rate.denominator == 1:
        return "FALSE"
    if rate == Fraction(nominal(rate) * 1000, 1001):
        return "TRUE"
    raise ValueError(f"xmeml cannot represent {rate}")


def _to_rfc_file_uri(path_str: str) -> str:
    resolved = str(Path(path_str).resolve()).replace("\\", "/")
    if not resolved.startswith("/"):
        # Windows path like D:/foo/bar -> file://localhost/D:/foo/bar
        return "file://localhost/" + urllib.parse.quote(resolved, safe=":/")
    return "file://localhost" + urllib.parse.quote(resolved, safe="/")


def export_otio(cutlist: dict[str, Any], out_path: Path, stem: str) -> Path:
    """Export primary Resolve_OTIO v1.0 .otio timeline (V5 or explicit legacy V1, A5 vocals).

    Source ranges are NATIVE frames at the native rate; clips stack contiguously so
    total elapsed time is exact. The integer record clock (rec_in/rec_out)
    governs EDL/XML/SRT timecode, not OTIO clip placement.
    """
    timeline = otio.schema.Timeline(
        name=stem,
        global_start_time=otio.opentime.RationalTime(0.0, float(record_rate(cutlist))),
    )
    timeline.metadata["Resolve_OTIO"] = {"Resolve OTIO Meta Version": "1.0"}

    v1 = otio.schema.Track(name="Video 1", kind=otio.schema.TrackKind.Video)
    v1.enabled = True

    a_tracks: list[otio.schema.Track] = []
    for i in range(1, 7):
        tr = otio.schema.Track(name=f"Audio {i}", kind=otio.schema.TrackKind.Audio)
        tr.enabled = True
        tr.metadata["Resolve_OTIO"] = {"Audio Type": "Mono"}
        a_tracks.append(tr)

    sources_by_id = {s["source_id"]: s for s in cutlist.get("sources", [])}

    for idx, ev in enumerate(cutlist.get("events", []), start=1):
        src_info = sources_by_id.get(ev["source_id"], {})
        v_info = src_info.get("video", {})
        src_rate = parse_rate(ev.get("src_rate", "24000/1001"))
        src_fps_float = float(src_rate)
        total_frames = int(ev.get("total_src_frames") or v_info.get("total_src_frames") or ev["src_out"])

        src_in = int(ev["src_in"])
        src_out = int(ev["src_out"])
        src_dur = src_out - src_in

        avail_range = otio.opentime.TimeRange(
            start_time=otio.opentime.RationalTime(0.0, src_fps_float),
            duration=otio.opentime.RationalTime(float(total_frames), src_fps_float),
        )
        src_range = otio.opentime.TimeRange(
            start_time=otio.opentime.RationalTime(float(src_in), src_fps_float),
            duration=otio.opentime.RationalTime(float(src_dur), src_fps_float),
        )

        media_ref_v = otio.schema.ExternalReference(
            target_url=str(ev["source_path"]),
            available_range=avail_range,
        )
        v_clip = otio.schema.Clip(
            name=f"{Path(ev['source_path']).stem}_{ev['event_id']}",
            media_reference=media_ref_v,
            source_range=src_range,
        )
        v_clip.metadata["Resolve_OTIO"] = {"Link Group ID": idx}
        v1.append(v_clip)

        media_ref_a = otio.schema.ExternalReference(
            target_url=str(ev["source_path"]),
            available_range=avail_range,
        )
        a5_clip = otio.schema.Clip(
            name=f"{Path(ev['source_path']).stem}_{ev['event_id']}_A5",
            media_reference=media_ref_a,
            source_range=src_range,
        )
        a5_clip.metadata["Resolve_OTIO"] = {
            "Link Group ID": idx,
            "Channels": [
                {
                    "Source Channel ID": int(ev.get("a5_channel", 0)),
                    "Source Track ID": int(ev.get("a5_stream_ordinal", 0)),
                }
            ],
        }
        a_tracks[4].append(a5_clip)

    presenter_track = int(cutlist.get("presenter_video_track", 5))
    if presenter_track not in (1, 5):
        raise ValueError("Use standard V5 or explicit legacy V1")
    for i in range(1, presenter_track):
        spacer = otio.schema.Track(name=f"Video {i}", kind=otio.schema.TrackKind.Video)
        spacer.append(otio.schema.Gap(duration=v1.duration()))
        timeline.tracks.append(spacer)
    v1.name = f"Video {presenter_track}"
    timeline.tracks.append(v1)
    for tr in a_tracks:
        timeline.tracks.append(tr)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    from speech_edit_engine.resolve_otio import write_resolve
    write_resolve(timeline, out_path)
    return out_path


def edl_supported(doc):
    rate = record_rate(doc)
    return (xml_supported(doc) and nominal(rate) <= 60 and len(doc["events"]) <= 999
            and (doc.get("timing_version", 1) == 1 or all(
                parse_rate(e["src_rate"]) == rate for e in doc["events"])))


def export_edl(cutlist: dict[str, Any], out_path: Path, stem: str) -> Path:
    """Export CMX 3600 EDL with 01:00:00:00 record TC and 00:00:00:00 source TC."""
    if not edl_supported(cutlist):
        raise ValueError("Unsupported CMX rate or event count")
    lines = [f"TITLE: {stem}", "FCM: NON-DROP FRAME", ""]
    rec_offset = nominal(record_rate(cutlist)) * 3600

    events = cutlist.get("events", [])
    # Canonical record positions recomputed from elapsed seconds (project record clock);
    # cutlist rec fields are cross-checked, never trusted.
    mapped = map_cutlist_record_intervals(events, record_rate(cutlist))
    for idx, (ev, mev) in enumerate(zip(events, mapped), start=1):
        src_rate = parse_rate(ev.get("src_rate", "24000/1001"))
        t_in_sec = Fraction(int(ev["src_in"]), 1) / src_rate
        t_out_sec = Fraction(int(ev["src_out"]), 1) / src_rate
        src_tc_in = frames_to_tc(round_half_up(t_in_sec * record_rate(cutlist)), record_rate(cutlist))
        src_tc_out = frames_to_tc(round_half_up(t_out_sec * record_rate(cutlist)), record_rate(cutlist))
        if "rec_in" in ev and (int(ev["rec_in"]) != mev["rec_in"] or int(ev.get("rec_out", mev["rec_out"])) != mev["rec_out"]):
            raise ValueError(
                f"{ev.get('event_id', idx)}: cutlist rec=[{ev['rec_in']}, {ev.get('rec_out')}] but canonical "
                f"record interval is [{mev['rec_in']}, {mev['rec_out']}); regenerate the cutlist via "
                "rewrite-cutlist (never hand-edit record fields)"
            )
        rec_tc_in = frames_to_tc(rec_offset + mev["rec_in"], record_rate(cutlist))
        rec_tc_out = frames_to_tc(rec_offset + mev["rec_out"], record_rate(cutlist))

        src_path = str(ev["source_path"])
        lines.append(f"{idx:03d}  AX       B     C        {src_tc_in} {src_tc_out} {rec_tc_in} {rec_tc_out}")
        lines.append(f"* FROM CLIP NAME: {Path(src_path).name}")
        lines.append(f"* SOURCE FILE: {src_path}")
        lines.append("")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def export_xml(cutlist: dict[str, Any], out_path: Path, stem: str) -> Path:
    """Export companion FCP7 xmeml v5 XML with <enabled>/<locked> strictly at track bottom."""
    events = cutlist.get("events", [])
    sources_by_id = {s["source_id"]: s for s in cutlist.get("sources", [])}
    mapped = map_cutlist_record_intervals(events, record_rate(cutlist))
    total_rec_frames = mapped[-1]["rec_out"] if mapped else 0

    root = ET.Element("xmeml", version="5")
    seq = ET.SubElement(root, "sequence", id="sequence-1")
    ET.SubElement(seq, "name").text = stem
    ET.SubElement(seq, "duration").text = str(total_rec_frames)

    rate = ET.SubElement(seq, "rate")
    ET.SubElement(rate, "timebase").text = str(nominal(record_rate(cutlist)))
    ET.SubElement(rate, "ntsc").text = _ntsc(record_rate(cutlist))

    tc = ET.SubElement(seq, "timecode")
    tc_rate = ET.SubElement(tc, "rate")
    ET.SubElement(tc_rate, "timebase").text = str(nominal(record_rate(cutlist)))
    ET.SubElement(tc_rate, "ntsc").text = _ntsc(record_rate(cutlist))
    ET.SubElement(tc, "string").text = "01:00:00:00"
    ET.SubElement(tc, "frame").text = str(nominal(record_rate(cutlist)) * 3600)
    ET.SubElement(tc, "displayformat").text = "NDF"

    media = ET.SubElement(seq, "media")
    video = ET.SubElement(media, "video")
    v_track = ET.SubElement(video, "track")

    audio = ET.SubElement(media, "audio")
    a_tracks = [ET.SubElement(audio, "track") for _ in range(6)]

    defined_files: set[str] = set()

    for idx, ev in enumerate(events, start=1):
        src_info = sources_by_id.get(ev["source_id"], {})
        v_info = src_info.get("video", {})
        src_rate = parse_rate(ev.get("src_rate", "24000/1001"))

        total_src_frames = int(ev.get("total_src_frames") or v_info.get("total_src_frames") or ev["src_out"])
        total_ch = int(src_info.get("total_embedded_audio_channels") or 2)

        t_in_sec = Fraction(int(ev["src_in"]), 1) / src_rate
        t_out_sec = Fraction(int(ev["src_out"]), 1) / src_rate
        native_in = int(ev["src_in"])
        native_out = int(ev["src_out"])

        file_id = f"file-{ev['source_id']}"
        v_clip_id = f"clipitem-v-{idx}"
        a_clip_id = f"clipitem-a5-{idx}"

        v_ci = ET.SubElement(v_track, "clipitem", id=v_clip_id)
        ET.SubElement(v_ci, "name").text = Path(ev["source_path"]).name
        ET.SubElement(v_ci, "duration").text = str(total_src_frames)
        ci_rate = ET.SubElement(v_ci, "rate")
        ET.SubElement(ci_rate, "timebase").text = str(nominal(src_rate))
        ET.SubElement(ci_rate, "ntsc").text = _ntsc(src_rate)
        mev = mapped[idx - 1]
        if "rec_in" in ev and (int(ev["rec_in"]) != mev["rec_in"] or int(ev.get("rec_out", mev["rec_out"])) != mev["rec_out"]):
            raise ValueError(
                f"{ev.get('event_id', idx)}: cutlist rec=[{ev['rec_in']}, {ev.get('rec_out')}] but canonical "
                f"record interval is [{mev['rec_in']}, {mev['rec_out']}); regenerate the cutlist via "
                "rewrite-cutlist (never hand-edit record fields)"
            )
        ET.SubElement(v_ci, "start").text = str(mev["rec_in"])
        ET.SubElement(v_ci, "end").text = str(mev["rec_out"])
        ET.SubElement(v_ci, "in").text = str(native_in)
        ET.SubElement(v_ci, "out").text = str(native_out)

        if file_id not in defined_files:
            defined_files.add(file_id)
            f_el = ET.SubElement(v_ci, "file", id=file_id)
            ET.SubElement(f_el, "name").text = Path(ev["source_path"]).name
            ET.SubElement(f_el, "pathurl").text = _to_rfc_file_uri(ev["source_path"])
            f_rate = ET.SubElement(f_el, "rate")
            ET.SubElement(f_rate, "timebase").text = str(nominal(src_rate))
            ET.SubElement(f_rate, "ntsc").text = _ntsc(src_rate)
            f_med = ET.SubElement(f_el, "media")
            ET.SubElement(f_med, "video")
            f_aud = ET.SubElement(f_med, "audio")
            ET.SubElement(f_aud, "channelcount").text = str(total_ch)
        else:
            ET.SubElement(v_ci, "file", id=file_id)

        link_v = ET.SubElement(v_ci, "link")
        ET.SubElement(link_v, "linkclipref").text = a_clip_id
        ET.SubElement(link_v, "mediatype").text = "audio"
        ET.SubElement(link_v, "trackindex").text = "5"

        # Audio 5 clipitem
        a_ci = ET.SubElement(a_tracks[4], "clipitem", id=a_clip_id)
        ET.SubElement(a_ci, "name").text = Path(ev["source_path"]).name
        a_ci.append(copy.deepcopy(ci_rate))
        ET.SubElement(a_ci, "start").text = str(mev["rec_in"])
        ET.SubElement(a_ci, "end").text = str(mev["rec_out"])
        ET.SubElement(a_ci, "in").text = str(native_in)
        ET.SubElement(a_ci, "out").text = str(native_out)
        ET.SubElement(a_ci, "file", id=file_id)
        st = ET.SubElement(a_ci, "sourcetrack")
        ET.SubElement(st, "mediatype").text = "audio"
        ET.SubElement(st, "trackindex").text = str(int(ev.get("a5_embedded_channel", 1)))
        link_a = ET.SubElement(a_ci, "link")
        ET.SubElement(link_a, "linkclipref").text = v_clip_id
        ET.SubElement(link_a, "mediatype").text = "video"
        ET.SubElement(link_a, "trackindex").text = "1"

    # Critical: <enabled> and <locked> at the END of every <track>
    ET.SubElement(v_track, "enabled").text = "TRUE"
    ET.SubElement(v_track, "locked").text = "FALSE"
    for tr in a_tracks:
        ET.SubElement(tr, "enabled").text = "TRUE"
        ET.SubElement(tr, "locked").text = "FALSE"

    _resolve_xml(root, cutlist)
    xml_bytes = minidom.parseString(ET.tostring(root, encoding="utf-8")).toprettyxml(indent="  ", encoding="utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(xml_bytes.replace(b"<xmeml ", b"<!DOCTYPE xmeml>\n<xmeml ", 1))
    return out_path



def export_broll_otio(
    plan: dict[str, Any],
    cutlist: dict[str, Any],
    out_path: str | Path,
    stem: str,
) -> dict[str, Any]:
    """Export the partial B-roll intercut timeline: V5 camera (from cutlist) + V6 cutaways
    with gaps + A3 linked source audio (5.1 channel map) + A5 narration (from cutlist).

    Record positions are integer record frames taken from the plan (verified against
    edited_words.json anchors). V6/A3 use the same Link Group ID so Resolve links them.
    """
    cues = sorted(plan.get("cues", []), key=lambda c: int(c["rec_in"]))
    from speech_edit_engine.clocks import validate_edit
    validate_edit(cutlist, plan)
    events = cutlist.get("events", [])
    sources_by_id = {s["source_id"]: s for s in cutlist.get("sources", [])}
    mapped = map_cutlist_record_intervals(events, record_rate(cutlist))
    total_rec_frames = mapped[-1]["rec_out"] if mapped else 0

    timeline = otio.schema.Timeline(name=stem, global_start_time=otio.opentime.RationalTime(0.0, float(record_rate(cutlist))))
    timeline.metadata["Resolve_OTIO"] = {"Resolve OTIO Meta Version": "1.0"}

    def _track(name: str, kind) -> otio.schema.Track:
        tr = otio.schema.Track(name=name, kind=kind)
        tr.enabled = True
        return tr

    v_tracks = {i: _track(f"Video {i}", otio.schema.TrackKind.Video) for i in range(1, 7)}
    a_tracks = {i: _track(f"Audio {i}", otio.schema.TrackKind.Audio) for i in range(1, 7)}
    for tr in a_tracks.values():
        tr.metadata["Resolve_OTIO"] = {"Audio Type": "Mono"}
    a_tracks[3].metadata["Resolve_OTIO"] = {"Audio Type": "5.1"}

    # --- V5 camera + A5 narration on the canonical project record clock ---
    # Source ranges are expressed as ELAPSED TIME (native frames / native rate),
    # so every track shares one timebase and clips stay contiguous.
    for idx, ev in enumerate(events, start=1):
        src_info = sources_by_id.get(ev["source_id"], {})
        src_rate = parse_rate(ev.get("src_rate", "24000/1001"))
        src_fps = float(src_rate)
        total_frames = int(ev.get("total_src_frames") or src_info.get("video", {}).get("total_src_frames") or ev["src_out"])
        src_in, src_out = int(ev["src_in"]), int(ev["src_out"])
        mev = mapped[idx - 1]
        avail = otio.opentime.TimeRange(otio.opentime.RationalTime(0.0, src_fps), otio.opentime.RationalTime(float(total_frames), src_fps))
        # Express native source offsets in record units, retaining subframes.
        # Camera plays 1:1, so the clip's timeline duration equals the canonical
        # record duration (rec_dur_frames) exactly — no fractional-second truncation.
        rec_dur = mev["rec_out"] - mev["rec_in"]
        sr = otio.opentime.TimeRange(
            otio.opentime.RationalTime(float(src_in) / src_fps * float(record_rate(cutlist)), float(record_rate(cutlist))),
            otio.opentime.RationalTime(float(rec_dur), float(record_rate(cutlist))),
        )
        gap_dur = mev["rec_in"] - (mapped[idx - 2]["rec_out"] if idx >= 2 else 0)
        if gap_dur > 0:
            g = otio.opentime.RationalTime(float(gap_dur), float(record_rate(cutlist)))
            v_tracks[5].append(otio.schema.Gap(duration=g))
            a_tracks[5].append(otio.schema.Gap(duration=g))
        v_clip = otio.schema.Clip(name=f"{Path(ev['source_path']).stem}_{ev['event_id']}",
                                  media_reference=otio.schema.ExternalReference(target_url=str(ev["source_path"]), available_range=avail),
                                  source_range=sr)
        v_clip.metadata["Resolve_OTIO"] = {"Link Group ID": idx}
        v_tracks[5].append(v_clip)
        a_clip = otio.schema.Clip(name=f"{Path(ev['source_path']).stem}_{ev['event_id']}_A5",
                                  media_reference=otio.schema.ExternalReference(target_url=str(ev["source_path"]), available_range=avail),
                                  source_range=sr)
        a_clip.metadata["Resolve_OTIO"] = {"Link Group ID": idx, "Channels": [
            {"Source Channel ID": int(ev.get("a5_channel", 0)), "Source Track ID": int(ev.get("a5_stream_ordinal", 0))}]}
        a_tracks[5].append(a_clip)

    # --- V6 cutaways + A3 linked audio with gaps ---
    BROLL_BASE_GROUP = 1000  # keep B-roll link groups out of camera group ids
    prev = 0
    for cue in cues:
        rec_in, rec_out = int(cue["rec_in"]), int(cue["rec_out"])
        src_rate = parse_rate(cue.get("src_rate", 24))
        src_in, src_out = int(cue["src_in"]), int(cue["src_out"])
        if rec_in < prev:
            raise ValueError(f"cue {cue['cue_idx']}: rec_in {rec_in} precedes previous cutaway end {prev}")
        if rec_in > prev:
            gap = otio.opentime.RationalTime(float(rec_in - prev), float(record_rate(cutlist)))
            v_tracks[6].append(otio.schema.Gap(duration=gap))
            a_tracks[3].append(otio.schema.Gap(duration=gap))
        group = BROLL_BASE_GROUP + int(cue["cue_idx"])
        clock = float(record_rate(cutlist))
        ref = otio.schema.ExternalReference(
            target_url=str(cue["source_path"]),
            available_range=otio.opentime.TimeRange(
                otio.opentime.RationalTime(0, float(src_rate)),
                otio.opentime.RationalTime(float(cue.get("total_src_frames", src_out)), float(src_rate))))
        sr = otio.opentime.TimeRange(
            otio.opentime.RationalTime(src_in * clock / float(src_rate), clock),
            otio.opentime.RationalTime(rec_out - rec_in, clock),
        )
        v_clip = otio.schema.Clip(name=f"{Path(cue['source_path']).stem}_CUE{int(cue['cue_idx']):02d}",
                                  media_reference=ref, source_range=sr)
        v_clip.metadata["Resolve_OTIO"] = {"Link Group ID": group}
        v_tracks[6].append(v_clip)
        a_clip = otio.schema.Clip(name=f"{Path(cue['source_path']).stem}_CUE{int(cue['cue_idx']):02d}_A3",
                                  media_reference=ref, source_range=sr)
        a_clip.metadata["Resolve_OTIO"] = {"Link Group ID": group, "Channels": [
            {"Source Channel ID": c, "Source Track ID": 0} for c in range(6)]}
        a_tracks[3].append(a_clip)
        prev = rec_out

    # trailing gap to timeline end on V6/A3
    if prev < total_rec_frames:
        v_tracks[6].append(otio.schema.Gap(duration=otio.opentime.RationalTime(float(total_rec_frames - prev), float(record_rate(cutlist)))))
        a_tracks[3].append(otio.schema.Gap(duration=otio.opentime.RationalTime(float(total_rec_frames - prev), float(record_rate(cutlist)))))

    for i in range(1, 7):
        timeline.tracks.append(v_tracks[i])
    for i in range(1, 7):
        timeline.tracks.append(a_tracks[i])

    from speech_edit_engine.resolve_otio import write_resolve
    info = write_resolve(timeline, out_path)
    return {"otio": str(out_path), **info, "cue_count": len(cues), "total_rec_frames": total_rec_frames}


def export_broll_xml(
    plan: dict[str, Any],
    cutlist: dict[str, Any],
    out_path: str | Path,
    stem: str,
) -> Path:
    """FCP7 xmeml v5 companion for the partial B-roll intercut timeline.

    Tracks: V5 camera + V6 cutaways (video), A3 B-roll source audio (5.1) + A5
    narration. <enabled>/<locked> appended at the END of every <track>.
    """
    cues = sorted(plan.get("cues", []), key=lambda c: int(c["rec_in"]))
    from speech_edit_engine.clocks import validate_edit
    validate_edit(cutlist, plan)
    events = cutlist.get("events", [])
    sources_by_id = {s["source_id"]: s for s in cutlist.get("sources", [])}
    mapped = map_cutlist_record_intervals(events, record_rate(cutlist))
    total_rec_frames = mapped[-1]["rec_out"] if mapped else 0

    root = ET.Element("xmeml", version="5")
    seq = ET.SubElement(root, "sequence", id="sequence-1")
    ET.SubElement(seq, "name").text = stem
    ET.SubElement(seq, "duration").text = str(total_rec_frames)
    rate = ET.SubElement(seq, "rate")
    ET.SubElement(rate, "timebase").text = str(nominal(record_rate(cutlist)))
    ET.SubElement(rate, "ntsc").text = _ntsc(record_rate(cutlist))
    tc = ET.SubElement(seq, "timecode")
    tc_rate = ET.SubElement(tc, "rate")
    ET.SubElement(tc_rate, "timebase").text = str(nominal(record_rate(cutlist)))
    ET.SubElement(tc_rate, "ntsc").text = _ntsc(record_rate(cutlist))
    ET.SubElement(tc, "string").text = "01:00:00:00"
    ET.SubElement(tc, "frame").text = str(nominal(record_rate(cutlist)) * 3600)
    ET.SubElement(tc, "displayformat").text = "NDF"

    media = ET.SubElement(seq, "media")
    video = ET.SubElement(media, "video")
    v_tracks = {i: ET.SubElement(video, "track") for i in range(1, 7)}
    audio = ET.SubElement(media, "audio")
    a_tracks = {i: ET.SubElement(audio, "track") for i in range(1, 7)}

    defined_files: set[str] = set()

    def _define_file(parent, file_id: str, path_str: str, total_ch: int, src_rate) -> None:
        if file_id in defined_files:
            ET.SubElement(parent, "file", id=file_id)
            return
        defined_files.add(file_id)
        f_el = ET.SubElement(parent, "file", id=file_id)
        ET.SubElement(f_el, "name").text = Path(path_str).name
        ET.SubElement(f_el, "pathurl").text = _to_rfc_file_uri(path_str)
        f_rate = ET.SubElement(f_el, "rate")
        ET.SubElement(f_rate, "timebase").text = str(nominal(src_rate))
        ET.SubElement(f_rate, "ntsc").text = _ntsc(src_rate)
        f_med = ET.SubElement(f_el, "media")
        ET.SubElement(f_med, "video")
        f_aud = ET.SubElement(f_med, "audio")
        ET.SubElement(f_aud, "channelcount").text = str(total_ch)

    # --- V5 camera + A5 narration ---
    for idx, ev in enumerate(events, start=1):
        src_info = sources_by_id.get(ev["source_id"], {})
        src_rate = parse_rate(ev.get("src_rate", "24000/1001"))
        total_src_frames = int(ev.get("total_src_frames") or src_info.get("video", {}).get("total_src_frames") or ev["src_out"])
        total_ch = int(src_info.get("total_embedded_audio_channels") or 2)
        t_in = Fraction(int(ev["src_in"]), 1) / src_rate
        t_out = Fraction(int(ev["src_out"]), 1) / src_rate
        native_in = int(ev["src_in"])
        native_out = int(ev["src_out"])
        mev = mapped[idx - 1]
        file_id = f"file-{ev['source_id']}"
        v_id, a_id = f"clipitem-v5-{idx}", f"clipitem-a5-{idx}"

        v_ci = ET.SubElement(v_tracks[5], "clipitem", id=v_id)
        ET.SubElement(v_ci, "name").text = Path(ev["source_path"]).name
        ET.SubElement(v_ci, "duration").text = str(total_src_frames)
        ci_rate = ET.SubElement(v_ci, "rate")
        ET.SubElement(ci_rate, "timebase").text = str(nominal(src_rate))
        ET.SubElement(ci_rate, "ntsc").text = _ntsc(src_rate)
        ET.SubElement(v_ci, "start").text = str(mev["rec_in"])
        ET.SubElement(v_ci, "end").text = str(mev["rec_out"])
        ET.SubElement(v_ci, "in").text = str(native_in)
        ET.SubElement(v_ci, "out").text = str(native_out)
        _define_file(v_ci, file_id, ev["source_path"], total_ch, src_rate)
        lv = ET.SubElement(v_ci, "link")
        ET.SubElement(lv, "linkclipref").text = a_id
        ET.SubElement(lv, "mediatype").text = "audio"
        ET.SubElement(lv, "trackindex").text = "5"

        a_ci = ET.SubElement(a_tracks[5], "clipitem", id=a_id)
        ET.SubElement(a_ci, "name").text = Path(ev["source_path"]).name
        a_ci.append(copy.deepcopy(ci_rate))
        ET.SubElement(a_ci, "start").text = str(mev["rec_in"])
        ET.SubElement(a_ci, "end").text = str(mev["rec_out"])
        ET.SubElement(a_ci, "in").text = str(native_in)
        ET.SubElement(a_ci, "out").text = str(native_out)
        ET.SubElement(a_ci, "file", id=file_id)
        st = ET.SubElement(a_ci, "sourcetrack")
        ET.SubElement(st, "mediatype").text = "audio"
        ET.SubElement(st, "trackindex").text = str(int(ev.get("a5_embedded_channel", 1)))
        la = ET.SubElement(a_ci, "link")
        ET.SubElement(la, "linkclipref").text = v_id
        ET.SubElement(la, "mediatype").text = "video"
        ET.SubElement(la, "trackindex").text = "5"

    # --- V6 cutaways + A3 linked audio ---
    BROLL_BASE_GROUP = 1000
    for cue in cues:
        n = int(cue["cue_idx"])
        rec_in, rec_out = int(cue["rec_in"]), int(cue["rec_out"])
        src_rate = parse_rate(cue.get("src_rate", 24))
        src_in, src_out = int(cue["src_in"]), int(cue["src_out"])
        file_id = f"file-broll-{n:02d}"
        v_id, a_id = f"clipitem-v6-{n:02d}", f"clipitem-a3-{n:02d}"

        v_ci = ET.SubElement(v_tracks[6], "clipitem", id=v_id)
        ET.SubElement(v_ci, "name").text = Path(cue["source_path"]).name
        ET.SubElement(v_ci, "duration").text = str(src_out - src_in)
        ci_rate = ET.SubElement(v_ci, "rate")
        ET.SubElement(ci_rate, "timebase").text = str(nominal(src_rate))
        ET.SubElement(ci_rate, "ntsc").text = _ntsc(src_rate)
        ET.SubElement(v_ci, "start").text = str(rec_in)
        ET.SubElement(v_ci, "end").text = str(rec_out)
        ET.SubElement(v_ci, "in").text = str(src_in)
        ET.SubElement(v_ci, "out").text = str(src_out)
        _define_file(v_ci, file_id, cue["source_path"], 6, src_rate)
        lv = ET.SubElement(v_ci, "link")
        ET.SubElement(lv, "linkclipref").text = a_id
        ET.SubElement(lv, "mediatype").text = "audio"
        ET.SubElement(lv, "trackindex").text = "3"

        a_ci = ET.SubElement(a_tracks[3], "clipitem", id=a_id)
        ET.SubElement(a_ci, "name").text = Path(cue["source_path"]).name
        a_ci.append(copy.deepcopy(ci_rate))
        ET.SubElement(a_ci, "start").text = str(rec_in)
        ET.SubElement(a_ci, "end").text = str(rec_out)
        ET.SubElement(a_ci, "in").text = str(src_in)
        ET.SubElement(a_ci, "out").text = str(src_out)
        ET.SubElement(a_ci, "file", id=file_id)
        st = ET.SubElement(a_ci, "sourcetrack")
        ET.SubElement(st, "mediatype").text = "audio"
        ET.SubElement(st, "trackindex").text = "1"
        la = ET.SubElement(a_ci, "link")
        ET.SubElement(la, "linkclipref").text = v_id
        ET.SubElement(la, "mediatype").text = "video"
        ET.SubElement(la, "trackindex").text = "6"

    # <enabled>/<locked> at END of every track
    for i in range(1, 7):
        ET.SubElement(v_tracks[i], "enabled").text = "TRUE"
        ET.SubElement(v_tracks[i], "locked").text = "FALSE"
        ET.SubElement(a_tracks[i], "enabled").text = "TRUE"
        ET.SubElement(a_tracks[i], "locked").text = "FALSE"

    _resolve_xml(root, cutlist, cues)
    xml_bytes = minidom.parseString(ET.tostring(root, encoding="utf-8")).toprettyxml(indent="  ", encoding="utf-8")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(xml_bytes.replace(b"<xmeml ", b"<!DOCTYPE xmeml>\n<xmeml ", 1))
    return out_path

def export_edited_words_and_srt(
    cutlist: dict[str, Any],
    out_words_path: Path,
    out_srt_path: Path,
) -> dict[str, Any]:
    """Derive edited_words.json and [MY EDIT SRT] from the final same-revision cutlist."""
    edited_words: list[dict[str, Any]] = []
    for ev in cutlist.get("events", []):
        src_rate = parse_rate(ev.get("src_rate", "24000/1001"))
        t_src_in = Fraction(int(ev["src_in"]), 1) / src_rate
        speed = Fraction(str(ev.get("playback_speed", "1")))

        for w in ev.get("words", []):
            mapped = map_word_to_record(
                word_start_sec=w["start_sec"],
                word_end_sec=w["end_sec"],
                t_source_in_sec=t_src_in,
                rec_in=int(ev["rec_in"]),
                rec_out=int(ev["rec_out"]),
                playback_speed=speed, record_fps=record_rate(cutlist),
            )
            edited_words.append(
                {
                    "word_id": w["word_id"],
                    "event_id": ev["event_id"],
                    "source_id": ev["source_id"],
                    "raw_text": w["raw_text"],
                    "normalized_text": w.get("normalized_text", w["raw_text"].lower()),
                    "src_start_sec": w["start_sec"],
                    "src_end_sec": w["end_sec"],
                    **mapped,
                }
            )

    payload = {
        "schema_version": SCHEMA_VERSION,
        "revision_fingerprint": cutlist.get("revision_fingerprint"),
        "record_fps": frame_pair(record_rate(cutlist)),
        "word_count": len(edited_words),
        "words": edited_words,
    }
    write_json(out_words_path, payload)

    # Group edited_words into clean SRT cues (max ~10 words or sentence punctuation)
    srt_lines: list[str] = []
    cue_idx = 1
    buf: list[dict[str, Any]] = []
    for w in edited_words:
        buf.append(w)
        if len(buf) >= 10 or w["raw_text"].strip().endswith((".", "?", "!")):
            t0 = sec_to_srt_tc(float(buf[0]["rec_start_sec"]))
            t1 = sec_to_srt_tc(float(buf[-1]["rec_end_sec"]))
            text = " ".join(x["raw_text"] for x in buf)
            srt_lines.extend([str(cue_idx), f"{t0} --> {t1}", text, ""])
            cue_idx += 1
            buf = []
    if buf:
        t0 = sec_to_srt_tc(float(buf[0]["rec_start_sec"]))
        t1 = sec_to_srt_tc(float(buf[-1]["rec_end_sec"]))
        text = " ".join(x["raw_text"] for x in buf)
        srt_lines.extend([str(cue_idx), f"{t0} --> {t1}", text, ""])

    out_srt_path.parent.mkdir(parents=True, exist_ok=True)
    out_srt_path.write_text("\n".join(srt_lines), encoding="utf-8")
    return payload


def export_edit_report(cutlist: dict[str, Any], out_report_path: Path, stem: str) -> Path:
    """Write human-readable edit_report.md with an explicit verification-status block."""
    events = cutlist.get("events", [])
    rejected = cutlist.get("rejected_takes", [])

    ver = cutlist.get("verification", {}) or {}
    asr_ran = ver.get("asr_verification", "not run")
    verified_items = ver.get("verified", []) or []
    skipped_items = ver.get("skipped", []) or []
    lines = [
        f"# Edit Report: {stem}",
        "",
        f"- **Revision Fingerprint:** `{cutlist.get('revision_fingerprint')}`",
        f"- **Kept Events:** {len(events)}",
        f"- **Rejected Takes:** {len(rejected)}",
        "",
        "## Verification Status",
        "",
        f"- **Independent ASR verification:** {asr_ran}",
    ]
    for item in verified_items:
        lines.append(f"- [x] {item}")
    for item in skipped_items:
        lines.append(f"- [ ] {item} — PENDING")
    lines.extend([
        "",
        "_This block is regenerated from the cutlist `verification` key on every export. "
        "An export is not final until independent ASR verification has run and findings are resolved._",
        "",
        "## Kept Events",
        "",
        "| Event | Source | Src In..Out | Rec In..Out (record frames) | Text |",
        "|---|---|---|---|---|",
    ])
    for ev in events:
        lines.append(
            f"| {ev['event_id']} | {ev['source_id']} | {ev['src_in']}..{ev['src_out']} | "
            f"{ev['rec_in']}..{ev['rec_out']} | {ev.get('text', '')[:80]} |"
        )

    lines.extend(["", "## Dropped Retakes / False Starts", ""])
    for r in rejected:
        lines.append(f"- **{r['take_id']}** ({r['source_id']} {r['src_in']}..{r['src_out']}): {r.get('reason')} — _{r.get('text', '')}_")

    lines.extend(["", "## Spoken Slips / Optional Re-Record Callouts", "", "_None logged yet (listening pending)._", ""])
    out_report_path.parent.mkdir(parents=True, exist_ok=True)
    out_report_path.write_text("\n".join(lines), encoding="utf-8")
    return out_report_path


def export_all(
    cutlist_path: str | Path,
    project_dir: str | Path,
    stem: str,
    verification: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Regenerate OTIO, EDL, XML, edited_words.json, SRT, and edit_report.md from one cutlist revision.

    After writing, the deliverables are read back and cross-checked against the cutlist
    (verify_export gate); a failure raises instead of reporting success.
    """
    cutlist = read_json(cutlist_path)
    from speech_edit_engine.clocks import validate_edit
    validate_edit(cutlist)
    if verification is not None:
        cutlist["verification"] = verification
    cutlist["revision_fingerprint"] = compute_revision_fingerprint(cutlist)

    proj = Path(project_dir)
    asm_dir = proj / "04_Timelines" / "Assembly"
    tr_dir = proj / "03_Transcripts"

    from speech_edit_engine.speech_review import write_review, review
    qa = write_review(cutlist, tr_dir / "QA" / stem)
    otio_path = export_otio(cutlist, asm_dir / f"{stem}.otio", stem)
    edl_path = export_edl(cutlist, asm_dir / f"{stem}.edl", stem) if edl_supported(cutlist) else None
    xml_path = export_xml(cutlist, asm_dir / f"{stem}.xml", stem) if xml_supported(cutlist) else None
    words_path = tr_dir / "edited_words.json"
    srt_path = tr_dir / f"{stem}_edited_timeline.srt"
    export_edited_words_and_srt(cutlist, words_path, srt_path)
    report_path = export_edit_report(cutlist, asm_dir / "edit_report.md", stem)

    from speech_edit_engine.clocks import delivery_plan
    from speech_edit_engine.verify import verify_export
    gate = verify_export(cutlist_path, proj, stem)
    if not gate["ok"]:
        raise RuntimeError(f"Post-export verification failed: {gate['failures']}")

    delivery = asm_dir / f"{stem}_delivery.json"
    write_json(delivery, delivery_plan(cutlist))
    return {
        "delivery": str(delivery),
        "verify_export": "passed" if gate["ok"] else "FAILED",
        "revision_fingerprint": cutlist["revision_fingerprint"],
        "speech_review": str(qa),
        "pending_speech_findings": len(review(cutlist)[2]),
        "original_word_inventory": bool(cutlist.get("speech_inventory")),
        "otio": str(otio_path),
        "edl": str(edl_path) if edl_path else None,
        "edl_status": "written" if edl_path else "unsupported",
        "xml": str(xml_path) if xml_path else None,
        "xml_status": "written" if xml_path else "unsupported",
        "edited_words": str(words_path),
        "edited_srt": str(srt_path),
        "edit_report": str(report_path),
    }
