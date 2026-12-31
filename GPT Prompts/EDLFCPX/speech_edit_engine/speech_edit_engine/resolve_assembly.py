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


def format_drt_timeline_name(template_name: str, project_name: str, variant: str | None = None) -> str:
    """Replace 'Assembly' in a studio DRT timeline name with the project folder name and optional -top/-vertbot suffix."""
    base = template_name.replace("Assembly", project_name) if "Assembly" in template_name else f"1. {project_name} {template_name}".strip()
    if variant:
        tag = variant.strip().lstrip("-").lower()
        if tag in ("top", "vertbot", "bot") and not base.endswith(f"-{tag}"):
            return f"{base}-{tag}"
    return base


def _extract_otio_media_url(clip_obj: dict[str, Any]) -> str:
    """Read target_url from either legacy media_reference or OTIO 0.17+ media_references.DEFAULT_MEDIA."""
    mr = clip_obj.get("media_reference") or {}
    if mr.get("target_url"):
        return str(mr["target_url"])
    dm = (clip_obj.get("media_references") or {}).get("DEFAULT_MEDIA") or {}
    return str(dm.get("target_url", ""))


def _resolve_otio_clip_path(clip_obj: dict[str, Any], project_dir: Path | None = None) -> str:
    """Convert an OTIO clip's media URL/path to a native path, with basename fallback under 02_Footage/Camera."""
    import os
    import urllib.parse

    raw_url = _extract_otio_media_url(clip_obj)
    if raw_url.lower().startswith("file:"):
        parsed = urllib.parse.urlparse(raw_url)
        p_str = urllib.parse.unquote(parsed.path)
        if os.name == "nt" and p_str.startswith("/") and len(p_str) > 2 and p_str[2] == ":":
            p_str = p_str[1:]
        cand = Path(os.path.normpath(p_str))
    else:
        cand = Path(raw_url) if raw_url else Path("")
    if cand and cand.exists():
        return str(cand)
    if project_dir is not None:
        base_name = clip_obj.get("name") or (cand.name if str(cand) else "")
        for sub in ("02_Footage/Camera", "02_Footage/B-Roll"):
            alt = project_dir / sub / base_name
            if alt.exists():
                return str(alt.resolve())
    return str(cand)


def _timeline_matches_project(tl: Any, project_name: str, dyn_tag: str) -> bool:
    """Return True only when an existing timeline matches both the project name and HDR/SDR tag."""
    if not tl:
        return False
    nm = tl.GetName()
    return project_name in nm and dyn_tag in nm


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


def _normalize_broll_entries(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Accept either plan['cues'] or plan['clips'], sorted by rec_in."""
    items = plan.get("cues") if "cues" in plan else plan.get("clips", [])
    return sorted(items, key=lambda c: int(c["rec_in"]))


def _normalize_gfx_entries(manifest: dict[str, Any], fps: float = 60.0) -> list[dict[str, Any]]:
    """Accept either canonical manifest['cues'] or card-style manifest['cards']."""
    if "cues" in manifest:
        cues = [c for c in manifest.get("cues", []) if not c.get("orphaned")]
        return sorted(cues, key=lambda c: int(c["rec_in"]))
    cards = manifest.get("cards", [])
    norm: list[dict[str, Any]] = []
    for c in cards:
        fp = str(c.get("file_path") or c.get("output_file") or "")
        rec_in = int(c["rec_in"]) if "rec_in" in c else int(round(float(c["in_sec"]) * fps))
        dur_f = int(c["duration_frames"]) if "duration_frames" in c else int(round(float(c["dur_sec"]) * fps))
        mode = c.get("mode")
        if not mode:
            mode = "OVL" if (fp.endswith("_OVL.mov") or "style" in c) else "FULL"
        norm.append({
            "id": c.get("id", Path(fp).stem),
            "output_file": fp,
            "rec_in": rec_in,
            "duration_frames": dur_f,
            "mode": mode,
        })
    return sorted(norm, key=lambda c: int(c["rec_in"]))


def _get_or_create_bin(mp: Any, parent: Any, name: str) -> Any:
    for sub in parent.GetSubFolderList():
        if sub.GetName() == name:
            return sub
    return mp.AddSubFolder(parent, name)


def _index_pool_paths(folder: Any, out: dict[str, Any]) -> None:
    import os
    for c in folder.GetClipList() or []:
        fp = c.GetClipProperty("File Path")
        if fp:
            out[os.path.normcase(os.path.normpath(fp))] = c
    for sub in folder.GetSubFolderList() or []:
        _index_pool_paths(sub, out)


def _normalize_broll_audio_mapping(mpi: Any) -> None:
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


def assemble_resolve_project(
    project_dir: str | Path,
    cutlist_path: str | Path,
    *,
    broll_plan_path: str | Path | None = None,
    checkerboard_plan_path: str | Path | None = None,
    gfx_manifest_path: str | Path | None = None,
    drt_path: str | Path | None = None,
    hdr: bool = True,
    obs_channel: int = 11,
    broll_gain_db: float = 0.0,
) -> dict[str, Any]:
    """Assemble Mode 2 (Minimal B-Roll), Checkerboard (V1/V2), V9 GFX, or Mode 3 (Monologue) directly in DaVinci Resolve."""
    import os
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
    if not _timeline_matches_project(tl, proj.GetName(), dyn_tag):
        tl = mp.ImportTimelineFromFile(str(template))
        if not tl:
            raise RuntimeError(f"Failed to import DRT: {template}")
        proj.SetCurrentTimeline(tl)
        tl.SetName(format_drt_timeline_name(tl.GetName(), proj.GetName()))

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

    clear_tracks: list[tuple[str, int]] = [("video", 5), ("audio", 5), ("video", 6), ("audio", 3)]
    for a_fan in range(6, 11):
        clear_tracks.append(("audio", a_fan))
    if checkerboard_plan_path:
        clear_tracks.extend([("video", 1), ("audio", 1), ("video", 2), ("audio", 2)])
    for tt, idx in clear_tracks:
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

    pool_by_norm: dict[str, Any] = {}
    _index_pool_paths(root, pool_by_norm)

    def _ensure_broll_pool(paths: list[str]) -> dict[str, Any]:
        mp.SetCurrentFolder(b_broll)
        missing = []
        seen_norm: set[str] = set()
        for p in paths:
            np_key = os.path.normcase(os.path.normpath(p))
            if np_key not in pool_by_norm and np_key not in seen_norm:
                seen_norm.add(np_key)
                missing.append(p)
        for i in range(0, len(missing), 5):
            for c in (mp.ImportMedia(missing[i : i + 5]) or []):
                fp = c.GetClipProperty("File Path")
                if fp:
                    pool_by_norm[os.path.normcase(os.path.normpath(fp))] = c
        res_map: dict[str, Any] = {}
        for p in paths:
            np_key = os.path.normcase(os.path.normpath(p))
            mpi = pool_by_norm[np_key]
            _normalize_broll_audio_mapping(mpi)
            res_map[p] = mpi
        return res_map

    # Optional 100% Checkerboard B-Roll (V1/A1 + V2/A2)
    if checkerboard_plan_path:
        cb_plan = read_json(checkerboard_plan_path)
        cb_cues = _normalize_broll_entries(cb_plan)
        cb_clips = _ensure_broll_pool([c["source_path"] for c in cb_cues])
        for track_idx, subset in ((1, cb_cues[0::2]), (2, cb_cues[1::2])):
            for i in range(0, len(subset), 36):
                chunk = subset[i : i + 36]
                v_infos = [
                    build_append_record(cb_clips[c["source_path"]], c["src_in"], c["src_out"], c["rec_in"], start_frame, track_idx, 1)
                    for c in chunk
                ]
                a_infos = [
                    build_append_record(cb_clips[c["source_path"]], c["src_in"], c["src_out"], c["rec_in"], start_frame, track_idx, 2)
                    for c in chunk
                ]
                v_its = mp.AppendToTimeline(v_infos)
                a_its = mp.AppendToTimeline(a_infos)
                if not v_its or not a_its or len(v_its) != len(a_its) or len(v_its) != len(chunk):
                    raise RuntimeError(f"Checkerboard V{track_idx} AppendToTimeline mismatch in chunk {i}")
                for v_it, a_it in zip(v_its, a_its):
                    tl.SetClipsLinked([v_it, a_it], True)
                    a_it.SetProperty("Volume", float(broll_gain_db))

    # Optional Mode 2 B-Roll (V6/A3)
    if broll_plan_path:
        plan = read_json(broll_plan_path)
        cues = _normalize_broll_entries(plan)
        broll_clips = _ensure_broll_pool([c["source_path"] for c in cues])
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

    if gfx_manifest_path:
        place_gfx_in_resolve(proj.GetName(), gfx_manifest_path)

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
    tl.SetCurrentTimecode("00:00:00:00")
    pm.SaveProject()

    return {
        "project": proj.GetName(),
        "timeline": tl.GetName(),
        "target_dir": target_dir,
        **check,
    }


def _find_bin_recursive(folder: Any, name: str) -> Any:
    for sub in folder.GetSubFolderList() or []:
        if sub.GetName() == name:
            return sub
        found = _find_bin_recursive(sub, name)
        if found:
            return found
    return None


def place_gfx_in_resolve(
    project_name: str,
    gfx_manifest_path: str | Path,
    *,
    track_index: int = 9,
    bin_name: str = "Motion Graphics",
) -> dict[str, Any]:
    """Purge stale bin clips, re-import fresh `.mov` files, set Straight alpha on OVL, place on V9, and save."""
    if str(DEFAULT_RESOLVE_MODULES) not in sys.path:
        sys.path.insert(0, str(DEFAULT_RESOLVE_MODULES))
    import DaVinciResolveScript as dvr  # type: ignore

    manifest = read_json(gfx_manifest_path)
    cues = _normalize_gfx_entries(manifest, fps=float(manifest.get("fps") or 60.0))

    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        raise RuntimeError("DaVinci Resolve is not running")
    pm = resolve.GetProjectManager()
    cur = pm.GetCurrentProject()
    if cur and cur.GetName() != project_name:
        pm.SaveProject()
    proj = cur if (cur and cur.GetName() == project_name) else pm.LoadProject(project_name)
    if not proj:
        raise RuntimeError(f"Could not load Resolve project: {project_name}")

    tl = proj.GetCurrentTimeline()
    if not tl:
        raise RuntimeError("No active timeline")
    sf = tl.GetStartFrame()

    while tl.GetTrackCount("video") < track_index:
        tl.AddTrack("video")
    existing_v = tl.GetItemListInTrack("video", track_index) or []
    if existing_v:
        tl.DeleteClips(existing_v, False)
    try:
        tl.SetTrackName("video", track_index, "Motion Graphics")
    except Exception:
        pass

    mp = proj.GetMediaPool()
    root = mp.GetRootFolder()
    gfx_bin = _find_bin_recursive(root, bin_name) or mp.AddSubFolder(root, bin_name)
    mp.SetCurrentFolder(gfx_bin)

    old_clips = gfx_bin.GetClipList() or []
    if old_clips:
        mp.DeleteClips(old_clips)

    to_import = [str(Path(c["output_file"])) for c in cues if Path(c["output_file"]).exists()]
    by_name: dict[str, Any] = {}
    for it in mp.ImportMedia(to_import) or []:
        by_name[it.GetName()] = it

    alpha_set = 0
    for c in cues:
        if c.get("mode") == "OVL":
            it = by_name.get(Path(c["output_file"]).name)
            if it and it.SetClipProperty("Alpha mode", "Straight"):
                alpha_set += 1

    clip_infos = [
        {
            "mediaPoolItem": by_name[Path(c["output_file"]).name],
            "startFrame": 0,
            "endFrame": int(c["duration_frames"]),
            "mediaType": 1,
            "trackIndex": int(track_index),
            "recordFrame": sf + int(c["rec_in"]),
        }
        for c in cues
        if Path(c["output_file"]).name in by_name
    ]
    mp.AppendToTimeline(clip_infos)

    placed = sorted(tl.GetItemListInTrack("video", track_index) or [], key=lambda x: x.GetStart())
    overlaps = [
        (placed[i].GetName(), placed[i].GetEnd() - sf, placed[i + 1].GetName(), placed[i + 1].GetStart() - sf)
        for i in range(len(placed) - 1)
        if placed[i].GetEnd() > placed[i + 1].GetStart()
    ]
    by_pl = {p.GetName(): p for p in placed}
    mismatches = [
        c["id"]
        for c in cues
        if Path(c["output_file"]).name not in by_pl
        or (by_pl[Path(c["output_file"]).name].GetStart() - sf) != int(c["rec_in"])
        or (by_pl[Path(c["output_file"]).name].GetEnd() - by_pl[Path(c["output_file"]).name].GetStart())
        != int(c["duration_frames"])
    ]
    pm.SaveProject()
    return {
        "project": proj.GetName(),
        "timeline": tl.GetName(),
        "track": f"V{track_index}",
        "imported": len(by_name),
        "alpha_straight_set": alpha_set,
        "placed_count": len(placed),
        "overlaps": overlaps,
        "mismatches": mismatches,
        "ok": not overlaps and not mismatches and len(placed) == len(cues),
    }


def audit_resolve_project(
    project_name: str,
    *,
    cutlist_path: str | Path | None = None,
    gfx_manifest_path: str | Path | None = None,
    gfx_track: int = 9,
) -> dict[str, Any]:
    """Read-only audit across all Resolve timeline tracks: V5/A5 continuity, overhangs, and V9 alpha/sync."""
    if str(DEFAULT_RESOLVE_MODULES) not in sys.path:
        sys.path.insert(0, str(DEFAULT_RESOLVE_MODULES))
    import DaVinciResolveScript as dvr  # type: ignore

    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        raise RuntimeError("DaVinci Resolve is not running")
    pm = resolve.GetProjectManager()
    cur = pm.GetCurrentProject()
    prev_name = cur.GetName() if cur else None
    if cur and prev_name != project_name:
        pm.SaveProject()
    proj = cur if (cur and cur.GetName() == project_name) else pm.LoadProject(project_name)
    if not proj:
        raise RuntimeError(f"Could not load Resolve project: {project_name}")

    try:
        tl = proj.GetCurrentTimeline()
        if not tl:
            raise RuntimeError("No active timeline")
        sf = tl.GetStartFrame()

        tracks: dict[str, dict[str, Any]] = {}
        for tt in ("video", "audio", "subtitle"):
            for idx in range(1, tl.GetTrackCount(tt) + 1):
                items = tl.GetItemListInTrack(tt, idx) or []
                if items:
                    tracks[f"{tt[0].upper()}{idx}"] = {
                        "name": tl.GetTrackName(tt, idx),
                        "count": len(items),
                        "min_frame": min(x.GetStart() - sf for x in items),
                        "max_frame": max(x.GetEnd() - sf for x in items),
                    }

        v5 = sorted(tl.GetItemListInTrack("video", 5) or [], key=lambda x: x.GetStart())
        a5 = sorted(tl.GetItemListInTrack("audio", 5) or [], key=lambda x: x.GetStart())
        v5_gaps = [(v5[i].GetEnd() - sf, v5[i + 1].GetStart() - sf) for i in range(len(v5) - 1) if v5[i].GetEnd() != v5[i + 1].GetStart()]
        v5_sync_mismatches = [
            i for i in range(min(len(v5), len(a5)))
            if v5[i].GetStart() != a5[i].GetStart() or v5[i].GetEnd() != a5[i].GetEnd()
        ]
        v5_end = (v5[-1].GetEnd() - sf) if v5 else 0

        cutlist_end = None
        if cutlist_path and Path(cutlist_path).exists():
            cl = read_json(cutlist_path)
            cutlist_end = int(cl["events"][-1]["rec_out"]) if cl.get("events") else 0

        overhangs: list[dict[str, Any]] = []
        if v5_end > 0:
            for tt in ("video", "audio", "subtitle"):
                for idx in range(1, tl.GetTrackCount(tt) + 1):
                    tkey = f"{tt[0].upper()}{idx}"
                    items = tl.GetItemListInTrack(tt, idx) or []
                    tail_items = [x for x in items if (x.GetEnd() - sf) > v5_end]
                    if tail_items:
                        sample = tail_items[-1]
                        node_count = 0
                        try:
                            ng = sample.GetNodeGraph()
                            node_count = ng.GetNumNodes() if ng else 0
                        except Exception:
                            pass
                        overhangs.append(
                            {
                                "track": tkey,
                                "track_end_frame": max(x.GetEnd() - sf for x in tail_items),
                                "v5_end_frame": v5_end,
                                "overhang_frames": max(x.GetEnd() - sf for x in tail_items) - v5_end,
                                "tail_item_count": len(tail_items),
                                "last_item_name": sample.GetName(),
                                "has_media_pool_item": bool(sample.GetMediaPoolItem()),
                                "color_node_count": node_count,
                            }
                        )

        gfx_report: dict[str, Any] | None = None
        if gfx_manifest_path and Path(gfx_manifest_path).exists():
            cm = read_json(gfx_manifest_path)
            tl_fps_val = float(tl.GetSetting("timelineFrameRate") or cm.get("fps") or 60.0)
            cues = _normalize_gfx_entries(cm, fps=tl_fps_val)
            vg = sorted(tl.GetItemListInTrack("video", gfx_track) or [], key=lambda x: x.GetStart())
            by_nm = {x.GetName(): x for x in vg}
            mismatches = []
            bad_alpha = []
            for c in cues:
                nm = Path(c["output_file"]).name
                it = by_nm.get(nm)
                if (
                    not it
                    or (it.GetStart() - sf) != int(c["rec_in"])
                    or (it.GetEnd() - it.GetStart()) != int(c["duration_frames"])
                ):
                    mismatches.append(c["id"])
                elif c.get("mode") == "OVL":
                    mpi = it.GetMediaPoolItem()
                    am = mpi.GetClipProperty("Alpha mode") if mpi else ""
                    if am != "Straight":
                        bad_alpha.append({"id": c["id"], "alpha_mode": am})
            vg_ov = [
                (vg[i].GetName(), vg[i].GetEnd() - sf, vg[i + 1].GetName(), vg[i + 1].GetStart() - sf)
                for i in range(len(vg) - 1)
                if vg[i].GetEnd() > vg[i + 1].GetStart()
            ]
            vg_oob = [x.GetName() for x in vg if v5_end and (x.GetEnd() - sf) > v5_end]
            gfx_report = {
                "track": f"V{gfx_track}",
                "placed_count": len(vg),
                "manifest_count": len(cues),
                "overlaps": vg_ov,
                "mismatches": mismatches,
                "bad_alpha": bad_alpha,
                "past_v5_end": vg_oob,
            }

        # Check A5 mono ch [11] mapping & A6-A10 OBS fanout
        a5_mono_target_channel_ok = True
        if a5:
            try:
                am_json = json.loads(a5[0].GetSourceAudioChannelMapping() or "{}")
                emb_ch = int(am_json.get("embedded_audio_channels") or 1)
                t1 = (am_json.get("track_mapping") or {}).get("1") or {}
                if emb_ch >= 11:
                    a5_mono_target_channel_ok = (
                        t1.get("channel_idx") == [11]
                        and str(t1.get("type", "")).lower() == "mono"
                    )
            except Exception:
                a5_mono_target_channel_ok = False

        obs_fanout_tracks = {
            f"A{idx}": len(tl.GetItemListInTrack("audio", idx) or [])
            for idx in range(6, 11)
            if len(tl.GetItemListInTrack("audio", idx) or []) > 0
        }

        # Check V7/V8 HDR adjustment clip underhangs (< v5_end)
        adjustment_clip_underhangs: list[dict[str, Any]] = []
        if v5_end > 0:
            for idx in (7, 8):
                adj_items = tl.GetItemListInTrack("video", idx) or []
                if adj_items:
                    max_end = max(x.GetEnd() - sf for x in adj_items)
                    if max_end < v5_end:
                        adjustment_clip_underhangs.append({
                            "track": f"V{idx}",
                            "track_end_frame": max_end,
                            "v5_end_frame": v5_end,
                            "missing_frames": v5_end - max_end,
                        })

        # Check A/V link ratios across V1/A1, V2/A2, V5/A5, V6/A3
        av_link_report: dict[str, dict[str, int]] = {}
        for v_lbl, a_lbl, v_idx, a_idx in (("V1", "A1", 1, 1), ("V2", "A2", 2, 2), ("V5", "A5", 5, 5), ("V6", "A3", 6, 3)):
            vi = tl.GetItemListInTrack("video", v_idx) or []
            ai = tl.GetItemListInTrack("audio", a_idx) or []
            if vi or ai:
                linked_cnt = sum(1 for it in vi if it.GetLinkedItems())
                av_link_report[f"{v_lbl}/{a_lbl}"] = {
                    "video_count": len(vi),
                    "audio_count": len(ai),
                    "video_linked": linked_cnt,
                }

        v6_items = tl.GetItemListInTrack("video", 6) or []
        v6_coverage_pct = round(sum(it.GetEnd() - it.GetStart() for it in v6_items) / v5_end * 100.0, 2) if v5_end > 0 else 0.0

        v1_items = tl.GetItemListInTrack("video", 1) or []
        v2_items = tl.GetItemListInTrack("video", 2) or []
        checkerboard_gaps: list[tuple[int, int]] = []
        if v1_items and v2_items:
            comb = sorted((it.GetStart() - sf, it.GetEnd() - sf) for it in (v1_items + v2_items))
            for i in range(1, len(comb)):
                if comb[i][0] > comb[i - 1][1]:
                    checkerboard_gaps.append((comb[i - 1][1], comb[i][0]))

        warnings: list[str] = []
        if adjustment_clip_underhangs:
            warnings.append(f"HDR adjustment clip underhang (< v5_end): {adjustment_clip_underhangs}")

        ok = (
            len(v5) == len(a5)
            and not v5_gaps
            and not v5_sync_mismatches
            and a5_mono_target_channel_ok
            and not obs_fanout_tracks
            and not checkerboard_gaps
            and (cutlist_end is None or v5_end == cutlist_end)
            and (gfx_report is None or (not gfx_report["overlaps"] and not gfx_report["mismatches"] and not gfx_report["bad_alpha"] and not gfx_report["past_v5_end"]))
        )
        return {
            "ok": ok,
            "project": proj.GetName(),
            "timeline": tl.GetName(),
            "fps": tl.GetSetting("timelineFrameRate"),
            "v5_end_frame": v5_end,
            "cutlist_end_frame": cutlist_end,
            "v5_gaps": v5_gaps,
            "v5_a5_sync_mismatches": v5_sync_mismatches,
            "a5_mono_target_channel_ok": a5_mono_target_channel_ok,
            "obs_fanout_tracks": obs_fanout_tracks,
            "adjustment_clip_underhangs": adjustment_clip_underhangs,
            "av_link_report": av_link_report,
            "v6_coverage_pct": v6_coverage_pct,
            "checkerboard_gaps": checkerboard_gaps,
            "warnings": warnings,
            "trailing_track_overhangs": overhangs,
            "gfx_report": gfx_report,
            "tracks": tracks,
        }
    finally:
        if prev_name and prev_name != project_name:
            pm.LoadProject(prev_name)


def assemble_from_otio(
    project_dir: str | Path,
    otio_path: str | Path,
    *,
    drt_path: str | Path | None = None,
    hdr: bool = True,
    obs_channel: int = 11,
    broll_gain_db: float = 0.0,
    video_only_broll: bool = False,
    checkerboard: bool | None = None,
) -> dict[str, Any]:
    """Import studio DRT template, rename 'Assembly' -> project name, and populate V5/A5, B-roll (V1/A1+V2/A2 checkerboard or V6/A3), and V9."""
    import os

    if str(DEFAULT_RESOLVE_MODULES) not in sys.path:
        sys.path.insert(0, str(DEFAULT_RESOLVE_MODULES))
    import DaVinciResolveScript as dvr  # type: ignore

    proj_dir = Path(project_dir).resolve()
    otio_data = read_json(otio_path)
    tracks_by_name = {t["name"]: t for t in otio_data["tracks"]["children"]}

    def _rt_sec(rt: dict[str, Any]) -> float:
        return float(rt["value"]) / float(rt["rate"])

    # Determine timeline fps from OTIO metadata or Video 5 clips
    v5_obj = tracks_by_name.get("Video 5") or tracks_by_name.get("V5")
    if not v5_obj:
        raise ValueError("OTIO missing 'Video 5' / 'V5' track")
    first_clip = next((c for c in v5_obj.get("children", []) if c.get("OTIO_SCHEMA", "").startswith("Clip.")), None)
    fps = float(first_clip["source_range"]["start_time"]["rate"]) if first_clip else 60.0
    template = Path(drt_path) if drt_path else default_drt_path(fps, hdr=hdr)
    if not template.exists():
        raise FileNotFoundError(f"Missing DRT template: {template}")

    resolve = dvr.scriptapp("Resolve")
    if not resolve:
        raise RuntimeError("DaVinci Resolve is not running")
    pm = resolve.GetProjectManager()
    proj = pm.GetCurrentProject()
    if not proj or proj.GetName() != proj_dir.name:
        proj = pm.LoadProject(proj_dir.name) or pm.CreateProject(proj_dir.name)
    if not proj:
        raise RuntimeError(f"Could not create/load Resolve project: {proj_dir.name}")

    mp = proj.GetMediaPool()
    root = mp.GetRootFolder()
    f_foot = _get_or_create_bin(mp, root, "02_Footage")
    b_cam = _get_or_create_bin(mp, f_foot, "Camera")
    b_broll = _get_or_create_bin(mp, f_foot, "B-Roll")
    b_tl = _get_or_create_bin(mp, root, "04_Timelines")
    f_gfx = _get_or_create_bin(mp, root, "05_GFX_Audio")
    b_mg = _get_or_create_bin(mp, f_gfx, "Motion Graphics")

    def _index_pool(folder: Any, out: dict[str, Any]) -> None:
        for c in folder.GetClipList() or []:
            fp = c.GetClipProperty("File Path")
            if fp:
                out[os.path.normcase(os.path.normpath(fp))] = c
        for sub in folder.GetSubFolderList() or []:
            _index_pool(sub, out)

    pool_map: dict[str, Any] = {}
    _index_pool(root, pool_map)

    def _ensure_bin_media(paths: list[str], target_bin: Any) -> list[Any]:
        missing = [p for p in paths if p and os.path.normcase(os.path.normpath(p)) not in pool_map]
        if missing:
            mp.SetCurrentFolder(target_bin)
            for c in (mp.ImportMedia(missing) or []):
                fp = c.GetClipProperty("File Path")
                if fp:
                    pool_map[os.path.normcase(os.path.normpath(fp))] = c
        return [pool_map[os.path.normcase(os.path.normpath(p))] for p in paths if p and os.path.normcase(os.path.normpath(p)) in pool_map]

    def _collect(track_obj: dict[str, Any] | None) -> list[str]:
        if not track_obj:
            return []
        out = []
        seen = set()
        for ch in track_obj.get("children", []):
            if ch.get("OTIO_SCHEMA", "").startswith("Clip."):
                p = _resolve_otio_clip_path(ch, proj_dir)
                if p and p not in seen:
                    seen.add(p)
                    out.append(p)
        return out

    v6_obj = tracks_by_name.get("V6_BRoll") or tracks_by_name.get("Video 6")
    v9_obj = tracks_by_name.get("V9_MotionGraphics") or tracks_by_name.get("Video 9")

    cam_mpis = _ensure_bin_media(_collect(v5_obj), b_cam)
    broll_mpis = _ensure_bin_media(_collect(v6_obj), b_broll)
    _ensure_bin_media(_collect(v9_obj), b_mg)

    # Set OBS Track 6 ch 11 Mono mapping on presenter camera clips so A6-A10 stay clean
    for mpi in cam_mpis:
        orig = json.loads(mpi.GetAudioMapping())
        emb = orig.get("embedded_audio_channels", 12)
        ch = [obs_channel] if emb >= obs_channel else [1]
        mpi.SetAudioMapping(json.dumps({
            "embedded_audio_channels": emb,
            "linked_audio": {},
            "track_mapping": {"1": {"channel_idx": ch, "mute": False, "type": "Mono"}},
        }))

    # Preserve native mono/stereo/5.1 audio layout on B-roll clips
    if not video_only_broll:
        for mpi in broll_mpis:
            orig = json.loads(mpi.GetAudioMapping())
            emb = orig.get("embedded_audio_channels", 2)
            layout = [1, 2, 3, 4, 5, 6] if emb >= 6 else ([1, 2] if emb >= 2 else [1])
            ch_type = "5.1" if len(layout) == 6 else ("Stereo" if len(layout) == 2 else "Mono")
            mpi.SetAudioMapping(json.dumps({
                "embedded_audio_channels": emb,
                "linked_audio": {},
                "track_mapping": {"1": {"channel_idx": layout, "mute": False, "type": ch_type}},
            }))

    # Import studio DRT template and rename "Assembly" -> project folder name (avoiding name collisions)
    mp.SetCurrentFolder(b_tl)
    tl = mp.ImportTimelineFromFile(str(template))
    if not tl:
        raise RuntimeError(f"Failed to import DRT template: {template}")
    proj.SetCurrentTimeline(tl)
    desired_name = format_drt_timeline_name(tl.GetName(), proj_dir.name)
    for idx_t in range(1, proj.GetTimelineCount() + 1):
        cand = proj.GetTimelineByIndex(idx_t)
        if cand and cand != tl and cand.GetName() == desired_name:
            cand.SetName(f"{desired_name} (prev)")
    tl.SetName(desired_name)
    while tl.GetTrackCount("video") < 9:
        tl.AddTrack("video")
    while tl.GetTrackCount("audio") < 6:
        tl.AddTrack("audio")

    # Auto-detect 100% continuous B-roll coverage -> checkerboard V1/A1 & V2/A2 (else V6/A3)
    use_checkerboard = checkerboard
    if use_checkerboard is None and v6_obj:
        has_gaps = any(ch.get("OTIO_SCHEMA", "").startswith("Gap.") for ch in v6_obj.get("children", []))
        clip_cnt = sum(1 for ch in v6_obj.get("children", []) if ch.get("OTIO_SCHEMA", "").startswith("Clip."))
        use_checkerboard = (clip_cnt > 0 and not has_gaps)
    use_checkerboard = bool(use_checkerboard)

    sf = tl.GetStartFrame()

    def _place(track_obj: dict[str, Any] | None, v_idx: int, a_idx: int | None = None, gain_db: float | None = None, alt_checkerboard: bool = False) -> int:
        if not track_obj:
            return 0
        cursor_sec = 0.0
        placed = 0
        for ch in track_obj.get("children", []):
            sch = ch.get("OTIO_SCHEMA", "")
            sr = ch.get("source_range") or {}
            dur_sec = _rt_sec(sr["duration"]) if sr.get("duration") else 0.0
            if sch.startswith("Gap."):
                cursor_sec += dur_sec
                continue
            if sch.startswith("Clip."):
                fp = _resolve_otio_clip_path(ch, proj_dir)
                mpi = pool_map.get(os.path.normcase(os.path.normpath(fp)))
                if not mpi:
                    raise RuntimeError(f"Missing media in Resolve pool: {ch.get('name')} ({fp})")
                if ch.get("metadata", {}).get("alpha_mode") == "Straight" or ch.get("metadata", {}).get("kind") == "OVL":
                    mpi.SetClipProperty("Alpha Mode", "Straight")
                st_f = int(sr["start_time"]["value"])
                dur_f = int(sr["duration"]["value"])
                rec_f = sf + int(round(cursor_sec * fps))
                cur_v = (1 if placed % 2 == 0 else 2) if alt_checkerboard else v_idx
                cur_a = (cur_v if alt_checkerboard else a_idx) if a_idx is not None else None
                v_its = mp.AppendToTimeline([{
                    "mediaPoolItem": mpi,
                    "startFrame": st_f,
                    "endFrame": st_f + dur_f,
                    "recordFrame": rec_f,
                    "trackIndex": cur_v,
                    "mediaType": 1,
                }])
                if cur_a is not None:
                    a_its = mp.AppendToTimeline([{
                        "mediaPoolItem": mpi,
                        "startFrame": st_f,
                        "endFrame": st_f + dur_f,
                        "recordFrame": rec_f,
                        "trackIndex": cur_a,
                        "mediaType": 2,
                    }])
                    if v_its and a_its:
                        tl.SetClipsLinked([v_its[0], a_its[0]], True)
                        if gain_db is not None:
                            a_its[0].SetProperty("Volume", float(gain_db))
                placed += 1
                cursor_sec += dur_sec
        return placed

    p_v5 = _place(v5_obj, 5, 5, gain_db=None)
    p_v6 = _place(
        v6_obj,
        1 if use_checkerboard else 6,
        None if video_only_broll else (1 if use_checkerboard else 3),
        gain_db=broll_gain_db if not video_only_broll else None,
        alt_checkerboard=use_checkerboard,
    )
    p_v9 = _place(v9_obj, 9, None)

    v5_its = tl.GetItemListInTrack("video", 5) or []
    a5_its = tl.GetItemListInTrack("audio", 5) or []
    verify_timeline_contiguity(v5_its, a5_its)
    target_dir = str(proj_dir / "06_Renders")
    proj.SetRenderSettings({"TargetDir": target_dir})
    tl.SetCurrentTimecode("00:00:00:00")
    pm.SaveProject()

    return {
        "project": proj.GetName(),
        "timeline": tl.GetName(),
        "template": str(template),
        "target_dir": target_dir,
        "checkerboard": use_checkerboard,
        "placed": {"V5_A5": p_v5, "broll": p_v6, "V9": p_v9},
        "v5_end_frame": v5_its[-1].GetEnd() - sf if v5_its else 0,
        "video_only_broll": video_only_broll,
        "broll_gain_db": broll_gain_db,
        "obs_channel": obs_channel,
    }
