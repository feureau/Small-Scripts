"""Reusable B-roll intercut pipeline: mine, QA, fix, export, gate, and spot.

Encapsulates the workflow used for the Blitzo video-essay B-roll pass so the same
steps can be re-run on any talking-head project with an episode B-roll library:

1. ``mine_broll_cues``   anchor narration phrases to record frames, validate against
                         episode bounds + end-card ceilings, dedupe against existing cues.
2. ``extract_cue_strips``/``assemble_contact_sheet``  4-frame visual QA strips + sheets.
3. ``measure_strip_brightness``/``find_dark_cues``  brightness gate (catches black frames).
4. ``fix_dark_cues``     shift a dim cue's source window to the brightest same-length sub-window.
5. ``compute_coverage_stats``  camera/B-roll percentages, median cutaway, longest camera stretch.
6. ``gate_broll_export`` read back OTIO+XML and cross-check every cue frame-exact (the ALL-GREEN gate).
7. ``render_spotting_sheet``  the Markdown spotting sheet with appraisal brief + coverage table.
8. ``run_broll_pipeline`` orchestrate the stages above.

Source and record spans use independent clocks.
"""

from __future__ import annotations

import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from statistics import median
from typing import Any, Iterable

import opentimelineio as otio

from fractions import Fraction
import math
from speech_edit_engine.timing import record_rate, frame_pair, parse_rate, round_half_up, frames_to_tc
from speech_edit_engine.schemas import SCHEMA_VERSION, read_json, write_json
from speech_edit_engine.timing import map_cutlist_record_intervals

# --- path relocation --------------------------------------------------------
def resolve_media_path(path_str: str, project_dir: str | Path | None = None) -> str:
    """Return an existing absolute path for ``path_str``, tolerating project relocation.

    Checks in order: the literal path, then the basename re-rooted under ``project_dir``,
    then a recursive basename search under ``project_dir`` (capped). Returns the input
    unchanged when nothing resolves, so callers can still surface a clear missing-media error.
    """
    p = Path(path_str)
    if p.is_absolute() and p.exists():
        return str(p)
    if project_dir is None:
        return path_str
    root = Path(project_dir)
    # candidate 1: basename under project_dir
    cand = root / p.name
    if cand.exists():
        return str(cand)
    # candidate 2: basename under a couple of likely subtrees, then a bounded recursive search
    for sub in ("02_Footage", "02_Footage/Camera", "02_Footage/B-Roll"):
        cand = root / sub / p.name
        if cand.exists():
            return str(cand)
    for hit in root.rglob(p.name):
        return str(hit)
    return path_str


def resolve_cutlist_paths(cutlist: dict[str, Any], project_dir: str | Path | None = None) -> dict[str, Any]:
    """Rewrite every event/source ``source_path`` in a cutlist to an existing location.

    Mutates and returns the cutlist. Used before B-roll export so a moved project root
    (e.g. D:\\Filmmaking -> E:\\toupload) does not break media resolution.
    """
    for ev in cutlist.get("events", []):
        if ev.get("source_path"):
            ev["source_path"] = resolve_media_path(ev["source_path"], project_dir)
    for s in cutlist.get("sources", []):
        if s.get("source_path"):
            s["source_path"] = resolve_media_path(s["source_path"], project_dir)
    return cutlist


# --- defaults tuned on the Blitzo pass -------------------------------------
DEFAULT_MIN_FRAMES = 44          # ~1.83 s at 24 fps; shortest acceptable cutaway
DEFAULT_DARK_THRESHOLD = 8.0     # mean luma below this (0-255) == black frame
DEFAULT_CUES_PER_SHEET = 10      # contact-sheet rows per image
DEFAULT_STRIP_WIDTH = 320        # px per strip frame
BROLL_BASE_GROUP = 1000          # link-group base for B-roll (keeps camera ids clean)


# ---------------------------------------------------------------------------
# anchor search
# ---------------------------------------------------------------------------
def _norm_tokens(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).split()


def build_word_index(words: list[dict[str, Any]]) -> list[tuple[dict[str, Any], list[str]]]:
    """Return [(word, normalized_token_list)] for anchor matching."""
    return [(w, _norm_tokens(w.get("raw_text", ""))) for w in words]


def find_anchor_span(
    words: list[dict[str, Any]],
    phrase: str,
    index: list[tuple[dict[str, Any], list[str]]] | None = None,
) -> tuple[int, int] | None:
    """Locate a narration phrase in the record clock; return (rec_in, rec_out) or None.

    Token match is substring-tolerant (``token in word`` or ``word in token``) so minor
    ASR drift still anchors. Returns the half-open frame span covering the phrase.
    """
    idx = index if index is not None else build_word_index(words)
    target = _norm_tokens(phrase)
    if not target:
        return None
    n = len(idx)
    for i in range(n):
        j = i
        ok = True
        for tk in target:
            if j >= n:
                ok = False
                break
            wn_tokens = idx[j][1]
            wn = " ".join(wn_tokens)
            if tk not in wn_tokens and tk not in wn and wn not in tk:
                ok = False
                break
            j += 1
        if ok and j > i:
            return int(idx[i][0]["rec_in"]), int(idx[j - 1][0]["rec_out"])
    return None


# ---------------------------------------------------------------------------
# mining
# ---------------------------------------------------------------------------
def make_cue(
    cue_idx: int,
    episode_code: str,
    source_path: str,
    rec_in: int,
    rec_out: int,
    src_in: int,
    words: list[dict[str, Any]] | None = None,
    narration: str = "",
    justification: str = "",
    trigger_tag: str = "Proof Receipt",
    layer: str = "primary",
    audio_db: float = 0.0,
    src_rate=24, record_fps=24,
) -> dict[str, Any]:
    """Cover a fixed record interval with native source samples."""
    rec_dur = rec_out - rec_in
    src_out = src_in + math.ceil(rec_dur * parse_rate(src_rate) / parse_rate(record_fps))
    start_word = end_word = ""
    spoken = ""
    if words is not None:
        inside = [w for w in words if int(w["rec_in"]) >= rec_in and int(w["rec_out"]) <= rec_out]
        if inside:
            start_word = inside[0]["word_id"]
            end_word = inside[-1]["word_id"]
            spoken = " ".join(w.get("raw_text", "") for w in inside)
    return {
        "cue_idx": int(cue_idx),
        "media_type": "video",
        "source_path": source_path,
        "episode_code": episode_code,
        "rec_in": int(rec_in),
        "rec_out": int(rec_out),
        "src_in": int(src_in),
        "src_out": int(src_out),
        "src_rate": str(parse_rate(src_rate)),
        "record_fps": frame_pair(record_fps),
        "start_word": start_word,
        "end_word": end_word,
        "spoken_span_text": spoken or narration,
        "trigger_tag": trigger_tag,
        "editorial_justification": justification,
        "layer": layer,
        "audio_db": float(audio_db),
        "narration_anchor": narration,
    }


def _rec_overlap(a_in: int, a_out: int, b_in: int, b_out: int) -> bool:
    return a_in < b_out and a_out > b_in


def mine_broll_cues(
    batch: list[dict[str, Any]],
    words: list[dict[str, Any]],
    library_index: dict[str, Any],
    existing_cues: list[dict[str, Any]] | None = None,
    ceilings_sec: dict[str, float] | None = None,
    min_frames: int | None = None,
    protected_regions: list[tuple[int, int]] | None = None,
    record_fps=24,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Turn a curated batch definition into validated, deduped cue records.

    ``batch`` items need: ``anchor`` (narration phrase), ``episode_code``, ``src_in_sec``,
    ``narration``, ``justification``, and optionally ``trigger_tag``. Each anchor is located
    in the record clock; the source window is taken from ``src_in_sec`` and stretched/shrunk
    to cover the elapsed record span. Candidates are validated against episode duration and
    end-card ceilings, then dropped if their record span overlaps an existing or accepted cue
    or a ``protected_regions`` record span (e.g. a CTA that must stay on camera).

    Returns ``(cues, report)`` where report lists no-anchor / bound-problem / dropped cues.
    """
    rate = parse_rate(record_fps)
    if min_frames is None:
        min_frames = math.ceil(rate * 11 / 6)
    if min_frames <= 0:
        raise ValueError("Minimum duration must be positive")
    existing = existing_cues or []
    ceilings = ceilings_sec or {}
    index = build_word_index(words)
    protected = protected_regions or []
    cues: list[dict[str, Any]] = []
    report: dict[str, Any] = {"no_anchor": [], "bound_problems": [], "dropped_overlap": [],
                              "dropped_protected": [], "kept": 0}

    for item in batch:
        anchor = item["anchor"]
        ep = item["episode_code"]
        span = find_anchor_span(words, anchor, index)
        if span is None:
            report["no_anchor"].append(anchor)
            continue
        rec_in, rec_out = span
        if rec_out - rec_in < min_frames:
            rec_out = rec_in + min_frames
        info = library_index.get(ep) or {}
        raw = info.get("src_fps", info.get("src_rate"))
        if raw is None and rate != 24:
            raise ValueError(f"Missing native src_fps for {ep}")
        source = parse_rate(raw if raw is not None else 24)
        src_in = round_half_up(Fraction(str(item["src_in_sec"])) * source)
        span_frames = math.ceil((rec_out - rec_in) * source / rate)
        rec_dur = rec_out - rec_in

        # bounds + ceiling validation
        ep_info = library_index.get(ep)
        problems = []
        if src_in < 0:
            problems.append("negative src_in")
        if ep_info:
            dur_frames = int(ep_info.get("total_frames") or round_half_up(Fraction(str(ep_info["dur_ms"])) * source / 1000))
            if src_in + span_frames > dur_frames:
                problems.append("exceeds episode duration")
            ceil = ceilings.get(ep)
            if ceil is not None and src_in + span_frames > int(Fraction(str(ceil)) * source):
                problems.append("exceeds end-card ceiling")
        if problems:
            report["bound_problems"].append({"anchor": anchor, "problems": problems})
            continue

        # protected regions are hard constraints (e.g. CTA stays on camera)
        if any(_rec_overlap(rec_in, rec_out, p0, p1) for p0, p1 in protected):
            report["dropped_protected"].append(anchor)
            continue

        # dedupe against existing + already-accepted
        clash = any(_rec_overlap(rec_in, rec_out, c["rec_in"], c["rec_out"]) for c in existing)
        clash = clash or any(_rec_overlap(rec_in, rec_out, c["rec_in"], c["rec_out"]) for c in cues)
        if clash:
            report["dropped_overlap"].append(anchor)
            continue

        cue = make_cue(
            cue_idx=0,  # renumbered by caller after merge
            episode_code=ep,
            source_path=ep_info["path"] if ep_info else "",
            rec_in=rec_in,
            rec_out=rec_out,
            src_in=src_in,
            words=words, src_rate=source, record_fps=rate,
            narration=item.get("narration", anchor),
            justification=item.get("justification", ""),
            trigger_tag=item.get("trigger_tag", "Proof Receipt"),
        )
        if ep_info:
            cue["total_src_frames"] = dur_frames
            if "scene_out" in item:
                cue["scene_out"] = min(int(item["scene_out"]), dur_frames,
                                       int(Fraction(str(ceil)) * source) if ceil is not None else dur_frames)
                if cue["src_out"] > cue["scene_out"]:
                    report["bound_problems"].append({"anchor": anchor, "problems": ["outside scene"]})
                    continue
        cues.append(cue)

    report["kept"] = len(cues)
    return cues, report


def merge_cues(base: list[dict[str, Any]], new: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge new cues into base, renumber cue_idx 1..N in record order, sort by rec_in."""
    merged = sorted(base + new, key=lambda c: (int(c["rec_in"]), int(c["cue_idx"])))
    for i, c in enumerate(merged, start=1):
        c["cue_idx"] = i
    return merged


# ---------------------------------------------------------------------------
# visual QA
# ---------------------------------------------------------------------------
def _sample_times(src_in: int, src_out: int, fps: int = 24) -> list[float]:
    return [i / float(fps) for i in sorted({src_in + (src_out - src_in - 1) * k // 3 for k in range(4)})]


def extract_cue_strips(
    cue: dict[str, Any],
    out_dir: str | Path,
    ffmpeg: str = "ffmpeg",
    width: int = DEFAULT_STRIP_WIDTH,
    fps: int = 24,
) -> list[Path]:
    """Extract 4 sample frames across a cue's source window into ``out_dir`` as c<idx>_<n>.jpg."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for n, t in enumerate(_sample_times(int(cue["src_in"]), int(cue["src_out"]), float(parse_rate(cue.get("src_rate", fps)))), start=1):
        p = out / f"c{int(cue['cue_idx']):03d}_{n}.jpg"
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-ss", f"{t:.9f}", "-i", str(cue["source_path"]),
             "-frames:v", "1", "-vf", f"scale={width}:-1", "-q:v", "4", str(p)],
            capture_output=True, timeout=60, check=True,
        )
        if p.exists():
            paths.append(p)
    return paths


def measure_strip_brightness(path: str | Path) -> float:
    """Mean luma (0-255) of a strip JPEG; used for the black-frame gate."""
    from PIL import Image
    import numpy as np
    with Image.open(path) as im:
        arr = np.asarray(im.convert("L"), dtype=float)
    return float(arr.mean()) if arr.size else 0.0


def find_dark_cues(
    cues: list[dict[str, Any]],
    strips_dir: str | Path,
    threshold: float = DEFAULT_DARK_THRESHOLD,
) -> list[dict[str, Any]]:
    """Return cues whose any strip mean luma < threshold (already-extracted strips)."""
    dark: list[dict[str, Any]] = []
    strips = Path(strips_dir)
    for cue in cues:
        for n in range(1, 5):
            p = strips / f"c{int(cue['cue_idx']):03d}_{n}.jpg"
            if p.exists() and measure_strip_brightness(p) < threshold:
                dark.append({"cue_idx": cue["cue_idx"], "strip": n, "episode_code": cue["episode_code"]})
                break
    return dark


def qa_broll_cues(
    cues: list[dict[str, Any]],
    library_index: dict[str, Any],
    strips_dir: str | Path,
    ffmpeg: str = "ffmpeg",
    threshold: float = DEFAULT_DARK_THRESHOLD,
    width: int = DEFAULT_STRIP_WIDTH,
) -> dict[str, Any]:
    """Extract strips for every cue (resolving source_path from the library when needed)
    and report dark cues. Writes strips under ``strips_dir``."""
    strips = Path(strips_dir)
    strips.mkdir(parents=True, exist_ok=True)
    resolved = []
    for cue in cues:
        c = dict(cue)
        if not c.get("source_path"):
            ep = library_index.get(c["episode_code"])
            c["source_path"] = ep["path"] if ep else ""
        resolved.append(c)
        if c["source_path"]:
            extract_cue_strips(c, strips, ffmpeg=ffmpeg, width=width)
    dark = find_dark_cues(resolved, strips, threshold=threshold)
    return {"qa_count": len(resolved), "dark": dark, "strips_dir": str(strips)}


def assemble_contact_sheets(
    cues: list[dict[str, Any]],
    strips_dir: str | Path,
    out_dir: str | Path,
    per_sheet: int = DEFAULT_CUES_PER_SHEET,
    label_prefix: str = "cue",
) -> list[Path]:
    """Stack 4-strip rows (one per cue) into multi-cue contact-sheet JPEGs."""
    from PIL import Image, ImageDraw
    strips = Path(strips_dir)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    sheets: list[Path] = []
    ordered = sorted(cues, key=lambda c: int(c["cue_idx"]))
    for s in range(0, len(ordered), per_sheet):
        group = ordered[s:s + per_sheet]
        rows: list[Image.Image] = []
        for cue in group:
            ci = int(cue["cue_idx"])
            imgs = []
            for n in range(1, 5):
                p = strips / f"c{ci:03d}_{n}.jpg"
                if p.exists():
                    with Image.open(p) as im:
                        imgs.append(im.copy())
            if not imgs:
                continue
            w_tot = sum(im.width for im in imgs)
            h_max = max(im.height for im in imgs)
            row = Image.new("RGB", (w_tot, h_max + 20), (18, 18, 18))
            draw = ImageDraw.Draw(row)
            draw.text((6, 3), f"{label_prefix} {ci:03d}", fill=(250, 220, 60))
            x = 0
            for im in imgs:
                row.paste(im, (x, 20))
                x += im.width
            rows.append(row)
        if not rows:
            continue
        sheet_w = max(r.width for r in rows)
        sheet_h = sum(r.height for r in rows)
        sheet = Image.new("RGB", (sheet_w, sheet_h), (10, 10, 10))
        y = 0
        for r in rows:
            sheet.paste(r, (0, y))
            y += r.height
        sp = out / f"sheet_{s // per_sheet + 1:02d}.jpg"
        sheet.save(sp, quality=88)
        sheets.append(sp)
    return sheets


# ---------------------------------------------------------------------------
# dark-cue repair
# ---------------------------------------------------------------------------
def scan_brighter_window(
    source_path: str,
    src_in: int,
    src_out: int,
    ffmpeg: str = "ffmpeg",
    fps: int = 24,
    step_sec: float = 0.5,
    scene_out: int | None = None,
    probe_dir: str | Path | None = None,
) -> int | None:
    """Return the src_in (frames) of the brightest same-length sub-window, or None if no probe.

    Slides a window of the cue's own duration across [src_in, src_out] at ``step_sec``
    and picks the start whose sampled frames are brightest. Used to repair dim cues.
    """
    from PIL import Image
    import numpy as np
    dur_frames = src_out - src_in
    dur_sec = dur_frames / fps
    probe = Path(probe_dir) if probe_dir else None
    if probe:
        probe.mkdir(parents=True, exist_ok=True)
    best_val, best_start = -1.0, None
    bound = src_out if scene_out is None else scene_out
    n_steps = max(0, int(min(bound - src_out, dur_frames) / (fps * step_sec)))
    for k in range(n_steps + 1):
        t0 = src_in / fps + k * step_sec
        if t0 + dur_sec > bound / fps + 1e-6:
            break
        vals = []
        for frac in (0.2, 0.5, 0.8):
            t = t0 + frac * dur_sec
            if probe:
                p = probe / f"probe_{int(t0*100)}_{int(frac*10)}.jpg"
                subprocess.run([ffmpeg, "-y", "-v", "error", "-ss", f"{t:.9f}", "-i", source_path,
                                "-frames:v", "1", "-vf", "scale=160:-1", "-q:v", "5", str(p)],
                               capture_output=True, timeout=30)
                if p.exists():
                    with Image.open(p) as im:
                        vals.append(float(np.asarray(im.convert("L"), dtype=float).mean()))
            else:
                r = subprocess.run([ffmpeg, "-v", "error", "-ss", f"{t:.9f}", "-i", source_path,
                                    "-frames:v", "1", "-vf", "scale=64:-1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                   capture_output=True, timeout=30)
                if r.stdout:
                    vals.append(float(np.frombuffer(r.stdout, dtype=np.uint8).mean()))
        if vals:
            v = sum(vals) / len(vals)
            if v > best_val:
                best_val, best_start = v, int(round(t0 * fps))
    return best_start


def fix_dark_cues(
    plan: dict[str, Any],
    library_index: dict[str, Any],
    dark_cues: list[dict[str, Any]],
    ffmpeg: str = "ffmpeg",
    probe_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Shift each dark cue's src window to the brightest same-length sub-window (rec unchanged)."""
    fixes: list[dict[str, Any]] = []
    by_idx = {int(c["cue_idx"]): c for c in plan["cues"]}
    for d in dark_cues:
        cue = by_idx.get(int(d["cue_idx"]))
        if not cue:
            continue
        ep = library_index.get(cue["episode_code"])
        src_path = cue.get("source_path") or (ep["path"] if ep else "")
        if not src_path:
            continue
        new_start = scan_brighter_window(src_path, int(cue["src_in"]), int(cue["src_out"]),
                                         fps=float(parse_rate(cue.get("src_rate", 24))), scene_out=cue.get("scene_out"), ffmpeg=ffmpeg, probe_dir=probe_dir)
        if new_start is not None and new_start != int(cue["src_in"]) and new_start + cue["src_out"] - cue["src_in"] <= cue.get("scene_out", cue["src_out"]):
            dur = int(cue["src_out"]) - int(cue["src_in"])
            fixes.append({"cue_idx": cue["cue_idx"], "old_src_in": int(cue["src_in"]), "new_src_in": new_start})
            cue["src_in"] = new_start
            cue["src_out"] = new_start + dur
    return {"fixed": fixes, "count": len(fixes)}


# ---------------------------------------------------------------------------
# coverage stats + spotting sheet
# ---------------------------------------------------------------------------
def compute_coverage_stats(
    cues: list[dict[str, Any]],
    total_rec_frames: int,
    fps: int = 24,
) -> dict[str, Any]:
    """Camera/B-roll percentages, cutaway count, median cutaway, longest camera stretch."""
    spans = sorted((int(c["rec_in"]), int(c["rec_out"])) for c in cues if c.get("media_type") == "video")
    # merge overlapping B-roll spans so coverage isn't double-counted
    merged: list[list[int]] = []
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    broll_frames = sum(b - a for a, b in merged)
    camera_frames = max(0, total_rec_frames - broll_frames)
    # longest camera-only stretch: gaps between merged spans (and ends)
    longest = 0
    prev = 0
    for a, b in merged:
        longest = max(longest, a - prev)
        prev = b
    longest = max(longest, total_rec_frames - prev)
    durs = [b - a for a, b in merged]
    return {
        "camera_frames": camera_frames,
        "video_broll_frames": broll_frames,
        "still_broll_frames": 0,
        "camera_pct": round(100 * camera_frames / total_rec_frames, 1) if total_rec_frames else 0.0,
        "video_broll_pct": round(100 * broll_frames / total_rec_frames, 1) if total_rec_frames else 0.0,
        "still_broll_pct": 0.0,
        "total_broll_pct": round(100 * broll_frames / total_rec_frames, 1) if total_rec_frames else 0.0,
        "cutaway_count": len(merged),
        "median_cutaway_s": round(median(durs) / fps, 1) if durs else 0.0,
        "longest_camera_stretch_s": round(longest / fps, 1),
    }


def _tc2f(frame: int, fps: int = 24) -> str:
    ff = frame % fps
    s = (frame // fps) % 60
    m = (frame // (fps * 60)) % 60
    h = frame // (fps * 3600)
    return f"{h:02d}:{m:02d}:{s:02d}:{ff:02d}"


def render_spotting_sheet(
    plan: dict[str, Any],
    out_path: str | Path,
    brief_path: str | Path | None = None,
) -> Path:
    """Render the Markdown spotting sheet (policy + brief + coverage table + cue table)."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    stem = plan.get("stem", "broll")
    stats = plan.get("coverage_stats", {})
    lines = [f"# B-Roll Spotting Sheet — {stem}", ""]
    lines.append(f"Plan: `{stem}_broll_plan.json` · assembly fingerprint `{plan.get('assembly_fingerprint','')}`")
    lines.append("")
    lines.append(f"Record clock: {record_rate(plan)} fps. Timestamps are record TC on the final assembled timeline.")
    lines.append("Native source frames and record timecode use independent clocks.")
    lines.append("")
    if brief_path and Path(brief_path).exists():
        lines.append("## Editorial Appraisal Brief")
        lines.append("")
        lines.append(Path(brief_path).read_text(encoding="utf-8"))
        lines.append("")
    lines.append("## Coverage Summary")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|---|---|")
    for k in ("camera_pct", "video_broll_pct", "still_broll_pct", "cutaway_count",
              "median_cutaway_s", "longest_camera_stretch_s"):
        if k in stats:
            lines.append(f"| {k} | {stats[k]} |")
    lines.append("")
    lines.append("## Spotting Table")
    lines.append("")
    lines.append("| # | Record TC (IN --> OUT) | Audio Cue | Source [Ep] | Source Frames | Trigger & Justification |")
    lines.append("|---|---|---|---|---|---|")
    for c in sorted(plan["cues"], key=lambda c: int(c["cue_idx"])):
        ts = f"{frames_to_tc(int(c['rec_in']), record_rate(plan))} --> {frames_to_tc(int(c['rec_out']), record_rate(plan))}"
        src = Path(c["source_path"]).name + f"  [{c['episode_code']}]"
        framing = f"{c['src_in']}–{c['src_out']} @ {c.get('src_rate', 24)}"
        trig = f"`{c['trigger_tag']}` — {c['editorial_justification']}"
        lines.append(f"| {c['cue_idx']} | {ts} | {c['narration_anchor']} | {src} | {framing} | {trig} |")
    lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


# ---------------------------------------------------------------------------
# anti-repeat, copyright-safe chaining & read-back gate
# ---------------------------------------------------------------------------
def interval_gap_sec(
    a_in: int | float,
    a_out: int | float,
    b_in: int | float,
    b_out: int | float,
    src_fps: float,
) -> float:
    """Return signed separation in seconds between two same-source intervals.

    Negative values indicate overlap; ``0.0 <= gap < min_gap`` indicates contiguous
    or too-close cuts; ``gap >= min_gap`` indicates a clean non-contiguous jump.
    """
    return (max(float(a_in), float(b_in)) - min(float(a_out), float(b_out))) / float(src_fps)


def check_broll_repetitions(
    cues: list[dict[str, Any]],
    *,
    window_clips: int = 5,
    min_consec_gap_s: float = 0.0,
    max_clip_s: float | None = None,
    excluded_patterns: tuple[str, ...] | list[str] | None = None,
    record_fps: float | None = None,
) -> dict[str, Any]:
    """Audit B-roll cues for sequential/window overlaps, close jumps, duration caps, and excluded paths."""
    ordered = sorted(cues, key=lambda c: int(c["rec_in"]))
    consec_overlaps: list[tuple[Any, Any, str, float]] = []
    consec_too_close: list[tuple[Any, Any, str, float]] = []
    window_overlaps: list[tuple[Any, Any, str, float]] = []
    duration_violations: list[tuple[Any, float]] = []
    excluded_hits: list[tuple[Any, str, str]] = []

    pats = [str(p).lower() for p in (excluded_patterns or ())]

    for i, a in enumerate(ordered):
        ep = str(a.get("episode_code") or Path(str(a.get("source_path", ""))).name)
        src_fps = float(parse_rate(a.get("src_rate", 24)))
        rec_fps = float(record_fps) if record_fps is not None else float(record_rate(a))
        dur_s = (int(a["rec_out"]) - int(a["rec_in"])) / rec_fps
        if max_clip_s is not None and dur_s > float(max_clip_s) + 1e-6:
            duration_violations.append((a.get("cue_idx", i), round(dur_s, 3)))

        sp_low = str(a.get("source_path", "")).lower()
        for pat in pats:
            if pat and pat in sp_low:
                excluded_hits.append((a.get("cue_idx", i), str(a.get("source_path", "")), pat))

        if i > 0:
            prev = ordered[i - 1]
            prev_ep = str(prev.get("episode_code") or Path(str(prev.get("source_path", ""))).name)
            if prev_ep == ep:
                gap_s = interval_gap_sec(prev["src_in"], prev["src_out"], a["src_in"], a["src_out"], src_fps)
                if gap_s <= 0.0:
                    consec_overlaps.append((prev.get("cue_idx", i - 1), a.get("cue_idx", i), ep, round(gap_s, 3)))
                elif min_consec_gap_s > 0.0 and gap_s < float(min_consec_gap_s) - 1e-6:
                    consec_too_close.append((prev.get("cue_idx", i - 1), a.get("cue_idx", i), ep, round(gap_s, 3)))

        for j in range(i + 1, min(len(ordered), i + 1 + int(window_clips))):
            b = ordered[j]
            b_ep = str(b.get("episode_code") or Path(str(b.get("source_path", ""))).name)
            if b_ep == ep:
                gap_s = interval_gap_sec(a["src_in"], a["src_out"], b["src_in"], b["src_out"], src_fps)
                if gap_s <= 0.0:
                    window_overlaps.append((a.get("cue_idx", i), b.get("cue_idx", j), ep, round(gap_s, 3)))

    ok = not (consec_overlaps or consec_too_close or window_overlaps or duration_violations or excluded_hits)
    return {
        "ok": ok,
        "consec_overlaps": consec_overlaps,
        "consec_too_close": consec_too_close,
        "window_overlaps": window_overlaps,
        "duration_violations": duration_violations,
        "excluded_hits": excluded_hits,
    }


def chain_beat_to_micro_clips(
    rec_in: int,
    rec_out: int,
    beat_words: list[dict[str, Any]] | None = None,
    *,
    min_clip_f: int = 111,
    max_clip_f: int = 204,
    tempo_targets: tuple[int, ...] = (144, 174, 192, 156, 180),
    snap_tol_f: int = 24,
    seed_idx: int = 0,
) -> list[tuple[int, int]]:
    """Split a sustained beat [rec_in, rec_out) into varied <=max_clip_f micro-clips snapped to words."""
    spans: list[tuple[int, int]] = []
    cur = int(rec_in)
    end = int(rec_out)
    words = beat_words or []
    step_i = 0
    while cur < end:
        rem = end - cur
        if rem <= max_clip_f:
            spans.append((cur, end))
            break
        target_f = int(tempo_targets[(seed_idx + step_i) % len(tempo_targets)])
        if rem - target_f < min_clip_f:
            target_f = rem // 2
        ideal_cut = cur + target_f
        best_cut = ideal_cut
        best_dist = snap_tol_f + 1
        for bw in words:
            wc = int(bw.get("rec_out", -1))
            if cur + min_clip_f <= wc <= cur + max_clip_f and end - wc >= min_clip_f:
                d = abs(wc - ideal_cut)
                if d < best_dist:
                    best_dist, best_cut = d, wc
        spans.append((cur, best_cut))
        cur = best_cut
        step_i += 1
    return spans


def allocate_non_overlapping_slot(
    scene_pool: list[dict[str, Any]],
    dur_s: float,
    tl_rec_in_s: float,
    placed_cues: list[dict[str, Any]],
    scene_cursor: dict[str, float],
    library_index: dict[str, Any],
    ceilings_sec: dict[str, float] | None = None,
    *,
    min_gap_s: float = 2.2,
    horizons: tuple[tuple[float, int], ...] = ((120.0, 10), (60.0, 8), (30.0, 6)),
) -> tuple[dict[str, Any], float] | None:
    """Pick a verified scene and non-overlapping source start time across a recency horizon."""
    if not scene_pool:
        return None
    ceil_map = ceilings_sec or {}
    last_cue = placed_cues[-1] if placed_cues else None
    if len(scene_pool) > 1 and last_cue is not None:
        last_sid = last_cue.get("scene_id")
        last_ep = last_cue.get("episode_code")
        ordered_scenes = (
            [sc for sc in scene_pool if sc["episode_code"] != last_ep]
            + [sc for sc in scene_pool if sc["episode_code"] == last_ep and sc["scene_id"] != last_sid]
            + [sc for sc in scene_pool if sc["scene_id"] == last_sid]
        )
    else:
        ordered_scenes = list(scene_pool)

    n_placed = len(placed_cues)
    for horizon_s, horizon_clips in horizons:
        recent = [
            p for idx_p, p in enumerate(placed_cues)
            if (n_placed - idx_p <= horizon_clips) or (tl_rec_in_s - float(p["tl_rec_in_s"]) <= horizon_s)
        ]
        for sc in ordered_scenes:
            ep = sc["episode_code"]
            if ep not in library_index:
                continue
            entry = library_index[ep]
            ceil_s = float(ceil_map.get(ep, entry["dur_ms"] / 1000.0 - 180.0))
            s_lo = float(sc["src_start_s"])
            s_hi = min(ceil_s, float(sc["src_end_s"]))
            if s_hi - s_lo < dur_s:
                continue
            max_start = s_hi - dur_s
            step = dur_s + max(2.5, min_gap_s)
            cur = float(scene_cursor.get(sc["scene_id"], s_lo))
            if cur < s_lo or cur > max_start:
                cur = s_lo

            candidates: list[float] = []
            pos = cur
            while pos <= max_start + 1e-6:
                candidates.append(min(pos, max_start))
                pos += step
            pos = s_lo
            while pos < cur - 0.5:
                candidates.append(pos)
                pos += step
            pos = s_lo
            while pos <= max_start + 1e-6:
                candidates.append(min(pos, max_start))
                pos += 1.5

            for cand_s in candidates:
                cand_e = cand_s + dur_s
                if last_cue and last_cue["episode_code"] == ep:
                    if interval_gap_sec(last_cue["src_start_s"], last_cue["src_end_s"], cand_s, cand_e, 1.0) < min_gap_s:
                        continue
                if all(
                    p["episode_code"] != ep
                    or interval_gap_sec(p["src_start_s"], p["src_end_s"], cand_s, cand_e, 1.0) >= min_gap_s
                    for p in recent
                ):
                    return (sc, cand_s)
    return None


def propagate_atom_context(
    atoms: list[dict[str, Any]],
    matcher,
    *,
    horizon_s: float = 45.0,
    record_fps: float = 60.0,
) -> dict[int, list[Any]]:
    """Carry forward the active matched scenes across pronoun/follow-up atoms within horizon_s."""
    ctx: dict[int, list[Any]] = {}
    active: list[Any] = []
    active_t = -1e9
    for a in atoms:
        t_s = float(a["rec_in"]) / float(record_fps)
        direct = matcher(a.get("text", ""))
        if direct:
            ctx[int(a["atom_idx"])] = direct
            active = direct
            active_t = t_s
        elif active and (t_s - active_t) <= float(horizon_s):
            ctx[int(a["atom_idx"])] = active
    return ctx


def split_long_gaps_contextual(
    beats: list[dict[str, Any]],
    atoms: list[dict[str, Any]],
    atom_scenes: dict[int, list[dict[str, Any]]],
    *,
    outro_rec_in: int,
    max_gap_s: float = 20.0,
    record_fps: float = 60.0,
    start_after_frame: int = 0,
    tier_cycle: tuple[float, ...] = (3.4, 5.8, 4.3, 7.0, 2.9),
    fallback_scenes: list[dict[str, Any]] | None = None,
    scene_pool_fn=None,
) -> list[dict[str, Any]]:
    """Iteratively split the largest non-outro gaps > max_gap_s with contextual clause-safe beats."""
    work = list(beats)
    max_gap_f = int(round(float(max_gap_s) * float(record_fps)))
    breather_f = int(round(1.5 * float(record_fps)))
    atom_by_idx = {int(a["atom_idx"]): a for a in atoms}

    def find_gaps() -> list[tuple[int, int, int]]:
        work.sort(key=lambda x: int(x["rec_in"]))
        g_list: list[tuple[int, int, int]] = []
        prev = int(start_after_frame)
        for b in work:
            r_in = int(b["rec_in"])
            if r_in - prev > max_gap_f:
                g_list.append((r_in - prev, prev, r_in))
            prev = max(prev, int(b["rec_out"]))
        if int(outro_rec_in) - prev > max_gap_f:
            g_list.append((int(outro_rec_in) - prev, prev, int(outro_rec_in)))
        g_list.sort(reverse=True)
        return g_list

    unsplittable: set[tuple[int, int]] = set()
    tc_i = 0
    passes: list[tuple[float, float, bool]] = [(0.30, 0.70, False), (0.15, 0.85, False)]
    if fallback_scenes:
        passes.append((0.25, 0.75, True))

    while True:
        gaps = [g for g in find_gaps() if (g[1], g[2]) not in unsplittable]
        if not gaps:
            break
        gdur_f, g0, g1 = gaps[0]
        if gdur_f <= max_gap_f:
            break

        placed = False
        for lo_frac, hi_frac, allow_fallback in passes:
            win0 = g0 + int(gdur_f * lo_frac)
            win1 = g0 + int(gdur_f * hi_frac)
            mid_target = g0 + int(gdur_f * (0.45 + 0.12 * ((tc_i % 3) - 1)))
            cands = [
                a for a in atoms
                if not a.get("is_outro")
                and int(a["rec_in"]) >= max(g0 + breather_f, win0)
                and int(a["rec_out"]) <= min(g1 - breather_f, win1)
                and (allow_fallback or int(a["atom_idx"]) in atom_scenes)
            ]
            cands.sort(key=lambda a: abs(int(a["rec_in"]) - mid_target))
            for cand_a in cands:
                ai = int(cand_a["atom_idx"])
                cap_s = float(tier_cycle[tc_i % len(tier_cycle)])
                end_ai = ai
                while (
                    (end_ai + 1) in atom_by_idx
                    and not atom_by_idx[end_ai + 1].get("is_outro")
                    and int(atom_by_idx[end_ai + 1]["rec_out"]) <= g1 - breather_f
                    and (int(atom_by_idx[end_ai + 1]["rec_out"]) - int(cand_a["rec_in"])) / float(record_fps) <= cap_s
                ):
                    end_ai += 1
                r0, r1 = int(cand_a["rec_in"]), int(atom_by_idx[end_ai]["rec_out"])
                dur_s = (r1 - r0) / float(record_fps)
                if dur_s < 2.2:
                    continue
                sc_list = atom_scenes.get(ai) or (fallback_scenes or [])
                if not sc_list:
                    continue
                scene_pool = scene_pool_fn(sc_list, tc_i) if scene_pool_fn else list(sc_list)
                sc0 = scene_pool[0]
                chars = sc0.get("characters_visible", [])
                work.append({
                    "cue_num": 0,
                    "scenes": scene_pool,
                    "a0": ai,
                    "a1": end_ai,
                    "rec_in": r0,
                    "rec_out": r1,
                    "dur_s": dur_s,
                    "priority": "Contextual",
                    "title": f"Contextual ({','.join(chars[:3])})" if chars else "Contextual",
                    "narration": " ".join(atom_by_idx[k].get("text", "") for k in range(ai, end_ai + 1) if k in atom_by_idx),
                })
                tc_i += 1
                placed = True
                break
            if placed:
                break
        if not placed:
            unsplittable.add((g0, g1))

    work.sort(key=lambda b: int(b["rec_in"]))
    return work


def search_library_subtitles(
    library_index: dict[str, Any],
    episode_code: str,
    pattern: str,
    *,
    window_sec: tuple[float, float] | None = None,
) -> list[dict[str, Any]]:
    """Return subtitle hits matching ``pattern`` in ``library_index[episode_code]``."""
    info = library_index.get(episode_code) or {}
    rx = re.compile(pattern, re.IGNORECASE)
    hits: list[dict[str, Any]] = []
    for sub in info.get("subtitles", []):
        st_s = float(sub["start_ms"]) / 1000.0
        en_s = float(sub["end_ms"]) / 1000.0
        if window_sec is not None and not (float(window_sec[0]) <= st_s <= float(window_sec[1])):
            continue
        txt = str(sub.get("text", ""))
        if rx.search(txt):
            hits.append({"start_s": st_s, "end_s": en_s, "text": txt})
    return hits


def allocate_non_overlapping_window(
    used_ranges: dict[str, list[tuple[float, float]]],
    episode_code: str,
    w_start_s: float,
    dur_s: float,
    ep_ceil_s: float,
    *,
    min_gap_s: float = 2.6,
    step_s: float = 2.8,
) -> float | None:
    """Find the earliest start >= w_start_s with >= min_gap_s separation from used ranges."""
    ep_used = used_ranges.setdefault(episode_code, [])
    cursor_s = max(0.0, float(w_start_s))
    for _ in range(300):
        cand_in = round(cursor_s, 3)
        cand_out = cand_in + float(dur_s)
        if cand_out > float(ep_ceil_s):
            return None
        conflict = any(
            interval_gap_sec(cand_in, cand_out, u_in, u_out, 1.0) < min_gap_s
            for u_in, u_out in ep_used
        )
        if not conflict:
            ep_used.append((cand_in, cand_out))
            return cand_in
        cursor_s += step_s
    return None


def gate_broll_export(
    plan: dict[str, Any],
    cutlist: dict[str, Any],
    otio_path: str | Path,
    xml_path: str | Path,
    *,
    check_overlaps: bool = True,
    window_clips: int = 5,
    copyright_safe: bool = False,
    min_consec_gap_s: float | None = None,
    max_clip_s: float | None = None,
    excluded_patterns: tuple[str, ...] | list[str] | None = None,
    check_media_exists: bool = False,
    max_camera_stretch_s: float | None = None,
) -> dict[str, Any]:
    """Read back exported OTIO+XML and cross-check every cue frame-exact (the ALL-GREEN gate).

    Checks: V5/A5/V6/A3 contiguity 0..total, per-cue record placement + source range,
    V6/A3 link-group alignment, XML duration + clipitem counts + track <enabled>/<locked>,
    plus optional 5-clip window overlap, copyright-safe duration/gap, blocklist, and media checks.
    """
    cues = sorted(plan["cues"], key=lambda c: int(c["rec_in"]))
    mapped = map_cutlist_record_intervals(cutlist.get("events", []), record_rate(cutlist))
    total = mapped[-1]["rec_out"] if mapped else 0
    fails: list[str] = []

    from speech_edit_engine.export import xml_supported
    has_xml = xml_supported(cutlist, plan["cues"])
    if not Path(otio_path).exists() or (has_xml and (not xml_path or not Path(xml_path).exists())):
        return {"ok": False, "failures": [f"missing export: {otio_path if not Path(otio_path).exists() else xml_path}"],
                "cue_count": len(cues), "total_rec_frames": total}

    tl = otio.adapters.read_from_file(str(otio_path))
    tracks = {t.name: t for t in tl.tracks}
    v5, v6 = tracks.get("Video 5"), tracks.get("Video 6")
    a3, a5 = tracks.get("Audio 3"), tracks.get("Audio 5")
    if not (v5 and v6 and a3 and a5):
        return {"ok": False, "failures": ["missing V5/V6/A3/A5 tracks"], "total_rec_frames": total}

    v6c = [x for x in v6 if isinstance(x, otio.schema.Clip)]
    a3c = [x for x in a3 if isinstance(x, otio.schema.Clip)]
    if len(v6c) != len(cues) or len(a3c) != len(cues):
        fails.append(f"V6/A3 clip counts {len(v6c)}/{len(a3c)} vs cues {len(cues)}")

    for i, cue in enumerate(cues):
        if i >= len(v6c) or i >= len(a3c):
            break
        vc, ac = v6c[i], a3c[i]
        p = vc.range_in_parent()
        if p.start_time.to_frames() != int(cue["rec_in"]) or p.duration.to_frames() != int(cue["rec_out"] - cue["rec_in"]):
            fails.append(f"cue {cue['cue_idx']}: V6 placement")
        sr = vc.source_range
        if abs(sr.start_time.to_seconds() * float(parse_rate(cue.get("src_rate", 24))) - cue["src_in"]) > 1e-5 or abs(sr.duration.to_seconds() * float(record_rate(cutlist)) - (cue["rec_out"] - cue["rec_in"])) > 1e-5:
            fails.append(f"cue {cue['cue_idx']}: V6 source range")
        ap = ac.range_in_parent()
        if ap.start_time.to_frames() != int(cue["rec_in"]) or ap.duration.to_frames() != int(cue["rec_out"] - cue["rec_in"]):
            fails.append(f"cue {cue['cue_idx']}: A3 placement")
        if vc.metadata.get("Resolve_OTIO", {}).get("Link Group ID") != ac.metadata.get("Resolve_OTIO", {}).get("Link Group ID"):
            fails.append(f"cue {cue['cue_idx']}: link group")

    for name, tr in (("V5", v5), ("V6", v6), ("A3", a3), ("A5", a5)):
        pos = 0
        for child in tr:
            p = child.range_in_parent()
            if p.start_time.to_frames() != pos:
                fails.append(f"{name} discontinuity at {pos}")
                break
            pos = p.start_time.to_frames() + p.duration.to_frames()
        if pos != total:
            fails.append(f"{name} end {pos} != {total}")

    if has_xml:
        root = ET.parse(str(xml_path)).getroot()
        seq = root.find("sequence")
        if seq is None or int(seq.findtext("duration")) != total:
            fails.append("XML duration mismatch")
        else:
            if seq.find("media/video/format/samplecharacteristics/rate") is None:
                fails.append("XML missing Resolve video format")
            v6_items = seq.find("media/video/track[6]").findall("clipitem")
            a3_items = seq.find("media/audio/track[3]").findall("clipitem")
            for ci, ac, cue in zip(v6_items, a3_items, cues):
                for item in (ci, ac):
                    if (int(item.findtext("start")), int(item.findtext("end"))) != (cue["rec_in"], cue["rec_out"]):
                        fails.append("XML B-roll placement mismatch")
            if len(v6_items) != len(cues) or len(a3_items) != len(cues):
                fails.append(f"XML counts {len(v6_items)}/{len(a3_items)} vs {len(cues)}")
        for tr in root.findall(".//track"):
            kids = list(tr)
            if len(kids) < 2 or kids[-2].tag != "enabled" or kids[-1].tag != "locked":
                fails.append("XML track missing enabled/locked flags")
                break

    if check_overlaps or excluded_patterns or copyright_safe:
        eff_min_gap = (2.2 if copyright_safe else 0.0) if min_consec_gap_s is None else float(min_consec_gap_s)
        eff_max_clip = (3.50 if copyright_safe else None) if max_clip_s is None else float(max_clip_s)
        rep = check_broll_repetitions(
            cues,
            window_clips=window_clips,
            min_consec_gap_s=eff_min_gap,
            max_clip_s=eff_max_clip,
            excluded_patterns=excluded_patterns,
            record_fps=float(record_rate(cutlist)),
        )
        if rep["consec_overlaps"]:
            fails.append(f"consecutive source overlaps: {len(rep['consec_overlaps'])}")
        if rep["consec_too_close"]:
            fails.append(f"consecutive source gaps < {eff_min_gap}s: {len(rep['consec_too_close'])}")
        if rep["window_overlaps"]:
            fails.append(f"within-{window_clips}-clip window source overlaps: {len(rep['window_overlaps'])}")
        if rep["duration_violations"]:
            fails.append(f"clips exceeding {eff_max_clip}s: {len(rep['duration_violations'])}")
        if rep["excluded_hits"]:
            fails.append(f"excluded/blocklisted sources: {len(rep['excluded_hits'])}")

    if check_media_exists:
        missing_srcs = sorted({str(c["source_path"]) for c in cues if not Path(str(c["source_path"])).exists()})
        if missing_srcs:
            fails.append(f"missing media files: {len(missing_srcs)} ({missing_srcs[0]})")

    if max_camera_stretch_s is not None:
        cov = plan.get("coverage_stats") or compute_coverage_stats(cues, total, float(record_rate(cutlist)))
        stretch = float(cov.get("longest_camera_stretch_s", 0.0))
        if stretch > float(max_camera_stretch_s):
            fails.append(f"longest_camera_stretch_s {stretch:.1f}s > {float(max_camera_stretch_s):.1f}s")

    return {"ok": not fails, "failures": fails, "cue_count": len(cues), "total_rec_frames": total}


# ---------------------------------------------------------------------------
# orchestration
# ---------------------------------------------------------------------------
def build_broll_plan(
    cutlist: dict[str, Any],
    base_cues: list[dict[str, Any]],
    new_cues: list[dict[str, Any]],
    stem: str,
) -> dict[str, Any]:
    """Assemble a full plan dict (merged+renumbered cues, coverage stats, fingerprint)."""
    from speech_edit_engine.schemas import compute_revision_fingerprint
    merged = merge_cues(base_cues, new_cues)
    mapped = map_cutlist_record_intervals(cutlist.get("events", []), record_rate(cutlist))
    total = mapped[-1]["rec_out"] if mapped else 0
    rate = record_rate(cutlist)
    for cue in merged:
        if record_rate(cue) != rate or cue["rec_out"] > total:
            raise ValueError("Stale B-roll rate or cue beyond program end")
    stats = compute_coverage_stats(merged, total, float(rate))
    return {
        "schema_version": SCHEMA_VERSION,
        "stem": stem,
        "appraisal_brief": "",
        "assembly_fingerprint": compute_revision_fingerprint(cutlist),
        "cues": merged,
        "coverage_stats": stats,
        "record_fps": frame_pair(rate),
    }


def run_broll_pipeline(
    batch: list[dict[str, Any]],
    words: list[dict[str, Any]],
    library_index: dict[str, Any],
    cutlist: dict[str, Any],
    stem: str,
    project_dir: str | Path,
    base_cues: list[dict[str, Any]] | None = None,
    ceilings_sec: dict[str, float] | None = None,
    min_frames: int | None = None,
    ffmpeg: str = "ffmpeg",
    do_qa: bool = True,
    do_fix: bool = True,
    protected_regions: list[tuple[int, int]] | None = None,
) -> dict[str, Any]:
    """Mine -> (QA -> fix) -> export -> gate -> spotting sheet. Returns a summary dict."""
    from speech_edit_engine.export import export_broll_otio, export_broll_xml, xml_supported
    proj = Path(project_dir)
    tr_dir = proj / "03_Transcripts"
    br_dir = proj / "04_Timelines" / "B-Roll"
    br_dir.mkdir(parents=True, exist_ok=True)

    cutlist = resolve_cutlist_paths(cutlist, proj)
    base = base_cues or []
    new_cues, report = mine_broll_cues(batch, words, library_index, base, ceilings_sec, min_frames,
                                       protected_regions=protected_regions, record_fps=record_rate(cutlist))
    plan = build_broll_plan(cutlist, base, new_cues, stem)

    qa_report: dict[str, Any] = {}
    fix_report: dict[str, Any] = {}
    if do_qa:
        qa = qa_broll_cues(plan["cues"], library_index, tr_dir / "QA" / "broll_strips", ffmpeg=ffmpeg)
        qa_report = qa
        if do_fix and qa["dark"]:
            fix_report = fix_dark_cues(plan, library_index, qa["dark"], ffmpeg=ffmpeg,
                                       probe_dir=tr_dir / "QA" / "broll_strips" / "probe")

    if fix_report.get("count"):
        qa_report = qa_broll_cues(plan["cues"], library_index, tr_dir / "QA" / "broll_strips", ffmpeg=ffmpeg)
    plan["coverage_stats"] = compute_coverage_stats(
        plan["cues"], map_cutlist_record_intervals(cutlist.get("events", []), record_rate(cutlist))[-1]["rec_out"], float(record_rate(cutlist)))

    otio_path = br_dir / f"{stem}_broll.otio"
    xml_path = br_dir / f"{stem}_broll.xml"
    export_broll_otio(plan, cutlist, otio_path, stem)
    if xml_supported(cutlist, plan["cues"]):
        export_broll_xml(plan, cutlist, xml_path, stem)
    else:
        xml_path = None
    gate = gate_broll_export(plan, cutlist, otio_path, xml_path)
    sheet = render_spotting_sheet(plan, br_dir / f"{stem}_minimal_broll_spotting_sheet.md")

    write_json(tr_dir / f"{stem}_broll_plan.json", plan)
    return {
        "cue_count": len(plan["cues"]),
        "coverage": plan["coverage_stats"],
        "mine_report": report,
        "qa": qa_report.get("dark", "skipped"),
        "fixes": fix_report.get("fixed", []),
        "gate_ok": gate["ok"],
        "gate_failures": gate["failures"],
        "otio": str(otio_path),
        "xml": str(xml_path) if xml_path else None, "xml_status": "written" if xml_path else "unsupported",
        "spotting_sheet": str(sheet),
    }
