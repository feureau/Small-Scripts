"""Stream-copy MKV jobs for vid.py."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import uuid
import xml.etree.ElementTree as ET
from collections import Counter


def editor_path():
    editor = os.environ.get("MKVPROPEDIT_PATH") or shutil.which("mkvpropedit")
    if not editor and os.environ.get("LOCALAPPDATA"):
        local = Path(os.environ["LOCALAPPDATA"]) / "vid.py/MKVToolNix/mkvpropedit.exe"
        if local.is_file():
            editor = local
    if not editor:
        editor = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "MKVToolNix/mkvpropedit.exe"
    if not Path(editor).is_file():
        raise ValueError("Install MKVToolNix or set MKVPROPEDIT_PATH to mkvpropedit.exe.")
    return str(editor)


def hdr_editor_args(options):
    editor = editor_path()
    pattern = "".join(label + r"\((\d+),(\d+)\)" for label in ("G", "B", "R", "WP", "L"))
    match = re.fullmatch(pattern, options["hdr_master_display"].replace(" ", ""))
    if not match:
        raise ValueError("Invalid HDR mastering display coordinates.")
    values = list(map(int, match.groups()))
    cll, fall = map(int, options["hdr_max_cll"].split(","))
    if not (0 <= fall <= cll <= 65535 and max(values[:8]) <= 50000
            and values[8] > values[9]):
        raise ValueError("Invalid HDR mastering or light level values.")
    fields = dict(zip(("chromaticity-coordinates-green-x", "chromaticity-coordinates-green-y",
                       "chromaticity-coordinates-blue-x", "chromaticity-coordinates-blue-y",
                       "chromaticity-coordinates-red-x", "chromaticity-coordinates-red-y",
                       "white-coordinates-x", "white-coordinates-y", "max-luminance", "min-luminance"),
                      (v / (50000 if i < 8 else 10000) for i, v in enumerate(values))))
    fields.update({"max-content-light": cll, "max-frame-light": fall})
    return [str(editor), "--edit", "track:v1", *[arg for k, v in fields.items()
                                               for arg in ("--set", f"{k}={v}")]]


def validate(job):
    opts = job["options"]
    if opts.get("remux_direct"):
        if Path(job["video_path"]).suffix.lower() != ".mkv":
            raise ValueError("Direct injection requires an existing MKV. Use Remux Only for MP4 or MOV.")
        if not (opts.get("remux_lut") or opts.get("remux_hdr") or job.get("chapter_edl_path")):
            raise ValueError("Direct injection needs a LUT, HDR metadata or a chapter EDL.")
        editor_path()
    if opts.get("remux_lut"):
        lut = Path(opts.get("hdr_lut_file") or "")
        if lut.suffix.lower() != ".cube" or not lut.is_file() or not lut.stat().st_size:
            raise ValueError(f"Select a nonempty .cube file for remuxing ({lut}).")
    if opts.get("remux_hdr"):
        hdr_editor_args(opts)
    if opts.get("remux_in_place") and Path(job["video_path"]).suffix.lower() != ".mkv":
        raise ValueError("In-place remux requires an MKV input.")


def _probe(path, probe):
    data = subprocess.check_output([probe, "-v", "error", "-show_streams", "-show_chapters",
                                    "-show_data_hash", "sha256", "-of", "json", str(path)])
    return json.loads(data)


def _cube(stream):
    tags = stream.get("tags", {})
    return (stream["codec_type"] == "attachment" and
            (tags.get("filename", "").lower().endswith(".cube")
             or tags.get("mimetype", "").lower() == "application/x-cube"))


def _chapter_file(path, chapters):
    with path.open("w", encoding="utf-8", newline="\n") as out:
        out.write(";FFMETADATA1\n")
        for ch in chapters:
            title = " ".join(ch["title"].splitlines())
            title = "".join(("\\" if c in "\\;#=" else "") + c for c in title)
            out.write("[CHAPTER]\nTIMEBASE=1/1000000\n"
                      f"START={round(ch['start_time']*1e6)}\nEND={round(ch['end_time']*1e6)}\n"
                      f"title={title}\n")


def _chapter_xml(path, chapters):
    root = ET.Element("Chapters")
    edition = ET.SubElement(root, "EditionEntry")
    for chapter in chapters:
        atom = ET.SubElement(edition, "ChapterAtom")
        for field, tag in (("start_time", "ChapterTimeStart"), ("end_time", "ChapterTimeEnd")):
            secs, ns = divmod(round(chapter[field] * 1e9), 10**9)
            ET.SubElement(atom, tag).text = f"{secs//3600:02}:{secs//60%60:02}:{secs%60:02}.{ns:09}"
        display = ET.SubElement(atom, "ChapterDisplay")
        ET.SubElement(display, "ChapterString").text = chapter["title"]
        ET.SubElement(display, "ChapterLanguage").text = "und"
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def inject(job, probe, read_chapters):
    """Edit the original MKV. Only chapter XML may need temporary storage."""
    opts = job["options"]
    if not opts.get("remux_direct"):
        raise ValueError("Direct injection was not selected.")
    validate(job)
    src = Path(job["video_path"]).resolve(strict=True)
    info = _probe(src, probe)
    streams = info["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    if not video:
        raise ValueError("No video track found.")
    lut = Path(opts["hdr_lut_file"]).resolve() if opts.get("remux_lut") else None
    if (lut or opts.get("remux_hdr")) and video.get("color_transfer") not in ("smpte2084", "arib-std-b67"):
        raise ValueError("HDR injection requires a PQ or HLG source.")
    args = [editor_path(), str(src)]
    cubes = [s for s in streams if _cube(s)]
    if lut:
        digest = "SHA256:" + hashlib.sha256(lut.read_bytes()).hexdigest()
        same = any(s.get("extradata_hash") == digest for s in cubes)
        replace = opts.get("remux_replace", True)
        if not same or (replace and not opts.get("remux_skip")):
            if replace:
                names = {s.get("tags", {}).get("filename") for s in cubes}
                if None in names or "" in names:
                    raise ValueError("Cannot safely select an unnamed LUT attachment.")
                for name in sorted(names):
                    if any(s.get("tags", {}).get("filename") == name and not _cube(s) for s in streams):
                        raise ValueError(f"Ambiguous attachment name: {name}")
                    args.extend(["--delete-attachment", "name:" + name])
            args += ["--attachment-name", lut.name, "--attachment-mime-type", "application/x-cube",
                     "--add-attachment", str(lut)]
    if opts.get("remux_hdr"):
        args.extend(hdr_editor_args(opts)[1:])
    edl = job.get("chapter_edl_path")
    with tempfile.TemporaryDirectory() as tmp:
        if edl:
            chapters = read_chapters(str(src), edl)
            xml = Path(tmp) / "chapters.xml"
            _chapter_xml(xml, chapters)
            args.extend(["--chapters", str(xml)])
        if len(args) == 2:
            print("[DIRECT] Identical LUT present. Skipping.")
            return str(src)
        result = subprocess.run(args, capture_output=True, text=True, errors="replace")
        if result.returncode:
            detail = (result.stderr + result.stdout).strip()
            raise RuntimeError(f"mkvpropedit returned {result.returncode}. Check the original MKV. {detail}")
    after = _probe(src, probe)
    def tracks(items):
        return Counter((s["codec_type"], s.get("codec_name"), s.get("extradata_hash"))
                       for s in items if not _cube(s))
    if tracks(streams) != tracks(after["streams"]):
        raise ValueError("Track verification failed after direct edit. Inspect the original MKV.")
    if lut and not any(_cube(s) and s.get("extradata_hash") == digest for s in after["streams"]):
        raise ValueError("LUT checksum failed after direct edit. Inspect the original MKV.")
    if len(after["chapters"]) != len(chapters if edl else info["chapters"]):
        raise ValueError("Chapter verification failed after direct edit. Inspect the original MKV.")
    print(f"[DIRECT] Updated {src}")
    return str(src)


def remux(job, directory, ffmpeg, probe, read_chapters):
    if job["options"].get("remux_direct"):
        raise ValueError("Direct injection cannot use the remux path.")
    validate(job)
    opts = job["options"]
    src = Path(job["video_path"]).resolve()
    before = src.stat()
    inplace = opts.get("remux_in_place", False)
    edl = job.get("chapter_edl_path")
    sub = job.get("subtitle_path") if opts.get("remux_subtitle") else None
    if sub and sub.startswith("embedded:"):
        sub = None  # All embedded tracks are already mapped.
    lut = Path(opts["hdr_lut_file"]) if opts.get("remux_lut") else None
    info = _probe(src, probe)
    streams = info["streams"]
    video = next(s for s in streams if s["codec_type"] == "video")
    if (lut or opts.get("remux_hdr")) and video.get("color_transfer") not in ("smpte2084", "arib-std-b67"):
        raise ValueError("HDR attachment and metadata require a PQ or HLG source. Remux cannot convert SDR.")
    cubes = [s for s in streams if _cube(s)]
    digest = "SHA256:" + hashlib.sha256(lut.read_bytes()).hexdigest() if lut else None
    same = lut and any(s.get("extradata_hash") == digest for s in cubes)
    if same and opts.get("remux_skip") and not (edl or sub or opts.get("remux_hdr")):
        print("[REMUX] Identical LUT present. Skipping job.")
        return str(src)
    drop = [s["index"] for s in cubes] if lut and opts.get("remux_replace", True) else []
    attach = lut and (drop or not same)
    kept = [s for s in streams if s["index"] not in drop and s["codec_type"] != "data"]
    if any(s["codec_type"] == "data" for s in streams):
        if inplace:
            raise ValueError("Cannot replace an input with unsupported data tracks.")
        print("[REMUX] Skipping container data tracks such as MOV timecode.")
    chapters = read_chapters(str(src), edl) if edl else info["chapters"]
    directory = src.parent if inplace else Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    label = "LUT" if lut else "Remux"
    stem = f"{src.stem} [{label}]"
    if sub:
        stem += f" [{Path(sub).stem[-20:]}]"
    if edl:
        stem += f" [{job.get('chapter_edl_suffix') or 'EDL'}]"
    dest = src if inplace else directory / (stem + ".mkv")
    with tempfile.TemporaryDirectory(dir=directory, prefix=".vid-remux-") as tmp:
        output = Path(tmp) / "output.mkv"
        cmd = [ffmpeg, "-nostdin", "-v", "warning", "-i", str(src)]
        if sub:
            cmd += ["-i", sub]
        if edl:
            meta = Path(tmp) / "chapters.ffmeta"
            _chapter_file(meta, chapters)
            cmd += ["-f", "ffmetadata", "-i", str(meta)]
        for s in kept:
            cmd += ["-map", f"0:{s['index']}"]
        if sub:
            cmd += ["-map", "1:s:0"]
        cmd += ["-map_metadata", "0", "-map_chapters", str(1 + bool(sub) if edl else 0), "-c", "copy"]
        for n, s in enumerate(s for s in kept if s["codec_type"] == "subtitle"):
            if s.get("codec_name") == "mov_text":
                cmd += [f"-c:s:{n}", "srt"]
        if attach:
            idx = sum(s["codec_type"] == "attachment" for s in kept)
            cmd += ["-attach", str(lut), f"-metadata:s:t:{idx}", "mimetype=application/x-cube",
                    f"-metadata:s:t:{idx}", f"filename={lut.name}"]
        subprocess.run([*cmd, str(output)], check=True)
        if opts.get("remux_hdr"):
            editor, *args = hdr_editor_args(opts)
            subprocess.run([editor, str(output), *args], check=True)
        result = _probe(output, probe)
        for kind in ("video", "audio", "subtitle", "attachment"):
            expected = sum(s["codec_type"] == kind for s in kept)
            expected += int(bool(sub) and kind == "subtitle") + int(bool(attach) and kind == "attachment")
            if sum(s["codec_type"] == kind for s in result["streams"]) != expected:
                raise ValueError(f"Remux verification failed for {kind} tracks.")
        if len(result["chapters"]) != len(chapters):
            raise ValueError("Remux chapter count mismatch.")
        if lut and not any(_cube(s) and s.get("extradata_hash") == digest for s in result["streams"]):
            raise ValueError("Remux LUT checksum mismatch.")
        if inplace:
            if src.stat().st_mtime_ns != before.st_mtime_ns or src.stat().st_size != before.st_size:
                raise ValueError("Source changed during remux.")
            os.replace(output, src)
        else:
            if dest.exists():
                dest = directory / f"{stem} [{uuid.uuid4().hex[:8]}].mkv"
            output.rename(dest)
    print(f"[REMUX] {dest}")
    return str(dest)
