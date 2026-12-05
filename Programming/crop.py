#!/usr/bin/env python3
"""
================================================================================================
Image Cropper and Converter (Multiprocessing Supported)
================================================================================================

This script is a robust command-line utility for batch processing images. It supports resizing,
cropping, padding, format conversion, and adding/removing borders.

--- Core Design & Reasoning ---

1. Multiprocessing (ProcessPoolExecutor)
   Image decoding, resampling, and encoding are heavily CPU-bound tasks. Python's Global
   Interpreter Lock (GIL) prevents threads from executing Python bytecodes in parallel. By using
   multiprocessing, the script spawns entirely separate Python processes, completely bypassing
   the GIL and achieving true parallelism across all available CPU cores.

2. EXIF Transpose (ImageOps.exif_transpose)
   Modern smartphones and cameras often save the raw image data exactly as it hit the sensor
   (e.g., sideways) and write an "Orientation" tag to the EXIF metadata. If we process the image
   and strip the EXIF data without reading it, the resulting output will appear sideways or upside
   down. This command bakes the EXIF rotation directly into the pixel data upon loading.

3. Color Space Normalization (RGB / RGBA)
   Images come in many color spaces (e.g., Grayscale 'L', Palette 'P', CMYK). If we attempt to
   draw a colored border (e.g., 'red') onto a Grayscale image, Pillow will crash because the image
   does not have color channels. Converting everything to RGB/RGBA immediately upon load ensures a
   predictable canvas for all subsequent operations.

4. High-Quality Resampling (LANCZOS)
   Lanczos resampling is hardcoded for resizing operations. While slightly slower than Nearest
   Neighbor or Bilinear, it provides vastly superior quality when downscaling images, effectively
   preventing jagged edges and moiré patterns (aliasing).

5. Auto Border Removal (ImageChops.difference)
   Instead of guessing border thickness, the `--remove-borders` flag uses mathematical differencing.
   It creates a solid image using the top-left pixel's color, subtracts the solid image from the
   original image, applies a tolerance threshold (to account for JPEG artifacts), and finds the
   bounding box of the non-zero pixels. This automatically and safely trims borders of varying
   thicknesses on all four sides simultaneously.
"""

import argparse
import ctypes
from ctypes import wintypes
import errno
import fnmatch
import glob
import os
import re
import shutil
import signal
import struct
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from PIL import Image, ImageColor, ImageOps, ImageChops

# Optional AVIF support
try:
    import pillow_avif  # noqa
except ImportError:
    pass

# --- Constants ---
DEFAULT_TARGET_WIDTH = 3840
DEFAULT_TARGET_HEIGHT = 2160
SUPPORTED_INPUT_EXTENSIONS = (
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".bmp",
    ".tiff",
    ".webp",
    ".avif",
)
DEFAULT_OUTPUT_FORMAT = "jpg"
DEFAULT_QUALITY = 85
DEFAULT_ARCHIVE_SUBFOLDER = "originals"
LEGACY_OUTPUT_SUBFOLDER = "cropped_output"
DEFAULT_BORDER_WIDTH = 120
DEFAULT_BORDER_COLOR = "red"
GENERATED_SUFFIX_RE = re.compile(
    r"^(?:_processed|_\d+x\d+|_(?:sq|port|land)_\d+px)(?:_crop\d+)?(?:_zoom\d+)?(?:_scale\d+)?$",
    re.IGNORECASE,
)

try:
    RESAMPLING_FILTER = Image.Resampling.LANCZOS
except AttributeError:
    RESAMPLING_FILTER = Image.LANCZOS

# --- Helpers ---


def validate_color_string(color_str: str) -> bool:
    try:
        ImageColor.getrgb(color_str)
        return True
    except ValueError:
        return False


def looks_like_file_token(token: str) -> bool:
    t = token.strip()
    if any(ch in t for ch in ("*", "?", "[", "]")):
        return True
    return Path(t).suffix.lower() in SUPPORTED_INPUT_EXTENSIONS


def _is_symmetric_border_pair(a: int, b: int) -> bool:
    if a <= 0 or b <= 0:
        return False
    return abs(a - b) <= max(3, int(0.35 * max(a, b)))


def remove_existing_borders(img, tolerance=15):
    bg_color = img.getpixel((0, 0))
    bg = Image.new(img.mode, img.size, bg_color)
    diff = ImageChops.difference(img, bg)
    mask = Image.eval(diff, lambda x: 255 if x > tolerance else 0)
    bbox = mask.getbbox()
    if not bbox:
        return img

    w, h = img.size
    left, top, right, bottom = bbox
    trim_l, trim_t, trim_r, trim_b = left, top, w - right, h - bottom

    if not _is_symmetric_border_pair(trim_l, trim_r):
        left, right = 0, w
    if not _is_symmetric_border_pair(trim_t, trim_b):
        top, bottom = 0, h

    if (left, top, right, bottom) == (0, 0, w, h):
        return img
    return img.crop((left, top, right, bottom))


def calculate_dynamic_dimensions(img_width, img_height, rw, rh, box):
    in_ratio = img_width / img_height
    tgt_ratio = rw / rh

    if in_ratio > tgt_ratio:
        h = img_height
        w = int(h * tgt_ratio)
    else:
        w = img_width
        h = int(w / tgt_ratio)

    if box and (w > box or h > box):
        s = min(box / w, box / h)
        w = int(w * s)
        h = int(h * s)

    return w, h


def center_crop(img, new_w, new_h):
    w, h = img.size
    l = (w - new_w) // 2
    t = (h - new_h) // 2
    return img.crop((l, t, l + new_w, t + new_h))


def resize_to_fit(img, width, height):
    scale = min(width / img.width, height / img.height)
    size = (max(1, int(img.width * scale)), max(1, int(img.height * scale)))
    return img.resize(size, RESAMPLING_FILTER)


def _resolve_archive_spec(cwd: Path, archive_dir: str) -> tuple[Path | None, tuple[str, ...]]:
    archive = Path(archive_dir)
    if archive.is_absolute():
        return archive, ()
    if ".." in archive.parts:
        return (cwd / archive).resolve(), ()
    return None, tuple(p for p in archive.parts if p not in ("", "."))


def strip_archive_suffix(dir_path: Path, archive_parts: tuple[str, ...]) -> Path | None:
    n = len(archive_parts)
    if n == 0 or len(dir_path.parents) < n:
        return None
    base = dir_path.parents[n - 1]
    if base.joinpath(*archive_parts) == dir_path:
        return base
    return None


def find_archive_under_cwd(
    path: Path, cwd: Path, archive_parts: tuple[str, ...]
) -> tuple[Path, Path] | None:
    if not archive_parts or not path.is_relative_to(cwd):
        return None
    rel_parent = path.parent.relative_to(cwd)
    if not rel_parent.parts:
        return None
    cur = cwd
    for part in rel_parent.parts:
        cur = cur / part
        base = strip_archive_suffix(cur, archive_parts)
        if base is not None and base.is_relative_to(cwd):
            return cur, base
    return None


def resolve_redo_output_dir(path: Path, cwd: Path, archive_dir: str) -> Path | None:
    abs_archive, archive_parts = _resolve_archive_spec(cwd, archive_dir)
    if abs_archive is not None:
        if not path.is_relative_to(abs_archive):
            return None
        base = abs_archive.parent if cwd.is_relative_to(abs_archive) else cwd
        rel_sub = path.parent.relative_to(abs_archive)
        return base / rel_sub if rel_sub != Path(".") else base

    if not archive_parts:
        return None

    nested = find_archive_under_cwd(path, cwd, archive_parts)
    if nested is not None:
        archive_root, base = nested
        rel_sub = path.parent.relative_to(archive_root)
        return base / rel_sub if rel_sub != Path(".") else base

    cwd_base = strip_archive_suffix(cwd, archive_parts)
    if cwd_base is not None and path.is_relative_to(cwd):
        rel_sub = path.parent.relative_to(cwd)
        return cwd_base / rel_sub if rel_sub != Path(".") else cwd_base

    if not path.is_relative_to(cwd):
        direct_base = strip_archive_suffix(path.parent, archive_parts)
        if direct_base is not None:
            return direct_base

    return None


def is_valid_input_path(
    path: Path,
    cwd: Path,
    archive_dir: str,
    file_patterns: list[str],
    allow_archive: bool = False,
) -> bool:
    if path.suffix.lower() not in SUPPORTED_INPUT_EXTENSIONS:
        return False
    if not allow_archive:
        abs_archive, archive_parts = _resolve_archive_spec(cwd, archive_dir)
        if abs_archive is not None:
            if path.is_relative_to(abs_archive):
                return False
        else:
            if find_archive_under_cwd(path, cwd, archive_parts) is not None:
                return False
    try:
        rel_path = path.relative_to(cwd)
    except ValueError:
        rel_path = path
    else:
        if (
            archive_dir == DEFAULT_ARCHIVE_SUBFOLDER
            and LEGACY_OUTPUT_SUBFOLDER in rel_path.parts
        ):
            return False

    if file_patterns:
        rel_str = str(rel_path).replace("\\", "/")
        name_str = path.name
        matched = any(
            fnmatch.fnmatch(rel_str, pat.replace("\\", "/"))
            or fnmatch.fnmatch(name_str, pat.replace("\\", "/"))
            for pat in file_patterns
        )
        if not matched:
            return False
    return True


def _matches_redo_patterns(
    path: Path, cwd: Path, redo_out_dir: Path, patterns: list[str]
) -> bool:
    candidates = [os.path.normcase(path.name).replace("\\", "/")]
    if path.is_relative_to(cwd):
        candidates.append(
            os.path.normcase(str(path.relative_to(cwd))).replace("\\", "/")
        )
    if redo_out_dir.is_relative_to(cwd):
        candidates.append(
            os.path.normcase(str((redo_out_dir / path.name).relative_to(cwd))).replace(
                "\\", "/"
            )
        )
    for pat in patterns:
        norm_pat = os.path.normcase(pat).replace("\\", "/")
        if any(fnmatch.fnmatchcase(cand, norm_pat) for cand in candidates):
            return True
    return False


def _get_archived_stems(archive_dir: Path, cache: dict[Path, set[str]]) -> set[str]:
    cached = cache.get(archive_dir)
    if cached is not None:
        return cached
    stems: set[str] = set()
    try:
        for entry in archive_dir.iterdir():
            if (
                entry.is_file()
                and entry.suffix.lower() in SUPPORTED_INPUT_EXTENSIONS
            ):
                stems.add(os.path.normcase(entry.stem))
    except OSError:
        pass
    cache[archive_dir] = stems
    return stems


def _candidate_archive_dirs_for(path: Path, cwd: Path, args) -> list[Path]:
    abs_archive, _ = _resolve_archive_spec(cwd, args.output_dir)
    dirs: list[Path] = []
    if abs_archive is not None:
        if path.parent.is_relative_to(cwd):
            rel_dir = path.parent.relative_to(cwd)
            if rel_dir != Path("."):
                dirs.append(abs_archive / rel_dir)
        dirs.append(abs_archive)
    else:
        dirs.append(path.parent / args.output_dir)
        if getattr(args, "pool", False):
            pooled = cwd / args.output_dir
            if pooled not in dirs:
                dirs.append(pooled)
    return dirs


def is_processed_output(
    path: Path, cwd: Path, args, cache: dict[Path, set[str]] | None = None
) -> bool:
    if cache is None:
        cache = {}
    stem_norm = os.path.normcase(path.stem)
    suffix_norm = os.path.normcase(getattr(args, "suffix", None) or "")
    for archive_dir in _candidate_archive_dirs_for(path, cwd, args):
        for orig_stem in _get_archived_stems(archive_dir, cache):
            if not stem_norm.startswith(orig_stem):
                continue
            remainder = stem_norm[len(orig_stem) :]
            if remainder == suffix_norm or GENERATED_SUFFIX_RE.match(remainder):
                return True
    return False


def _matches_file_patterns(path: Path, cwd: Path, patterns: list[str]) -> bool:
    candidates = [os.path.normcase(path.name).replace("\\", "/")]
    if path.is_relative_to(cwd):
        candidates.append(
            os.path.normcase(str(path.relative_to(cwd))).replace("\\", "/")
        )
    for pat in patterns:
        norm_pat = os.path.normcase(pat).replace("\\", "/")
        if any(fnmatch.fnmatchcase(cand, norm_pat) for cand in candidates):
            return True
    return False


def discover_files(args, cwd: Path) -> list[tuple[str, Path | None]]:
    abs_archive, archive_parts = _resolve_archive_spec(cwd, args.output_dir)
    archive_stem_cache: dict[Path, set[str]] = {}
    if args.redo:
        candidates: dict[str, Path | None] = {}
        if abs_archive is not None:
            if abs_archive.exists():
                for p in abs_archive.rglob("*"):
                    if (
                        p.is_file()
                        and p.suffix.lower() in SUPPORTED_INPUT_EXTENSIONS
                    ):
                        out_dir = resolve_redo_output_dir(p, cwd, args.output_dir)
                        if out_dir is not None:
                            candidates[str(p)] = out_dir
        elif strip_archive_suffix(cwd, archive_parts) is not None:
            for p in cwd.rglob("*"):
                if p.is_file() and is_valid_input_path(
                    p, cwd, args.output_dir, [], allow_archive=False
                ):
                    out_dir = resolve_redo_output_dir(p, cwd, args.output_dir)
                    if out_dir is not None:
                        candidates[str(p)] = out_dir
        else:
            for p in cwd.rglob("*"):
                if (
                    p.is_file()
                    and p.suffix.lower() in SUPPORTED_INPUT_EXTENSIONS
                ):
                    nested = find_archive_under_cwd(p, cwd, archive_parts)
                    if nested is None:
                        continue
                    archive_root, _ = nested
                    if find_archive_under_cwd(p, archive_root, archive_parts) is not None:
                        continue
                    if (
                        args.output_dir == DEFAULT_ARCHIVE_SUBFOLDER
                        and LEGACY_OUTPUT_SUBFOLDER in p.relative_to(cwd).parts
                    ):
                        continue
                    out_dir = resolve_redo_output_dir(p, cwd, args.output_dir)
                    if out_dir is not None:
                        candidates[str(p)] = out_dir

        cwd_is_archive = (
            abs_archive is not None and cwd.is_relative_to(abs_archive)
        ) or (
            abs_archive is None
            and strip_archive_suffix(cwd, archive_parts) is not None
        )
        if not cwd_is_archive:
            for p in cwd.rglob("*"):
                if p.is_file() and is_valid_input_path(
                    p, cwd, args.output_dir, [], allow_archive=False
                ):
                    if is_processed_output(p, cwd, args, archive_stem_cache):
                        continue
                    candidates.setdefault(str(p), None)

        if args.files:
            selected: dict[str, Path | None] = {}
            for path_str, out_dir in candidates.items():
                p = Path(path_str)
                if out_dir is not None:
                    if _matches_redo_patterns(p, cwd, out_dir, args.files):
                        selected[path_str] = out_dir
                elif _matches_file_patterns(p, cwd, args.files):
                    selected[path_str] = None
            for f in args.files:
                is_glob = glob.has_magic(f)
                for matched in glob.glob(f, recursive=True):
                    p = Path(os.path.abspath(matched))
                    if p.is_file() and is_valid_input_path(
                        p, cwd, args.output_dir, [], allow_archive=True
                    ):
                        out_dir = resolve_redo_output_dir(p, cwd, args.output_dir)
                        if (
                            out_dir is None
                            and is_glob
                            and is_processed_output(p, cwd, args, archive_stem_cache)
                        ):
                            continue
                        selected[str(p)] = out_dir
            return [(k, selected[k]) for k in sorted(selected)]
        return [(k, candidates[k]) for k in sorted(candidates)]

    found: dict[str, Path | None] = {}
    if not args.files:
        for p in cwd.rglob("*"):
            if p.is_file() and is_valid_input_path(
                p, cwd, args.output_dir, [], allow_archive=False
            ):
                redo_out = resolve_redo_output_dir(p, cwd, args.output_dir)
                if redo_out is None and is_processed_output(
                    p, cwd, args, archive_stem_cache
                ):
                    continue
                found[str(p)] = redo_out
    else:
        for f in args.files:
            is_glob = glob.has_magic(f)
            for matched in glob.glob(f, recursive=True):
                p = Path(os.path.abspath(matched))
                if p.is_file() and is_valid_input_path(
                    p, cwd, args.output_dir, [], allow_archive=True
                ):
                    redo_out = resolve_redo_output_dir(p, cwd, args.output_dir)
                    if (
                        redo_out is None
                        and is_glob
                        and is_processed_output(p, cwd, args, archive_stem_cache)
                    ):
                        continue
                    found[str(p)] = redo_out
    return [(k, found[k]) for k in sorted(found)]


def _init_worker():
    """Ignore SIGINT in child worker processes so Ctrl+C is handled cleanly by main."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def wait_until_file_ready(path: Path, retries: int = 25, delay: float = 0.05) -> bool:
    """
    Wait until a newly created/modified image file is completely written,
    its size/mtime have settled across a 150ms window, and it is readable.
    """
    for _ in range(retries):
        if not path.exists():
            return False
        try:
            st1 = path.stat()
            if st1.st_size == 0:
                time.sleep(delay)
                continue
            time.sleep(0.15)
            st2 = path.stat()
            if (st1.st_mtime_ns, st1.st_size) != (st2.st_mtime_ns, st2.st_size):
                continue
            with Image.open(path) as img:
                img.load()
            return True
        except Exception:
            time.sleep(delay)
    return False


# --- Event-Driven Directory Watcher (Windows ReadDirectoryChangesW) ---


class OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ("Internal", ctypes.c_void_p),
        ("InternalHigh", ctypes.c_void_p),
        ("Offset", wintypes.DWORD),
        ("OffsetHigh", wintypes.DWORD),
        ("hEvent", wintypes.HANDLE),
    ]


def watch_directory_events(watch_dir: Path):
    """
    Generator yielding sets of Path objects whenever the OS kernel notifies of
    added, modified, or renamed files in watch_dir (and subdirectories).
    Uses Win32 ReadDirectoryChangesW with OVERLAPPED I/O for zero-polling wait
    while remaining responsive to Ctrl+C (KeyboardInterrupt).
    """
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    kernel32.CreateFileW.restype = wintypes.HANDLE

    kernel32.CreateEventW.argtypes = [
        wintypes.LPVOID,
        wintypes.BOOL,
        wintypes.BOOL,
        wintypes.LPCWSTR,
    ]
    kernel32.CreateEventW.restype = wintypes.HANDLE

    kernel32.ResetEvent.argtypes = [wintypes.HANDLE]
    kernel32.ResetEvent.restype = wintypes.BOOL

    kernel32.ReadDirectoryChangesW.argtypes = [
        wintypes.HANDLE,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.BOOL,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(OVERLAPPED),
        wintypes.LPVOID,
    ]
    kernel32.ReadDirectoryChangesW.restype = wintypes.BOOL

    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD

    kernel32.GetOverlappedResult.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(OVERLAPPED),
        ctypes.POINTER(wintypes.DWORD),
        wintypes.BOOL,
    ]
    kernel32.GetOverlappedResult.restype = wintypes.BOOL

    kernel32.CancelIo.argtypes = [wintypes.HANDLE]
    kernel32.CancelIo.restype = wintypes.BOOL

    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    FILE_LIST_DIRECTORY = 0x0001
    FILE_SHARE_READ = 0x00000001
    FILE_SHARE_WRITE = 0x00000002
    FILE_SHARE_DELETE = 0x00000004
    OPEN_EXISTING = 3
    FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
    FILE_FLAG_OVERLAPPED = 0x40000000

    FILE_NOTIFY_CHANGE_FILE_NAME = 0x00000001
    FILE_NOTIFY_CHANGE_SIZE = 0x00000008
    FILE_NOTIFY_CHANGE_LAST_WRITE = 0x00000010

    FILE_ACTION_ADDED = 0x00000001
    FILE_ACTION_MODIFIED = 0x00000003
    FILE_ACTION_RENAMED_NEW_NAME = 0x00000005

    WAIT_OBJECT_0 = 0x00000000
    WAIT_TIMEOUT = 0x00000102
    ERROR_IO_PENDING = 997
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    h_dir = kernel32.CreateFileW(
        str(watch_dir),
        FILE_LIST_DIRECTORY,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        None,
        OPEN_EXISTING,
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OVERLAPPED,
        None,
    )
    if h_dir == INVALID_HANDLE_VALUE or not h_dir:
        err = ctypes.get_last_error()
        raise OSError(err, f"Failed to open directory handle for {watch_dir}")

    h_event = kernel32.CreateEventW(None, True, False, None)
    if not h_event:
        err = ctypes.get_last_error()
        kernel32.CloseHandle(h_dir)
        raise OSError(err, "Failed to create event handle")

    buf_size = 65536
    buf = ctypes.create_string_buffer(buf_size)
    overlapped = OVERLAPPED()
    overlapped.hEvent = h_event
    bytes_returned = wintypes.DWORD(0)

    notify_filter = (
        FILE_NOTIFY_CHANGE_FILE_NAME
        | FILE_NOTIFY_CHANGE_SIZE
        | FILE_NOTIFY_CHANGE_LAST_WRITE
    )

    def arm_read():
        kernel32.ResetEvent(h_event)
        ok = kernel32.ReadDirectoryChangesW(
            h_dir,
            buf,
            buf_size,
            True,  # Watch subtree
            notify_filter,
            None,
            ctypes.byref(overlapped),
            None,
        )
        if not ok:
            err = ctypes.get_last_error()
            if err != ERROR_IO_PENDING:
                raise OSError(err, "ReadDirectoryChangesW failed")

    try:
        arm_read()
        while True:
            # Wait in kernel on the event handle; yield every 400ms only so Python
            # can process Ctrl+C (SIGINT) without touching the filesystem.
            while True:
                wait_res = kernel32.WaitForSingleObject(h_event, 400)
                if wait_res == WAIT_OBJECT_0:
                    break
                if wait_res != WAIT_TIMEOUT:
                    err = ctypes.get_last_error()
                    raise OSError(err, "WaitForSingleObject failed")

            if not kernel32.GetOverlappedResult(
                h_dir, ctypes.byref(overlapped), ctypes.byref(bytes_returned), False
            ):
                err = ctypes.get_last_error()
                raise OSError(err, "GetOverlappedResult failed")

            n_bytes = bytes_returned.value
            raw = buf.raw[:n_bytes] if n_bytes > 0 else b""

            # Re-arm immediately so kernel continues buffering events while we process
            arm_read()

            if not raw:
                continue

            offset = 0
            changed_paths = set()

            while offset < n_bytes:
                next_offset, action, name_len = struct.unpack_from("<III", raw, offset)
                name_start = offset + 12
                rel_name = raw[name_start : name_start + name_len].decode(
                    "utf-16-le", errors="replace"
                )
                if action in (
                    FILE_ACTION_ADDED,
                    FILE_ACTION_MODIFIED,
                    FILE_ACTION_RENAMED_NEW_NAME,
                ):
                    changed_paths.add(watch_dir / rel_name)

                if next_offset == 0:
                    break
                offset += next_offset

            if changed_paths:
                yield changed_paths
    finally:
        kernel32.CancelIo(h_dir)
        kernel32.CloseHandle(h_event)
        kernel32.CloseHandle(h_dir)


# --- Core Processing ---


def archive_original(path, archive_dir):
    archive_dir.mkdir(parents=True, exist_ok=True)
    archive_path = archive_dir / path.name
    index = 1
    while True:
        try:
            archive_path.touch(exist_ok=False)
            break
        except FileExistsError:
            archive_path = archive_dir / f"{path.stem}_{index}{path.suffix}"
            index += 1

    try:
        try:
            path.replace(archive_path)
        except OSError as e:
            if e.errno != errno.EXDEV:
                raise
            shutil.move(path, archive_path)
    except OSError:
        archive_path.unlink()
        raise
    return archive_path


def process_image(
    path_str, archive_dir, args, border_color, border_width, redo_output_dir=None
):
    """Return the saved path and stat on success, along with a status message."""
    path = Path(path_str)

    try:
        with Image.open(path) as src_img:
            img = ImageOps.exif_transpose(src_img)

            # Ensure we are in a color mode (RGB or RGBA) so that color borders
            # and color output work even if the input is grayscale.
            if img.mode not in ("RGB", "RGBA"):
                if "transparency" in img.info or img.mode in ("LA", "PA"):
                    img = img.convert("RGBA")
                else:
                    img = img.convert("RGB")
            else:
                img = img.copy()

        if args.remove_borders:
            img = remove_existing_borders(img, tolerance=args.crop_tolerance)

    except Exception as e:
        return None, f"[Error] {path.name}: Open failed ({e})"

    # --- Target sizing ---
    if img.height > img.width:
        target_w, target_h = DEFAULT_TARGET_HEIGHT, DEFAULT_TARGET_WIDTH
    else:
        target_w, target_h = DEFAULT_TARGET_WIDTH, DEFAULT_TARGET_HEIGHT

    if args.fixed:
        target_w, target_h = args.fixed
    elif args.square or args.portrait or args.landscape or args.ratio:
        rw, rh = 16, 9
        if args.square:
            rw, rh = 1, 1
        elif args.portrait:
            rw, rh = 9, 16
        elif args.landscape:
            rw, rh = 16, 9
        elif args.ratio:
            rw, rh = map(float, args.ratio.split(":"))

        target_w, target_h = calculate_dynamic_dimensions(
            img.width, img.height, rw, rh, args.box
        )

    # --- Crop / resize to target ---
    if border_color:
        inner_w = target_w - (2 * border_width)
        inner_h = target_h - (2 * border_width)
        if inner_w <= 0 or inner_h <= 0:
            return None, (
                f"[Error] {path.name}: A {border_width}px border leaves no room "
                f"for the image on a {target_w}x{target_h} canvas."
            )
        img = resize_to_fit(img, inner_w, inner_h)
    elif args.fit:
        img = resize_to_fit(img, target_w, target_h)
    else:
        img = ImageOps.fit(img, (target_w, target_h), RESAMPLING_FILTER)

    edit_w, edit_h = img.size if border_color else (target_w, target_h)

    # --- Crop Percent ---
    if args.crop_percent:
        scale = args.crop_percent / 100.0
        img = center_crop(
            img, max(1, int(edit_w * scale)), max(1, int(edit_h * scale))
        )

    # --- Zoom Percent ---
    if args.zoom_percent:
        scale = args.zoom_percent / 100.0
        cropped = center_crop(
            img, max(1, int(edit_w * scale)), max(1, int(edit_h * scale))
        )
        img = cropped.resize((edit_w, edit_h), RESAMPLING_FILTER)

    # --- Scale Percent ---
    if args.scale_percent:
        scale = args.scale_percent / 100.0
        new_w = max(1, int(img.width * scale))
        new_h = max(1, int(img.height * scale))
        img = img.resize((new_w, new_h), RESAMPLING_FILTER)

    # --- Border ---
    final = img
    if border_color:
        if img.width > inner_w or img.height > inner_h:
            img = resize_to_fit(img, inner_w, inner_h)
        final = Image.new(img.mode, (target_w, target_h), border_color)
        offset = ((target_w - img.width) // 2, (target_h - img.height) // 2)
        final.paste(img, offset, img if img.mode == "RGBA" else None)

    # --- Save ---
    out_fmt = args.output_format.upper()
    out_ext = args.output_format.lower()
    if out_fmt == "JPG":
        out_fmt = "JPEG"
    if out_ext == "jpeg":
        out_ext = "jpg"

    opts = {}
    if out_fmt in ("JPEG", "WEBP", "AVIF"):
        opts["quality"] = min(max(1, args.quality), 95 if out_fmt == "JPEG" else 100)

    if out_fmt == "JPEG" and final.mode != "RGB":
        bg = Image.new("RGB", final.size, (255, 255, 255))
        bg.paste(final, mask=final.split()[-1] if final.mode == "RGBA" else None)
        final = bg

    out_dir = Path(redo_output_dir) if redo_output_dir is not None else path.parent
    out_path = out_dir / f"{path.stem}{args.suffix}.{out_ext}"

    try:
        if redo_output_dir is not None:
            if out_path.resolve() == path.resolve():
                return (
                    None,
                    f"[Error] {path.name}: Output path matches original file; refusing to overwrite original.",
                )
            out_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=out_dir) as temp_dir:
                staged = Path(temp_dir) / "crop.tmp"
                final.save(staged, format=out_fmt, **opts)
                stat = staged.stat()
                staged.replace(out_path)
        else:
            with tempfile.TemporaryDirectory(dir=path.parent) as temp_dir:
                staged = Path(temp_dir) / "crop.tmp"
                final.save(staged, format=out_fmt, **opts)
                stat = staged.stat()

                # Reserve a new destination without overwriting an existing image.
                reserved_output = out_path != path
                if reserved_output:
                    out_path.touch(exist_ok=False)
                try:
                    archive_path = archive_original(path, archive_dir)
                    try:
                        staged.replace(out_path)
                    except OSError:
                        shutil.move(archive_path, path)
                        raise
                except OSError:
                    if reserved_output:
                        out_path.unlink(missing_ok=True)
                    raise

        # Calculate relative path for cleaner display
        try:
            display_path = os.path.relpath(out_path, Path.cwd())
        except ValueError:
            display_path = str(out_path)
        return (out_path, stat), f"[OK] {path.name} -> {display_path}"
    except Exception as e:
        return None, f"[Error] {path.name}: Save failed ({e})"


# --- Main ---


def main():
    parser = argparse.ArgumentParser(
        formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    parser.add_argument("files", nargs="*")
    parser.add_argument(
        "-d",
        "--output-dir",
        default=DEFAULT_ARCHIVE_SUBFOLDER,
        help="Subfolder for original images",
    )
    parser.add_argument(
        "--pool",
        action="store_true",
        help="Move all originals to one directory under the working directory",
    )
    parser.add_argument(
        "--redo",
        action="store_true",
        help="Re-process archived images from the originals folder into their parent folder (overwriting matching outputs) and process any new images",
    )

    parser.add_argument(
        "-w",
        "--workers",
        type=int,
        default=os.cpu_count(),
        help="Number of parallel processes",
    )
    parser.add_argument(
        "-W",
        "--watch",
        "--monitor",
        dest="watch",
        action="store_true",
        help="Monitor folder for new/modified images and process automatically until Ctrl+C",
    )

    parser.add_argument("-x", "--suffix", help="Custom filename suffix")
    parser.add_argument(
        "-o",
        "--output-format",
        default=DEFAULT_OUTPUT_FORMAT,
        choices=["jpg", "png", "webp", "tiff", "bmp", "avif"],
    )
    parser.add_argument("-q", "--quality", type=int, default=DEFAULT_QUALITY)

    border_mgmt = parser.add_mutually_exclusive_group()
    border_mgmt.add_argument(
        "-R",
        "--remove-borders",
        action="store_true",
        help="Automatically crop out existing borders (enabled by default with -b)",
    )
    border_mgmt.add_argument(
        "-K",
        "--keep-borders",
        action="store_true",
        help="Disable automatic border removal when using -b",
    )

    parser.add_argument(
        "-T",
        "--crop-tolerance",
        type=int,
        default=15,
        help="Color tolerance for border removal (0-255) to handle JPEG artifacts",
    )
    parser.add_argument(
        "-b",
        "--border",
        nargs="?",
        const=DEFAULT_BORDER_COLOR,
        help=f"Fit the full image inside a frame. Use COLOR or COLOR:WIDTH "
        f"(e.g. black or #ffffff:40). If color is omitted, use {DEFAULT_BORDER_COLOR}.",
    )

    dim = parser.add_argument_group("Dimensions")
    dim.add_argument("-D", "--fixed", type=int, nargs=2, help="Fixed W H")
    dim.add_argument("-s", "--square", action="store_true")
    dim.add_argument("-p", "--portrait", action="store_true")
    dim.add_argument("-l", "--landscape", action="store_true")
    dim.add_argument("-r", "--ratio", help="Aspect Ratio (e.g., 21:9)")
    dim.add_argument(
        "-m", "--box", type=int, help="Max dimension (contains within box)"
    )

    dim.add_argument(
        "-f",
        "--fit",
        action="store_true",
        help="Fit image by padding instead of cropping",
    )
    dim.add_argument("-c", "--crop-percent", type=int)
    dim.add_argument("-z", "--zoom-percent", type=int)
    dim.add_argument("-S", "--scale-percent", type=int)

    args = parser.parse_args()

    # Compatibility: allow patterns like `-b *.png`.
    # If -b consumed a file token, treat it as an input file and keep border enabled with default color.
    if (
        args.border
        and not validate_color_string(args.border.split(":", 1)[0].strip())
        and looks_like_file_token(args.border)
    ):
        args.files.insert(0, args.border)
        args.border = DEFAULT_BORDER_COLOR

    if args.border and not args.keep_borders:
        args.remove_borders = True

    # --- Validation ---
    if args.redo and args.watch:
        print("[Error] --redo cannot be combined with --watch.")
        sys.exit(1)

    if args.crop_percent and args.zoom_percent:
        print("[Error] --crop-percent and --zoom-percent are mutually exclusive.")
        sys.exit(1)

    for name in ("crop_percent", "zoom_percent", "scale_percent"):
        val = getattr(args, name)
        if val is not None and not (1 <= val <= 200):
            print(f"[Error] {name.replace('_', '-')} must be between 1 and 200.")
            sys.exit(1)

    # --- Suffix ---
    if args.suffix is None:
        if args.fixed:
            args.suffix = f"_{args.fixed[0]}x{args.fixed[1]}"
        elif args.box:
            shape = "sq" if args.square else ("port" if args.portrait else "land")
            args.suffix = f"_{shape}_{args.box}px"
        else:
            args.suffix = "_processed"

    if args.crop_percent:
        args.suffix += f"_crop{args.crop_percent}"
    if args.zoom_percent:
        args.suffix += f"_zoom{args.zoom_percent}"
    if args.scale_percent:
        args.suffix += f"_scale{args.scale_percent}"

    # --- Border ---
    border_color = None
    border_width = DEFAULT_BORDER_WIDTH
    if args.border:
        spec = args.border.strip()
        color_candidate = spec
        width_candidate = None
        if ":" in spec:
            color_candidate, width_candidate = spec.rsplit(":", 1)
            color_candidate = color_candidate.strip()
            width_candidate = width_candidate.strip()

        if validate_color_string(color_candidate):
            border_color = color_candidate
            if width_candidate:
                if width_candidate.isdigit():
                    border_width = int(width_candidate)
                else:
                    print(
                        f"[Warning] Invalid border width '{width_candidate}'. Using default {DEFAULT_BORDER_WIDTH}."
                    )
        else:
            print("[Warning] Invalid border color. Skipping border.")

    # --- Files ---
    cwd = Path.cwd()
    global_archive = cwd / args.output_dir
    files = discover_files(args, cwd)

    if not files and not args.watch:
        if args.redo:
            abs_archive, _ = _resolve_archive_spec(cwd, args.output_dir)
            if abs_archive is not None:
                print(f"No images found in {cwd} or {abs_archive}.")
            else:
                print(f"No images or originals found in {cwd}.")
        else:
            print(f"No images found in {cwd}.")
        sys.exit(1)

    ok_count = 0
    total_count = 0
    processed_signatures = {}

    def record_output(output):
        path, stat = output
        processed_signatures[path] = (
            stat.st_mtime_ns,
            stat.st_size,
            time.monotonic(),
        )

    # --- Multiprocessing Execution ---
    executor = ProcessPoolExecutor(
        max_workers=args.workers, initializer=_init_worker
    )
    try:
        if files:
            print(
                f"Starting processing on {len(files)} files using {args.workers} workers..."
            )
            futures = []
            now_init = time.monotonic()
            for f, redo_output_dir in files:
                p = Path(f)
                try:
                    st = p.stat()
                    processed_signatures[p] = (
                        st.st_mtime_ns,
                        st.st_size,
                        now_init,
                    )
                except OSError:
                    pass
                archive_dir = global_archive if args.pool else p.parent / args.output_dir
                futures.append(
                    executor.submit(
                        process_image,
                        f,
                        archive_dir,
                        args,
                        border_color,
                        border_width,
                        redo_output_dir,
                    )
                )

            for future in as_completed(futures):
                output, message = future.result()
                print(message, flush=True)
                total_count += 1
                if output:
                    ok_count += 1
                    record_output(output)

            if not args.watch:
                print(f"\nDone. {ok_count}/{len(files)} successful.")

        if args.watch:
            print(
                f"\nWatching {cwd} for new images... (Press Ctrl+C to stop)",
                flush=True,
            )
            try:
                for changed_paths in watch_directory_events(cwd):
                    batch = []
                    for p in sorted(changed_paths):
                        if not is_valid_input_path(
                            p, cwd, args.output_dir, args.files
                        ):
                            continue
                        if (
                            resolve_redo_output_dir(p, cwd, args.output_dir) is None
                            and is_processed_output(p, cwd, args)
                        ):
                            continue
                        if not wait_until_file_ready(p):
                            continue
                        try:
                            st = p.stat()
                        except OSError:
                            continue

                        now = time.monotonic()
                        prev = processed_signatures.get(p)
                        if prev is not None:
                            prev_mtime, prev_size, prev_time = prev
                            if prev_mtime == st.st_mtime_ns and prev_size == st.st_size:
                                continue
                            # Ignore post-save metadata/ADS timestamp updates when size is unchanged
                            if prev_size == st.st_size and (now - prev_time) < 3.0:
                                processed_signatures[p] = (
                                    st.st_mtime_ns,
                                    st.st_size,
                                    now,
                                )
                                continue

                        processed_signatures[p] = (
                            st.st_mtime_ns,
                            st.st_size,
                            now,
                        )
                        batch.append(p)

                    if batch:
                        futures = []
                        for p in batch:
                            archive_dir = (
                                global_archive
                                if args.pool
                                else p.parent / args.output_dir
                            )
                            redo_output_dir = resolve_redo_output_dir(
                                p, cwd, args.output_dir
                            )
                            futures.append(
                                executor.submit(
                                    process_image,
                                    str(p),
                                    archive_dir,
                                    args,
                                    border_color,
                                    border_width,
                                    redo_output_dir,
                                )
                            )
                        for future in as_completed(futures):
                            output, message = future.result()
                            print(message, flush=True)
                            total_count += 1
                            if output:
                                ok_count += 1
                                record_output(output)
            except KeyboardInterrupt:
                print(
                    f"\nStopped watching. {ok_count}/{total_count} total processed."
                )
                executor.shutdown(wait=False, cancel_futures=True)
                return
    except KeyboardInterrupt:
        executor.shutdown(wait=False, cancel_futures=True)
        raise
    else:
        executor.shutdown(wait=True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(1)
