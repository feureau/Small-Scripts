"""Exact rational mixed-frame-rate timing arithmetic (§4 of shared contract)."""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction
from typing import Any

RECORD_FPS = Fraction(24, 1)
NTSC_23976 = Fraction(24000, 1001)


def parse_rate(rate: str | int | float | Fraction) -> Fraction:
    """Parse a frame rate into an exact Fraction."""
    if isinstance(rate, Fraction):
        return rate
    if isinstance(rate, int):
        return Fraction(rate, 1)
    if isinstance(rate, float):
        if abs(rate - 23.976) < 0.001:
            return NTSC_23976
        if abs(rate - 29.97) < 0.001:
            return Fraction(30000, 1001)
        if abs(rate - 59.94) < 0.001:
            return Fraction(60000, 1001)
        return Fraction(str(rate))
    s = str(rate).strip()
    if "/" in s:
        num, den = s.split("/", 1)
        return Fraction(int(num), int(den))
    val = float(s)
    if abs(val - 23.976) < 0.001:
        return NTSC_23976
    return Fraction(s)


def round_half_up(value: Fraction) -> int:
    """Deterministic half-up integer rounding for exact Fractions."""
    if value >= 0:
        return math.floor(value + Fraction(1, 2))
    return -math.floor(-value + Fraction(1, 2))


def to_decimal_str(value: Fraction | float | Decimal, places: int = 6) -> str:
    """Format an exact Fraction or number as a fixed-precision decimal string."""
    if isinstance(value, Fraction):
        d = Decimal(value.numerator) / Decimal(value.denominator)
        return f"{d:.{places}f}"
    return f"{Decimal(str(value)):.{places}f}"


def frames_to_tc(frame: int, fps: int = 24) -> str:
    """Convert a 0-based frame count to non-drop-frame HH:MM:SS:FF timecode."""
    if frame < 0:
        raise ValueError(f"Negative frame index cannot be formatted as timecode: {frame}")
    ff = frame % fps
    total_sec = frame // fps
    ss = total_sec % 60
    total_min = total_sec // 60
    mm = total_min % 60
    hh = total_min // 60
    return f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"


def sec_to_srt_tc(sec: float | Fraction) -> str:
    """Convert seconds to SRT timestamp HH:MM:SS,mmm."""
    total_ms = max(0, round_half_up(Fraction(str(sec)) * 1000))
    ms = total_ms % 1000
    total_s = total_ms // 1000
    ss = total_s % 60
    total_m = total_s // 60
    mm = total_m % 60
    hh = total_m // 60
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def validate_source_bounds(src_in: int, src_out: int, total_src_frames: int | None = None) -> None:
    """Validate half-open source frame bounds [src_in, src_out); reject OOB rather than truncating."""
    if src_in < 0:
        raise ValueError(f"Illegal negative src_in: {src_in}")
    if src_out <= src_in:
        raise ValueError(f"Illegal empty/inverted source range: [{src_in}, {src_out})")
    if total_src_frames is not None and src_out > total_src_frames:
        raise ValueError(
            f"Out-of-bounds source range [{src_in}, {src_out}) exceeds total_src_frames={total_src_frames}"
        )


def map_cutlist_record_intervals(
    events: list[dict[str, Any]],
    record_fps: Fraction = RECORD_FPS,
) -> list[dict[str, Any]]:
    """Compute cumulative half-open [rec_in, rec_out) intervals at 24 fps from native source ranges.

    Uses exact Fraction cumulative elapsed seconds and deterministic half-up rounding,
    computing successive record durations by differences so long/many-cut timelines never drift.
    """
    cum_elapsed_sec = Fraction(0, 1)
    prev_rec_frame = 0
    mapped: list[dict[str, Any]] = []

    for idx, ev in enumerate(events):
        src_in = int(ev["src_in"])
        src_out = int(ev["src_out"])
        total_src = ev.get("total_src_frames")
        validate_source_bounds(src_in, src_out, int(total_src) if total_src is not None else None)

        src_rate = parse_rate(ev.get("src_rate", NTSC_23976))
        speed = Fraction(str(ev.get("playback_speed", 1)))
        if speed <= 0:
            raise ValueError(f"Invalid playback_speed={speed} on event {idx}")

        elapsed = (Fraction(src_out - src_in) / src_rate) / speed
        cum_elapsed_sec += elapsed
        next_rec_frame = round_half_up(record_fps * cum_elapsed_sec)
        if next_rec_frame <= prev_rec_frame:
            next_rec_frame = prev_rec_frame + 1

        ev_copy = dict(ev)
        ev_copy["src_rate_num"] = src_rate.numerator
        ev_copy["src_rate_den"] = src_rate.denominator
        ev_copy["elapsed_sec"] = to_decimal_str(elapsed, 6)
        ev_copy["rec_in"] = prev_rec_frame
        ev_copy["rec_out"] = next_rec_frame
        ev_copy["rec_dur_frames"] = next_rec_frame - prev_rec_frame
        mapped.append(ev_copy)
        prev_rec_frame = next_rec_frame

    return mapped


def derive_source_frames_for_record_dur(
    rec_dur_frames: int,
    src_in: int,
    src_rate: Fraction,
    record_fps: Fraction = RECORD_FPS,
    playback_speed: Fraction = Fraction(1, 1),
    total_src_frames: int | None = None,
) -> tuple[int, int]:
    """Derive half-open [src_in, src_out) for a fixed record duration at 24 fps."""
    if rec_dur_frames <= 0:
        raise ValueError(f"rec_dur_frames must be positive, got {rec_dur_frames}")
    target_elapsed = (Fraction(rec_dur_frames) / record_fps) * playback_speed
    src_dur = max(1, round_half_up(target_elapsed * src_rate))
    src_out = src_in + src_dur
    validate_source_bounds(src_in, src_out, total_src_frames)
    return src_in, src_out


def map_word_to_record(
    word_start_sec: float | str | Fraction,
    word_end_sec: float | str | Fraction,
    t_source_in_sec: float | str | Fraction,
    rec_in: int,
    rec_out: int,
    playback_speed: Fraction = Fraction(1, 1),
    record_fps: Fraction = RECORD_FPS,
) -> dict[str, Any]:
    """Map a source-relative word span into [rec_in, rec_out) with outward quantization and clipping."""
    w_s = Fraction(str(word_start_sec))
    w_e = Fraction(str(word_end_sec))
    s_in = Fraction(str(t_source_in_sec))

    t_rec_start = Fraction(rec_in, 1) / record_fps + (w_s - s_in) / playback_speed
    t_rec_end = Fraction(rec_in, 1) / record_fps + (w_e - s_in) / playback_speed

    raw_rec_in = math.floor(t_rec_start * record_fps)
    raw_rec_out = math.ceil(t_rec_end * record_fps)

    clipped_in = max(rec_in, min(rec_out, raw_rec_in))
    clipped_out = max(clipped_in, min(rec_out, raw_rec_out))

    return {
        "rec_start_sec": to_decimal_str(Fraction(clipped_in, 1) / record_fps, 6),
        "rec_end_sec": to_decimal_str(Fraction(clipped_out, 1) / record_fps, 6),
        "rec_in": clipped_in,
        "rec_out": clipped_out,
        "raw_quantized_in": raw_rec_in,
        "raw_quantized_out": raw_rec_out,
        "clipped": (clipped_in != raw_rec_in) or (clipped_out != raw_rec_out),
    }
