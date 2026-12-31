"""Post-render caption completeness check against edited_words.json and optional audio (§5b)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from speech_edit_engine.align import normalize_token
from speech_edit_engine.schemas import read_json
from speech_edit_engine.timing import record_rate

_TS_RE = re.compile(r"(\d+):(\d+):(\d+)[,\.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,\.](\d+)")


def _to_sec(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")[:3]) / 1000.0


def parse_srt_cues(srt_path: str | Path) -> list[dict[str, Any]]:
    """Parse an SRT file into [{index, start_sec, end_sec, text, tokens}]."""
    raw = Path(srt_path).read_text(encoding="utf-8", errors="replace").strip()
    if not raw:
        return []
    cues: list[dict[str, Any]] = []
    for block in re.split(r"\r?\n\r?\n", raw):
        lines = block.splitlines()
        ts_idx = next((i for i, ln in enumerate(lines) if _TS_RE.search(ln)), None)
        if ts_idx is None:
            continue
        m = _TS_RE.search(lines[ts_idx])
        assert m is not None
        t0 = _to_sec(m.group(1), m.group(2), m.group(3), m.group(4))
        t1 = _to_sec(m.group(5), m.group(6), m.group(7), m.group(8))
        text = " ".join(ln.strip() for ln in lines[ts_idx + 1 :] if ln.strip())
        toks = [normalize_token(t) for t in text.split() if normalize_token(t)]
        cues.append(
            {
                "index": len(cues) + 1,
                "start_sec": t0,
                "end_sec": t1,
                "text": text,
                "tokens": toks,
            }
        )
    return cues


def _measure_mean_volume_db(
    media_path: str | Path, start_sec: float, duration_sec: float, ffmpeg: str = "ffmpeg"
) -> float | None:
    if duration_sec <= 0.1 or not Path(media_path).exists():
        return None
    try:
        res = subprocess.run(
            [
                ffmpeg,
                "-v",
                "info",
                "-ss",
                f"{max(0.0, start_sec):.3f}",
                "-t",
                f"{duration_sec:.3f}",
                "-i",
                str(media_path),
                "-af",
                "volumedetect",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        for ln in res.stderr.splitlines():
            if "mean_volume:" in ln:
                val = ln.split("mean_volume:")[1].strip().split()[0]
                return float(val)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return None


def check_rendered_captions(
    rendered_srt_path: str | Path,
    edited_words_path: str | Path,
    *,
    media_path: str | Path | None = None,
    gap_check_sec: float = 2.5,
    min_missing_words: int = 3,
    ffmpeg: str = "ffmpeg",
) -> dict[str, Any]:
    """Compare a rendered SRT against edited_words.json to catch silently dropped clauses."""
    cues = parse_srt_cues(rendered_srt_path)
    ew = read_json(edited_words_path)
    fps = float(record_rate(ew)) if ew.get("record_fps") else 60.0
    words = ew.get("words", [])

    if not cues:
        return {
            "ok": len(words) == 0,
            "cue_count": 0,
            "word_count": len(words),
            "dropped_spans": [{"kind": "empty_srt", "missing_word_count": len(words)}] if words else [],
        }

    # Build normalized (t0, t1, token, raw_text) tuples from edited_words
    norm_words: list[tuple[float, float, str, str]] = []
    for w in words:
        raw = str(w.get("raw_text", w.get("word", "")))
        tok = normalize_token(raw)
        if not tok:
            continue
        t0 = float(w["rec_start_sec"]) if "rec_start_sec" in w else float(w.get("rec_in", 0)) / fps
        t1 = float(w["rec_end_sec"]) if "rec_end_sec" in w else float(w.get("rec_out", 0)) / fps
        norm_words.append((t0, t1, tok, raw))

    windows: list[tuple[str, float, float]] = []
    if cues[0]["start_sec"] >= gap_check_sec:
        windows.append(("opening_gap", 0.0, cues[0]["start_sec"]))
    for i in range(len(cues) - 1):
        g0, g1 = cues[i]["end_sec"], cues[i + 1]["start_sec"]
        if g1 - g0 >= gap_check_sec:
            windows.append(("interior_gap", g0, g1))
    last_word_end = norm_words[-1][1] if norm_words else cues[-1]["end_sec"]
    if last_word_end - cues[-1]["end_sec"] >= gap_check_sec:
        windows.append(("trailing_gap", cues[-1]["end_sec"], last_word_end))

    dropped_spans: list[dict[str, Any]] = []
    for kind, g0, g1 in windows:
        # Tokens spoken strictly inside [g0 + 0.15, g1 - 0.15]
        inside = [w for w in norm_words if w[0] >= g0 + 0.15 and w[1] <= g1 - 0.15]
        if len(inside) < min_missing_words:
            continue
        # Compare against tokens present in nearby SRT cues (within +-2.0s) so minor timing skew isn't a false positive
        nearby_toks: set[str] = set()
        for c in cues:
            if c["end_sec"] >= g0 - 2.0 and c["start_sec"] <= g1 + 2.0:
                nearby_toks.update(c["tokens"])
        missing = [w for w in inside if w[2] not in nearby_toks]
        if len(missing) >= min_missing_words:
            rec: dict[str, Any] = {
                "kind": kind,
                "start_sec": round(g0, 3),
                "end_sec": round(g1, 3),
                "gap_sec": round(g1 - g0, 3),
                "missing_word_count": len(missing),
                "missing_text": " ".join(w[3] for w in missing),
            }
            if media_path is not None:
                rec["mean_volume_db"] = _measure_mean_volume_db(media_path, g0, g1 - g0, ffmpeg=ffmpeg)
            dropped_spans.append(rec)

    return {
        "ok": len(dropped_spans) == 0,
        "cue_count": len(cues),
        "word_count": len(norm_words),
        "dropped_spans": dropped_spans,
    }
