"""Constant-gain single-channel audio extraction for ASR (16 kHz) and full-band acoustic edges (§1.2)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from speech_edit_engine.probe import probe_media_file
from speech_edit_engine.schemas import SCHEMA_VERSION, read_json, write_json


def compute_linear_gain_db(peak_db: float | None, target_peak_db: float = -3.0, max_gain_db: float = 42.0) -> float:
    """Compute constant linear gain in dB (never dynamic normalization)."""
    if peak_db is None or peak_db <= -110.0:
        return 0.0
    gain = target_peak_db - peak_db
    return round(max(-12.0, min(max_gain_db, gain)), 2)


def extract_source_audio(
    source_info: dict[str, Any],
    out_dir: str | Path,
    stream_ordinal: int | None = None,
    channel_in_stream: int | None = None,
    gain_db: float | None = None,
    highpass_hz: int = 120,
    duration_sec: float | None = None,
) -> dict[str, Any]:
    """Extract 16 kHz mono ASR WAV and full-band high-passed WAV for one source."""
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    rec_input = source_info.get("recommended_vocal_input") or {}
    s_ord = stream_ordinal if stream_ordinal is not None else int(rec_input.get("stream_ordinal", 0))
    ch_idx = channel_in_stream if channel_in_stream is not None else int(rec_input.get("channel_in_stream", 0))

    audio_streams = source_info.get("audio_streams", [])
    matched_stream = next((s for s in audio_streams if s["stream_ordinal"] == s_ord), None)
    if matched_stream is None:
        raise ValueError(f"Audio stream ordinal {s_ord} not found in {source_info['filename']}")

    ch_levels = matched_stream.get("channel_levels", [])
    matched_ch = next((c for c in ch_levels if c["channel"] == ch_idx), {})
    peak_db = matched_ch.get("peak_db")
    applied_gain = gain_db if gain_db is not None else compute_linear_gain_db(peak_db)

    src_path = Path(source_info["path"])
    stem = src_path.stem
    asr_wav = out_root / f"{stem}_asr16k.wav"
    fullband_wav = out_root / f"{stem}_fullband.wav"

    dur_args = ["-t", str(duration_sec)] if duration_sec is not None else []

    # 16 kHz mono WAV for ASR (no dynamic normalization)
    cmd_asr = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(src_path),
        *dur_args,
        "-map",
        f"0:a:{s_ord}",
        "-af",
        f"pan=mono|c0=c{ch_idx},volume={applied_gain}dB",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(asr_wav),
    ]
    subprocess.run(cmd_asr, check=True)

    # Native-rate high-passed full-band WAV (NO lowpass=f=3500) for 5 ms acoustic edge analysis
    native_sr = int(matched_stream.get("sample_rate") or 48000)
    cmd_fb = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(src_path),
        *dur_args,
        "-map",
        f"0:a:{s_ord}",
        "-af",
        f"pan=mono|c0=c{ch_idx},highpass=f={highpass_hz},volume={applied_gain}dB",
        "-ar",
        str(native_sr),
        "-c:a",
        "pcm_s16le",
        str(fullband_wav),
    ]
    subprocess.run(cmd_fb, check=True)

    return {
        "source_id": source_info["source_id"],
        "source_path": str(src_path),
        "content_sha256_head_tail": source_info["content_sha256_head_tail"],
        "stream_ordinal": s_ord,
        "channel_in_stream": ch_idx,
        "embedded_resolve_channel": matched_ch.get("embedded_resolve_channel"),
        "applied_gain_db": applied_gain,
        "audio_to_video_offset_sec": matched_stream.get("audio_to_video_offset_sec", 0.0),
        "asr_wav": str(asr_wav),
        "asr_sample_rate": 16000,
        "fullband_wav": str(fullband_wav),
        "fullband_sample_rate": native_sr,
        "highpass_hz": highpass_hz,
    }


def extract_from_manifest(
    probe_manifest_path: str | Path | None,
    media_paths: list[str | Path],
    out_dir: str | Path,
    stream_ordinal: int | None = None,
    channel_in_stream: int | None = None,
    gain_db: float | None = None,
    out_manifest: str | Path | None = None,
) -> dict[str, Any]:
    """Extract audio for all sources in a probe manifest or direct media list."""
    if probe_manifest_path is not None:
        probe_data = read_json(probe_manifest_path)
        sources = probe_data["sources"]
    else:
        sources = [probe_media_file(p, source_id=f"SRC_{i + 1:03d}") for i, p in enumerate(media_paths)]

    extracted = [
        extract_source_audio(
            src,
            out_dir=out_dir,
            stream_ordinal=stream_ordinal,
            channel_in_stream=channel_in_stream,
            gain_db=gain_db,
        )
        for src in sources
    ]
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "extractions": extracted,
    }
    if out_manifest is not None:
        write_json(out_manifest, manifest)
    return manifest
