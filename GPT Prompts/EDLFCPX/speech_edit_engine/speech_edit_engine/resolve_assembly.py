"""Direct DaVinci Resolve Studio assembly from canonical cutlists and B-roll plans."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from speech_edit_engine.schemas import read_json
from speech_edit_engine.timing import record_rate

DEFAULT_DRT_DIR = Path(r"f:\GitHub\Small-Scripts\DaVinci Resolve")
DEFAULT_RESOLVE_MODULES = Path(r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules")


def default_drt_path(rec_fps: Any, hdr: bool = True, drt_dir: Path = DEFAULT_DRT_DIR) -> Path:
    """Return the studio .drt template path, defaulting to HDR."""
    rate_val = float(record_rate({"record_fps": rec_fps}) if not isinstance(rec_fps, (int, float)) else rec_fps)
    rate_tag = "60p" if rate_val >= 50.0 else "24p"
    dyn = "HDR" if hdr else "SDR"
    return drt_dir / f"1. Assembly {rate_tag} {dyn}.drt"


def build_append_record(
    mpi: Any,
    src_in: int,
    src_out: int,
    rec_in: int,
    start_frame: int,
    track_index: int,
    media_type: int,
) -> dict[str, Any]:
    """Build an AppendToTimeline dict with EXCLUSIVE endFrame (never src_out - 1)."""
    s_in = int(src_in)
    s_out = int(src_out)
    if s_out <= s_in:
        raise ValueError(f"Invalid source range [{s_in}, {s_out})")
    return {
        "mediaPoolItem": mpi,
        "startFrame": s_in,
        "endFrame": s_out,
        "recordFrame": int(start_frame) + int(rec_in),
        "trackIndex": int(track_index),
        "mediaType": int(media_type),
    }


def verify_timeline_contiguity(
    v5_items: list[Any],
    a5_items: list[Any],
    v6_items: list[Any] | None = None,
    *,
    small_gap_threshold: int = 10,
) -> dict[str, Any]:
    """Verify 0 gaps on V5/A5 and 0 unintended small gaps (<10f) on consecutive V6 B-roll."""
    v5_gaps = [
        (i, v5_items[i].GetStart() - v5_items[i - 1].GetEnd())
        for i in range(1, len(v5_items))
        if v5_items[i].GetStart() != v5_items[i - 1].GetEnd()
    ]
    a5_gaps = [
        (i, a5_items[i].GetStart() - a5_items[i - 1].GetEnd())
        for i in range(1, len(a5_items))
        if a5_items[i].GetStart() != a5_items[i - 1].GetEnd()
    ]
    v6_small_gaps: list[tuple[int, int]] = []
    if v6_items:
        v6_small_gaps = [
            (i, v6_items[i].GetStart() - v6_items[i - 1].GetEnd())
            for i in range(1, len(v6_items))
            if 0 < (v6_items[i].GetStart() - v6_items[i - 1].GetEnd()) < small_gap_threshold
        ]
    if v5_gaps or a5_gaps or v6_small_gaps:
        raise AssertionError(
            f"Timeline gap check failed: v5_gaps={v5_gaps}, a5_gaps={a5_gaps}, v6_small_gaps={v6_small_gaps}"
        )
    return {"v5_count": len(v5_items), "a5_count": len(a5_items), "v6_count": len(v6_items or []), "ok": True}


def _get_or_create_bin(mp: Any, parent: Any, name: str) -> Any:
    for sub in parent.GetSubFolderList():
        if sub.GetName() == name:
            return sub
    return mp.AddSubFolder(parent, name)


def assemble_resolve_project(
    project_dir: str | Path,
    cutlist_path: str | Path,
    *,
    broll_plan_path: str | Path | None = None,
    drt_path: str | Path | None = None,
    hdr: bool = True,
    obs_channel: int = 11,
    broll_gain_db: float = -96.0,
) -> dict[str, Any]:
    """Assemble Mode 2 (Minimal B-Roll) or Mode 3 (Monologue) directly in DaVinci Resolve."""
    if str(DEFAULT_RESOLVE_MODULES) not in sys.path:
        sys.path.insert(0, str(DEFAULT_RESOLVE_MODULES))
    import DaVinciResolveScript as dvr  # type: ignore

    proj_dir = Path(project_dir)
    cutlist = read_json(cutlist_path)
    events = cutlist["events"]
    rate = record_rate(cutlist)
    rate_str = "60" if float(rate) >= 50.0 else "24"
    template = Path(drt_path) if drt_path else default_drt_path(float(rate), hdr=hdr)
    if not template.exists():
        raise FileNotFoundError(f"Missing DRT template: {template}")

    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        raise RuntimeError("DaVinci Resolve is not running")
    pm = resolve.GetProjectManager()
    proj = pm.LoadProject(proj_dir.name) or pm.CreateProject(proj_dir.name)
    if not proj:
        raise RuntimeError(f"Could not create/load Resolve project: {proj_dir.name}")

    proj.SetSetting("timelineResolutionWidth", "1920")
    proj.SetSetting("timelineResolutionHeight", "1080")
    proj.SetSetting("timelineFrameRate", rate_str)
    proj.SetSetting("timelinePlaybackFrameRate", rate_str)

    mp = proj.GetMediaPool()
    root = mp.GetRootFolder()
    f_foot = _get_or_create_bin(mp, root, "02_Footage")
    b_cam = _get_or_create_bin(mp, f_foot, "Camera")
    b_broll = _get_or_create_bin(mp, f_foot, "B-Roll")
    _get_or_create_bin(mp, f_foot, "Images")
    b_tl = _get_or_create_bin(mp, root, "04_Timelines")
    f_gfx = _get_or_create_bin(mp, root, "05_GFX_Audio")
    _get_or_create_bin(mp, f_gfx, "Motion Graphics")

    mp.SetCurrentFolder(b_tl)
    tl = proj.GetCurrentTimeline()
    dyn_tag = "HDR" if hdr else "SDR"
    if not tl or dyn_tag not in tl.GetName():
        tl = mp.ImportTimelineFromFile(str(template))
        if not tl:
            raise RuntimeError(f"Failed to import DRT: {template}")
        proj.SetCurrentTimeline(tl)
        tl.SetName(tl.GetName().replace("Assembly", proj.GetName()))

    start_frame = tl.GetStartFrame()

    # Camera A-Roll (V5/A5)
    mp.SetCurrentFolder(b_cam)
    cam_clips = {c.GetClipProperty("File Path"): c for c in b_cam.GetClipList() if c.GetClipProperty("File Path")}
    cam_needed = []
    for ev in events:
        if ev["source_path"] not in cam_clips and ev["source_path"] not in cam_needed:
            cam_needed.append(ev["source_path"])
    for i in range(0, len(cam_needed), 5):
        for c in (mp.ImportMedia(cam_needed[i : i + 5]) or []):
            cam_clips[c.GetClipProperty("File Path")] = c

    for mpi in cam_clips.values():
        orig = json.loads(mpi.GetAudioMapping())
        emb = orig.get("embedded_audio_channels", 12)
        ch = [obs_channel] if emb >= obs_channel else [1]
        ok = mpi.SetAudioMapping(json.dumps({
            "embedded_audio_channels": emb,
            "linked_audio": {},
            "track_mapping": {"1": {"channel_idx": ch, "mute": False, "type": "Mono"}},
        }))
        if not ok:
            raise RuntimeError(f"Camera SetAudioMapping failed: {mpi.GetName()}")

    for tt, idx in [("video", 5), ("audio", 5), ("video", 6), ("audio", 3)]:
        old = tl.GetItemListInTrack(tt, idx)
        if old:
            tl.DeleteClips(old, False)

    for i in range(0, len(events), 35):
        chunk = events[i : i + 35]
        v_infos = [
            build_append_record(cam_clips[ev["source_path"]], ev["src_in"], ev["src_out"], ev["rec_in"], start_frame, 5, 1)
            for ev in chunk
        ]
        a_infos = [
            build_append_record(cam_clips[ev["source_path"]], ev["src_in"], ev["src_out"], ev["rec_in"], start_frame, 5, 2)
            for ev in chunk
        ]
        v_its = mp.AppendToTimeline(v_infos)
        a_its = mp.AppendToTimeline(a_infos)
        if not v_its or not a_its or len(v_its) != len(a_its) or len(v_its) != len(chunk):
            raise RuntimeError("Camera AppendToTimeline mismatch")
        for v_it, a_it in zip(v_its, a_its):
            tl.SetClipsLinked([v_it, a_it], True)

    # Optional Mode 2 B-Roll (V6/A3)
    if broll_plan_path:
        plan = read_json(broll_plan_path)
        cues = sorted(plan["cues"], key=lambda c: int(c["rec_in"]))
        mp.SetCurrentFolder(b_broll)
        broll_clips = {c.GetClipProperty("File Path"): c for c in b_broll.GetClipList() if c.GetClipProperty("File Path")}
        broll_needed = []
        for c in cues:
            if c["source_path"] not in broll_clips and c["source_path"] not in broll_needed:
                broll_needed.append(c["source_path"])
        for i in range(0, len(broll_needed), 5):
            for c in (mp.ImportMedia(broll_needed[i : i + 5]) or []):
                broll_clips[c.GetClipProperty("File Path")] = c

        for mpi in broll_clips.values():
            orig = json.loads(mpi.GetAudioMapping())
            emb = orig.get("embedded_audio_channels", 6)
            layout = [1, 2, 3, 4, 5, 6] if emb >= 6 else ([1, 2] if emb == 2 else [1])
            ch_type = "5.1" if len(layout) == 6 else ("Stereo" if len(layout) == 2 else "Mono")
            ok = mpi.SetAudioMapping(json.dumps({
                "embedded_audio_channels": emb,
                "linked_audio": {},
                "track_mapping": {"1": {"channel_idx": layout, "mute": False, "type": ch_type}},
            }))
            if not ok:
                raise RuntimeError(f"B-Roll SetAudioMapping failed: {mpi.GetName()}")

        for i in range(0, len(cues), 36):
            chunk = cues[i : i + 36]
            v_infos = [
                build_append_record(broll_clips[c["source_path"]], c["src_in"], c["src_out"], c["rec_in"], start_frame, 6, 1)
                for c in chunk
            ]
            a_infos = [
                build_append_record(broll_clips[c["source_path"]], c["src_in"], c["src_out"], c["rec_in"], start_frame, 3, 2)
                for c in chunk
            ]
            v_its = mp.AppendToTimeline(v_infos)
            a_its = mp.AppendToTimeline(a_infos)
            if not v_its or not a_its or len(v_its) != len(a_its) or len(v_its) != len(chunk):
                raise RuntimeError(f"B-roll AppendToTimeline mismatch in chunk {i}")
            for v_it, a_it in zip(v_its, a_its):
                tl.SetClipsLinked([v_it, a_it], True)
                a_it.SetProperty("Volume", float(broll_gain_db))

    v5 = tl.GetItemListInTrack("video", 5) or []
    a5 = tl.GetItemListInTrack("audio", 5) or []
    v6 = tl.GetItemListInTrack("video", 6) or []
    check = verify_timeline_contiguity(v5, a5, v6 if broll_plan_path else None)

    target_dir = str(proj_dir / "06_Renders")
    proj.SetRenderSettings({"TargetDir": target_dir})
    jid = proj.AddRenderJob()
    job = [j for j in proj.GetRenderJobList() if j["JobId"] == jid][0]
    if job["TargetDir"] != target_dir:
        raise AssertionError(f"TargetDir mismatch: {job['TargetDir']} != {target_dir}")
    proj.DeleteRenderJob(jid)
    pm.SaveProject()

    return {
        "project": proj.GetName(),
        "timeline": tl.GetName(),
        "target_dir": target_dir,
        **check,
    }
