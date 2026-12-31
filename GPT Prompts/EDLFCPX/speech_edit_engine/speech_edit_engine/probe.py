"""Media probing, content fingerprinting, PTS offset, and OBS audio stream audit (§1.1)."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from speech_edit_engine.schemas import SCHEMA_VERSION, write_json
from speech_edit_engine.timing import parse_rate


def compute_head_tail_sha256(path: Path, chunk_bytes: int = 65536) -> str:
    """Compute fast deterministic fingerprint from file size + head + tail bytes."""
    size = path.stat().st_size
    h = hashlib.sha256()
    h.update(str(size).encode("utf-8"))
    with open(path, "rb") as fh:
        h.update(fh.read(chunk_bytes))
        if size > chunk_bytes:
            fh.seek(max(0, size - chunk_bytes))
            h.update(fh.read(chunk_bytes))
    return h.hexdigest()


def _parse_astats_channels(stderr_text: str) -> list[dict[str, float | None]]:
    """Parse FFmpeg astats stderr output into per-channel RMS and Peak dB."""
    channels: list[dict[str, float | None]] = []
    current: dict[str, float | None] | None = None

    for line in stderr_text.splitlines():
        m_ch = re.search(r"Channel:\s*(\d+)", line)
        if m_ch:
            if current is not None:
                channels.append(current)
            current = {"channel": int(m_ch.group(1)) - 1, "rms_db": None, "peak_db": None}
            continue
        if current is None:
            continue
        m_rms = re.search(r"RMS level dB:\s*([-\d\.]+|-inf|-)", line)
        if m_rms:
            val = m_rms.group(1)
            current["rms_db"] = -120.0 if val in ("-inf", "-") else float(val)
        m_peak = re.search(r"Peak level dB:\s*([-\d\.]+|-inf|-)", line)
        if m_peak:
            val = m_peak.group(1)
            current["peak_db"] = -120.0 if val in ("-inf", "-") else float(val)

    if current is not None:
        channels.append(current)
    return channels


def probe_audio_stream_levels(media_path: Path, stream_ordinal: int, sample_sec: int = 60) -> list[dict[str, Any]]:
    """Run ffmpeg astats on a single audio stream (0:a:<stream_ordinal>) for up to sample_sec."""
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-y",
        "-i",
        str(media_path),
        "-vn",
        "-map",
        f"0:a:{stream_ordinal}",
        "-t",
        str(sample_sec),
        "-af",
        "astats=metadata=0:reset=0",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    return _parse_astats_channels(proc.stderr)


def _best_channel_in_stream(stream: dict[str, Any]) -> dict[str, Any] | None:
    """Pick the loudest non-silent channel in a probed audio stream (or ch 0 if unmeasured)."""
    levels = stream.get("channel_levels") or []
    if not levels:
        return None
    measured = [c for c in levels if c.get("rms_db") is not None]
    if measured:
        active = [c for c in measured if float(c["rms_db"]) > -90.0]
        if not active:
            return None
        chosen = max(active, key=lambda c: float(c["rms_db"]))
    else:
        chosen = levels[0]
    return {
        "stream_ordinal": int(stream["stream_ordinal"]),
        "channel_in_stream": int(chosen["channel"]),
        "embedded_resolve_channel": int(
            chosen.get("embedded_resolve_channel", int(stream.get("embedded_channel_start", 1)) + int(chosen["channel"]))
        ),
        "rms_db": chosen.get("rms_db"),
        "peak_db": chosen.get("peak_db"),
    }


def select_recommended_vocal_input(audio_info: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Select vocal stream: 6-track OBS prefers Track 6 (raw) -> Track 5 (denoised); 1-track uses Track 1."""
    if not audio_info:
        return None

    if len(audio_info) >= 6:
        raw_t6 = _best_channel_in_stream(audio_info[5])
        if raw_t6 is not None:
            raw_t6["selection_reason"] = "obs_6track_raw_track6"
            return raw_t6
        norm_t5 = _best_channel_in_stream(audio_info[4])
        if norm_t5 is not None:
            norm_t5["selection_reason"] = "obs_6track_fallback_track5"
            return norm_t5

    if len(audio_info) == 1:
        first = _best_channel_in_stream(audio_info[0])
        if first is not None:
            first["selection_reason"] = "single_track_first_available"
            return first

    best_candidate: dict[str, Any] | None = None
    for stream in audio_info:
        cand = _best_channel_in_stream(stream)
        if cand is None:
            continue
        if best_candidate is None or (cand["rms_db"] or -120.0) > (best_candidate["rms_db"] or -120.0):
            best_candidate = cand
    if best_candidate is not None:
        best_candidate["selection_reason"] = "loudest_channel"
        return best_candidate

    fallback = _best_channel_in_stream(audio_info[0])
    if fallback is not None:
        fallback["selection_reason"] = "single_track_first_available"
    return fallback


def probe_media_file(
    media_path: str | Path,
    source_id: str | None = None,
    astats_sec: int = 20,
    measure_levels: bool = True,
    workers: int = 4,
) -> dict[str, Any]:
    """Probe a media file for video/audio streams, PTS offsets, frame count, and audio levels."""
    path = Path(media_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Media file not found: {path}")

    cmd = [
        "ffprobe",
        "-v",
        "error",

        "-show_entries",
        "format=duration,start_time:stream=index,codec_type,codec_name,r_frame_rate,avg_frame_rate,time_base,start_pts,start_time,width,height,sample_rate,channels,channel_layout,nb_read_packets",
        "-of",
        "json",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    raw = json.loads(proc.stdout)

    streams = raw.get("streams", [])
    fmt = raw.get("format", {})
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]

    v0 = video_streams[0] if video_streams else {}
    src_rate = parse_rate(v0["r_frame_rate"] if v0.get("r_frame_rate") not in (None, "0/0") else v0["avg_frame_rate"])
    from speech_edit_engine.clocks import scan_video
    scan = scan_video(path, src_rate, v0["time_base"])
    duration_sec = float(fmt.get("duration") or 0.0)


    video_start_time = float(v0.get("start_time") or 0.0)
    ntsc_flag = src_rate.denominator == 1001

    audio_info: list[dict[str, Any]] = []
    preceding_channels = 0

    # Measure audio stream levels concurrently for multi-track OBS recordings
    levels_by_ord: dict[int, list[dict[str, Any]]] = {}
    if measure_levels and audio_streams:
        max_w = max(1, min(int(workers), len(audio_streams)))
        with ThreadPoolExecutor(max_workers=max_w) as pool:
            futs = {a_ord: pool.submit(probe_audio_stream_levels, path, a_ord, sample_sec=astats_sec) for a_ord in range(len(audio_streams))}
            for a_ord, fut in futs.items():
                levels_by_ord[a_ord] = fut.result()

    for a_ord, a_stream in enumerate(audio_streams):
        ch_count = int(a_stream.get("channels") or 1)
        a_start_time = float(a_stream.get("start_time") or 0.0)
        offset_sec = round(a_start_time - video_start_time, 6)

        levels = levels_by_ord.get(a_ord, []) if measure_levels else []
        if not levels:
            levels = [{"channel": c, "rms_db": None, "peak_db": None} for c in range(ch_count)]

        for ch_entry in levels:
            ch_idx = int(ch_entry["channel"])
            embedded_idx = 1 + preceding_channels + ch_idx
            ch_entry["embedded_resolve_channel"] = embedded_idx

        audio_info.append(
            {
                "stream_ordinal": a_ord,
                "stream_index": int(a_stream.get("index", a_ord + 1)),
                "codec_name": a_stream.get("codec_name"),
                "sample_rate": int(a_stream.get("sample_rate") or 48000),
                "channels": ch_count,
                "channel_layout": a_stream.get("channel_layout"),
                "time_base": a_stream.get("time_base"),
                "start_pts": a_stream.get("start_pts"),
                "start_time_sec": a_start_time,
                "audio_to_video_offset_sec": offset_sec,
                "embedded_channel_start": 1 + preceding_channels,
                "channel_levels": levels,
            }
        )
        preceding_channels += ch_count

    best_candidate = select_recommended_vocal_input(audio_info)

    stat = path.stat()
    return {
        "schema_version": SCHEMA_VERSION,
        "source_id": source_id or path.stem,
        "path": str(path),
        "filename": path.name,
        "size_bytes": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
        "content_sha256_head_tail": compute_head_tail_sha256(path),
        "duration_sec": duration_sec,
        "format_start_time_sec": float(fmt.get("start_time") or 0.0),
        "video": {
            "width": int(v0.get("width") or 0),
            "height": int(v0.get("height") or 0),
            "codec_name": v0.get("codec_name"),
            "r_frame_rate": v0.get("r_frame_rate"),
            "avg_frame_rate": v0.get("avg_frame_rate"),
            "src_rate_num": src_rate.numerator,
            "src_rate_den": src_rate.denominator,
            "ntsc_flag": ntsc_flag,
            "time_base": v0.get("time_base"),
            "start_pts": v0.get("start_pts"),
            "start_time_sec": video_start_time,
            **scan,
        },
        "total_embedded_audio_channels": preceding_channels,
        "audio_streams": audio_info,
        "recommended_vocal_input": best_candidate,
    }


def probe_inputs(
    inputs: list[str | Path],
    out_path: str | Path | None = None,
    astats_sec: int = 20,
    measure_levels: bool = True,
    workers: int = 4,
) -> dict[str, Any]:
    """Probe one or more media files or directories of media files."""
    media_files: list[Path] = []
    for item in inputs:
        p = Path(item)
        if p.is_dir():
            for ext in ("*.mkv", "*.mp4", "*.mov"):
                media_files.extend(sorted(p.glob(ext)))
        else:
            media_files.append(p)

    # Deduplicate and sort chronologically by filename
    unique_files = sorted({p.resolve() for p in media_files}, key=lambda x: x.name)
    total = len(unique_files)
    if total > 1 and int(workers) > 1:
        indexed_results: list[dict[str, Any] | None] = [None] * total
        done_count = 0

        def _probe_one(idx: int, f: Path) -> tuple[int, dict[str, Any], float]:
            t0 = time.monotonic()
            res = probe_media_file(
                f,
                source_id=f"SRC_{idx + 1:03d}",
                astats_sec=astats_sec,
                measure_levels=measure_levels,
                workers=2,
            )
            return idx, res, time.monotonic() - t0

        with ThreadPoolExecutor(max_workers=int(workers)) as pool:
            futs = [pool.submit(_probe_one, idx, f) for idx, f in enumerate(unique_files)]
            for fut in futs:
                idx, res, elapsed = fut.result()
                indexed_results[idx] = res
                done_count += 1
                print(f"[probe {done_count}/{total}] {unique_files[idx].name} ({elapsed:.1f}s)", file=sys.stderr, flush=True)
        probed = [r for r in indexed_results if r is not None]
    else:
        probed = []
        for idx, f in enumerate(unique_files):
            t0 = time.monotonic()
            probed.append(
                probe_media_file(
                    f,
                    source_id=f"SRC_{idx + 1:03d}",
                    astats_sec=astats_sec,
                    measure_levels=measure_levels,
                    workers=workers,
                )
            )
            print(f"[probe {idx + 1}/{total}] {f.name} ({time.monotonic() - t0:.1f}s)", file=sys.stderr, flush=True)
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "file_count": len(probed),
        "sources": probed,
    }
    if out_path is not None:
        write_json(out_path, manifest)
    return manifest
