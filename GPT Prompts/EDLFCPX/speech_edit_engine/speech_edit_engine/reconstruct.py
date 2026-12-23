"""Continuous dialogue reconstruction, seam_audit.mp3, and ~90s review chunk export (§5)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from speech_edit_engine.schemas import SCHEMA_VERSION, read_json, write_json
from speech_edit_engine.timing import parse_rate


def _extract_event_audio_16k(
    ev: dict[str, Any],
    ext_info: dict[str, Any] | None,
    sr: int = 16000,
) -> np.ndarray:
    """Slice exact source-time audio for an event from its extracted ASR WAV or via FFmpeg."""
    src_rate = parse_rate(ev.get("src_rate", "24000/1001"))
    t_in = float(int(ev["src_in"]) / src_rate)
    t_out = float(int(ev["src_out"]) / src_rate)
    dur = max(0.01, t_out - t_in)

    if ext_info and ext_info.get("asr_wav") and Path(ext_info["asr_wav"]).exists():
        audio, wav_sr = sf.read(str(ext_info["asr_wav"]), dtype="float32", always_2d=False)
        if audio.ndim > 1:
            audio = audio[:, 0]
        s_idx = max(0, int(round(t_in * wav_sr)))
        e_idx = min(len(audio), int(round(t_out * wav_sr)))
        if e_idx > s_idx:
            return audio[s_idx:e_idx]
        return np.zeros(int(round(dur * wav_sr)), dtype=np.float32)

    # Fallback: direct FFmpeg extraction from source media with channel routing
    src_path = ev["source_path"]
    s_ord = int(ev.get("a5_stream_ordinal", 0))
    ch = int(ev.get("a5_channel", 0))
    gain = float(ext_info.get("applied_gain_db", 0.0)) if ext_info else 0.0
    offset = float(ext_info.get("audio_to_video_offset_sec", 0.0)) if ext_info else 0.0
    seek_t = max(0.0, t_in - offset)

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{seek_t:.6f}",
        "-t",
        f"{dur:.6f}",
        "-i",
        str(src_path),
        "-map",
        f"0:a:{s_ord}",
        "-af",
        f"pan=mono|c0=c{ch},volume={gain}dB",
        "-ar",
        str(sr),
        "-f",
        "f32le",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def _wav_to_mp3(wav_path: Path, mp3_path: Path) -> None:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(wav_path),
        "-c:a",
        "libmp3lame",
        "-b:a",
        "128k",
        str(mp3_path),
    ]
    subprocess.run(cmd, check=True)


def reconstruct_dialogue(
    cutlist_path: str | Path,
    out_dir: str | Path,
    chunk_sec: float = 90.0,
    seam_window_sec: float = 2.5,
) -> dict[str, Any]:
    """Reconstruct continuous edited dialogue WAV, seam_audit.mp3, and ~90s review chunks."""
    cutlist = read_json(cutlist_path)
    events = cutlist.get("events", [])
    ext_by_src = {e["source_id"]: e for e in cutlist.get("extractions", [])}
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    sr = 16000
    segments: list[np.ndarray] = []
    event_offsets: list[dict[str, Any]] = []
    cursor_samples = 0

    for ev in events:
        ext = ext_by_src.get(ev["source_id"])
        seg = _extract_event_audio_16k(ev, ext, sr=sr)
        segments.append(seg)
        s_sec = cursor_samples / sr
        cursor_samples += len(seg)
        e_sec = cursor_samples / sr
        event_offsets.append(
            {
                "event_id": ev["event_id"],
                "start_sec": round(s_sec, 4),
                "end_sec": round(e_sec, 4),
                "rec_in": ev["rec_in"],
                "rec_out": ev["rec_out"],
            }
        )

    full_audio = np.concatenate(segments) if segments else np.zeros(sr, dtype=np.float32)
    full_wav = out_root / "reconstructed_dialogue.wav"
    sf.write(str(full_wav), full_audio, sr, subtype="PCM_16")

    # Build seam_audit.mp3 (2.5s before -> 2.5s after each cut seam + short 880 Hz tone marker)
    seam_pieces: list[np.ndarray] = []
    tone_t = np.linspace(0, 0.12, int(0.12 * sr), endpoint=False, dtype=np.float32)
    tone = 0.15 * np.sin(2 * np.pi * 880.0 * tone_t).astype(np.float32)
    pad_s = int(round(seam_window_sec * sr))

    for i in range(len(event_offsets) - 1):
        join_sample = int(round(event_offsets[i]["end_sec"] * sr))
        a0 = max(0, join_sample - pad_s)
        a1 = min(len(full_audio), join_sample + pad_s)
        seam_pieces.append(full_audio[a0:a1])
        seam_pieces.append(tone)

    seam_mp3 = out_root / "seam_audit.mp3"
    if seam_pieces:
        seam_wav = out_root / "_seam_audit_tmp.wav"
        sf.write(str(seam_wav), np.concatenate(seam_pieces), sr, subtype="PCM_16")
        _wav_to_mp3(seam_wav, seam_mp3)
        seam_wav.unlink(missing_ok=True)

    # Build ~90s review chunks
    chunk_samples = int(round(chunk_sec * sr))
    review_chunks: list[dict[str, Any]] = []
    pos = 0
    c_idx = 1
    while pos < len(full_audio):
        end = min(len(full_audio), pos + chunk_samples)
        c_wav = out_root / f"_chunk_{c_idx:02d}.wav"
        c_mp3 = out_root / f"assembled_audit_{c_idx:02d}.mp3"
        sf.write(str(c_wav), full_audio[pos:end], sr, subtype="PCM_16")
        _wav_to_mp3(c_wav, c_mp3)
        c_wav.unlink(missing_ok=True)

        t0 = pos / sr
        t1 = end / sr
        covered_evs = [
            eo["event_id"] for eo in event_offsets if eo["end_sec"] >= t0 and eo["start_sec"] <= t1
        ]
        review_chunks.append(
            {
                "chunk_file": str(c_mp3),
                "start_sec": round(t0, 2),
                "end_sec": round(t1, 2),
                "events": covered_evs,
            }
        )
        pos = end
        c_idx += 1

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "revision_fingerprint": cutlist.get("revision_fingerprint"),
        "reconstructed_wav": str(full_wav),
        "duration_sec": round(len(full_audio) / sr, 4),
        "seam_audit_mp3": str(seam_mp3) if seam_pieces else None,
        "review_chunks": review_chunks,
        "event_offsets": event_offsets,
    }
    write_json(out_root / "reconstruct_manifest.json", manifest)
    return manifest
