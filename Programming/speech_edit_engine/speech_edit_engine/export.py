"""Export Resolve_OTIO v1.0 .otio, CMX 3600 .edl, FCP7 xmeml v5 .xml, edited_words.json, SRT, and report (§4, §6)."""

from __future__ import annotations

import urllib.parse
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path
from typing import Any
from xml.dom import minidom

import opentimelineio as otio

from speech_edit_engine.schemas import SCHEMA_VERSION, compute_revision_fingerprint, read_json, write_json
from speech_edit_engine.timing import (
    RECORD_FPS,
    frames_to_tc,
    map_word_to_record,
    parse_rate,
    round_half_up,
    sec_to_srt_tc,
)


def _to_rfc_file_uri(path_str: str) -> str:
    resolved = str(Path(path_str).resolve()).replace("\\", "/")
    if not resolved.startswith("/"):
        # Windows path like D:/foo/bar -> file://localhost/D:/foo/bar
        return "file://localhost/" + urllib.parse.quote(resolved, safe=":/")
    return "file://localhost" + urllib.parse.quote(resolved, safe="/")


def export_otio(cutlist: dict[str, Any], out_path: Path, stem: str) -> Path:
    """Export primary Resolve_OTIO v1.0 .otio timeline (Mode A: V1, A1-A4 spacers, A5/A6 vocals)."""
    timeline = otio.schema.Timeline(
        name=stem,
        global_start_time=otio.opentime.RationalTime(0.0, 24.0),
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
        # Convert native source range into exact elapsed time at native rate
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

    timeline.tracks.append(v1)
    for tr in a_tracks:
        timeline.tracks.append(tr)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    otio.adapters.write_to_file(timeline, str(out_path))
    return out_path


def export_edl(cutlist: dict[str, Any], out_path: Path, stem: str) -> Path:
    """Export CMX 3600 EDL with 01:00:00:00 record TC and 00:00:00:00 source TC."""
    lines = [f"TITLE: {stem}", "FCM: NON-DROP FRAME", ""]
    rec_offset = 86400  # 01:00:00:00 at 24 fps

    for idx, ev in enumerate(cutlist.get("events", []), start=1):
        src_rate = parse_rate(ev.get("src_rate", "24000/1001"))
        t_in_sec = Fraction(int(ev["src_in"]), 1) / src_rate
        t_out_sec = Fraction(int(ev["src_out"]), 1) / src_rate
        src_tc_in = frames_to_tc(round_half_up(t_in_sec * RECORD_FPS), 24)
        src_tc_out = frames_to_tc(round_half_up(t_out_sec * RECORD_FPS), 24)
        rec_tc_in = frames_to_tc(rec_offset + int(ev["rec_in"]), 24)
        rec_tc_out = frames_to_tc(rec_offset + int(ev["rec_out"]), 24)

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
    total_rec_frames = events[-1]["rec_out"] if events else 0

    root = ET.Element("xmeml", version="5")
    seq = ET.SubElement(root, "sequence", id="sequence-1")
    ET.SubElement(seq, "name").text = stem
    ET.SubElement(seq, "duration").text = str(total_rec_frames)

    rate = ET.SubElement(seq, "rate")
    ET.SubElement(rate, "timebase").text = "24"
    ET.SubElement(rate, "ntsc").text = "FALSE"

    tc = ET.SubElement(seq, "timecode")
    tc_rate = ET.SubElement(tc, "rate")
    ET.SubElement(tc_rate, "timebase").text = "24"
    ET.SubElement(tc_rate, "ntsc").text = "FALSE"
    ET.SubElement(tc, "string").text = "01:00:00:00"
    ET.SubElement(tc, "frame").text = "86400"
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
        ntsc_str = "TRUE" if v_info.get("ntsc_flag", True) else "FALSE"
        total_src_frames = int(ev.get("total_src_frames") or v_info.get("total_src_frames") or ev["src_out"])
        total_ch = int(src_info.get("total_embedded_audio_channels") or 2)

        t_in_sec = Fraction(int(ev["src_in"]), 1) / src_rate
        t_out_sec = Fraction(int(ev["src_out"]), 1) / src_rate
        in_24 = round_half_up(t_in_sec * RECORD_FPS)
        out_24 = round_half_up(t_out_sec * RECORD_FPS)

        file_id = f"file-{ev['source_id']}"
        v_clip_id = f"clipitem-v-{idx}"
        a_clip_id = f"clipitem-a5-{idx}"

        v_ci = ET.SubElement(v_track, "clipitem", id=v_clip_id)
        ET.SubElement(v_ci, "name").text = Path(ev["source_path"]).name
        ET.SubElement(v_ci, "duration").text = str(round_half_up((Fraction(total_src_frames, 1) / src_rate) * RECORD_FPS))
        ci_rate = ET.SubElement(v_ci, "rate")
        ET.SubElement(ci_rate, "timebase").text = "24"
        ET.SubElement(ci_rate, "ntsc").text = "FALSE"
        ET.SubElement(v_ci, "start").text = str(ev["rec_in"])
        ET.SubElement(v_ci, "end").text = str(ev["rec_out"])
        ET.SubElement(v_ci, "in").text = str(in_24)
        ET.SubElement(v_ci, "out").text = str(out_24)

        if file_id not in defined_files:
            defined_files.add(file_id)
            f_el = ET.SubElement(v_ci, "file", id=file_id)
            ET.SubElement(f_el, "name").text = Path(ev["source_path"]).name
            ET.SubElement(f_el, "pathurl").text = _to_rfc_file_uri(ev["source_path"])
            f_rate = ET.SubElement(f_el, "rate")
            ET.SubElement(f_rate, "timebase").text = "24"
            ET.SubElement(f_rate, "ntsc").text = ntsc_str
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
        ET.SubElement(a_ci, "start").text = str(ev["rec_in"])
        ET.SubElement(a_ci, "end").text = str(ev["rec_out"])
        ET.SubElement(a_ci, "in").text = str(in_24)
        ET.SubElement(a_ci, "out").text = str(out_24)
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

    xml_bytes = minidom.parseString(ET.tostring(root, encoding="utf-8")).toprettyxml(indent="  ", encoding="utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(xml_bytes)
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
                playback_speed=speed,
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
        "record_fps": [24, 1],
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
    """Write human-readable edit_report.md."""
    events = cutlist.get("events", [])
    rejected = cutlist.get("rejected_takes", [])
    lines = [
        f"# Edit Report: {stem}",
        "",
        f"- **Revision Fingerprint:** `{cutlist.get('revision_fingerprint')}`",
        f"- **Kept Events:** {len(events)}",
        f"- **Rejected Takes:** {len(rejected)}",
        "",
        "## Kept Events",
        "",
        "| Event | Source | Src In..Out | Rec In..Out (24p) | Text |",
        "|---|---|---|---|---|",
    ]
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
) -> dict[str, str]:
    """Regenerate OTIO, EDL, XML, edited_words.json, SRT, and edit_report.md from one cutlist revision."""
    cutlist = read_json(cutlist_path)
    cutlist["revision_fingerprint"] = compute_revision_fingerprint(cutlist)

    proj = Path(project_dir)
    asm_dir = proj / "04_Timelines" / "Assembly"
    tr_dir = proj / "03_Transcripts"

    otio_path = export_otio(cutlist, asm_dir / f"{stem}.otio", stem)
    edl_path = export_edl(cutlist, asm_dir / f"{stem}.edl", stem)
    xml_path = export_xml(cutlist, asm_dir / f"{stem}.xml", stem)
    words_path = tr_dir / "edited_words.json"
    srt_path = tr_dir / f"{stem}_edited_timeline.srt"
    export_edited_words_and_srt(cutlist, words_path, srt_path)
    report_path = export_edit_report(cutlist, asm_dir / "edit_report.md", stem)

    return {
        "revision_fingerprint": cutlist["revision_fingerprint"],
        "otio": str(otio_path),
        "edl": str(edl_path),
        "xml": str(xml_path),
        "edited_words": str(words_path),
        "edited_srt": str(srt_path),
        "edit_report": str(report_path),
    }
