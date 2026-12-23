"""JSON schema helpers and deterministic revision fingerprinting."""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0.0"


def read_json(path: str | Path) -> Any:
    """Read UTF-8 JSON file."""
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: str | Path, data: Any) -> Path:
    """Write formatted UTF-8 JSON file, creating parent directories if needed."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    return out


def fraction_to_pair(frac: Fraction) -> list[int]:
    """Serialize a Fraction as [numerator, denominator]."""
    return [frac.numerator, frac.denominator]


def pair_to_fraction(pair: list[int] | tuple[int, int]) -> Fraction:
    """Deserialize [numerator, denominator] into a Fraction."""
    return Fraction(int(pair[0]), int(pair[1]))


def compute_revision_fingerprint(cutlist: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 fingerprint over ordered cutlist, sources, routing, and rates."""
    payload = {
        "schema_version": cutlist.get("schema_version", SCHEMA_VERSION),
        "presenter_video_track": cutlist.get("presenter_video_track", 5),
        "record_fps": cutlist.get("record_fps", [24, 1]),
        "sources": [
            {
                "source_id": s.get("source_id"),
                "content_sha256_head_tail": s.get("content_sha256_head_tail"),
                "src_rate": s.get("src_rate"),
                "audio_to_video_offset_sec": s.get("audio_to_video_offset_sec"),
                "audio_routing": s.get("audio_routing"),
            }
            for s in cutlist.get("sources", [])
        ],
        "events": [
            {
                "event_id": ev.get("event_id"),
                "source_id": ev.get("source_id"),
                "src_in": ev.get("src_in"),
                "src_out": ev.get("src_out"),
                "rec_in": ev.get("rec_in"),
                "rec_out": ev.get("rec_out"),
                "source_path": str(ev.get("source_path", "")),
                "src_rate": str(ev.get("src_rate", "")),
                "a5_stream_ordinal": ev.get("a5_stream_ordinal"),
                "a5_embedded_channel": ev.get("a5_embedded_channel"),
                "src_rate_num": ev.get("src_rate_num"),
                "src_rate_den": ev.get("src_rate_den"),
                "playback_speed": str(ev.get("playback_speed", "1")),
                "a5_channel": ev.get("a5_channel"),
                "a6_channel": ev.get("a6_channel"),
            }
            for ev in cutlist.get("events", [])
        ],
    }
    if cutlist.get("timing_version", 1) >= 2:
        for key in ("timing_version", "record_origin", "sampling", "rounding", "audio_sample_rate"):
            payload[key] = cutlist.get(key)
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
