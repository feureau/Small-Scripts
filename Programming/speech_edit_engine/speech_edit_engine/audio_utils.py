"""5 ms full-band RMS envelope, hysteresis edge walk, <=10s splitting, and ghost-speech diagnostics."""

from __future__ import annotations

import math
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

WINDOW_SEC = 0.005  # 5 ms sub-frame resolution


def compute_rms_envelope_5ms(wav_path: str | Path) -> tuple[np.ndarray, int, int]:
    """Read a mono/multi-channel WAV and compute 5 ms RMS dBFS envelope on channel 0."""
    data, sr = sf.read(str(wav_path), dtype="float32", always_2d=True)
    mono = data[:, 0]
    total_samples = len(mono)
    win_samples = max(1, int(round(sr * WINDOW_SEC)))
    n_windows = max(1, total_samples // win_samples)
    trimmed = mono[: n_windows * win_samples].reshape(n_windows, win_samples)
    rms = np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-12)
    rms_db = 20.0 * np.log10(np.maximum(rms, 1e-6))
    return rms_db, sr, total_samples


def compute_thresholds(rms_db: np.ndarray) -> dict[str, float]:
    """Compute calibrated core and room-noise floor thresholds (§Phase 1.3)."""
    p5 = float(np.percentile(rms_db, 5))
    th_core = max(-51.0, min(-44.0, p5 + 17.5))
    th_floor = p5 + 3.0
    return {
        "p5_db": round(p5, 3),
        "th_core_db": round(th_core, 3),
        "th_floor_db": round(th_floor, 3),
    }


def _split_long_chunk(
    rms_db: np.ndarray,
    start_w: int,
    end_w: int,
    max_windows: int = 2000,  # 10.0s / 0.005s
    edge_guard_w: int = 500,  # 2.5s
    min_dip_w: int = 16,  # 80 ms
) -> list[tuple[int, int]]:
    """Recursively split any RMS speech chunk > 10.0s at its deepest internal valley."""
    if (end_w - start_w) <= max_windows:
        return [(start_w, end_w)]

    search_s = start_w + edge_guard_w
    search_e = end_w - edge_guard_w
    if search_e <= search_s + min_dip_w:
        mid = (start_w + end_w) // 2
        return _split_long_chunk(rms_db, start_w, mid, max_windows, edge_guard_w, min_dip_w) + _split_long_chunk(
            rms_db, mid, end_w, max_windows, edge_guard_w, min_dip_w
        )

    sub = rms_db[search_s:search_e]
    # Moving average over min_dip_w (80 ms) to locate deepest sustained valley
    kernel = np.ones(min_dip_w, dtype=np.float32) / min_dip_w
    smoothed = np.convolve(sub, kernel, mode="valid")
    best_idx = int(np.argmin(smoothed))
    split_w = search_s + best_idx + (min_dip_w // 2)

    return _split_long_chunk(rms_db, start_w, split_w, max_windows, edge_guard_w, min_dip_w) + _split_long_chunk(
        rms_db, split_w, end_w, max_windows, edge_guard_w, min_dip_w
    )


def detect_speech_chunks(
    rms_db: np.ndarray,
    src_fps: Fraction,
    th_core: float,
    th_floor: float,
    min_chunk_frames: int = 5,
    bridge_gap_frames: int = 8,
    max_chunk_sec: float = 10.0,
) -> list[dict[str, Any]]:
    """Detect <= 10.0s speech chunks with 5 ms hysteresis edge walk and short-word blip guard."""
    n_w = len(rms_db)
    if n_w == 0:
        return []

    win_per_frame = (1 / 24) / WINDOW_SEC  # reference durations independent of capture rate
    bridge_w = max(1, int(round(bridge_gap_frames * win_per_frame)))
    min_w = max(1, int(round(min_chunk_frames * win_per_frame)))
    blip_gap_max_w = max(1, int(round(40 * win_per_frame)))
    blip_min_w = max(1, int(round(2 * win_per_frame)))
    blip_max_w = max(blip_min_w, int(round(5 * win_per_frame)))

    active = rms_db > th_core

    # Extract raw active spans
    raw_spans: list[tuple[int, int]] = []
    in_span = False
    s_idx = 0
    for i, val in enumerate(active):
        if val and not in_span:
            in_span = True
            s_idx = i
        elif not val and in_span:
            in_span = False
            raw_spans.append((s_idx, i))
    if in_span:
        raw_spans.append((s_idx, n_w))

    # Bridge intra-clause micro-dips <= bridge_gap_frames
    bridged: list[tuple[int, int]] = []
    for sp in raw_spans:
        if bridged and (sp[0] - bridged[-1][1]) <= bridge_w:
            bridged[-1] = (bridged[-1][0], sp[1])
        else:
            bridged.append(sp)

    # Filter >= min_chunk_frames
    kept_cores = [sp for sp in bridged if (sp[1] - sp[0]) >= min_w]

    # Short-word blip guard: recover 2-5 frame high-energy spikes (> -35 dBFS) in gaps < 40 frames
    for sp in bridged:
        w_len = sp[1] - sp[0]
        if blip_min_w <= w_len <= blip_max_w and float(np.max(rms_db[sp[0] : sp[1]])) > -35.0:
            if sp not in kept_cores:
                near_kept = any(
                    abs(sp[0] - k[1]) <= blip_gap_max_w or abs(k[0] - sp[1]) <= blip_gap_max_w
                    for k in kept_cores
                )
                if near_kept:
                    kept_cores.append(sp)
    kept_cores.sort(key=lambda x: x[0])

    # Two-threshold 5 ms hysteresis edge walk (25 ms = 5 consecutive windows <= th_floor)
    walked: list[tuple[int, int]] = []
    for cs, ce in kept_cores:
        ws = cs
        consec = 0
        while ws > 0:
            ws -= 1
            if rms_db[ws] <= th_floor:
                consec += 1
                if consec >= 5:
                    ws += 5
                    break
            else:
                consec = 0

        we = ce
        consec = 0
        while we < n_w:
            if rms_db[we] <= th_floor:
                consec += 1
                if consec >= 5:
                    we -= 4
                    break
            else:
                consec = 0
            we += 1
        we = max(ws + 1, min(n_w, we))

        if walked and ws <= walked[-1][1]:
            walked[-1] = (walked[-1][0], max(walked[-1][1], we))
        else:
            walked.append((ws, we))

    # Recursive <= 10.0s splitting
    max_w = int(round(max_chunk_sec / WINDOW_SEC))
    split_spans: list[tuple[int, int]] = []
    for ws, we in walked:
        split_spans.extend(_split_long_chunk(rms_db, ws, we, max_windows=max_w))

    fps_float = float(src_fps)
    chunks: list[dict[str, Any]] = []
    for idx, (ws, we) in enumerate(split_spans):
        t_start = ws * WINDOW_SEC
        t_end = we * WINDOW_SEC
        chunks.append(
            {
                "chunk_idx": idx,
                "start_sec": round(t_start, 6),
                "end_sec": round(t_end, 6),
                "src_in_frame": math.floor(t_start * fps_float),
                "src_out_frame": math.ceil(t_end * fps_float),
                "peak_db": round(float(np.max(rms_db[ws:we])), 2),
            }
        )
    return chunks


def detect_ghost_speech_islands(
    rms_db: np.ndarray,
    words: list[dict[str, Any]],
    span_start_sec: float,
    span_end_sec: float,
    th_core: float,
    min_island_ms: float = 180.0,
    sustained_ms: float = 120.0,
    word_pad_ms: float = 80.0,
) -> list[dict[str, Any]]:
    """Detect >= 180 ms active-speech islands not covered by non-stretched words."""
    s_w = max(0, int(math.floor(span_start_sec / WINDOW_SEC)))
    e_w = min(len(rms_db), int(math.ceil(span_end_sec / WINDOW_SEC)))
    if e_w <= s_w:
        return []

    sustained_w = max(1, int(round((sustained_ms / 1000.0) / WINDOW_SEC)))
    min_island_w = max(1, int(round((min_island_ms / 1000.0) / WINDOW_SEC)))
    pad_sec = word_pad_ms / 1000.0

    # Active mask: runs of rms_db > th_core of length >= sustained_w
    sub_active = rms_db[s_w:e_w] > th_core
    mask = np.zeros(e_w - s_w, dtype=bool)
    run_start = None
    for i, flag in enumerate(sub_active):
        if flag and run_start is None:
            run_start = i
        elif not flag and run_start is not None:
            if (i - run_start) >= sustained_w:
                mask[run_start:i] = True
            run_start = None
    if run_start is not None and (len(sub_active) - run_start) >= sustained_w:
        mask[run_start:] = True

    # Subtract non-stretched words (word_dur <= 1.25s, padded ±80 ms)
    for w in words:
        w_s = float(w["start_sec"])
        w_e = float(w["end_sec"])
        if (w_e - w_s) > 1.25:
            continue
        ws = max(0, int(math.floor((w_s - pad_sec) / WINDOW_SEC)) - s_w)
        we = min(len(mask), int(math.ceil((w_e + pad_sec) / WINDOW_SEC)) - s_w)
        if we > ws:
            mask[ws:we] = False

    islands: list[dict[str, Any]] = []
    run_start = None
    for i, flag in enumerate(mask):
        if flag and run_start is None:
            run_start = i
        elif not flag and run_start is not None:
            if (i - run_start) >= min_island_w:
                t0 = (s_w + run_start) * WINDOW_SEC
                t1 = (s_w + i) * WINDOW_SEC
                islands.append(
                    {
                        "start_sec": round(t0, 4),
                        "end_sec": round(t1, 4),
                        "duration_ms": round((t1 - t0) * 1000.0, 1),
                    }
                )
            run_start = None
    if run_start is not None and (len(mask) - run_start) >= min_island_w:
        t0 = (s_w + run_start) * WINDOW_SEC
        t1 = (s_w + len(mask)) * WINDOW_SEC
        islands.append(
            {
                "start_sec": round(t0, 4),
                "end_sec": round(t1, 4),
                "duration_ms": round((t1 - t0) * 1000.0, 1),
            }
        )
    return islands


def generate_burst_map(
    rms_db: np.ndarray,
    span_start_sec: float,
    span_end_sec: float,
    th_core: float,
    min_valley_ms: float = 100.0,
    min_dip_db: float = 12.0,
) -> list[dict[str, Any]]:
    """Segment a retake/anomaly window at internal 5 ms RMS valleys into numbered bursts."""
    s_w = max(0, int(math.floor(span_start_sec / WINDOW_SEC)))
    e_w = min(len(rms_db), int(math.ceil(span_end_sec / WINDOW_SEC)))
    if e_w <= s_w:
        return []

    sub = rms_db[s_w:e_w]
    valley_w = max(1, int(round((min_valley_ms / 1000.0) / WINDOW_SEC)))
    local_peak = float(np.percentile(sub, 90))
    valley_thresh = max(th_core, local_peak - min_dip_db)
    is_valley = sub <= valley_thresh

    # Find valley runs >= valley_w
    cuts: list[int] = []
    run_s = None
    for i, v in enumerate(is_valley):
        if v and run_s is None:
            run_s = i
        elif not v and run_s is not None:
            if (i - run_s) >= valley_w and run_s > 0:
                cuts.append(run_s + int(np.argmin(sub[run_s:i])))
            run_s = None

    boundaries = [0] + cuts + [len(sub)]
    bursts: list[dict[str, Any]] = []
    for idx in range(len(boundaries) - 1):
        b0 = boundaries[idx]
        b1 = boundaries[idx + 1]
        if b1 <= b0:
            continue
        t0 = (s_w + b0) * WINDOW_SEC
        t1 = (s_w + b1) * WINDOW_SEC
        bursts.append(
            {
                "burst_id": idx + 1,
                "wav_offset_start_sec": round(b0 * WINDOW_SEC, 3),
                "wav_offset_end_sec": round(b1 * WINDOW_SEC, 3),
                "src_start_sec": round(t0, 4),
                "src_end_sec": round(t1, 4),
                "peak_db": round(float(np.max(sub[b0:b1])), 2),
            }
        )
    return bursts
