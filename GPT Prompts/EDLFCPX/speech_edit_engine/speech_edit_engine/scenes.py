"""Reusable PySceneDetect shot-boundary extractor and Windows-safe contact-sheet builder (§6)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
from scenedetect import ContentDetector, detect

from speech_edit_engine.schemas import SCHEMA_VERSION, write_json


def detect_video_scenes(
    video_path: str | Path,
    threshold: float = 27.0,
    min_scene_len: int | None = None,
    out_path: str | Path | None = None,
) -> dict[str, Any]:
    """Detect shot boundaries using PySceneDetect ContentDetector."""
    vpath = Path(video_path).resolve()
    from speech_edit_engine.probe import probe_media_file
    from fractions import Fraction
    import math
    video = probe_media_file(vpath, measure_levels=False)["video"]
    rate = Fraction(video["src_rate_num"], video["src_rate_den"])
    if min_scene_len is None:
        min_scene_len = math.ceil(rate * 15 / 24)
    scene_list = detect(str(vpath), ContentDetector(threshold=threshold, min_scene_len=min_scene_len))
    scenes: list[dict[str, Any]] = []
    for idx, (start_tc, end_tc) in enumerate(scene_list):
        scenes.append(
            {
                "scene_idx": idx,
                "start_sec": round(start_tc.get_seconds(), 4),
                "end_sec": round(end_tc.get_seconds(), 4),
                "start_frame": start_tc.get_frames(),
                "end_frame": end_tc.get_frames(),
                "start_tc": start_tc.get_timecode(),
                "end_tc": end_tc.get_timecode(),
            }
        )
    result = {
        "schema_version": SCHEMA_VERSION,
        "video_path": str(vpath),
        "src_fps": str(rate),
        "min_scene_len": min_scene_len,
        "threshold": threshold,
        "scene_count": len(scenes),
        "scenes": scenes,
    }
    if out_path is not None:
        write_json(out_path, result)
    return result


def build_contact_sheet(
    cues: list[dict[str, Any]],
    out_jpg: str | Path,
    temp_dir: str | Path,
    frame_width: int = 320,
) -> Path:
    """Build a 4-frame horizontal strip contact sheet per cue with Windows PIL lock safety.

    Always copies temp images inside `with Image.open(tmp) as im:` before unlinking.
    """
    out_path = Path(out_jpg)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_root = Path(temp_dir)
    tmp_root.mkdir(parents=True, exist_ok=True)

    rows: list[Image.Image] = []
    for c_idx, cue in enumerate(cues):
        vpath = str(cue["source_path"])
        s_in = float(cue["src_in_sec"])
        s_out = float(cue["src_out_sec"])
        dur = max(0.1, s_out - s_in)
        sample_times = [
            min(s_out - 0.05, s_in + 0.3),
            s_in + dur * 0.35,
            s_in + dur * 0.70,
            max(s_in + 0.05, s_out - 0.3),
        ]

        strip_imgs: list[Image.Image] = []
        for f_idx, t_sec in enumerate(sample_times):
            tmp_jpg = tmp_root / f"cue_{c_idx:03d}_f{f_idx}.jpg"
            cmd = [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                f"{t_sec:.3f}",
                "-i",
                vpath,
                "-frames:v",
                "1",
                "-vf",
                f"scale={frame_width}:-1",
                str(tmp_jpg),
            ]
            subprocess.run(cmd, check=False)
            if tmp_jpg.exists():
                with Image.open(tmp_jpg) as im:
                    strip_imgs.append(im.copy())
                tmp_jpg.unlink()

        if strip_imgs:
            w_tot = sum(im.width for im in strip_imgs)
            h_max = max(im.height for im in strip_imgs)
            row = Image.new("RGB", (w_tot, h_max + 22), (20, 20, 20))
            draw = ImageDraw.Draw(row)
            label = f"{cue.get('cue_id', f'C{c_idx+1}')} | {Path(vpath).name} [{s_in:.2f}s - {s_out:.2f}s]"
            draw.text((6, 4), label, fill=(240, 240, 240))
            x = 0
            for im in strip_imgs:
                row.paste(im, (x, 22))
                x += im.width
            rows.append(row)

    if not rows:
        placeholder = Image.new("RGB", (frame_width * 4, 80), (30, 30, 30))
        placeholder.save(out_path, quality=90)
        return out_path

    sheet_w = max(r.width for r in rows)
    sheet_h = sum(r.height for r in rows)
    sheet = Image.new("RGB", (sheet_w, sheet_h), (10, 10, 10))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height
    sheet.save(out_path, quality=90)
    return out_path
