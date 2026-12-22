"""
# Ultimate YouTube Batch Uploader & Manager

Desktop (Tkinter) tool for two workflows:
1. **Update mode**: bulk-edit existing YouTube videos (schedule, visibility, metadata).
2. **Upload mode**: upload local video files with optional metadata/subtitle matching.

---

## What This Script Does

- Authenticates with the YouTube Data API (OAuth installed app flow).
- Loads existing channel videos or videos from a specific playlist.
- Matches local JSON metadata and subtitle files to videos.
- Bulk updates titles/descriptions/tags/category/language/scheduling/privacy.
- Uploads local files with title, description, tags, and category as private videos.
- Previews upload requests without authentication or file movement in Dry Run.
- Leaves videos and sidecars in their original folders.
- Provides guardrails (blank metadata-file skip, dry-run mode, log persistence).
- Preserves unspecified metadata during updates and rejects invalid or ambiguous sources.

---

## High-Level Architecture

### 1) Configuration and constants
- API scopes, file/folder names, upload patterns, limits, and language/category maps.

### 2) Logging
- Standard logger outputs to console and in-memory list.
- Optional "save log on exit" writes buffered logs to `yt_manager.log`.

### 3) Utility helpers
- Text normalization for matching; validation for approved metadata payloads.
- Strict JSON metadata reading with field-presence and source-shape checks.
- Local metadata, subtitle, and thumbnail matching.

### 4) Data models
- `VideoData`: existing YouTube video + API metadata cache.
- `VideoEntry`: local file queued for upload + inferred metadata/subtitle.
- `UploadJobOptions`: immutable selection/options snapshot passed to the upload worker.

### 5) GUI controller (`MainApp`)
- Builds the interface, handles mode switching, filtering, selection, and actions.
- Spawns background threads for API-heavy operations.
- Keeps UI responsive while updating status bar text.

### 6) Processing engines
- `update_videos_on_youtube(...)`: applies updates in batch order.
- `upload_new_videos(...)`: uploads selected local files.

---

## End-to-End Flows

## Update Mode Flow
1. Authenticate.
2. Load existing videos (uploads playlist or custom playlist ID).
3. (Optional) Filter/select subset in tree view.
4. Set schedule/visibility/metadata options.
5. Click `PROCESS` to update selected videos.

Notes:
- Scheduling uses `First Publish + interval` sequence.
- Auto-set buttons:
  - `Auto-Regular`: anchor to latest scheduled regular video.
  - `Auto-Shorts`: anchor to latest scheduled short video.
- Shorts heuristic in this script:
  - vertical aspect ratio (`height > width`) and
  - duration `<= 180` seconds.

## Upload Mode Flow
1. Load local files matching video patterns.
2. Explicit main.json mappings take priority, then exact `<video-stem>-youtube.json`,
   then a unique legacy metadata match. Invalid exact files and tied matches block the item.
3. Select desired rows and execution options, then click `PROCESS`.
4. Dry Run previews the file, metadata source, sanitized tags, and request settings;
   no authentication, media upload, API insertion, or file movement occurs.
5. Actual uploads require authentication and insert the prepared title, description,
   tags, and category as private. With Update Schedule enabled, preview the local times
   and apply each future slot after YouTube returns the private video ID.
6. Upload enabled attachments using the returned video ID. Keep source files in place.

---

## API Usage Summary

- `channels().list(...)`: channel info and uploads playlist ID.
- `playlistItems().list(...)`: enumerate video IDs in a playlist.
- `videos().list(...)`: fetch `snippet,status,fileDetails,contentDetails`.
- `videos().update(...)`: apply metadata/status changes.
- `videos().insert(...)`: resumable upload with `snippet.tags` in the initial request.

Key fields used:
- `status.publishAt`: schedule timestamp.
- `status.privacyStatus`: private/unlisted/public.
- `contentDetails.duration`: ISO-8601 duration (for short detection).
- `fileDetails.videoStreams`: width/height and source file hints.

---

## Section-by-Section Reference

### Logger and auth helpers
- `ListHandler`: stores formatted log lines in memory.
- `revoke_token`, `setup_revocation_on_exit`: cleanup token on exit/signals.
- `get_authenticated_service`: OAuth bootstrap + credential refresh + service build.

### Text and metadata sanitizers
- `normalize_for_matching`: normalize text for loose matching.
- `sanitize_for_youtube`: legacy filename/matching cleanup.
- `validate_title`: validates approved titles without truncating them.
- `sanitize_description`: validates the 5000 UTF-8 byte limit; rejects forbidden
  characters or oversized copy instead of truncating it.
- `assemble_description`: appends hashtags once, then validates the assembled bytes.
- `prepare_tags`: validates at most 15 unique tags, each 1-30 ASCII letters/numbers/spaces,
  and the platform budget including separators and space-related quoting overhead.
  The count, per-tag, and ASCII limits are local compatibility choices.
- `sanitize_tags`: explicit legacy cleanup with diagnostics for changed/dropped tags.
- `read_metadata_file`: strict JSON and sidecar-shape validation.
- `sanitize_and_parse_json`: retained tolerant parser for legacy GUI/import helpers.

### File movement and logs
- `generate_batch_id`: unique batch key.
- `safe_move_file`: collision-safe move helper.
- `move_uploaded_files`: move video/description/subtitles after upload.
- `save_upload_log`: save structured upload result JSON.

### Data model classes
- `VideoData`:
  - stores raw API payload fragments + current effective values.
  - parses ISO-8601 duration to seconds.
  - `is_likely_short()` for scheduling heuristics.
- `VideoEntry`:
  - represents local upload candidate.
  - resolves adjacent JSON metadata and subtitles; retains metadata errors for safe rejection.

### GUI class (`MainApp`)
- `build_gui`: constructs all widgets and binds callbacks.
- Scheduling helpers:
  - `_read_interval_delta`
  - `_get_latest_scheduled_dt`
  - `_auto_set_start_time`
  - `auto_set_start_time_regular`
  - `auto_set_start_time_shorts`
  - `auto_set_start_time` (backward-compatible fallback)
- Mode/UI handlers:
  - `_update_gui_for_mode`, `_update_ui_states`
  - `_populate_treeview`, `on_video_select_display_info`
  - filter + sorting helpers (`apply_filters`, `_sort_column`, etc.)
- Load/auth handlers:
  - `select_credentials_and_auth`, `load_channel_categories`
  - `gui_load_existing_videos`, `run_video_load`, `finish_video_load`
  - `gui_load_files_for_upload`
- Data fetch:
  - `fetch_all_videos_from_api` (playlist traversal + local file matching).
- Execution:
  - `start_processing_thread`, `run_update_processing`, `run_upload_processing`
  - `on_exit`

### Processing functions
- `update_videos_on_youtube(service, processing_data)`:
  - overlays explicitly supplied metadata on cached remote mutable snippet values.
  - absent fields preserve remote values; `tags: []` explicitly clears tags.
  - missing required preservation data or invalid metadata rejects that item.
  - applies scheduling/visibility/metadata options.
  - supports dry run and blank-file safety skip.
- `upload_new_videos(service, video_entries, skip_subtitles, *, dry_run=False, upload_thumbnails=False, ...)`:
  - validates supplied tags through the same helper used by metadata updates.
  - prepares one request body for both execution and preview.
  - Dry Run counts planned uploads separately from successful uploads; no video URL
    is reported for a preview. The full prepared body is available at DEBUG log level.
  - reports resumable upload progress and sends enabled attachments using the returned video ID.

---

## Safety Guards and Behaviors

- Blank metadata files (`.txt`/`.json`) are skipped.
- Invalid date input for scheduling aborts update run with log error.
- Network/API exceptions are logged; app continues where possible.
- Dry Run logs intended updates without calling `videos().update(...)` and previews
  uploads before `MediaFileUpload`, `videos().insert(...)`, or `next_chunk()`.
- Upload selections, thumbnail, subtitle, and Dry Run options are captured on
  the GUI thread; the worker does not read Tk variables for these options.
- Sidecars contain only title, description, hashtags, and tags. Partial metadata is
  allowed; null, invalid field types, malformed JSON, and timing-export fields are rejected.
- Empty or unchanged GUI description/tag fields mean no override. Use an explicit
  empty array in source metadata to clear tags on an existing video.
- Untouched remote tags, including Unicode tags, retain their original values.
- Python callers can opt into lossy legacy tag cleanup with `legacy_tag_cleanup=True`
  for uploads or `processing_data['legacy_tag_cleanup'] = True` for updates. The GUI
  uses strict validation. Cleanup reports every changed or dropped value.

## Focused Regression Tests

Run `python -m unittest discover -s Programming/tests -p "test_yt*.py"`
from the repository root with the application dependencies installed. Tests capture
requests through a fake API client; they do not open the GUI or upload media.
Coverage includes uploads/Dry Run, partial-update preservation, deterministic matching,
invalid inputs, explicit legacy cleanup, and platform byte/character boundaries.

---

## Local Files and Folders Used

- `token.json`: OAuth credentials.
- `yt_manager.log`: optional saved runtime logs.

---

## Entry Point

- Script starts with:
  - `if __name__ == '__main__': MainApp()`
"""

import os
import sys
import json
import signal
import atexit
import re
import logging
import shutil
import glob
import math
import mimetypes
import random
import threading
import time as _time
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from datetime import datetime, timedelta, time, timezone
from dataclasses import dataclass

import requests
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# --- Constants ---
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl"
]
TOKEN_FILE = "token.json"
FAILED_UPDATES_FOLDER = "failed_updates"
UPLOADED_FOLDER = "uploaded"
UPLOADED_VIDEOS_SUBFOLDER = "videos"
UPLOADED_DESCRIPTIONS_SUBFOLDER = "descriptions"
UPLOADED_SUBTITLES_SUBFOLDER = "subtitles"
UPLOADED_THUMBNAILS_SUBFOLDER = "thumbnails"
UPLOADED_LOGS_SUBFOLDER = "logs"
LOG_FILE = "yt_manager.log"
OAUTH_PORT = 0
API_TIMEOUT_SECONDS = 60
YOUTUBE_RESUMABLE_UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
UPLOAD_STREAM_CHUNK_BYTES = 64 * 1024 * 1024   # 64 MB (multiple of 256 KB)
UPLOAD_SOCKET_BLOCKSIZE = 512 * 1024           # 512 KB socket write buffer
UPLOAD_MAX_RETRIES = 5
DEFAULT_PARALLEL_UPLOADS = 2
MAX_PARALLEL_UPLOADS = 3
QUOTA_DAILY_SHARED_LIMIT = 10_000
QUOTA_DAILY_UPLOAD_LIMIT = 100
QUOTA_COST_VIDEO_UPDATE = 50
QUOTA_COST_THUMBNAIL_SET = 50
QUOTA_COST_CAPTION_INSERT = 400
QUOTA_COST_VIDEO_LIST = 1
TYPICAL_THUMB_POLL_CALLS = 3
VIDEO_PATTERNS = ["*.mp4", "*.mkv", "*.avi", "*.mov", "*.wmv"]
SUBTITLE_PATTERNS = ["*.srt", "*.sbv", "*.vtt", "*.scc", "*.ttml"]
METADATA_EXTENSIONS = {".json"}
THUMBNAIL_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
DEFAULT_MOVE_SUBFOLDER = "moved"
VIDEO_EXTENSIONS = {p.replace("*", "").lower() for p in VIDEO_PATTERNS}
SUBTITLE_EXTENSIONS = {p.replace("*", "").lower() for p in SUBTITLE_PATTERNS}
ASSOCIATED_SIDECAR_EXTENSIONS = set(THUMBNAIL_EXTENSIONS) | set(METADATA_EXTENSIONS) | SUBTITLE_EXTENSIONS | {".txt", ".description"}
PROTECTED_SHARED_FILENAMES = {"main.json", TOKEN_FILE.casefold(), "client_secrets.json", LOG_FILE.casefold()}
YOUTUBE_THUMBNAIL_MAX_BYTES = 2 * 1024 * 1024
YOUTUBE_TAGS_MAX_LENGTH = 500
YOUTUBE_TAGS_MAX_COUNT = 15
YOUTUBE_TITLE_MAX_LENGTH = 100
YOUTUBE_DESCRIPTION_MAX_BYTES = 5000
LANGUAGES_MAP = {"Don't Change": None, "English": "en", "Spanish": "es", "French": "fr", "German": "de", "Japanese": "ja", "Chinese": "zh"}
STATIC_CATEGORY_MAP = {"Film & Animation": "1", "Autos & Vehicles": "2", "Music": "10", "Pets & Animals": "15", "Sports": "17", "Travel & Events": "19", "Gaming": "20", "People & Blogs": "22", "Comedy": "23", "Entertainment": "24", "News & Politics": "25", "Howto & Style": "26", "Education": "27", "Science & Technology": "28", "Nonprofits & Activism": "29"}

# --- Logger Setup ---
log_records = []
class ListHandler(logging.Handler):
    def emit(self, record): log_records.append(self.format(record))
logger = logging.getLogger("yt_manager"); logger.setLevel(logging.INFO)
formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
if not logger.handlers:
    console_handler = logging.StreamHandler(sys.stdout); console_handler.setFormatter(formatter)
    list_handler = ListHandler(); list_handler.setFormatter(formatter)
    logger.addHandler(console_handler); logger.addHandler(list_handler)

# --- Helper, Auth & Data Models ---
def extract_core_name(filename: str) -> str:
    stem = Path(filename).stem
    stem = re.sub(r'^\d+[_\-]?', '', stem)
    stem = re.sub(r'[_\-]?[a-f0-9]{6,12}$', '', stem, flags=re.IGNORECASE)
    return normalize_for_matching(stem)

def revoke_token():
    if not os.path.exists(TOKEN_FILE): return
    logger.info("Revoking token on exit...")
    try:
        with open(TOKEN_FILE, 'r') as f: token_data = json.load(f)
        if token_data.get('refresh_token'):
            requests.post('https://oauth2.googleapis.com/revoke', params={'token': token_data['refresh_token']}, timeout=10)
    except Exception as e: logger.error(f"Token revocation failed: {e}")
    finally:
        try: os.remove(TOKEN_FILE)
        except OSError: pass

def setup_revocation_on_exit():
    atexit.register(revoke_token)
    signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(1))
    signal.signal(signal.SIGINT, lambda signum, frame: sys.exit(1))

def get_authenticated_service(secrets_path):
    creds = None
    if Path(TOKEN_FILE).exists():
        try: creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        except Exception: creds = None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try: creds.refresh(Request(timeout=API_TIMEOUT_SECONDS))
            except Exception as e: logger.error(f"Token refresh failed: {e}"); creds = None
        if not creds:
            if not secrets_path or not Path(secrets_path).exists(): logger.error("Client secrets file missing."); return None
            try:
                flow = InstalledAppFlow.from_client_secrets_file(secrets_path, SCOPES)
                creds = flow.run_local_server(port=OAUTH_PORT, open_browser=True, timeout=900)
            except Exception as e:
                logger.error(f"OAuth local server flow failed: {e}. Falling back to console.")
                flow = InstalledAppFlow.from_client_secrets_file(secrets_path, SCOPES); creds = flow.run_console()
        with open(TOKEN_FILE, 'w') as f: f.write(creds.to_json())
    return build('youtube', 'v3', credentials=creds, cache_discovery=False)

def normalize_for_matching(text: str) -> str:
    text = text.lower()
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    text = re.sub(r'\s+', '_', text)
    return text.strip(' _')

def nuclear_clean(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r'\.[a-z0-9]{3,4}$', '', text, flags=re.IGNORECASE)
    return re.sub(r'[^a-z0-9]', '', text.lower())

def extract_marker_number(text: str):
    if not text:
        return None
    lowered = text.lower()
    m = re.search(r'\bmarker[\s_\-\(\)]*(\d{1,4})(?!\d)', lowered)
    if m:
        return int(m.group(1))
    m2 = re.search(r'\bmarker(\d{1,4})(?!\d)', lowered)
    if m2:
        return int(m2.group(1))
    return None

def has_eng_token(text: str) -> bool:
    if not text:
        return False
    return bool(re.search(r'\beng\b', text.lower()))

THUMBNAIL_SUFFIX_RE = re.compile(
    r'[\-_](?:thumbnail(?:[\-_]processed)*|thumb)$',
    flags=re.IGNORECASE,
)
SIDECAR_SUFFIX_RE = re.compile(
    r'[\-_](?:youtube|thumbnail(?:[\-_]processed)*|thumb)$',
    flags=re.IGNORECASE,
)


def strip_thumbnail_suffix(stem: str) -> str:
    return THUMBNAIL_SUFFIX_RE.sub('', stem) if stem else ''


def strip_sidecar_suffix(stem: str) -> str:
    return SIDECAR_SUFFIX_RE.sub('', stem) if stem else ''


TRAILING_HASH8_RE = re.compile(r'[_\-]([a-f0-9]{8})$', flags=re.IGNORECASE)


def strip_trailing_hash8(stem: str) -> str:
    return TRAILING_HASH8_RE.sub('', stem) if stem else ''


def extract_trailing_hash8(text: str):
    if not text:
        return None
    stem = re.sub(r'\.[a-z0-9]{2,4}$', '', str(text), flags=re.IGNORECASE)
    stem = strip_sidecar_suffix(stem)
    m = TRAILING_HASH8_RE.search(stem)
    return m.group(1).lower() if m else None

def extract_title_from_metadata_file(path: Path) -> str | None:
    """Best-effort metadata title extraction for robust local/YouTube matching."""
    try:
        if path.suffix.lower() != ".json" or path.stat().st_size <= 0:
            return None
        content = path.read_text(encoding="utf-8", errors="replace")
        data = sanitize_and_parse_json(content)
        if isinstance(data, dict):
            title = data.get("title")
            if title:
                return str(title)
    except Exception:
        return None
    return None

def sanitize_for_youtube(text: str, max_len=None) -> str:
    sanitized = text.replace('<', '').replace('>', '')
    return sanitized[:max_len] if max_len else sanitized

def sanitize_description(desc: str) -> str:
    """Validate approved copy without truncating or rewriting it."""
    if not isinstance(desc, str):
        raise ValueError("Description must be a string.")
    if '<' in desc or '>' in desc or re.search(r'[\x00-\x08\x0B-\x0C\x0E-\x1F\x7F]', desc):
        raise ValueError("Description contains forbidden <, >, or control characters.")
    size = len(desc.encode('utf-8'))
    if size > YOUTUBE_DESCRIPTION_MAX_BYTES:
        raise ValueError(f"Description exceeds {YOUTUBE_DESCRIPTION_MAX_BYTES} UTF-8 bytes ({size}); correct the source instead of truncating it.")
    return desc


def validate_title(title):
    if not isinstance(title, str) or not title.strip() or len(title) > YOUTUBE_TITLE_MAX_LENGTH:
        raise ValueError(f"Title must be a nonempty string of at most {YOUTUBE_TITLE_MAX_LENGTH} characters.")
    if '<' in title or '>' in title or re.search(r'[\x00-\x1F\x7F]', title):
        raise ValueError("Title contains forbidden <, >, or control characters.")
    return title


def require_string_list(values, field):
    if not isinstance(values, list) or any(not isinstance(value, str) for value in values):
        raise ValueError(f"{field} must be an array of strings; null is invalid.")
    return values


def effective_tag_length(tags):
    require_string_list(tags, 'Tags')
    return sum(len(tag) for tag in tags) + max(0, len(tags) - 1) + 2 * sum(' ' in tag for tag in tags)


def validate_tag_budget(tags):
    if effective_tag_length(tags) > YOUTUBE_TAGS_MAX_LENGTH:
        raise ValueError(f"Tags exceed the {YOUTUBE_TAGS_MAX_LENGTH}-character effective platform budget.")


def sanitize_tags(raw_tags, *, diagnostics=None):
    """Explicit legacy cleanup. Each discarded or changed value produces a diagnostic."""
    require_string_list(raw_tags, 'Tags')
    losses = []
    clean = []
    for index, raw in enumerate(raw_tags, 1):
        tag = re.sub(r'[\x00-\x1F\x7F]', '', raw.strip())
        tag = re.sub(r'[^A-Za-z0-9 ]+', '', tag)[:30].strip()
        if tag != raw:
            losses.append(f"Tag {index} changed by ASCII/whitespace cleanup or the 30-character limit: {raw!r} -> {tag!r}")
        if not tag:
            losses.append(f"Tag {index} dropped because it is empty after cleanup.")
        elif tag in clean:
            losses.append(f"Tag {index} dropped as a duplicate: {tag!r}")
        elif len(clean) >= YOUTUBE_TAGS_MAX_COUNT or effective_tag_length(clean + [tag]) > YOUTUBE_TAGS_MAX_LENGTH:
            losses.append(f"Tag {index} dropped because the tag count or platform budget is exhausted: {tag!r}")
        else:
            clean.append(tag)
    if diagnostics is not None:
        diagnostics.extend(losses)
    elif losses:
        logger.warning("Legacy tag cleanup: %s", '; '.join(losses))
    return clean


def prepare_tags(tags, *, legacy_cleanup=False):
    require_string_list(tags, 'Tags')
    if legacy_cleanup:
        return sanitize_tags(tags)
    if len(tags) > YOUTUBE_TAGS_MAX_COUNT:
        raise ValueError(f"Local policy allows at most {YOUTUBE_TAGS_MAX_COUNT} tags; no keywords were dropped.")
    for index, tag in enumerate(tags, 1):
        if not tag or tag != tag.strip() or len(tag) > 30 or not re.fullmatch(r'[A-Za-z0-9 ]+', tag):
            raise ValueError(f"Tag {index} violates local policy: use 1-30 ASCII letters/numbers/spaces with no outer whitespace; correct the source or explicitly enable legacy_tag_cleanup.")
    if len(set(tags)) != len(tags):
        raise ValueError("Duplicate tags are invalid; correct the source or explicitly enable legacy_tag_cleanup.")
    validate_tag_budget(tags)
    return list(tags)


def assemble_description(description, hashtags):
    require_string_list(hashtags, 'Hashtags')
    if any(not re.fullmatch(r'#[^\s#<>]+', tag) for tag in hashtags) or len(set(hashtags)) != len(hashtags):
        raise ValueError("Hashtags must be unique, nonempty #tokens without spaces or angle brackets.")
    if not isinstance(description, str):
        raise ValueError("Description must be a string.")
    body = description.strip()
    if hashtags:
        terminal = body.splitlines()[-1].split() if body else []
        if terminal != hashtags:
            if terminal and all(token.startswith('#') for token in terminal) and set(terminal) & set(hashtags):
                raise ValueError("Description has a conflicting terminal hashtag line; correct the source.")
            body = f"{body}\n\n{' '.join(hashtags)}".strip()
    return sanitize_description(body)

def sanitize_and_parse_json(content: str) -> dict | None:
    # Clean control characters first
    content_cleaned = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', content)
    try:
        # 1. Try direct loading (most reliable for valid, clean JSON files)
        return json.loads(content_cleaned, strict=False)
    except Exception:
        pass
    
    # 2. Fallback to bracket extractor if there is extra text before/after the JSON
    try:
        start_index = content_cleaned.find('{')
        if start_index == -1: return None
        brace_level, in_string, end_index = 1, False, -1
        for i in range(start_index + 1, len(content_cleaned)):
            char = content_cleaned[i]
            if char == '"' and content_cleaned[i-1] != '\\': in_string = not in_string
            if in_string: continue
            if char == '{': brace_level += 1
            elif char == '}': brace_level -= 1
            if brace_level == 0: end_index = i + 1; break
        if end_index == -1: return None
        json_str = content_cleaned[start_index:end_index]
        def escape_quotes(match): return match.group(1) + match.group(2).replace('"', '\\"') + match.group(3)
        json_str = re.sub(r'(".*?":\s*")(.*?)(")', escape_quotes, json_str, flags=re.DOTALL)
        json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
        return json.loads(json_str, strict=False)
    except Exception:
        return None

ALLOWED_METADATA_FIELDS = {'title', 'description', 'hashtags', 'tags', 'filename', 'id', 'video_id'}

def validate_metadata_object(data):
    """Validate supplied fields without losing the distinction between absent and empty."""
    if not isinstance(data, dict) or not ({'title', 'description', 'hashtags', 'tags'} & data.keys()):
        raise ValueError("Metadata must be an object containing title, description, hashtags, or tags.")
    if 'filename' in data and not isinstance(data['filename'], str):
        raise ValueError("Metadata filename must be a string.")
    for field in ('title', 'description'):
        if field in data and not isinstance(data[field], str):
            raise ValueError(f"Metadata {field} must be a string.")
    for field in ('hashtags', 'tags'):
        if field in data and (not isinstance(data[field], list) or any(not isinstance(value, str) for value in data[field])):
            raise ValueError(f"Metadata {field} must be an array of strings; null is invalid.")
    return data


def read_metadata_file(path, *, allow_unrelated=False):
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        if allow_unrelated and (not isinstance(data, dict) or not ({'title', 'description', 'hashtags', 'tags'} & data.keys())):
            return None
        if isinstance(data, dict):
            unexpected = data.keys() - ALLOWED_METADATA_FIELDS
            if unexpected:
                raise ValueError(f"Unexpected sidecar fields: {', '.join(sorted(unexpected))}; use only title, description, hashtags, and tags.")
        return validate_metadata_object(data)
    except (ValueError, UnicodeError) as error:
        raise ValueError(f"{path}: {error}") from error


def unique_metadata_match(matches, label):
    if not matches:
        return None
    best_rank = min(rank for rank, value in matches)
    best = [value for rank, value in matches if rank == best_rank]
    if len(best) > 1:
        names = sorted(str(value.get('video_id') or value.get('id') or value.get('filename') or value.get('title') or '<unnamed entry>') if isinstance(value, dict) else str(value) for value in best)
        raise ValueError(f"Ambiguous {label}: {'; '.join(names)}")
    return best[0]


def match_main_json(items, *, filename=None, video_id=None, title=None):
    """Explicit IDs/filenames outrank normalized matches, regardless of list order."""
    matches = []
    filename = str(filename or '')
    names = {name for name in (filename, Path(filename).stem if filename else '', title) if name}
    normalized = {normalize_for_matching(name) for name in names} - {''}
    nuclear = {nuclear_clean(name) for name in names} - {''}
    for item in items or []:
        if not isinstance(item, dict):
            raise ValueError("Each main.json entry must be a metadata object.")
        item_id = item.get('video_id') or item.get('id')
        if video_id and item_id:
            if str(item_id) == str(video_id):
                matches.append((0, item))
            continue
        item_filename = item.get('filename', '')
        if not isinstance(item_filename, str):
            raise ValueError("main.json filename must be a string.")
        if item_filename and (item_filename in names or Path(item_filename).stem in names):
            matches.append((1, item))
        elif item_filename and normalize_for_matching(Path(item_filename).stem) in normalized:
            matches.append((2, item))
        elif item_filename and nuclear_clean(item_filename) in nuclear:
            matches.append((3, item))
        elif title and isinstance(item.get('title'), str) and normalize_for_matching(item['title']) in normalized:
            matches.append((4, item))
    match = unique_metadata_match(matches, f"main.json mapping for {video_id or filename}")
    return validate_metadata_object(match) if match is not None else None


def compatible_render_variant(source_stem, candidate_stem):
    pattern = r'(?:^|[\s_-])(top|bottom)(?=[\s_-]|$)'
    source = set(re.findall(pattern, source_stem.lower()))
    candidate = set(re.findall(pattern, candidate_stem.lower()))
    if source and candidate and source != candidate:
        return False
    orient_pattern = r'(?:^|[\s_-])(horz|horizontal|vert|vertical)(?=[\s_-]|$)'
    norm_orient = lambda s: {'horz' if t.startswith('hor') else 'vert' for t in re.findall(orient_pattern, s.lower())}
    src_orient = norm_orient(source_stem)
    cand_orient = norm_orient(candidate_stem)
    return not (src_orient and cand_orient and src_orient != cand_orient)


def find_upload_metadata(video_path):
    video_path = Path(video_path)
    exact = video_path.with_name(f"{video_path.stem}-youtube.json")
    if exact.is_file():
        if exact.stat().st_size:
            read_metadata_file(exact)  # An invalid exact sidecar blocks fallback matching.
        return exact
    stem_no_hash = strip_trailing_hash8(video_path.stem)
    if stem_no_hash and stem_no_hash != video_path.stem:
        hashless_exact = video_path.with_name(f"{stem_no_hash}-youtube.json")
        if hashless_exact.is_file():
            if hashless_exact.stat().st_size:
                read_metadata_file(hashless_exact)
            return hashless_exact
    matches = []
    nuclear = nuclear_clean(video_path.stem)
    nuclear_no_hash = nuclear_clean(stem_no_hash) if stem_no_hash and stem_no_hash != video_path.stem else ""
    vid_hash = extract_trailing_hash8(video_path.stem)
    marker = extract_marker_number(video_path.stem)
    for candidate in sorted(video_path.parent.iterdir()):
        if not candidate.is_file() or candidate.suffix.lower() not in METADATA_EXTENSIONS or candidate.name.lower() == 'main.json' or not candidate.stat().st_size:
            continue
        if not compatible_render_variant(video_path.stem, candidate.stem):
            continue
        cand_hash = extract_trailing_hash8(candidate.stem)
        if vid_hash and cand_hash and vid_hash != cand_hash:
            continue
        candidate_nuclear = nuclear_clean(strip_sidecar_suffix(candidate.stem))
        score = None
        if nuclear and candidate_nuclear == nuclear:
            score = 0
        elif nuclear_no_hash and candidate_nuclear == nuclear_no_hash:
            score = 0.5
        elif candidate_nuclear and (
            (nuclear and (nuclear in candidate_nuclear or candidate_nuclear in nuclear))
            or (nuclear_no_hash and (nuclear_no_hash in candidate_nuclear or candidate_nuclear in nuclear_no_hash))
        ):
            score = 1
        elif marker is not None and extract_marker_number(candidate.stem) == marker:
            score = 1.5 if has_eng_token(video_path.stem) and has_eng_token(candidate.stem) else 2
        if score is not None:
            try:
                if read_metadata_file(candidate, allow_unrelated=True) is None:
                    continue
            except (ValueError, OSError):
                pass  # A malformed matching source must block the item, not become filename defaults.
            matches.append((score, candidate))
    match = unique_metadata_match(matches, f"metadata for {video_path.name}")
    if match is not None:
        read_metadata_file(match)
    return match


def prepare_update_snippet(video, options):
    """Overlay intentionally supplied fields on the last fetched mutable snippet."""
    if getattr(video, 'metadata_error', None):
        raise ValueError(video.metadata_error)
    fields = ('title', 'description', 'tags', 'categoryId', 'defaultLanguage', 'defaultAudioLanguage')
    snippet = {key: deepcopy(value) for key, value in video.video_snippet.items() if key in fields}
    data = {}
    if video.main_json_dict is not None:
        data = validate_metadata_object(video.main_json_dict)
    elif video.description_file_path:
        path = Path(video.description_file_path)
        data = {'description': path.read_text(encoding='utf-8')} if path.suffix.lower() == '.txt' else read_metadata_file(path)
    if 'title' in data:
        snippet['title'] = data['title']
    if 'description' in data:
        snippet['description'] = assemble_description(data['description'], data.get('hashtags', []))
    elif 'hashtags' in data:
        raise ValueError("Supply description together with hashtags so existing copy can be preserved.")
    if 'tags' in data:
        snippet['tags'] = prepare_tags(data['tags'], legacy_cleanup=options.get('legacy_tag_cleanup', False))
    description_override = options.get('description_override', '')
    if description_override.strip():
        snippet['description'] = description_override
    tags_override = options.get('tags_override', '')
    if tags_override.strip():
        tags = [value.strip() for value in tags_override.split(',') if value.strip()]
        if not tags:
            raise ValueError("Tags override must contain at least one tag; an empty field means no override.")
        snippet['tags'] = prepare_tags(tags, legacy_cleanup=options.get('legacy_tag_cleanup', False))
    if options.get('category_id'):
        snippet['categoryId'] = options['category_id']
    for required in ('title', 'categoryId'):
        if not snippet.get(required):
            raise ValueError(f"Cannot preserve {required}: required remote value is unavailable; reload the video or supply it explicitly.")
    validate_title(snippet['title'])
    if not isinstance(snippet['categoryId'], str):
        raise ValueError("Category ID must be a string.")
    if 'description' in snippet:
        sanitize_description(snippet['description'])
    if 'tags' in snippet:
        validate_tag_budget(snippet['tags'])
    return snippet


# File Management Functions
def generate_batch_id():
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    random_str = ''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=6))
    return f"batch_{timestamp}_{random_str}"

def safe_move_file(source_path, destination_path):
    source = Path(source_path)
    destination = Path(destination_path)
    if not source.exists(): return False
    counter = 1
    original_dest = destination
    while destination.exists():
        stem = original_dest.stem
        suffix = original_dest.suffix
        destination = original_dest.parent / f"{stem}_{counter}{suffix}"
        counter += 1
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(destination))
        logger.info(f"Moved: {source.name} -> {destination.name}")
        return True
    except Exception as e:
        logger.error(f"Failed to move {source.name}: {e}")
        return False

def move_uploaded_files(video_entry, batch_id, upload_success=True):
    moved_files = {}
    if upload_success:
        base_folder = UPLOADED_FOLDER
        batch_folder = f"{datetime.now().strftime('%Y-%m-%d_%H%M%S')}_{batch_id}"
        target_dir = Path(base_folder) / batch_folder
    else:
        target_dir = Path(FAILED_UPDATES_FOLDER) / batch_id
    
    (target_dir / UPLOADED_VIDEOS_SUBFOLDER).mkdir(parents=True, exist_ok=True)
    (target_dir / UPLOADED_DESCRIPTIONS_SUBFOLDER).mkdir(parents=True, exist_ok=True)
    (target_dir / UPLOADED_SUBTITLES_SUBFOLDER).mkdir(parents=True, exist_ok=True)
    (target_dir / UPLOADED_THUMBNAILS_SUBFOLDER).mkdir(parents=True, exist_ok=True)
    
    video_src = Path(video_entry.filepath)
    video_dst = target_dir / UPLOADED_VIDEOS_SUBFOLDER / video_src.name
    if safe_move_file(video_src, video_dst):
        moved_files['video'] = (str(video_src), str(video_dst))
    
    if hasattr(video_entry, 'description_file_path') and video_entry.description_file_path:
        desc_src = Path(video_entry.description_file_path)
        desc_dst = target_dir / UPLOADED_DESCRIPTIONS_SUBFOLDER / desc_src.name
        if safe_move_file(desc_src, desc_dst): moved_files['description'] = (str(desc_src), str(desc_dst))
    
    if hasattr(video_entry, 'subtitle_path') and video_entry.subtitle_path:
        sub_src = Path(video_entry.subtitle_path)
        sub_dst = target_dir / UPLOADED_SUBTITLES_SUBFOLDER / sub_src.name
        if safe_move_file(sub_src, sub_dst): moved_files['subtitle'] = (str(sub_src), str(sub_dst))

    if hasattr(video_entry, 'thumbnail_path') and video_entry.thumbnail_path:
        thumb_src = Path(video_entry.thumbnail_path)
        thumb_dst = target_dir / UPLOADED_THUMBNAILS_SUBFOLDER / thumb_src.name
        if safe_move_file(thumb_src, thumb_dst): moved_files['thumbnail'] = (str(thumb_src), str(thumb_dst))
    
    return moved_files


def _path_dedup_key(path: Path | str) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def resolve_move_destination(raw_input: str, base_dir: Path | str) -> Path:
    """Resolve user destination input as either a subfolder of base_dir or an absolute directory."""
    text = (raw_input or "").strip()
    if not text:
        raise ValueError("Destination folder cannot be empty.")
    candidate = Path(text)
    return candidate if candidate.is_absolute() else Path(base_dir) / candidate


def _belongs_to_other_video(
    cand: Path,
    base_stems: list[str],
    base_stem_set: set[str],
    other_video_stems: list[str],
    other_video_stem_set: set[str],
) -> bool:
    cand_stem_cf = cand.stem.casefold()
    cand_stripped_cf = strip_sidecar_suffix(cand.stem).casefold()
    if cand_stripped_cf in base_stem_set:
        return False
    if cand_stripped_cf in other_video_stem_set:
        return True
    best_own_len = max(
        (len(s) for s in base_stems if cand_stem_cf.startswith(tuple(s.casefold() + sep for sep in ("-", "_", ".", " ")))),
        default=0,
    )
    return any(
        len(other_stem) > best_own_len
        and cand_stem_cf.startswith(tuple(other_stem.casefold() + sep for sep in ("-", "_", ".", " ")))
        for other_stem in other_video_stems
    )


def collect_associated_files(video_entry, *, all_video_paths=None) -> list[Path]:
    """Collect a VideoEntry's video file together with all matching per-video sidecar files."""
    video_path = Path(video_entry.filepath)
    result: list[Path] = []
    seen: set[str] = set()

    def add_if_file(path_like) -> None:
        if not path_like:
            return
        candidate = Path(path_like)
        if not candidate.is_file():
            return
        key = _path_dedup_key(candidate)
        if key not in seen:
            seen.add(key)
            result.append(candidate)

    add_if_file(video_path)

    desc_path = getattr(video_entry, "description_file_path", None)
    if desc_path and Path(desc_path).name.casefold() not in PROTECTED_SHARED_FILENAMES:
        add_if_file(desc_path)

    parent = video_path.parent
    raw_stems = [video_path.stem]
    if desc_path:
        raw_stems.append(Path(desc_path).stem)

    other_raw_stems: list[str] = []
    if parent.is_dir():
        video_key = _path_dedup_key(video_path)
        parent_key = _path_dedup_key(parent)
        for f in parent.iterdir():
            if f.is_file() and f.suffix.lower() in VIDEO_EXTENSIONS and _path_dedup_key(f) != video_key:
                other_raw_stems.append(f.stem)
        for vp in all_video_paths or []:
            vp_path = Path(vp)
            if _path_dedup_key(vp_path.parent) == parent_key and _path_dedup_key(vp_path) != video_key:
                other_raw_stems.append(vp_path.stem)

    stem_no_hash = strip_trailing_hash8(video_path.stem)
    other_hashless_cf = {strip_trailing_hash8(s).casefold() for s in other_raw_stems if s}
    if stem_no_hash and stem_no_hash != video_path.stem and stem_no_hash.casefold() not in other_hashless_cf:
        raw_stems.append(stem_no_hash)

    base_stems = _expand_lookup_stems(raw_stems)
    base_stem_set = {s.casefold() for s in base_stems}

    other_video_stems = [s for s in _expand_lookup_stems(other_raw_stems) if s.casefold() not in base_stem_set]
    other_video_stem_set = {s.casefold() for s in other_video_stems}

    for tracked in (
        getattr(video_entry, "subtitle_path", None),
        getattr(video_entry, "thumbnail_path", None),
        *(getattr(video_entry, "thumbnail_choices", None) or []),
    ):
        if not tracked:
            continue
        tracked_path = Path(tracked)
        if _belongs_to_other_video(tracked_path, base_stems, base_stem_set, other_video_stems, other_video_stem_set):
            continue
        add_if_file(tracked_path)

    if parent.is_dir():
        extra_sidecars: list[Path] = []
        for cand in sorted(parent.iterdir(), key=lambda f: f.name.casefold()):
            if not cand.is_file():
                continue
            key = _path_dedup_key(cand)
            if key in seen:
                continue
            if cand.name.casefold() in PROTECTED_SHARED_FILENAMES:
                continue
            ext = cand.suffix.lower()
            if ext in VIDEO_EXTENSIONS or ext not in ASSOCIATED_SIDECAR_EXTENSIONS:
                continue

            cand_hash = extract_trailing_hash8(cand.stem)
            vid_hash = extract_trailing_hash8(video_path.stem)
            if cand_hash and vid_hash and cand_hash != vid_hash:
                continue

            cand_stem_cf = cand.stem.casefold()
            cand_stripped_cf = strip_sidecar_suffix(cand.stem).casefold()
            if cand_stripped_cf in base_stem_set:
                extra_sidecars.append(cand)
                continue

            matched = False
            for stem in base_stems:
                stem_cf = stem.casefold()
                prefixes = tuple(stem_cf + sep for sep in ("-", "_", ".", " "))
                if not cand_stem_cf.startswith(prefixes):
                    continue
                stem_hash = extract_trailing_hash8(stem)
                if cand_hash and stem_hash and cand_hash != stem_hash:
                    continue
                if _belongs_to_other_video(cand, base_stems, base_stem_set, other_video_stems, other_video_stem_set):
                    continue
                matched = True
                break
            if matched:
                extra_sidecars.append(cand)

        for extra in extra_sidecars:
            add_if_file(extra)

    return result


def move_entries_to_folder(entries, destination_dir: Path | str, *, all_video_paths=None) -> dict:
    """Move selected VideoEntry videos and all associated files flat into destination_dir."""
    entry_list = list(entries or [])
    dest_dir = Path(destination_dir)
    dest_resolved = dest_dir.resolve(strict=False)
    for entry in entry_list:
        if Path(entry.filepath).parent.resolve(strict=False) == dest_resolved:
            raise ValueError("Destination folder must be different from the source folder.")

    dest_dir.mkdir(parents=True, exist_ok=True)
    already_moved: set[str] = set()
    moved_entries = []
    failed_entries = []
    moved_files = 0
    failed_files: list[Path] = []

    for entry in entry_list:
        video_path = Path(entry.filepath)
        video_key = _path_dedup_key(video_path)
        files = collect_associated_files(entry, all_video_paths=all_video_paths)
        video_ok = False
        for src in files:
            key = _path_dedup_key(src)
            if key in already_moved:
                if key == video_key:
                    video_ok = True
                continue
            if safe_move_file(src, dest_dir / src.name):
                already_moved.add(key)
                moved_files += 1
                if key == video_key:
                    video_ok = True
            else:
                failed_files.append(src)
        if video_ok:
            moved_entries.append(entry)
        else:
            failed_entries.append(entry)

    return {
        "destination": dest_dir,
        "moved_entries": moved_entries,
        "failed_entries": failed_entries,
        "moved_files": moved_files,
        "failed_files": failed_files,
    }


def _expand_lookup_stems(stems) -> list[str]:
    expanded = []
    seen = set()
    for raw in stems or []:
        if not raw:
            continue
        for candidate in (strip_sidecar_suffix(str(raw)), str(raw)):
            key = candidate.casefold()
            if candidate and key not in seen:
                seen.add(key)
                expanded.append(candidate)
    return expanded


def _thumbnail_suffix_priority(path: Path) -> tuple[int, int]:
    match = THUMBNAIL_SUFFIX_RE.search(path.stem)
    if not match:
        return (3, 0)
    suffix = match.group(0).casefold()
    processed_count = len(re.findall(r'[\-_]processed', suffix))
    if processed_count > 0:
        return (0, -processed_count)
    if 'thumbnail' in suffix:
        return (1, 0)
    return (2, 0)


def thumbnail_candidates(parent_dir, stems, *, allow_suffix=False):
    parent_dir = Path(parent_dir)
    if not parent_dir.is_dir():
        return []
    expanded_stems = _expand_lookup_stems(stems)
    if not expanded_stems:
        return []
    extensions = (".jpg", ".jpeg", ".png", ".webp")
    images = sorted(
        (f for f in parent_dir.iterdir() if f.suffix.lower() in extensions
         and f.is_file() and f.stat().st_size),
        key=lambda f: (extensions.index(f.suffix.lower()), f.name.casefold()),
    )
    for stem in expanded_stems:
        matches = [f for f in images if f.stem.casefold() == stem.casefold()]
        if matches:
            return matches
    for stem in expanded_stems:
        matches = [
            f for f in images
            if THUMBNAIL_SUFFIX_RE.search(f.stem)
            and strip_thumbnail_suffix(f.stem).casefold() == stem.casefold()
        ]
        if matches:
            return sorted(
                matches,
                key=lambda f: (_thumbnail_suffix_priority(f), extensions.index(f.suffix.lower()), f.name.casefold()),
            )
    if allow_suffix:
        results = []
        seen_paths = set()
        for stem in expanded_stems:
            stem_hash = extract_trailing_hash8(stem)
            prefixes = tuple(stem.casefold() + separator for separator in "-_ ")
            for f in images:
                if f in seen_paths or THUMBNAIL_SUFFIX_RE.search(f.stem):
                    continue
                if f.stem.casefold().startswith(prefixes):
                    cand_hash = extract_trailing_hash8(f.stem)
                    if cand_hash and cand_hash != stem_hash:
                        continue
                    seen_paths.add(f)
                    results.append(f)
        return results
    return []


def find_matching_thumbnail_for_stem(parent_dir: Path, stems: list[str], *, exclude: set[Path] | None = None) -> Path | None:
    excluded = exclude or set()
    for candidate in thumbnail_candidates(parent_dir, stems, allow_suffix=True):
        if candidate not in excluded:
            return candidate
    return None


def find_matching_subtitle_for_stem(parent_dir: Path, stems: list[str], *, exclude: set[Path] | None = None) -> Path | None:
    parent_dir = Path(parent_dir)
    if not parent_dir.is_dir():
        return None
    expanded_stems = _expand_lookup_stems(stems)
    if not expanded_stems:
        return None
    excluded = exclude or set()
    sub_exts = tuple(p.replace("*", "").lower() for p in SUBTITLE_PATTERNS)
    subs = sorted(
        (f for f in parent_dir.iterdir()
         if f.is_file() and f.suffix.lower() in sub_exts and f.stat().st_size > 0 and f not in excluded),
        key=lambda f: (sub_exts.index(f.suffix.lower()), f.name.casefold()),
    )
    for stem in expanded_stems:
        for f in subs:
            if f.stem.casefold() == stem.casefold():
                return f
    for stem in expanded_stems:
        stem_hash = extract_trailing_hash8(stem)
        prefixes = tuple(stem.casefold() + separator for separator in "-_. ")
        for f in subs:
            if f.stem.casefold().startswith(prefixes):
                cand_hash = extract_trailing_hash8(f.stem)
                if cand_hash and cand_hash != stem_hash:
                    continue
                return f
    return None


def _validate_local_thumbnail_file(thumb_path: str | Path) -> Path:
    p = Path(thumb_path)
    if not p.is_file() or p.stat().st_size == 0:
        raise ValueError(f"Thumbnail '{p}' is missing or empty.")
    file_size = p.stat().st_size
    if file_size > YOUTUBE_THUMBNAIL_MAX_BYTES:
        raise ValueError(f"Thumbnail '{p.name}' exceeds 2 MB limit ({file_size} bytes).")
    return p


def upload_video_thumbnail(service, video_id: str, thumb_path: str | Path, *, is_dry_run: bool = False) -> bool:
    """Validate size and upload a custom thumbnail image to YouTube via thumbnails.set."""
    p = Path(thumb_path)
    if not p.is_file() or p.stat().st_size == 0:
        logger.warning(f"Skipping thumbnail upload for {video_id}: '{p}' missing or empty.")
        return False
    file_size = p.stat().st_size
    if file_size > YOUTUBE_THUMBNAIL_MAX_BYTES:
        logger.error(f"Thumbnail '{p.name}' exceeds 2 MB limit ({file_size} bytes); skipping thumbnail upload.")
        return False
    if is_dry_run:
        logger.info(f"DRY RUN Thumbnail: video_id={video_id} <- '{p.name}'")
        return True
    media = MediaFileUpload(str(p), resumable=False)
    try:
        service.thumbnails().set(
            videoId=video_id,
            media_body=media,
        ).execute()
    finally:
        stream = media.stream() if hasattr(media, 'stream') else None
        if stream is not None and hasattr(stream, 'close'):
            stream.close()
    logger.info(f"Uploaded thumbnail '{p.name}' for video {video_id}.")
    return True

def save_upload_log(batch_id, upload_data):
    log_file = Path(UPLOADED_FOLDER) / UPLOADED_LOGS_SUBFOLDER / f"{batch_id}.json"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    log_data = {'batch_id': batch_id, 'upload_time': datetime.now().isoformat(), 'total_videos': len(upload_data), 'uploads': upload_data}
    try:
        with open(log_file, 'w', encoding='utf-8') as f: json.dump(log_data, f, indent=2)
    except Exception as e: logger.error(f"Failed to save upload log: {e}")

class VideoData:
    def __init__(self, video_id, video_title, video_snippet, video_status, video_file_details=None, video_content_details=None, video_statistics=None):
        self.video_id = video_id
        self.original_title = video_title 
        self.video_snippet = video_snippet or {}
        self.video_status = video_status or {}
        self.video_content_details = video_content_details or {}
        self.video_statistics = video_statistics or {}
        self.view_count = self.video_statistics.get('viewCount', '0')
        self.like_count = self.video_statistics.get('likeCount', '0')
        self.comment_count = self.video_statistics.get('commentCount', '0')
        self.upload_date = self.video_snippet.get('publishedAt', '')
        self.description_file_path, self.description_filename = None, "N/A"
        self.subtitle_file_path, self.subtitle_filename = None, "N/A"
        self.thumbnail_file_path, self.thumbnail_filename = None, "N/A"
        self.width, self.height = 0, 0
        self.original_upload_filename = None
        self.main_json_dict = None
        self.metadata_error = None
        if video_file_details:
            self.original_upload_filename = video_file_details.get('fileName')
            if 'videoStreams' in video_file_details and video_file_details['videoStreams']:
                stream = video_file_details['videoStreams'][0]
                self.width, self.height = stream.get('widthPixels', 0), stream.get('heightPixels', 0)
        self.current_title = self.video_snippet.get('title', self.original_title)
        self.current_description = self.video_snippet.get('description', '')
        self.current_tags = self.video_snippet.get('tags', [])
        self.current_category_id = self.video_snippet.get('categoryId', '24')
        self.current_video_language = self.video_snippet.get('defaultAudioLanguage', 'en')
        self.current_default_language = self.video_snippet.get('defaultLanguage', 'en')
        self.current_recording_date = (self.video_snippet.get('recordingDetails') or {}).get('recordingDate', '')
        self.current_made_for_kids = self.video_status.get('selfDeclaredMadeForKids')
        self.current_embeddable = self.video_status.get('embeddable', True)
        self.current_public_stats_viewable = self.video_status.get('publicStatsViewable', False)
        self.duration_seconds = self._parse_iso8601_duration_seconds(self.video_content_details.get('duration'))

    @staticmethod
    def _parse_iso8601_duration_seconds(duration_str):
        if not duration_str:
            return None
        # Supports common YouTube API formats like PT59S, PT1M2S, PT2H5M.
        match = re.fullmatch(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', duration_str)
        if not match:
            return None
        hours = int(match.group(1) or 0)
        minutes = int(match.group(2) or 0)
        seconds = int(match.group(3) or 0)
        return hours * 3600 + minutes * 60 + seconds

    def is_likely_short(self):
        is_vertical = self.height > self.width if self.width and self.height else False
        if self.duration_seconds is None:
            return is_vertical
        # Shorts eligibility now supports up to 3 minutes.
        return self.duration_seconds <= 180 and is_vertical

class VideoEntry:
    def __init__(self, filepath, main_json_data=None):
        p = Path(filepath); self.filepath = str(p); self.title = sanitize_for_youtube(p.stem, YOUTUBE_TITLE_MAX_LENGTH); self.description, self.description_source = "", "None"; self.subtitle_path, self.subtitle_source = None, "None"; self.thumbnail_path, self.thumbnail_source = None, "None"; self.tags = []; self.description_file_path = None
        self.thumbnail_choices = []
        self.thumbnail_source = "No thumbnail found"
        self.scheduled_at = None
        self.uploaded_video_id = None
        self.uploaded_attachments = set()
        self.upload_result = ""
        self.metadata_error = None
        try:
            data = match_main_json(main_json_data, filename=p.name)
            if data is not None:
                self.description_source = "main.json"
            else:
                metadata_file = find_upload_metadata(p)
                if metadata_file:
                    self.description_source = metadata_file.name
                    self.description_file_path = str(metadata_file)
                    if metadata_file.stat().st_size:
                        data = read_metadata_file(metadata_file)
            if data is not None:
                self.title = data.get('title', self.title)
                self.description = assemble_description(data.get('description', ''), data.get('hashtags', []))
                self.tags = list(data.get('tags', []))
                logger.info("Loaded metadata from %s for '%s'.", self.description_source, p.name)
        except (ValueError, OSError) as error:
            self.metadata_error = str(error)
            logger.error("Metadata error for '%s': %s", p.name, error)
        try:
            exact_sub = p.with_suffix(".srt")
            found_subs = [exact_sub] if exact_sub.is_file() else sorted(
                f for f in p.parent.iterdir() if f.is_file() and f.suffix.lower() == ".srt"
                and f.stem.casefold().startswith(p.stem.casefold())
            )
            if found_subs:
                sub_file = found_subs[0]
                self.subtitle_path = str(sub_file)
                self.subtitle_source = sub_file.name
                logger.info("Found matching subtitle file '%s' for video '%s'.", sub_file.name, p.name)
        except Exception as e: logger.error(f"Error searching for subtitle file for '{p.name}': {e}")
        try:
            candidate_stems = [p.stem]
            if self.description_file_path:
                candidate_stems.append(Path(self.description_file_path).stem)
            self.thumbnail_choices = thumbnail_candidates(p.parent, candidate_stems, allow_suffix=True)
            if len(self.thumbnail_choices) > 1:
                self.thumbnail_source = "Choose thumbnail before upload"
            elif self.thumbnail_choices:
                thumb_file = self.thumbnail_choices[0]
                logger.info(f"Found matching thumbnail file '{thumb_file.name}' for video '{p.name}'.")
                self.thumbnail_path = str(thumb_file)
                self.thumbnail_source = thumb_file.name
        except Exception as e:
            logger.error(f"Error searching for thumbnail file for '{p.name}': {e}")
        self.categoryId = '24'; self.videoLanguage = 'en'; self.defaultLanguage = 'en'; self.recordingDate = None; self.notifySubscribers = False; self.madeForKids = False; self.embeddable = True; self.publicStatsViewable = False; self.playlistId = ''; self.publishAt = None


def _is_quota_error(exc) -> bool:
    return isinstance(exc, HttpError) and ('quota' in str(exc).lower() or 'quota' in getattr(exc, 'reason', '').lower())


def estimate_batch_quota(
    mode: str,
    items,
    *,
    scope_label: str = "",
    dry_run: bool = False,
    update_metadata: bool = False,
    update_schedule: bool = False,
    remove_schedule: bool = False,
    update_visibility: bool = False,
    upload_thumbnails: bool = False,
    skip_subtitles: bool = True,
    pool_thumbnails: bool = False,
) -> dict:
    """Estimate YouTube Data API v3 quota usage before running an upload or update batch."""
    item_list = list(items or [])
    count = len(item_list)
    scope = scope_label or f"{count} selected"

    if mode == "upload":
        video_uploads = sum(1 for e in item_list if not getattr(e, "uploaded_video_id", None))
        video_updates = (
            sum(1 for e in item_list if getattr(e, "uploaded_video_id", None) and not getattr(e, "scheduled_at", None))
            if update_schedule
            else 0
        )
        caption_uploads = (
            0
            if skip_subtitles
            else sum(
                1 for e in item_list
                if getattr(e, "subtitle_path", None) and "Subtitles" not in getattr(e, "uploaded_attachments", set())
            )
        )
        thumbnail_uploads = (
            0
            if not upload_thumbnails
            else sum(
                1 for e in item_list
                if (getattr(e, "thumbnail_path", None) or getattr(e, "thumbnail_choices", None))
                and "Thumbnail" not in getattr(e, "uploaded_attachments", set())
            )
        )
        poll_batches = math.ceil(thumbnail_uploads / 50) if (thumbnail_uploads and pool_thumbnails) else thumbnail_uploads
        poll_units = poll_batches * TYPICAL_THUMB_POLL_CALLS * QUOTA_COST_VIDEO_LIST
        upload_calls = video_uploads
    else:
        needs_video_update = bool(update_metadata or update_schedule or remove_schedule or update_visibility)
        video_updates = count if needs_video_update else 0
        thumbnail_uploads = sum(1 for vd in item_list if getattr(vd, "thumbnail_file_path", None)) if upload_thumbnails else 0
        caption_uploads = 0
        poll_units = 0
        upload_calls = 0

    write_shared_units = (
        video_updates * QUOTA_COST_VIDEO_UPDATE
        + caption_uploads * QUOTA_COST_CAPTION_INSERT
        + thumbnail_uploads * QUOTA_COST_THUMBNAIL_SET
    )
    shared_units = write_shared_units + poll_units
    total_units = shared_units + upload_calls
    exceeds_shared = shared_units > QUOTA_DAILY_SHARED_LIMIT
    exceeds_uploads = upload_calls > QUOTA_DAILY_UPLOAD_LIMIT

    if exceeds_shared or exceeds_uploads:
        severity = "danger"
    elif shared_units >= int(QUOTA_DAILY_SHARED_LIMIT * 0.8) or upload_calls >= int(QUOTA_DAILY_UPLOAD_LIMIT * 0.8):
        severity = "warning"
    else:
        severity = "normal"

    parts = []
    if video_updates:
        parts.append(f"{video_updates} update×{QUOTA_COST_VIDEO_UPDATE}={video_updates * QUOTA_COST_VIDEO_UPDATE:,}")
    if caption_uploads:
        parts.append(f"{caption_uploads} sub×{QUOTA_COST_CAPTION_INSERT}={caption_uploads * QUOTA_COST_CAPTION_INSERT:,}")
    if thumbnail_uploads:
        parts.append(f"{thumbnail_uploads} thumb×{QUOTA_COST_THUMBNAIL_SET}={thumbnail_uploads * QUOTA_COST_THUMBNAIL_SET:,}")
    if poll_units:
        parts.append(f"~{poll_units:,} poll")

    tilde = "~" if poll_units else ""
    if count == 0:
        label_text = f"Est. Quota: Total 0 units [0 / {QUOTA_DAILY_SHARED_LIMIT:,} shared units] (load or select videos)"
    else:
        breakdown = f" ({', '.join(parts)})" if parts else ""
        shared_part = f"{tilde}{shared_units:,} / {QUOTA_DAILY_SHARED_LIMIT:,} shared units{breakdown}"
        bucket_detail = (
            f"{upload_calls} / {QUOTA_DAILY_UPLOAD_LIMIT} upload units + {shared_part}"
            if mode == "upload"
            else shared_part
        )
        dry_tag = " [Dry Run: 0 spent]" if dry_run else ""
        warn_tag = " — OVER DAILY LIMIT" if (exceeds_shared or exceeds_uploads) else ""
        label_text = f"Est. Quota ({scope}): Total {tilde}{total_units:,} units [{bucket_detail}]{warn_tag}{dry_tag}"

    warning_lines = [
        f"Estimated API usage for {scope} exceeds the default daily YouTube Data API quota:",
        "",
        f"• Total estimated: {tilde}{total_units:,} units",
        f"• Shared daily pool: {shared_units:,} / {QUOTA_DAILY_SHARED_LIMIT:,} units",
    ]
    if parts:
        warning_lines.append(f"  Breakdown: {', '.join(parts)}")
    if mode == "upload":
        warning_lines.append(f"• Daily upload bucket: {upload_calls} / {QUOTA_DAILY_UPLOAD_LIMIT} upload units (1 per videos.insert)")
    warning_lines.extend(["", "Continue anyway?"])

    return {
        "mode": mode,
        "scope": scope,
        "count": count,
        "dry_run": dry_run,
        "video_updates": video_updates,
        "caption_uploads": caption_uploads,
        "thumbnail_uploads": thumbnail_uploads,
        "poll_units": poll_units,
        "write_shared_units": write_shared_units,
        "shared_units": shared_units,
        "total_units": total_units,
        "upload_calls": upload_calls,
        "exceeds_shared": exceeds_shared,
        "exceeds_uploads": exceeds_uploads,
        "severity": severity,
        "label_text": label_text,
        "warning_text": "\n".join(warning_lines),
    }


@dataclass(frozen=True)
class UploadJobOptions:
    """Selection and execution options captured on the GUI thread."""

    video_entries: tuple[VideoEntry, ...]
    skip_subtitles: bool
    dry_run: bool = False
    upload_thumbnails: bool = False
    notify_subscribers: bool = False
    max_workers: int = 1
    pool_thumbnails: bool = False


def parse_iso_to_utc(raw_iso: str) -> datetime:
    """Parse an ISO-8601/RFC-3339 timestamp string into an aware UTC datetime."""
    text = (raw_iso or "").strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def local_input_to_utc(local_str: str, fmt: str = "%Y-%m-%d %H:%M") -> datetime:
    """Parse a local wall-clock timestamp string and convert it to aware UTC."""
    naive = datetime.strptime((local_str or "").strip(), fmt)
    return naive.astimezone(timezone.utc)


def step_local_schedule_to_utc(
    start_local_str: str,
    count: int,
    delta: timedelta,
    fmt: str = "%Y-%m-%d %H:%M",
) -> list[datetime]:
    """Step a schedule in local wall-clock time and convert each slot to aware UTC."""
    base_naive = datetime.strptime((start_local_str or "").strip(), fmt)
    return [(base_naive + i * delta).astimezone(timezone.utc) for i in range(count)]


def format_local_datetime(dt_or_iso, *, include_offset: bool = False) -> str:
    """Format a datetime or ISO-8601 timestamp string in the user's local timezone."""
    if isinstance(dt_or_iso, str):
        local_dt = parse_iso_to_utc(dt_or_iso).astimezone()
    else:
        local_dt = dt_or_iso.astimezone()
    return local_dt.strftime("%Y-%m-%d %H:%M %z" if include_offset else "%Y-%m-%d %H:%M")


def format_utc_rfc3339(dt: datetime, *, milliseconds: bool = False) -> str:
    """Format a datetime as a YouTube API UTC RFC-3339 string ending in 'Z'."""
    utc_dt = dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    timespec = "milliseconds" if milliseconds else "seconds"
    return utc_dt.isoformat(timespec=timespec).replace("+00:00", "Z")


def calculate_default_start_time():
    now = datetime.now(); minimum_time = now + timedelta(hours=1); midnight_today = datetime.combine(now.date(), time()); minutes_from_midnight_to_minimum = (minimum_time - midnight_today).total_seconds() / 60; interval_minutes = 144; num_intervals = math.ceil(minutes_from_midnight_to_minimum / interval_minutes); scheduled_time = midnight_today + timedelta(minutes=num_intervals * interval_minutes)
    return scheduled_time.strftime('%Y-%m-%d %H:%M')

class MainApp:
    def __init__(self):
        self.service = None; self.videos_to_process = []; self.dynamic_category_map = {}; self.app_mode = "update"; self.main_json_data = None
        self.root = tk.Tk(); setup_revocation_on_exit(); self.root.title('Ultimate YouTube Batch Uploader & Manager 1.7')
        self.build_gui(); self.root.protocol("WM_DELETE_WINDOW", self.on_exit); self._update_gui_for_mode(); self.root.mainloop()
    
    def build_gui(self):
        frm = ttk.Frame(self.root, padding=10); frm.pack(fill=tk.BOTH, expand=True)
        top_frame = ttk.Frame(frm); top_frame.pack(fill=tk.X, pady=5)
        self.select_cred_button = ttk.Button(top_frame, text='1. Select client_secrets.json & Authenticate', command=self.select_credentials_and_auth)
        self.select_cred_button.pack(side=tk.TOP, fill=tk.X, expand=True, padx=(0, 5), pady=(0, 2))
        self.load_main_json_button = ttk.Button(top_frame, text='Load Main JSON Data (Optional)', command=self.gui_load_main_json)
        self.load_main_json_button.pack(side=tk.TOP, fill=tk.X, expand=True, padx=(0, 5))

        load_frame = ttk.Frame(frm); load_frame.pack(fill=tk.X, pady=5)
        self.load_existing_button = ttk.Button(load_frame, text='2. Load Existing Videos', command=self.gui_load_existing_videos, state=tk.DISABLED)
        self.load_existing_button.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        
        ttk.Label(load_frame, text='From Playlist ID:').pack(side=tk.LEFT, padx=(10, 2))
        self.playlist_id_entry_var = tk.StringVar()
        playlist_id_entry = ttk.Entry(load_frame, textvariable=self.playlist_id_entry_var, width=25)
        playlist_id_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        ttk.Label(load_frame, text='Mode:').pack(side=tk.LEFT, padx=(10, 2))
        self.playlist_load_mode_var = tk.StringVar(value='Playlist Only')
        playlist_load_mode_cb = ttk.Combobox(load_frame, textvariable=self.playlist_load_mode_var, values=['Playlist Only', 'Uploads + Playlist'], state="readonly", width=16)
        playlist_load_mode_cb.pack(side=tk.LEFT, padx=(0, 5))
        
        self.load_for_upload_button = ttk.Button(load_frame, text='OR: Load Files for Upload', command=self.gui_load_files_for_upload, state=tk.NORMAL)
        self.load_for_upload_button.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        ttk.Label(load_frame, text='Max to Load:').pack(side=tk.LEFT, padx=(10, 2))
        self.max_videos_var = tk.StringVar(value='100')
        ttk.Spinbox(load_frame, from_=0, to=10000, width=5, textvariable=self.max_videos_var).pack(side=tk.LEFT, padx=(0, 5))

        list_lf = ttk.LabelFrame(frm, text="Video List", padding=5); list_lf.pack(fill=tk.BOTH, expand=True, pady=5)
        tree_frame = ttk.Frame(list_lf); tree_frame.pack(fill=tk.BOTH, expand=True)
        self.tree = ttk.Treeview(tree_frame, columns=('id_or_path', 'title', 'views', 'likes', 'comments', 'desc_file', 'sub_file', 'thumb_file', 'status', 'publish_at', 'upload_date'), show='headings', selectmode="extended")
        for col in self.tree['columns']: self.tree.heading(col, command=lambda c=col: self._sort_column(c, False))
        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview); self.tree.configure(yscrollcommand=vsb.set); self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True); vsb.pack(side=tk.RIGHT, fill=tk.Y); self.tree.bind('<<TreeviewSelect>>', self.on_video_select_display_info)

        list_controls = ttk.Frame(list_lf); list_controls.pack(fill=tk.X, pady=(5, 0))
        ttk.Label(list_controls, text="Search:").pack(side=tk.LEFT, padx=(0, 2))
        self.search_var = tk.StringVar(); self.search_var.trace_add("write", lambda *args: self.apply_filters())
        self.search_entry = ttk.Entry(list_controls, textvariable=self.search_var, width=20); self.search_entry.pack(side=tk.LEFT, padx=(0, 10))
        self.filter_menubutton = ttk.Menubutton(list_controls, text="Filter by...", state=tk.DISABLED); self.filter_menubutton.pack(side=tk.LEFT, padx=(0, 10)); self.filter_menu = tk.Menu(self.filter_menubutton, tearoff=0); self.filter_menubutton["menu"] = self.filter_menu; self.filter_vars = {k: tk.BooleanVar() for k in ["public", "not_public", "private", "not_private", "unlisted", "not_unlisted", "has_schedule", "no_schedule", "has_main_json", "no_main_json", "has_desc_file", "no_desc_file", "has_sub_file", "no_sub_file", "has_thumb_file", "no_thumb_file", "is_horizontal", "is_vertical"]}; self.filter_menu.add_checkbutton(label="Public", variable=self.filter_vars["public"], command=self.apply_filters); self.filter_menu.add_checkbutton(label="Not Public", variable=self.filter_vars["not_public"], command=self.apply_filters); self.filter_menu.add_separator(); self.filter_menu.add_checkbutton(label="Private", variable=self.filter_vars["private"], command=self.apply_filters); self.filter_menu.add_checkbutton(label="Not Private", variable=self.filter_vars["not_private"], command=self.apply_filters); self.filter_menu.add_separator(); self.filter_menu.add_checkbutton(label="Unlisted", variable=self.filter_vars["unlisted"], command=self.apply_filters); self.filter_menu.add_checkbutton(label="Not Unlisted", variable=self.filter_vars["not_unlisted"], command=self.apply_filters); self.filter_menu.add_separator(); self.filter_menu.add_checkbutton(label="Has Schedule", variable=self.filter_vars["has_schedule"], command=self.apply_filters); self.filter_menu.add_checkbutton(label="Not Scheduled", variable=self.filter_vars["no_schedule"], command=self.apply_filters); self.filter_menu.add_separator(); self.filter_menu.add_checkbutton(label="Has Main JSON Match", variable=self.filter_vars["has_main_json"], command=self.apply_filters); self.filter_menu.add_checkbutton(label="No Main JSON Match", variable=self.filter_vars["no_main_json"], command=self.apply_filters); self.filter_menu.add_separator(); self.filter_menu.add_checkbutton(label="Has Description File", variable=self.filter_vars["has_desc_file"], command=self.apply_filters); self.filter_menu.add_checkbutton(label="No Description File", variable=self.filter_vars["no_desc_file"], command=self.apply_filters); self.filter_menu.add_separator(); self.filter_menu.add_checkbutton(label="Has Subtitle File", variable=self.filter_vars["has_sub_file"], command=self.apply_filters); self.filter_menu.add_checkbutton(label="No Subtitle File", variable=self.filter_vars["no_sub_file"], command=self.apply_filters); self.filter_menu.add_separator(); self.filter_menu.add_checkbutton(label="Has Thumbnail File", variable=self.filter_vars["has_thumb_file"], command=self.apply_filters); self.filter_menu.add_checkbutton(label="No Thumbnail File", variable=self.filter_vars["no_thumb_file"], command=self.apply_filters); self.filter_menu.add_separator(); self.filter_menu.add_checkbutton(label="Horizontal Video", variable=self.filter_vars["is_horizontal"], command=self.apply_filters); self.filter_menu.add_checkbutton(label="Vertical Video", variable=self.filter_vars["is_vertical"], command=self.apply_filters); self.filter_menu.add_separator(); self.filter_menu.add_command(label="Clear All Filters", command=self.clear_filters)
        ttk.Button(list_controls, text='Select All Visible', command=lambda: self.tree.selection_set(self.tree.get_children())).pack(side=tk.LEFT, padx=2); ttk.Button(list_controls, text='Select Main JSON', command=self.select_main_json_matches).pack(side=tk.LEFT, padx=2); ttk.Button(list_controls, text='Deselect All', command=lambda: self.tree.selection_remove(self.tree.selection())).pack(side=tk.LEFT, padx=2)
        self.move_selected_button = ttk.Button(list_controls, text='Move Selected...', command=self.move_selected_files_dialog, state=tk.DISABLED)
        self.move_selected_button.pack(side=tk.LEFT, padx=2)
        self._last_move_destination = DEFAULT_MOVE_SUBFOLDER
        ttk.Button(list_controls, text='Export Data', command=self.export_data).pack(side=tk.RIGHT, padx=2)

        bottom_frame = ttk.Frame(frm); bottom_frame.pack(fill=tk.X, pady=5)
        sched = ttk.LabelFrame(bottom_frame, text='Scheduling & Visibility', padding=10); sched.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 5))
        meta = ttk.LabelFrame(bottom_frame, text='Metadata', padding=10); meta.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        ttk.Label(sched, text='First Publish (local):').grid(row=0, column=0, sticky='w')
        self.start_ent = ttk.Entry(sched, width=20)
        self.start_ent.insert(0, calculate_default_start_time())
        self.start_ent.grid(row=0, column=1, sticky='ew', padx=5, pady=2)
        ttk.Button(sched, text="Auto-Regular", width=12, command=self.auto_set_start_time_regular).grid(row=0, column=2, sticky='w', padx=2)
        ttk.Button(sched, text="Auto-Shorts", width=12, command=self.auto_set_start_time_shorts).grid(row=0, column=3, sticky='w', padx=2)

        ttk.Label(sched, text='Interval Hours:').grid(row=1, column=0, sticky='w')
        self.interval_hour_var = tk.StringVar(value='2')
        ttk.Spinbox(sched, from_=0, to=1000, width=5, textvariable=self.interval_hour_var).grid(row=1, column=1, sticky='w', padx=5, pady=2)
        ttk.Label(sched, text='Interval Mins:').grid(row=2, column=0, sticky='w')
        self.interval_minute_var = tk.StringVar(value='24')
        ttk.Spinbox(sched, from_=0, to=59, width=5, textvariable=self.interval_minute_var).grid(row=2, column=1, sticky='w', padx=5, pady=2)
        
        ttk.Separator(sched, orient='horizontal').grid(row=3, column=0, columnspan=2, sticky='ew', pady=10)
        def _on_update_toggle():
            if getattr(self, 'update_schedule_var', None) and self.update_schedule_var.get(): self.remove_schedule_var.set(False)
            self._update_ui_states()
        def _on_remove_toggle():
            if getattr(self, 'remove_schedule_var', None) and self.remove_schedule_var.get(): self.update_schedule_var.set(False)
            self._update_ui_states()
        def _on_vis_toggle():
            if getattr(self, 'update_visibility_var', None) and self.update_visibility_var.get() and getattr(self, 'update_schedule_var', None) and self.update_schedule_var.get():
                self.update_schedule_var.set(False)
            self._update_ui_states()
        def _on_vis_radio_select():
            if getattr(self, 'update_schedule_var', None) and self.update_schedule_var.get():
                self.update_schedule_var.set(False)
            self.update_visibility_var.set(True)
            self._update_ui_states()
        self.update_schedule_var = tk.BooleanVar(value=True); ttk.Checkbutton(sched, text="Update Schedule", variable=self.update_schedule_var, command=_on_update_toggle).grid(row=4, column=0, sticky='w')
        self.remove_schedule_var = tk.BooleanVar(value=False); ttk.Checkbutton(sched, text="Remove Schedule", variable=self.remove_schedule_var, command=_on_remove_toggle).grid(row=4, column=1, sticky='w')
        self.update_visibility_var = tk.BooleanVar(value=False); self.vis_cb = ttk.Checkbutton(sched, text="Update Visibility Status", variable=self.update_visibility_var, command=_on_vis_toggle); self.vis_cb.grid(row=5, column=0, columnspan=2, sticky='w')
        self.visibility_choice_var = tk.StringVar(value='private'); self.rad_private = ttk.Radiobutton(sched, text="Private", variable=self.visibility_choice_var, value='private', command=_on_vis_radio_select); self.rad_private.grid(row=6, column=0, columnspan=2, sticky='w', padx=10); self.rad_unlisted = ttk.Radiobutton(sched, text="Unlisted", variable=self.visibility_choice_var, value='unlisted', command=_on_vis_radio_select); self.rad_unlisted.grid(row=7, column=0, columnspan=2, sticky='w', padx=10); self.rad_public = ttk.Radiobutton(sched, text="Public", variable=self.visibility_choice_var, value='public', command=_on_vis_radio_select); self.rad_public.grid(row=8, column=0, columnspan=2, sticky='w', padx=10)
        ttk.Label(sched, text='Schedule Order:').grid(row=9, column=0, sticky='w', pady=(5,0))
        self.schedule_order_var = tk.StringVar(value='Random')
        self.schedule_order_cb = ttk.Combobox(sched, textvariable=self.schedule_order_var, values=['As is', 'File Name (Asc)', 'File Name (Desc)', 'Random'], state="readonly", width=15)
        self.schedule_order_cb.grid(row=9, column=1, sticky='w', padx=5, pady=(5,0), columnspan=3)

        self.update_metadata_var = tk.BooleanVar(value=True)
        self.update_metadata_cb = ttk.Checkbutton(meta, text="Update Metadata (Title / Desc / Tags / Settings) — uncheck for Visibility/Schedule only", variable=self.update_metadata_var, command=self._on_update_metadata_toggle)
        self.update_metadata_cb.grid(row=0, column=0, columnspan=4, sticky='w', pady=(0, 6))

        ttk.Label(meta, text='Description:').grid(row=1, column=0, sticky='nw'); self.desc_txt = tk.Text(meta, height=3, width=40, wrap=tk.WORD); self.desc_txt.grid(row=1, column=1, sticky='ew', columnspan=3)
        ttk.Label(meta, text='Tags (comma-sep):').grid(row=2, column=0, sticky='w', pady=(5,0)); self.tags_ent = ttk.Entry(meta); self.tags_ent.grid(row=2, column=1, sticky='ew', pady=(5,0), columnspan=3)
        ttk.Label(meta, text='Video Category:').grid(row=3, column=0, sticky='w', pady=(5,0)); self.category_var = tk.StringVar(); self.category_cb = ttk.Combobox(meta, textvariable=self.category_var, values=["Don't Change"], state="readonly"); self.category_cb.set("Don't Change"); self.category_cb.grid(row=3, column=1, sticky='ew', pady=(5,0), columnspan=3)
        ttk.Label(meta, text='Metadata Lang:').grid(row=4, column=0, sticky='w', pady=(5,0)); self.metadata_lang_var = tk.StringVar(); self.metadata_lang_cb = ttk.Combobox(meta, textvariable=self.metadata_lang_var, values=list(LANGUAGES_MAP.keys()), state="readonly"); self.metadata_lang_cb.set('English'); self.metadata_lang_cb.grid(row=4, column=1, sticky='ew', pady=(5,0), columnspan=3)
        ttk.Label(meta, text='Audio Language:').grid(row=5, column=0, sticky='w', pady=(5,0)); self.audio_lang_var = tk.StringVar(); self.audio_lang_cb = ttk.Combobox(meta, textvariable=self.audio_lang_var, values=list(LANGUAGES_MAP.keys()), state="readonly"); self.audio_lang_cb.set('English'); self.audio_lang_cb.grid(row=5, column=1, sticky='ew', pady=(5,0), columnspan=3)
        ttk.Label(meta, text='Recording Date (YYYY-MM-DD):').grid(row=6, column=0, sticky='w', pady=(5,0)); self.recording_date_var = tk.StringVar(value=datetime.now().strftime('%Y-%m-%d')); self.recording_date_ent = ttk.Entry(meta, textvariable=self.recording_date_var); self.recording_date_ent.grid(row=6, column=1, sticky='ew', pady=(5,0), columnspan=3)
        ttk.Label(meta, text='Playlist ID:').grid(row=7, column=0, sticky='w', pady=(5,0)); self.playlist_id_var = tk.StringVar(); self.playlist_id_ent = ttk.Entry(meta, textvariable=self.playlist_id_var); self.playlist_id_ent.grid(row=7, column=1, sticky='ew', pady=(5,0), columnspan=3)
        option_frame = ttk.Frame(meta); option_frame.grid(row=8, column=0, columnspan=4, sticky='w', pady=(5,0)); self.allow_embedding_var = tk.BooleanVar(value=True); self.allow_embedding_cb = ttk.Checkbutton(option_frame, text="Allow Embedding", variable=self.allow_embedding_var); self.allow_embedding_cb.pack(side=tk.LEFT, padx=(0,10)); self.notify_subscribers_var = tk.BooleanVar(value=False); self.notify_subscribers_cb = ttk.Checkbutton(option_frame, text="Notify Subscribers (on public)", variable=self.notify_subscribers_var); self.notify_subscribers_cb.pack(side=tk.LEFT, padx=(0,10)); self.public_stats_var = tk.BooleanVar(value=False); self.public_stats_cb = ttk.Checkbutton(option_frame, text="Public Stats Visible", variable=self.public_stats_var); self.public_stats_cb.pack(side=tk.LEFT)
        ttk.Label(meta, text='Made for Kids:').grid(row=9, column=0, sticky='w', pady=(5,0)); self.made_for_kids_var = tk.StringVar(value='no'); mfk_frame = ttk.Frame(meta); mfk_frame.grid(row=9, column=1, sticky='ew', pady=(5,0), columnspan=3); self.mfk_no_rb = ttk.Radiobutton(mfk_frame, text="No", variable=self.made_for_kids_var, value='no'); self.mfk_no_rb.pack(side=tk.LEFT, padx=(0, 10)); self.mfk_yes_rb = ttk.Radiobutton(mfk_frame, text="Yes", variable=self.made_for_kids_var, value='yes'); self.mfk_yes_rb.pack(side=tk.LEFT, padx=(0, 10)); self.mfk_dc_rb = ttk.Radiobutton(mfk_frame, text="Don't Change", variable=self.made_for_kids_var, value='dont_change'); self.mfk_dc_rb.pack(side=tk.LEFT); meta.grid_columnconfigure(1, weight=1)

        action_frame = ttk.LabelFrame(frm, text="Execution", padding=10)
        action_frame.pack(fill=tk.X, pady=5)
        action_row = ttk.Frame(action_frame)
        action_row.pack(fill=tk.X)
        self.dry_run_var = tk.BooleanVar(value=False)
        dry_run_cb = ttk.Checkbutton(action_row, text="Dry Run (Test Mode)", variable=self.dry_run_var)
        dry_run_cb.pack(side=tk.LEFT, padx=(0, 15))
        self.skip_subs_var = tk.BooleanVar(value=True)
        skip_subs_cb = ttk.Checkbutton(action_row, text="Skip Subtitle Uploads", variable=self.skip_subs_var)
        skip_subs_cb.pack(side=tk.LEFT, padx=(0, 15))
        self.update_thumbnails_var = tk.BooleanVar(value=False)
        self.upload_thumbnails_var = tk.BooleanVar(value=False)
        self.upload_thumbs_cb = ttk.Checkbutton(action_row, text="Upload Matched Thumbnails", variable=self.upload_thumbnails_var)
        self.upload_thumbs_cb.pack(side=tk.LEFT, padx=(0, 15))
        self.pool_thumbnails_var = tk.BooleanVar(value=True)
        self.pool_thumbnails_cb = ttk.Checkbutton(action_row, text="Pool Thumbnails at End", variable=self.pool_thumbnails_var)
        self.pool_thumbnails_cb.pack(side=tk.LEFT, padx=(0, 15))
        ttk.Label(action_row, text="Parallel Uploads:").pack(side=tk.LEFT, padx=(0, 4))
        self.parallel_uploads_var = tk.StringVar(value=str(DEFAULT_PARALLEL_UPLOADS))
        self.parallel_uploads_cb = ttk.Combobox(
            action_row,
            textvariable=self.parallel_uploads_var,
            values=[str(i) for i in range(1, MAX_PARALLEL_UPLOADS + 1)],
            width=3,
            state="readonly",
        )
        self.parallel_uploads_cb.pack(side=tk.LEFT, padx=(0, 15))
        self.save_log_var = tk.BooleanVar(value=False)
        save_log_cb = ttk.Checkbutton(action_row, text="Save log on exit", variable=self.save_log_var)
        save_log_cb.pack(side=tk.LEFT)
        self.quota_label = ttk.Label(action_frame, text="Est. Quota: Total 0 units [0 / 10,000 shared units] (load or select videos)", anchor="w")
        self.quota_label.pack(fill=tk.X, pady=(6, 0))

        for var_name in (
            'dry_run_var', 'skip_subs_var', 'upload_thumbnails_var', 'update_thumbnails_var',
            'pool_thumbnails_var', 'update_metadata_var', 'update_schedule_var',
            'remove_schedule_var', 'update_visibility_var',
        ):
            var = getattr(self, var_name, None)
            if var is not None:
                var.trace_add("write", lambda *_: self._on_execution_option_change())
        
        self.upload_progress = ttk.Progressbar(frm, maximum=100)
        self.process_button = ttk.Button(frm, text='PROCESS', command=self.start_processing_thread, state=tk.DISABLED); self.process_button.pack(fill=tk.X, ipady=8, pady=(5, 0)); self.status_bar = ttk.Label(frm, text="Welcome! Authenticate to load existing videos.", relief=tk.SUNKEN, anchor='w'); self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)
    
    def export_data(self):
        if not self.tree.get_children():
            messagebox.showinfo("No Data", "There is no data to export.")
            return
        
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
            title="Export Data"
        )
        if not file_path:
            return
            
        import csv
        try:
            with open(file_path, mode='w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                headers = [self.tree.heading(col)['text'] for col in self.tree['columns']]
                writer.writerow(headers)
                for item_id in self.tree.get_children():
                    row_data = self.tree.item(item_id)['values']
                    writer.writerow(row_data)
            messagebox.showinfo("Export Successful", f"Data successfully exported to:\n{file_path}")
        except Exception as e:
            logger.error(f"Failed to export data: {e}")
            messagebox.showerror("Export Failed", f"An error occurred while exporting data:\n{e}")

    def _execute_move_selected(self, selected_entries, destination_dir: Path | str, *, all_video_paths=None) -> dict:
        result = move_entries_to_folder(selected_entries, destination_dir, all_video_paths=all_video_paths)
        moved_ids = {id(entry) for entry in result["moved_entries"]}
        moved_keys = {_path_dedup_key(entry.filepath) for entry in result["moved_entries"]}
        if moved_ids:
            self.videos_to_process = [
                item for item in self.videos_to_process
                if id(item) not in moved_ids
                and (not isinstance(item, VideoEntry) or _path_dedup_key(item.filepath) not in moved_keys)
            ]
            if hasattr(self, "_upload_plan"):
                settings, slots = self._upload_plan
                self._upload_plan = (settings, {e: s for e, s in slots.items() if id(e) not in moved_ids})

        self.apply_filters()
        self.on_video_select_display_info(None)
        if hasattr(self, "process_button"):
            self.process_button.config(state=tk.NORMAL if self.videos_to_process else tk.DISABLED)

        moved_count = len(result["moved_entries"])
        msg = f"Moved {moved_count} video(s) ({result['moved_files']} file(s) total) to '{result['destination']}'."
        logger.info(msg)
        self.update_status(msg)
        if result["failed_files"]:
            failed_names = "\n".join(p.name for p in result["failed_files"][:15])
            if len(result["failed_files"]) > 15:
                failed_names += f"\n... and {len(result['failed_files']) - 15} more"
            logger.error("Some files failed to move (%d): %s", len(result["failed_files"]), failed_names)
            messagebox.showwarning("Partial Move", f"Some files could not be moved:\n\n{failed_names}")
        return result

    def move_selected_files_dialog(self):
        if self.app_mode != "upload" or getattr(self, "upload_running", False):
            return
        selected_iids = list(self.tree.selection())
        if not selected_iids:
            self.update_status("No videos selected to move.")
            return
        by_id = {ve.filepath: ve for ve in self.videos_to_process if isinstance(ve, VideoEntry)}
        selected_entries = [by_id[iid] for iid in selected_iids if iid in by_id]
        if not selected_entries:
            self.update_status("No local video entries selected to move.")
            return

        all_video_paths = [Path(ve.filepath) for ve in self.videos_to_process if isinstance(ve, VideoEntry)]
        plan = [(entry, collect_associated_files(entry, all_video_paths=all_video_paths)) for entry in selected_entries]
        base_dir = Path(selected_entries[0].filepath).resolve().parent
        unique_file_keys = {_path_dedup_key(f) for _, files in plan for f in files}
        total_files = len(unique_file_keys)
        total_sidecars = max(0, total_files - len(selected_entries))

        dialog = tk.Toplevel(self.root)
        dialog.title("Move Selected Files")
        dialog.transient(self.root)

        outer = ttk.Frame(dialog, padding=10)
        outer.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            outer,
            text=f"Move {len(selected_entries)} selected video(s) and {total_sidecars} associated file(s) ({total_files} total file(s))",
            font=("", 10, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        dest_row = ttk.Frame(outer)
        dest_row.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(dest_row, text="Destination:").pack(side=tk.LEFT, padx=(0, 6))
        dest_var = tk.StringVar(value=getattr(self, "_last_move_destination", DEFAULT_MOVE_SUBFOLDER))
        dest_entry = ttk.Entry(dest_row, textvariable=dest_var, width=48)
        dest_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))

        def browse_dest():
            chosen = filedialog.askdirectory(parent=dialog, initialdir=str(base_dir), title="Select Destination Folder")
            if chosen:
                dest_var.set(chosen)

        ttk.Button(dest_row, text="Browse...", command=browse_dest).pack(side=tk.LEFT)

        resolved_label = ttk.Label(outer, text="", wraplength=680, justify=tk.LEFT)
        resolved_label.pack(anchor="w", pady=(0, 8))

        def refresh_target_preview(*_):
            try:
                resolved = resolve_move_destination(dest_var.get(), base_dir).resolve(strict=False)
                if resolved == base_dir.resolve(strict=False):
                    resolved_label.config(text=f"Target: {resolved} (same as current folder — choose a different folder)", foreground="#c62828")
                elif resolved.exists():
                    resolved_label.config(text=f"Target: {resolved} (existing folder)", foreground="")
                else:
                    resolved_label.config(text=f"Target: {resolved} (will be created)", foreground="")
            except ValueError:
                resolved_label.config(text="Enter a subfolder name or browse to a folder.", foreground="#c62828")

        dest_var.trace_add("write", refresh_target_preview)
        refresh_target_preview()

        tree_frame = ttk.Frame(outer)
        tree_frame.pack(fill=tk.BOTH, expand=True)
        preview = ttk.Treeview(
            tree_frame,
            columns=("video", "associated", "count"),
            show="headings",
            height=min(10, max(4, len(plan))),
        )
        preview.heading("video", text="Video File")
        preview.heading("associated", text="Associated Files")
        preview.heading("count", text="Files")
        preview.column("video", width=260, anchor="w")
        preview.column("associated", width=360, anchor="w")
        preview.column("count", width=55, anchor="center")
        p_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=preview.yview)
        preview.configure(yscrollcommand=p_scroll.set)
        preview.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        p_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        for entry, files in plan:
            vname = Path(entry.filepath).name
            sidecars = [f.name for f in files[1:]]
            preview.insert("", tk.END, values=(vname, ", ".join(sidecars) if sidecars else "(none)", len(files)))

        btn_row = ttk.Frame(outer)
        btn_row.pack(fill=tk.X, pady=(10, 0))

        def confirm_move():
            try:
                dest = resolve_move_destination(dest_var.get(), base_dir)
                if dest.resolve(strict=False) == base_dir.resolve(strict=False):
                    raise ValueError("Destination folder must be different from the current folder.")
            except ValueError as exc:
                messagebox.showerror("Invalid Destination", str(exc), parent=dialog)
                return
            self._last_move_destination = dest_var.get().strip()
            dialog.destroy()
            self._execute_move_selected(selected_entries, dest, all_video_paths=all_video_paths)

        ttk.Button(btn_row, text="Move Files", command=confirm_move).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_row, text="Cancel", command=dialog.destroy).pack(side=tk.RIGHT)
        dest_entry.focus_set()
        dest_entry.select_range(0, tk.END)
        dialog.bind("<Return>", lambda *_: confirm_move())
        dialog.bind("<Escape>", lambda *_: dialog.destroy())
        dialog.grab_set()
        self.root.wait_window(dialog)

    def _read_interval_delta(self):
        try: hours = int(self.interval_hour_var.get()); mins = int(self.interval_minute_var.get())
        except ValueError: hours, mins = 2, 24
        return timedelta(hours=hours, minutes=mins)

    def _get_latest_scheduled_dt(self, filter_type="all"):
        latest_scheduled_dt = None
        if self.app_mode != "update":
            return None

        for vd in self.videos_to_process:
            if not isinstance(vd, VideoData):
                continue

            if filter_type == "regular" and vd.is_likely_short():
                continue
            if filter_type == "shorts" and not vd.is_likely_short():
                continue

            raw_time = vd.video_status.get('publishAt')
            if not raw_time:
                continue
            try:
                dt = parse_iso_to_utc(raw_time)
                if latest_scheduled_dt is None or dt > latest_scheduled_dt:
                    latest_scheduled_dt = dt
            except ValueError:
                pass
        return latest_scheduled_dt

    def _auto_set_start_time(self, filter_type="all", label="selected videos"):
        interval_delta = self._read_interval_delta()
        latest_scheduled_dt = self._get_latest_scheduled_dt(filter_type=filter_type)

        if latest_scheduled_dt:
            new_start_time = latest_scheduled_dt.astimezone() + interval_delta
            self.update_status(f"Found latest schedule for {label}. Setting start to {new_start_time.strftime('%Y-%m-%d %H:%M')}")
        else:
            new_start_time = datetime.now() + interval_delta
            self.update_status(f"No previous schedule found for {label}. Setting start to Now + Interval.")

        self.start_ent.delete(0, tk.END)
        self.start_ent.insert(0, new_start_time.strftime('%Y-%m-%d %H:%M'))

    def auto_set_start_time_regular(self):
        self._auto_set_start_time(filter_type="regular", label="regular videos")

    def auto_set_start_time_shorts(self):
        self._auto_set_start_time(filter_type="shorts", label="short videos")

    def auto_set_start_time(self):
        # Backward-compatible fallback if any older code path still calls this.
        interval_delta = self._read_interval_delta(); latest_scheduled_dt = None
        if self.app_mode == "update":
            for vd in self.videos_to_process:
                if isinstance(vd, VideoData):
                    raw_time = vd.video_status.get('publishAt')
                    if raw_time:
                        try:
                            dt = parse_iso_to_utc(raw_time)
                            if latest_scheduled_dt is None or dt > latest_scheduled_dt: latest_scheduled_dt = dt
                        except ValueError: pass
        if latest_scheduled_dt: new_start_time = latest_scheduled_dt.astimezone() + interval_delta; self.update_status(f"Found schedule. Setting start to {new_start_time.strftime('%Y-%m-%d %H:%M')}")
        else: new_start_time = datetime.now() + interval_delta; self.update_status(f"No previous schedule found. Setting start to Now + Interval.")
        self.start_ent.delete(0, tk.END); self.start_ent.insert(0, new_start_time.strftime('%Y-%m-%d %H:%M'))

    def _update_gui_for_mode(self):
        thumbnail_option = self.upload_thumbnails_var if self.app_mode == "upload" else self.update_thumbnails_var
        self.upload_thumbs_cb.configure(variable=thumbnail_option)
        self.tree.delete(*self.tree.get_children())
        if self.app_mode == "update":
            self.filter_menubutton.config(state=tk.NORMAL); self.process_button.config(text="PROCESS SELECTED VIDEOS"); self.tree.heading('id_or_path', text='Video ID'); self.tree.heading('title', text='Title'); self.tree.heading('views', text='Views'); self.tree.column('views', width=60); self.tree.heading('likes', text='Likes'); self.tree.column('likes', width=60); self.tree.heading('comments', text='Comments'); self.tree.column('comments', width=70); self.tree.heading('desc_file', text='Description File'); self.tree.heading('sub_file', text='Subtitle File'); self.tree.heading('thumb_file', text='Thumbnail File'); self.tree.heading('status', text='Privacy'); self.tree.heading('publish_at', text='Publish At (Local)'); self.tree.heading('upload_date', text='Upload Date (Local)'); self.tree.column('upload_date', width=150); self.vis_cb.config(state=tk.NORMAL); self.rad_private.config(state=tk.NORMAL); self.rad_unlisted.config(state=tk.NORMAL); self.rad_public.config(state=tk.NORMAL)
            self.update_status("UPDATE MODE: Load existing videos or select from list.")
        elif self.app_mode == "upload":
            self.clear_filters(); self.filter_menubutton.config(state=tk.DISABLED); self.process_button.config(text="UPLOAD SELECTED FILES"); self.tree.heading('id_or_path', text='File Path'); self.tree.heading('title', text='Title'); self.tree.heading('views', text=''); self.tree.heading('likes', text=''); self.tree.heading('comments', text=''); self.tree.heading('desc_file', text='Description Source'); self.tree.heading('sub_file', text=''); self.tree.heading('thumb_file', text='Thumbnail Source'); self.tree.heading('status', text='Upload result'); self.tree.heading('publish_at', text='Video link'); self.tree.heading('upload_date', text='Subtitle Source'); self.tree.column('upload_date', width=120)
            self.vis_cb.config(state=tk.DISABLED); self.rad_private.config(state=tk.DISABLED); self.rad_unlisted.config(state=tk.DISABLED); self.rad_public.config(state=tk.DISABLED)
            self.update_status("UPLOAD MODE: Load local files or select from list to upload.")
        self._update_ui_states()
    
    def _on_update_metadata_toggle(self):
        self._update_ui_states()
        if self.app_mode == "update" and self.videos_to_process:
            update_meta = getattr(self, 'update_metadata_var', tk.BooleanVar(value=True)).get()
            for vd in self.videos_to_process:
                if isinstance(vd, VideoData) and getattr(vd, 'main_json_dict', None):
                    if update_meta:
                        if "title" in vd.main_json_dict:
                            vd.current_title = vd.main_json_dict["title"]
                        hashtags = " ".join(vd.main_json_dict.get("hashtags", []))
                        if "description" in vd.main_json_dict:
                            vd.current_description = f"{vd.main_json_dict['description']}\n\n{hashtags}".strip()
                        if "tags" in vd.main_json_dict:
                            vd.current_tags = vd.main_json_dict["tags"]
                    else:
                        vd.current_title = vd.video_snippet.get('title', vd.original_title)
                        vd.current_description = vd.video_snippet.get('description', '')
                        vd.current_tags = vd.video_snippet.get('tags', [])
            selected = self.tree.selection()
            self.apply_filters()
            if selected:
                valid_iids = [iid for iid in selected if self.tree.exists(iid)]
                if valid_iids:
                    self.tree.selection_set(valid_iids)

    def _update_ui_states(self):
        is_scheduling = self.update_schedule_var.get()
        is_removing = getattr(self, 'remove_schedule_var', tk.BooleanVar(value=False)).get()
        if self.app_mode == "update":
            if is_scheduling:
                self.update_visibility_var.set(True)
                self.visibility_choice_var.set('private')
            if is_removing:
                self.update_visibility_var.set(True)
            self.vis_cb.config(state=tk.NORMAL)
            self.rad_private.config(state=tk.NORMAL)
            self.rad_unlisted.config(state=tk.NORMAL)
            self.rad_public.config(state=tk.NORMAL)
        update_meta = getattr(self, 'update_metadata_var', tk.BooleanVar(value=True)).get()
        meta_state = tk.NORMAL if update_meta else tk.DISABLED
        combo_state = "readonly" if update_meta else tk.DISABLED
        if hasattr(self, 'desc_txt'):
            self.desc_txt.config(state=meta_state)
        for attr in ('tags_ent', 'recording_date_ent', 'playlist_id_ent', 'allow_embedding_cb', 'public_stats_cb', 'mfk_no_rb', 'mfk_yes_rb', 'mfk_dc_rb'):
            if hasattr(self, attr):
                getattr(self, attr).config(state=meta_state)
        if hasattr(self, 'notify_subscribers_cb'):
            self.notify_subscribers_cb.config(state=(tk.NORMAL if update_meta else tk.DISABLED) if self.app_mode == "upload" else tk.DISABLED)
        if hasattr(self, 'parallel_uploads_cb'):
            self.parallel_uploads_cb.config(state="readonly" if self.app_mode == "upload" else tk.DISABLED)
        if hasattr(self, 'pool_thumbnails_cb'):
            pool_enabled = (
                self.app_mode == "upload"
                and getattr(self, 'upload_thumbnails_var', tk.BooleanVar(value=False)).get()
                and not getattr(self, 'upload_running', False)
            )
            self.pool_thumbnails_cb.config(state=tk.NORMAL if pool_enabled else tk.DISABLED)
        if hasattr(self, 'move_selected_button'):
            can_move = self.app_mode == "upload" and not getattr(self, 'upload_running', False)
            self.move_selected_button.config(state=tk.NORMAL if can_move else tk.DISABLED)
        for attr in ('category_cb', 'metadata_lang_cb', 'audio_lang_cb'):
            if hasattr(self, attr):
                getattr(self, attr).config(state=combo_state)
        self.update_quota_estimate()

    def _on_execution_option_change(self):
        if not hasattr(self, 'quota_label') or not hasattr(self, 'tree'):
            return
        if hasattr(self, 'pool_thumbnails_cb'):
            pool_enabled = (
                self.app_mode == "upload"
                and getattr(self, 'upload_thumbnails_var', tk.BooleanVar(value=False)).get()
                and not getattr(self, 'upload_running', False)
            )
            self.pool_thumbnails_cb.config(state=tk.NORMAL if pool_enabled else tk.DISABLED)
        if hasattr(self, 'move_selected_button'):
            can_move = self.app_mode == "upload" and not getattr(self, 'upload_running', False)
            self.move_selected_button.config(state=tk.NORMAL if can_move else tk.DISABLED)
        self.update_quota_estimate()

    def _get_quota_target_items(self):
        if not hasattr(self, 'tree'):
            return [], "0 items"
        selected_iids = list(self.tree.selection())
        use_iids = selected_iids if selected_iids else list(self.tree.get_children(''))
        if self.app_mode == "upload":
            by_id = {ve.filepath: ve for ve in self.videos_to_process if isinstance(ve, VideoEntry)}
        else:
            by_id = {vd.video_id: vd for vd in self.videos_to_process if isinstance(vd, VideoData)}
        items = [by_id[iid] for iid in use_iids if iid in by_id]
        scope = f"{len(items)} selected" if selected_iids else f"all {len(items)} loaded"
        return items, scope

    def update_quota_estimate(self) -> dict:
        if not hasattr(self, 'quota_label') or not hasattr(self, 'tree'):
            return {}
        items, scope = self._get_quota_target_items()
        info = estimate_batch_quota(
            self.app_mode,
            items,
            scope_label=scope,
            dry_run=getattr(self, 'dry_run_var', tk.BooleanVar(value=False)).get(),
            update_metadata=getattr(self, 'update_metadata_var', tk.BooleanVar(value=True)).get(),
            update_schedule=getattr(self, 'update_schedule_var', tk.BooleanVar(value=False)).get(),
            remove_schedule=getattr(self, 'remove_schedule_var', tk.BooleanVar(value=False)).get(),
            update_visibility=getattr(self, 'update_visibility_var', tk.BooleanVar(value=False)).get(),
            upload_thumbnails=(
                getattr(self, 'upload_thumbnails_var', tk.BooleanVar(value=False)).get()
                if self.app_mode == "upload"
                else getattr(self, 'update_thumbnails_var', tk.BooleanVar(value=False)).get()
            ),
            skip_subtitles=getattr(self, 'skip_subs_var', tk.BooleanVar(value=True)).get(),
            pool_thumbnails=getattr(self, 'pool_thumbnails_var', tk.BooleanVar(value=False)).get(),
        )
        color_map = {"danger": "#c62828", "warning": "#b26a00", "normal": ""}
        self.quota_label.config(text=info["label_text"], foreground=color_map.get(info["severity"], ""))
        return info
    
    def _sort_column(self, col, reverse):
        def get_sort_key(item_id):
            value = self.tree.set(item_id, col)

            if col in ['publish_at', 'upload_date'] and self.app_mode == 'update':
                if value == "Not Scheduled" or not value:
                    return datetime.min
                try:
                    return datetime.strptime(value.strip()[:16], '%Y-%m-%d %H:%M')
                except ValueError:
                    return datetime.min

            if col in ['views', 'likes', 'comments']:
                try:
                    return int(value)
                except ValueError:
                    return -1

            str_val = str(value).lower().strip()
            if str_val in ["", "n/a", "none"]:
                return "zzzzzz"
            return str_val

        data = [(get_sort_key(k), k) for k in self.tree.get_children('')]; data.sort(reverse=reverse)
        for i, item in enumerate(data): self.tree.move(item[1], '', i)
        self.tree.heading(col, command=lambda c=col: self._sort_column(c, not reverse))
    
    def update_status(self, message): self.root.after(0, lambda: self._set_status_text(message))
    def _set_status_text(self, message): self.status_bar.config(text=message)

    def apply_filters(self):
        search_text = getattr(self, 'search_var', tk.StringVar()).get().lower()
        active_filters = {key for key, var in getattr(self, 'filter_vars', {}).items() if var.get()}
        if not active_filters and not search_text: return self._populate_treeview(self.videos_to_process)
        filtered_list = []
        for vd in self.videos_to_process:
            if isinstance(vd, VideoData):
                if search_text and search_text not in vd.current_title.lower() and search_text not in vd.original_title.lower():
                    continue
                status = vd.video_status.get('privacyStatus'); has_schedule = bool(vd.video_status.get('publishAt'))
                has_main = bool(getattr(vd, 'main_json_dict', None))
                has_desc = bool(vd.description_file_path or has_main)
                conditions = {"public": status == 'public', "not_public": status != 'public', "private": status == 'private', "not_private": status != 'private', "unlisted": status == 'unlisted', "not_unlisted": status != 'unlisted', "has_schedule": has_schedule, "no_schedule": not has_schedule, "has_main_json": has_main, "no_main_json": not has_main, "has_desc_file": has_desc, "no_desc_file": not has_desc, "has_sub_file": bool(vd.subtitle_file_path), "no_sub_file": not vd.subtitle_file_path, "has_thumb_file": bool(vd.thumbnail_file_path), "no_thumb_file": not vd.thumbnail_file_path}
                if vd.width > 0 and vd.height > 0: conditions.update({"is_horizontal": vd.width > vd.height, "is_vertical": vd.height >= vd.width})
                if active_filters and not all(conditions.get(key, True) for key in active_filters): continue
                filtered_list.append(vd)
            elif isinstance(vd, VideoEntry):
                if search_text and search_text not in vd.title.lower() and search_text not in Path(vd.filepath).name.lower():
                    continue
                filtered_list.append(vd)
        self._populate_treeview(filtered_list)
    
    def clear_filters(self):
        for var in getattr(self, 'filter_vars', {}).values(): var.set(False)
        if hasattr(self, 'search_var'): self.search_var.set("")
        self.apply_filters()
    
    def _populate_treeview(self, videos_to_display):
        self.tree.delete(*self.tree.get_children())
        if not videos_to_display: return
        if self.app_mode == "update":
            for vd in videos_to_display:
                publish_at, upload_date = vd.video_status.get('publishAt'), vd.upload_date
                if publish_at:
                    try: publish_at = format_local_datetime(publish_at)
                    except (ValueError, TypeError): pass
                else: publish_at = "Not Scheduled"
                if upload_date:
                    try: upload_date = format_local_datetime(upload_date)
                    except (ValueError, TypeError): pass
                self.tree.insert('', tk.END, values=(vd.video_id, vd.current_title, vd.view_count, vd.like_count, vd.comment_count, vd.description_filename, vd.subtitle_filename, vd.thumbnail_filename, vd.video_status.get('privacyStatus', 'N/A'), publish_at, upload_date), iid=vd.video_id)
        elif self.app_mode == "upload":
            for ve in videos_to_display: self.tree.insert('', tk.END, values=(ve.filepath, ve.title, '', '', '', ve.description_source, '', ve.thumbnail_source, ve.upload_result, f'https://youtu.be/{ve.uploaded_video_id}' if ve.uploaded_video_id else '', ve.subtitle_source), iid=ve.filepath)
        self.update_status(f"Displaying {len(videos_to_display)} videos in {self.app_mode.upper()} mode.")
        self.update_quota_estimate()
    
    def on_video_select_display_info(self, event):
        selected_items = self.tree.selection()
        if len(selected_items) == 1:
            item_iid = selected_items[0]
            if self.app_mode == "update":
                vd_obj = next((vd for vd in self.videos_to_process if isinstance(vd, VideoData) and vd.video_id == item_iid), None)
                if vd_obj:
                    self.desc_txt.delete('1.0', tk.END); self.desc_txt.insert('1.0', vd_obj.current_description); self.tags_ent.delete(0, tk.END); self.tags_ent.insert(0, ", ".join(vd_obj.current_tags)); cat_name = next((k for k, v in self.dynamic_category_map.items() if v == vd_obj.current_category_id), "Don't Change"); self.category_cb.set(cat_name); meta_lang_name = next((k for k, v in LANGUAGES_MAP.items() if v == vd_obj.current_default_language), "Don't Change"); self.metadata_lang_cb.set(meta_lang_name); audio_lang_name = next((k for k, v in LANGUAGES_MAP.items() if v == vd_obj.current_video_language), "Don't Change"); self.audio_lang_cb.set(audio_lang_name); self.recording_date_var.set(vd_obj.current_recording_date.split('T')[0] if vd_obj.current_recording_date else ''); self.allow_embedding_var.set(vd_obj.current_embeddable); self.public_stats_var.set(vd_obj.current_public_stats_viewable)
                    if vd_obj.current_made_for_kids is True: self.made_for_kids_var.set('yes')
                    elif vd_obj.current_made_for_kids is False: self.made_for_kids_var.set('no')
                    else: self.made_for_kids_var.set('dont_change')
            elif self.app_mode == "upload":
                ve_obj = next((ve for ve in self.videos_to_process if isinstance(ve, VideoEntry) and ve.filepath == item_iid), None)
                if ve_obj: self.desc_txt.delete('1.0', tk.END); self.desc_txt.insert('1.0', ve_obj.description); self.tags_ent.delete(0, tk.END); self.tags_ent.insert(0, ", ".join(ve_obj.tags))
        elif len(selected_items) != 1: self.desc_txt.delete('1.0', tk.END); self.tags_ent.delete(0, tk.END); self.category_cb.set("Don't Change"); self.metadata_lang_cb.set("English"); self.audio_lang_cb.set("English"); self.recording_date_var.set(datetime.now().strftime('%Y-%m-%d')); self.allow_embedding_var.set(True); self.public_stats_var.set(False); self.made_for_kids_var.set('no')
        self._displayed_metadata_values = {
            'description': self.desc_txt.get('1.0', 'end-1c'),
            'tags': self.tags_ent.get(),
        }
        self.update_quota_estimate()
    
    def select_credentials_and_auth(self):
        path = filedialog.askopenfilename(title='Select client_secrets.json', filetypes=[('JSON files', '*.json')])
        if path: self.update_status("Authenticating..."); self.service = get_authenticated_service(path)
        if self.service: self.load_channel_categories(); self.load_existing_button.config(state=tk.NORMAL)
        else: self.update_status("Authentication failed.")
    
    def load_channel_categories(self):
        self.update_status("Loading channel categories...");
        try:
            channels_resp = self.service.channels().list(part="snippet", mine=True).execute(); categories_resp = self.service.videoCategories().list(part="snippet", regionCode=channels_resp["items"][0]["snippet"].get("country", "US")).execute(); self.dynamic_category_map = {item['snippet']['title']: item['id'] for item in categories_resp.get("items", []) if item.get('snippet', {}).get('assignable', False)}; sorted_categories = sorted(self.dynamic_category_map.keys()); self.category_cb['values'] = ["Don't Change"] + sorted_categories; self.update_status("Authentication successful. Categories loaded.")
        except Exception as e: logger.error(f"Failed to load video categories: {e}"); self.update_status("Error: Could not load categories.")
    
    def _match_video_to_main_json(self, vd_obj: VideoData) -> dict | None:
        try:
            return match_main_json(
                getattr(self, 'main_json_data', None), video_id=vd_obj.video_id,
                filename=vd_obj.original_upload_filename, title=vd_obj.original_title,
            )
        except ValueError as error:
            vd_obj.metadata_error = str(error)
            logger.error("Metadata error for '%s': %s", vd_obj.original_title, error)
            return None

    def _apply_main_json_to_video(self, vd_obj: VideoData, main_json_item: dict, apply_metadata: bool | None = None):
        vd_obj.main_json_dict = main_json_item
        vd_obj.description_filename = "main.json"
        if apply_metadata is None:
            apply_metadata = getattr(self, 'update_metadata_var', tk.BooleanVar(value=True)).get()
        if apply_metadata:
            if "title" in main_json_item:
                vd_obj.current_title = main_json_item["title"]
            hashtags = " ".join(main_json_item.get("hashtags", []))
            if "description" in main_json_item:
                vd_obj.current_description = f"{main_json_item['description']}\n\n{hashtags}".strip()
            if "tags" in main_json_item:
                vd_obj.current_tags = main_json_item["tags"]

    def _apply_main_json_matches_to_loaded_videos(self) -> int:
        if self.app_mode != "update" or not self.videos_to_process:
            return 0
        apply_metadata = getattr(self, 'update_metadata_var', tk.BooleanVar(value=True)).get()
        if self.service and getattr(self, 'main_json_data', None):
            existing_ids = {vd.video_id for vd in self.videos_to_process if isinstance(vd, VideoData)}
            missing_ids = []
            for item in self.main_json_data:
                if isinstance(item, dict):
                    vid = item.get("video_id") or item.get("id")
                    if vid and str(vid) not in existing_ids and str(vid) not in missing_ids:
                        missing_ids.append(str(vid))
            if missing_ids:
                logger.info(f"Fetching {len(missing_ids)} Main JSON video IDs missing from playlist load...")
                try:
                    for i in range(0, len(missing_ids), 50):
                        resp = self.service.videos().list(
                            id=",".join(missing_ids[i:i + 50]),
                            part="snippet,status,fileDetails,contentDetails,statistics"
                        ).execute()
                        for item in resp.get("items", []):
                            vd_obj = VideoData(
                                item["id"],
                                item["snippet"]["title"],
                                item["snippet"],
                                item["status"],
                                item.get("fileDetails"),
                                item.get("contentDetails"),
                                item.get("statistics")
                            )
                            self.videos_to_process.append(vd_obj)
                            existing_ids.add(item["id"])
                except Exception as e:
                    logger.error(f"Failed fetching missing Main JSON IDs: {e}")

        matched_count = 0
        used_thumbs = {Path(v.thumbnail_file_path) for v in self.videos_to_process if isinstance(v, VideoData) and getattr(v, 'thumbnail_file_path', None)}
        used_subs = {Path(v.subtitle_file_path) for v in self.videos_to_process if isinstance(v, VideoData) and getattr(v, 'subtitle_file_path', None)}
        cwd_root = Path.cwd()
        for vd_obj in self.videos_to_process:
            if not isinstance(vd_obj, VideoData):
                continue
            match = self._match_video_to_main_json(vd_obj)
            if match:
                self._apply_main_json_to_video(vd_obj, match, apply_metadata=apply_metadata)
                main_fn = match.get("filename")
                if main_fn and (not vd_obj.thumbnail_file_path or not vd_obj.subtitle_file_path):
                    fn_path = Path(str(main_fn))
                    main_stem = re.sub(r'\.[a-z0-9]{2,4}$', '', fn_path.name, flags=re.IGNORECASE)
                    search_dirs = [cwd_root]
                    if fn_path.parent != Path('.'):
                        search_dirs.insert(0, cwd_root / fn_path.parent)
                    for search_dir in search_dirs:
                        if not vd_obj.thumbnail_file_path:
                            thumb = find_matching_thumbnail_for_stem(search_dir, [main_stem], exclude=used_thumbs)
                            if thumb:
                                vd_obj.thumbnail_file_path = str(thumb)
                                vd_obj.thumbnail_filename = thumb.name
                                used_thumbs.add(thumb)
                        if not vd_obj.subtitle_file_path:
                            sub = find_matching_subtitle_for_stem(search_dir, [main_stem], exclude=used_subs)
                            if sub:
                                vd_obj.subtitle_file_path = str(sub)
                                vd_obj.subtitle_filename = sub.name
                                used_subs.add(sub)
                matched_count += 1
        self.apply_filters()
        self.select_main_json_matches(silent=True)
        return matched_count

    def select_main_json_matches(self, silent=False):
        if self.app_mode != "update":
            return
        matched_iids = [
            vd.video_id
            for vd in self.videos_to_process
            if isinstance(vd, VideoData) and getattr(vd, 'main_json_dict', None) and self.tree.exists(vd.video_id)
        ]
        self.tree.selection_set(matched_iids)
        if matched_iids:
            self.tree.see(matched_iids[0])
        if not silent:
            self.update_status(f"Selected {len(matched_iids)} videos matching Main JSON.")
        self.update_quota_estimate()

    def gui_load_main_json(self):
        path = filedialog.askopenfilename(title='Select main.json', filetypes=[('JSON files', '*.json')])
        if path:
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    raw = f.read()
                try:
                    data = json.loads(raw)
                except Exception:
                    data = sanitize_and_parse_json(raw)
                if isinstance(data, dict):
                    data = data.get("videos") or data.get("items") or [data]
                if not isinstance(data, list):
                    raise ValueError("Main JSON must be a JSON list of video objects (or an object containing 'videos'/'items').")
                self.main_json_data = data
                if self.app_mode == "update" and self.videos_to_process:
                    matched = self._apply_main_json_matches_to_loaded_videos()
                    self.update_status(f"Loaded Main JSON ({len(self.main_json_data)} entries). Matched & selected {matched} loaded videos.")
                    logger.info(f"Loaded Main JSON ({len(self.main_json_data)} entries). Matched {matched} loaded videos.")
                else:
                    self.update_status(f"Loaded Main JSON with {len(self.main_json_data)} entries.")
                    logger.info(f"Loaded Main JSON with {len(self.main_json_data)} entries.")
            except Exception as e:
                logger.error(f"Failed to load Main JSON: {e}")
                self.update_status("Error loading Main JSON.")
    
    def gui_load_existing_videos(self):
        self.videos_to_process = []
        self.app_mode = "update"
        self._update_gui_for_mode()
        try: max_to_load = int(self.max_videos_var.get())
        except ValueError: max_to_load = 50
        playlist_id = self.playlist_id_entry_var.get().strip()
        load_mode = self.playlist_load_mode_var.get()
        apply_metadata = getattr(self, 'update_metadata_var', tk.BooleanVar(value=True)).get()
        self.update_status(f"Loading up to {max_to_load or 'ALL'} videos..."); self.load_existing_button.config(state=tk.DISABLED)
        threading.Thread(target=self.run_video_load, args=(max_to_load, playlist_id, load_mode, apply_metadata), daemon=True).start()
    
    def run_video_load(self, max_to_load, playlist_id=None, load_mode="Playlist Only", apply_metadata=True):
        videos = self.fetch_all_videos_from_api(max_videos_to_fetch=max_to_load, playlist_id=playlist_id, load_mode=load_mode, apply_metadata=apply_metadata)
        self.root.after(100, self.finish_video_load, videos)

    def finish_video_load(self, videos):
        if getattr(self, "upload_running", False):
            return
        self.load_existing_button.config(state=tk.NORMAL)
        if self.app_mode != "update":
            return
        self.videos_to_process = videos
        self.apply_filters()
        self.process_button.config(state=tk.NORMAL)
        self.filter_menubutton.config(state=tk.NORMAL)
        if getattr(self, 'main_json_data', None):
            self.select_main_json_matches(silent=True)
            matched_count = len(self.tree.selection())
            self.update_status(f"Loaded {len(self.videos_to_process)} videos ({matched_count} matched & selected from Main JSON).")
        else:
            self.update_status(f"Loaded {len(self.videos_to_process)} videos.")
        self.update_quota_estimate()
    
    def gui_load_files_for_upload(self):
        self.videos_to_process = []
        self.app_mode = "upload"
        self._update_gui_for_mode()
        logger.info("Scanning for video files to upload...")
        for pat in VIDEO_PATTERNS:
            for f in glob.glob(pat):
                if f not in [v.filepath for v in self.videos_to_process]:
                    self.videos_to_process.append(VideoEntry(f, self.main_json_data if hasattr(self, 'main_json_data') else None))
        detected_subs = sum(1 for ve in self.videos_to_process if getattr(ve, 'subtitle_path', None))
        detected_thumbs = sum(
            1 for ve in self.videos_to_process
            if getattr(ve, 'thumbnail_path', None) or getattr(ve, 'thumbnail_choices', None)
        )
        # Keep subtitle uploads skipped by default (captions.insert costs 400 units/video).
        self.skip_subs_var.set(True)
        self.upload_thumbnails_var.set(detected_thumbs > 0)
        logger.info(
            "Found %d videos to upload (detected %d subtitle(s) [skipped by default], %d thumbnail(s); skip_subtitles=%s, upload_thumbnails=%s).",
            len(self.videos_to_process), detected_subs, detected_thumbs,
            self.skip_subs_var.get(), self.upload_thumbnails_var.get(),
        )
        self._populate_treeview(self.videos_to_process)
        notes = []
        if detected_subs:
            notes.append(f"{detected_subs} subtitle(s) [skipped by default]")
        if detected_thumbs:
            notes.append(f"{detected_thumbs} thumbnail(s) [auto-enabled]")
        if notes:
            self.update_status(f"Displaying {len(self.videos_to_process)} videos in UPLOAD mode • Detected: {', '.join(notes)}.")
        self.process_button.config(state=tk.NORMAL if self.videos_to_process else tk.DISABLED)
        self.update_quota_estimate()
    
    def fetch_all_videos_from_api(self, max_videos_to_fetch=0, playlist_id=None, load_mode="Playlist Only", apply_metadata=True):
        all_video_data_map, video_ids = {}, []
        
        try:
            target_playlist_ids = []
            
            uploads_playlist_id = None
            if not playlist_id or load_mode == "Uploads + Playlist":
                logger.info("Fetching default 'Uploads' playlist ID.")
                uploads_id_req = self.service.channels().list(part="contentDetails", mine=True).execute()
                if uploads_id_req.get("items"):
                    uploads_playlist_id = uploads_id_req["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
            
            if not playlist_id:
                if uploads_playlist_id:
                    target_playlist_ids.append(uploads_playlist_id)
            else:
                if load_mode == "Uploads + Playlist":
                    if uploads_playlist_id:
                        target_playlist_ids.append(uploads_playlist_id)
                    target_playlist_ids.append(playlist_id)
                else:
                    target_playlist_ids.append(playlist_id)
            
            if not target_playlist_ids:
                return []
            
            for pid in target_playlist_ids:
                next_page_token = None
                logger.info(f"Fetching from Playlist ID: {pid}")
                while True:
                    pl_resp = self.service.playlistItems().list(
                        playlistId=pid, part="contentDetails", maxResults=50, pageToken=next_page_token
                    ).execute()
                    
                    for item in pl_resp.get("items", []):
                        vid = item["contentDetails"]["videoId"]
                        if vid not in video_ids:
                            video_ids.append(vid)
                            
                    if max_videos_to_fetch and len(video_ids) >= max_videos_to_fetch: break
                    next_page_token = pl_resp.get("nextPageToken")
                    if not next_page_token: break
                if max_videos_to_fetch and len(video_ids) >= max_videos_to_fetch: break
    
            if max_videos_to_fetch: video_ids = video_ids[:max_videos_to_fetch]
            if getattr(self, 'main_json_data', None):
                existing_set = set(video_ids)
                for item in self.main_json_data:
                    if isinstance(item, dict):
                        vid = item.get("video_id") or item.get("id")
                        if vid and str(vid) not in existing_set:
                            video_ids.append(str(vid))
                            existing_set.add(str(vid))
            if not video_ids: return []
    
            cwd_root = Path.cwd()
            ignored_dirs = {'originals', UPLOADED_FOLDER.lower()}
            local_files = [
                f for f in cwd_root.rglob('*')
                if f.is_file() and not any(part.lower() in ignored_dirs for part in f.relative_to(cwd_root).parts[:-1])
            ]
            logger.info(f"--- DEBUG: FOUND {len(local_files)} LOCAL FILES ---")
            metadata_title_cache = {}
            valid_metadata_files = set()
            metadata_file_errors = {}
            for f in local_files:
                if f.suffix.lower() in METADATA_EXTENSIONS and f.name.lower() != 'main.json':
                    try:
                        data = read_metadata_file(f, allow_unrelated=True)
                        if data is None:
                            continue
                        valid_metadata_files.add(f)
                        metadata_title_cache[f] = normalize_for_matching(data.get('title', ''))
                    except (ValueError, OSError) as error:
                        metadata_file_errors[f] = str(error)
            
            # High-Precision TIMESTAMP_PATTERN (Captures Seconds)
            TIMESTAMP_PATTERN = re.compile(r'(202\d)[\.\-\s_]?([01]\d)[\.\-\s_]?([0-3]\d).*?([0-2]\d)[\.\-\s_]?([0-5]\d)[\.\-\s_]?([0-5]\d)?')
            
            used_metadata_files = set()
            used_subtitle_files = set()
            used_thumbnail_files = set()

            for i in range(0, len(video_ids), 50):
                self.update_status(f"Fetching details... ({min(i + 50, len(video_ids))}/{len(video_ids)})")
                videos_resp = self.service.videos().list(id=",".join(video_ids[i:i + 50]), part="snippet,status,fileDetails,contentDetails,statistics").execute()
                
                for item in videos_resp.get("items", []):
                    video_id = item["id"]
                    if video_id in all_video_data_map: continue

                    vd_obj = VideoData(
                        video_id,
                        item["snippet"]["title"],
                        item["snippet"],
                        item["status"],
                        item.get("fileDetails"),
                        item.get("contentDetails"),
                        item.get("statistics")
                    )
                    logger.info(f"\n[Processing Video]: {vd_obj.current_title[:60]}... (Original: {vd_obj.original_upload_filename or 'Unknown'})")
                    
                    yt_timestamps = set()
                    def get_ts(s):
                        if not s: return None
                        m = TIMESTAMP_PATTERN.search(s)
                        if m:
                            secs = m.group(6) if m.group(6) else "00"
                            return f"{m.group(1)}-{m.group(2)}-{m.group(3)} {m.group(4)}-{m.group(5)}-{secs}"
                        return None
                    
                    ts_title = get_ts(vd_obj.current_title)
                    if ts_title: yt_timestamps.add(ts_title)
                    if vd_obj.original_upload_filename:
                        ts_orig = get_ts(vd_obj.original_upload_filename)
                        if ts_orig: yt_timestamps.add(ts_orig)

                    yt_norm_title = normalize_for_matching(vd_obj.current_title)
                    orig_upload_stem = re.sub(r'\.[a-z0-9]{2,4}$', '', vd_obj.original_upload_filename, flags=re.IGNORECASE) if vd_obj.original_upload_filename else None
                    orig_norm_stem = normalize_for_matching(orig_upload_stem) if orig_upload_stem else ""
                    nuclear_title = nuclear_clean(vd_obj.current_title)
                    marker_num_title = extract_marker_number(vd_obj.current_title)
                    
                    main_json_item = self._match_video_to_main_json(vd_obj)

                    if main_json_item:
                        self._apply_main_json_to_video(vd_obj, main_json_item, apply_metadata=apply_metadata)
                        best_meta_match_name = "main.json"
                        logger.info(f"  > MAIN JSON MATCH FOUND for '{vd_obj.original_title}'")

                    if not orig_upload_stem and isinstance(main_json_item, dict) and main_json_item.get("filename"):
                        main_fn = str(main_json_item["filename"])
                        orig_upload_stem = re.sub(r'\.[a-z0-9]{2,4}$', '', Path(main_fn).name, flags=re.IGNORECASE)
                        orig_norm_stem = normalize_for_matching(orig_upload_stem) if orig_upload_stem else ""
                        ts_main = get_ts(main_fn)
                        if ts_main:
                            yt_timestamps.add(ts_main)

                    yt_hash_tokens = set()
                    for src in (vd_obj.current_title, vd_obj.original_upload_filename, orig_upload_stem):
                        h = extract_trailing_hash8(src)
                        if h:
                            yt_hash_tokens.add(h)
                    best_txt_match = None; best_sub_match = None; best_thumb_match = None
                    best_txt_score = float('inf')
                    best_sub_score = float('inf')
                    best_thumb_score = float('inf')
                    if not main_json_item:
                        best_meta_match_name = None
                    best_sub_match_name = None
                    best_thumb_match_name = None
                    best_txt_hash_tiebreak = -1
                    best_sub_hash_tiebreak = -1
                    best_thumb_hash_tiebreak = -1
                    best_metadata_candidates = []
                    exact_metadata = None
                    if not main_json_item and not vd_obj.metadata_error:
                        try:
                            stems = [orig_upload_stem] if orig_upload_stem else [vd_obj.current_title]
                            exact_yt_names = {f'{stem}-youtube.json'.lower() for stem in stems if stem}
                            exact_json_names = {f'{stem}.json'.lower() for stem in stems if stem}
                            exact_candidates = [
                                (0, path) for path in local_files
                                if path not in used_metadata_files and path.name.lower() in exact_yt_names
                            ] + [
                                (1, path) for path in local_files
                                if path not in used_metadata_files and path.name.lower() in exact_json_names and (path in valid_metadata_files or path in metadata_file_errors)
                            ]
                            exact_metadata = unique_metadata_match(exact_candidates, f"metadata for {vd_obj.original_title}")
                            if exact_metadata in metadata_file_errors:
                                raise ValueError(metadata_file_errors[exact_metadata])
                            if exact_metadata is not None and exact_metadata not in valid_metadata_files:
                                raise ValueError(f"{exact_metadata}: exact sidecar must contain a metadata object, not a timing export or another JSON type.")
                        except ValueError as error:
                            vd_obj.metadata_error = str(error)
                            logger.error("Metadata error for '%s': %s", vd_obj.original_title, error)

                    for file_path in local_files:
                        ext_lower = file_path.suffix.lower()
                        if ext_lower in METADATA_EXTENSIONS and (file_path not in valid_metadata_files and file_path not in metadata_file_errors or vd_obj.metadata_error): continue
                        if (ext_lower in METADATA_EXTENSIONS or ext_lower in THUMBNAIL_EXTENSIONS) and orig_upload_stem and not compatible_render_variant(orig_upload_stem, file_path.stem): continue
                        # Guard: Skip blank files
                        if (ext_lower in METADATA_EXTENSIONS or ext_lower in THUMBNAIL_EXTENSIONS) and file_path.stat().st_size == 0: continue
                        if ext_lower in METADATA_EXTENSIONS and file_path in used_metadata_files: continue
                        if any(ext_lower == p.replace('*', '') for p in SUBTITLE_PATTERNS) and file_path in used_subtitle_files: continue
                        if ext_lower in THUMBNAIL_EXTENSIONS and file_path in used_thumbnail_files: continue
                        
                        current_score = float('inf')
                        file_ts = get_ts(file_path.name)
                        file_base_stem = strip_sidecar_suffix(file_path.stem)
                        file_norm_stem = normalize_for_matching(file_base_stem) or normalize_for_matching(file_path.stem)
                        nuclear_file = nuclear_clean(file_path.name)
                        file_hash = extract_trailing_hash8(file_path.stem)
                        hash_tiebreak = 1 if (file_hash and file_hash in yt_hash_tokens) else 0

                        # A. EXACT NORMALIZED TITLE/ORIGINAL-FILENAME <-> STEM MATCH (strongest non-timestamp signal)
                        if file_norm_stem and (file_norm_stem == yt_norm_title or (orig_norm_stem and file_norm_stem == orig_norm_stem)):
                            current_score = 0.1

                        # B. TIMESTAMP MATCH (Score 0 or 5 based on Replay status)
                        if file_ts and file_ts in yt_timestamps:
                            current_score = 0
                            yt_has_replay = "replay" in vd_obj.current_title.lower()
                            file_has_replay = "replay" in file_path.name.lower()
                            if yt_has_replay != file_has_replay:
                                current_score = 5 # Penalty for Rec/Replay mismatch
                                
                            marker_num_file = extract_marker_number(file_path.stem)
                            if marker_num_title is not None:
                                if marker_num_file == marker_num_title:
                                    current_score -= 0.05
                                elif marker_num_file is not None:
                                    current_score += 0.5
                                else:
                                    current_score += 0.1

                        # C. NUCLEAR TEXT MATCH (Score 1)
                        if current_score > 1 and len(nuclear_file) > 8 and len(nuclear_title) > 0:
                            if nuclear_file in nuclear_title or nuclear_title in nuclear_file:
                                current_score = 1
                        # D. Marker token match (handles "Marker X ..."-style names)
                        if current_score > 1:
                            marker_num_file = extract_marker_number(file_path.stem)
                            if marker_num_title is not None and marker_num_file == marker_num_title:
                                current_score = 2
                                if has_eng_token(vd_obj.current_title) and has_eng_token(file_path.stem):
                                    current_score = 1.5
                        # E. Metadata JSON title match (handles custom YT titles vs timestamp filenames)
                        if current_score > 0.5 and file_path.suffix.lower() in METADATA_EXTENSIONS:
                            metadata_norm_title = metadata_title_cache.get(file_path, "")
                            if metadata_norm_title and yt_norm_title:
                                if metadata_norm_title == yt_norm_title:
                                    current_score = 0.5
                                elif (len(metadata_norm_title) > 4 and metadata_norm_title in yt_norm_title) or (len(yt_norm_title) > 4 and yt_norm_title in metadata_norm_title):
                                    current_score = min(current_score, 0.75)

                        # F. Hash Priority Override
                        if hash_tiebreak == 1:
                            current_score = -1
                        if file_path == exact_metadata:
                            current_score = -2

                        if current_score < float('inf'):
                            ext = file_path.suffix.lower()
                            if ext in METADATA_EXTENSIONS:
                                if main_json_item: continue # Skip if main json matched
                                if (current_score < best_txt_score) or (current_score == best_txt_score and hash_tiebreak > best_txt_hash_tiebreak):
                                    best_txt_score = current_score
                                    best_txt_match = file_path
                                    best_meta_match_name = file_path.name
                                    best_txt_hash_tiebreak = hash_tiebreak
                                    best_metadata_candidates = [file_path]
                                elif current_score == best_txt_score and hash_tiebreak == best_txt_hash_tiebreak:
                                    best_metadata_candidates.append(file_path)
                            elif any(ext == p.replace('*', '') for p in SUBTITLE_PATTERNS):
                                if (current_score < best_sub_score) or (current_score == best_sub_score and hash_tiebreak > best_sub_hash_tiebreak):
                                    best_sub_score = current_score
                                    best_sub_match = file_path
                                    best_sub_match_name = file_path.name
                                    best_sub_hash_tiebreak = hash_tiebreak
                            elif ext in THUMBNAIL_EXTENSIONS:
                                if (current_score < best_thumb_score) or (current_score == best_thumb_score and hash_tiebreak > best_thumb_hash_tiebreak):
                                    best_thumb_score = current_score
                                    best_thumb_match = file_path
                                    best_thumb_match_name = file_path.name
                                    best_thumb_hash_tiebreak = hash_tiebreak

                    if len(best_metadata_candidates) > 1:
                        vd_obj.metadata_error = f"Ambiguous metadata for {vd_obj.original_title}: {'; '.join(str(path) for path in sorted(best_metadata_candidates))}"
                        logger.error(vd_obj.metadata_error)
                        best_txt_match = None
                        best_meta_match_name = None
                    elif best_txt_match in metadata_file_errors:
                        vd_obj.metadata_error = metadata_file_errors[best_txt_match]
                        logger.error("Metadata error for '%s': %s", vd_obj.original_title, vd_obj.metadata_error)
                        best_txt_match = None
                        best_meta_match_name = None
                    sibling_dir = best_txt_match.parent if best_txt_match else (cwd_root if orig_upload_stem else None)
                    sibling_stems = (
                        _expand_lookup_stems([best_txt_match.stem, orig_upload_stem])
                        if best_txt_match
                        else _expand_lookup_stems([orig_upload_stem])
                    )
                    if sibling_dir and sibling_stems:
                        if best_thumb_match is None or (best_txt_match and best_thumb_score > best_txt_score):
                            sibling_thumb = find_matching_thumbnail_for_stem(sibling_dir, sibling_stems, exclude=used_thumbnail_files)
                            if sibling_thumb:
                                best_thumb_match = sibling_thumb
                                best_thumb_match_name = sibling_thumb.name
                        if best_sub_match is None or (best_txt_match and best_sub_score > best_txt_score):
                            sibling_sub = find_matching_subtitle_for_stem(sibling_dir, sibling_stems, exclude=used_subtitle_files)
                            if sibling_sub:
                                best_sub_match = sibling_sub
                                best_sub_match_name = sibling_sub.name
                    if best_txt_match or best_sub_match or best_thumb_match:
                         if best_txt_match:
                             vd_obj.description_file_path = str(best_txt_match)
                             vd_obj.description_filename = best_txt_match.name
                             used_metadata_files.add(best_txt_match)
                         if best_sub_match:
                             vd_obj.subtitle_file_path = str(best_sub_match)
                             vd_obj.subtitle_filename = best_sub_match.name
                             used_subtitle_files.add(best_sub_match)
                         if best_thumb_match:
                             vd_obj.thumbnail_file_path = str(best_thumb_match)
                             vd_obj.thumbnail_filename = best_thumb_match.name
                             used_thumbnail_files.add(best_thumb_match)
                         logger.info(f"  > MATCH FOUND -> metadata={best_meta_match_name or 'None'}, subtitle={best_sub_match_name or 'None'}, thumbnail={best_thumb_match_name or 'None'}")
                    elif not main_json_item:
                         logger.info("  > NO LOCAL MATCH FOUND")

                    all_video_data_map[video_id] = vd_obj

        except Exception as e:
            logger.error(f"Error fetching videos: {e}", exc_info=True)
        return list(all_video_data_map.values())

    def choose_thumbnail(self, entry):
        dialog = tk.Toplevel(self.root)
        dialog.title("Choose thumbnail")
        dialog.transient(self.root)
        ttk.Label(dialog, text=entry.title).pack(anchor="w", padx=8, pady=5)
        names = [path.name for path in entry.thumbnail_choices]
        choice = ttk.Combobox(dialog, values=names, state="readonly", width=min(130, max(map(len, names))))
        choice.pack(fill=tk.X, padx=8)
        selected = None

        def confirm():
            nonlocal selected
            if choice.current() >= 0:
                selected = entry.thumbnail_choices[choice.current()]
                dialog.destroy()

        ttk.Button(dialog, text="Use selected image", command=confirm).pack(pady=5)
        dialog.grab_set()
        self.root.wait_window(dialog)
        return selected

    def plan_upload_schedule(self, entries, order):
        start = self.start_ent.get().strip()
        hours = int(self.interval_hour_var.get())
        minutes = int(self.interval_minute_var.get())
        if hours < 0 or not 0 <= minutes < 60:
            raise ValueError("Use nonnegative hours and minutes between 0 and 59.")
        settings = (start, hours, minutes, order)
        selected = set(entries)
        cached_settings, cached_slots = getattr(self, "_upload_plan", (None, {}))
        if cached_settings == settings and selected.issubset(cached_slots):
            slots = {entry: slot for entry, slot in cached_slots.items() if entry in selected}
        else:
            delta = timedelta(hours=hours, minutes=minutes)
            try:
                local_input_to_utc(start)
            except ValueError as exc:
                raise ValueError("Use YYYY-MM-DD HH:MM in local time.") from exc
            if order == "Random":
                random.shuffle(entries)
            utc_slots = step_local_schedule_to_utc(start, len(entries), delta)
            slots = dict(zip(entries, utc_slots))
        now = datetime.now(timezone.utc)
        if any(slot <= now and not entry.scheduled_at for entry, slot in slots.items()):
            raise ValueError("Choose a future first publish time for the selected files.")
        if cached_settings != settings or not selected.issubset(cached_slots):
            self._upload_plan = (settings, slots)
        return {entry: entry.scheduled_at or slot for entry, slot in slots.items()}

    def preview_upload_schedule(self, slots, dry_run, quota_info=None):
        dialog = tk.Toplevel(self.root)
        dialog.title("Batch upload schedule")
        dialog.transient(self.root)
        frame = ttk.Frame(dialog, padding=8)
        frame.pack(fill=tk.BOTH, expand=True)
        if quota_info and quota_info.get("label_text"):
            q_color = {"danger": "#c62828", "warning": "#b26a00"}.get(quota_info.get("severity"), "")
            ttk.Label(frame, text=quota_info["label_text"], foreground=q_color, wraplength=760, justify=tk.LEFT).pack(anchor="w", pady=(0, 6))
        listing = ttk.Treeview(frame, columns=("slot", "file"), show="headings",
                               height=min(16, len(slots)))
        listing.heading("slot", text="Publish time (local)")
        listing.heading("file", text="Video file")
        listing.column("slot", width=220, stretch=False)
        listing.column("file", width=550)
        scroll = ttk.Scrollbar(frame, command=listing.yview)
        listing.configure(yscrollcommand=scroll.set)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        listing.pack(fill=tk.BOTH, expand=True)
        for entry, slot in slots.items():
            listing.insert("", tk.END, values=(format_local_datetime(slot, include_offset=True),
                                                Path(entry.filepath).name))
        accepted = False

        def proceed():
            nonlocal accepted
            accepted = True
            dialog.destroy()

        ttk.Button(dialog, text="Run dry run" if dry_run else "Start scheduled uploads",
                   command=proceed).pack(side=tk.RIGHT, padx=8, pady=6)
        ttk.Button(dialog, text="Cancel", command=dialog.destroy).pack(side=tk.RIGHT)
        dialog.grab_set()
        self.root.wait_window(dialog)
        return accepted

    def start_processing_thread(self):
        selected_iids = self.tree.selection()
        if not selected_iids: return self.update_status("Error: No items selected.")
        self.process_button.config(state=tk.DISABLED)
        order = self.schedule_order_var.get()
        if self.app_mode == "update":
            selected_videos = []
            for iid in selected_iids:
                match = next((vd for vd in self.videos_to_process if isinstance(vd, VideoData) and vd.video_id == iid), None)
                if match: selected_videos.append(match)
            if order == 'File Name (Asc)':
                selected_videos.sort(key=lambda x: str(x.original_upload_filename or x.current_title).lower())
            elif order == 'File Name (Desc)':
                selected_videos.sort(key=lambda x: str(x.original_upload_filename or x.current_title).lower(), reverse=True)
            elif order == 'Random':
                random.shuffle(selected_videos)
            description_override = self.desc_txt.get('1.0', 'end-1c')
            tags_override = self.tags_ent.get()
            displayed = getattr(self, '_displayed_metadata_values', {})
            if description_override == displayed.get('description'): description_override = ''
            if tags_override == displayed.get('tags'): tags_override = ''
            processing_data = {"videos": selected_videos, "start_time_str": self.start_ent.get(), "interval_hours": int(self.interval_hour_var.get()), "interval_mins": int(self.interval_minute_var.get()), "playlist_id": self.playlist_id_var.get().strip(), "is_dry_run": self.dry_run_var.get(), "update_metadata": getattr(self, 'update_metadata_var', tk.BooleanVar(value=True)).get(), "upload_thumbnails": self.update_thumbnails_var.get(), "update_schedule": self.update_schedule_var.get(), "remove_schedule": getattr(self, 'remove_schedule_var', tk.BooleanVar(value=False)).get(), "update_visibility": self.update_visibility_var.get(), "visibility_to_set": self.visibility_choice_var.get(), "notify_subscribers": self.notify_subscribers_var.get(), "category_id": self.dynamic_category_map.get(self.category_var.get()) if self.category_var.get() != "Don't Change" else None, "description_override": description_override, "tags_override": tags_override, "metadata_lang_name": self.metadata_lang_var.get(), "audio_lang_name": self.audio_lang_var.get(), "recording_date": self.recording_date_var.get().strip(), "allow_embedding": self.allow_embedding_var.get(), "public_stats_viewable": self.public_stats_var.get(), "made_for_kids": self.made_for_kids_var.get()}
            quota_info = estimate_batch_quota(
                "update",
                selected_videos,
                scope_label=f"{len(selected_videos)} selected",
                dry_run=processing_data["is_dry_run"],
                update_metadata=processing_data["update_metadata"],
                update_schedule=processing_data["update_schedule"],
                remove_schedule=processing_data["remove_schedule"],
                update_visibility=processing_data["update_visibility"],
                upload_thumbnails=processing_data["upload_thumbnails"],
            )
            if not processing_data["is_dry_run"] and (quota_info["exceeds_shared"] or quota_info["exceeds_uploads"]):
                if not messagebox.askyesno("Quota Warning", quota_info["warning_text"]):
                    self.process_button.config(state=tk.NORMAL)
                    self.update_status("Update cancelled due to quota estimate.")
                    return
            self.update_status("Updating... Check console."); threading.Thread(target=self.run_update_processing, args=(processing_data,), daemon=True).start()
        elif self.app_mode == "upload":
            selected_videos = []
            for iid in selected_iids:
                match = next((ve for ve in self.videos_to_process if isinstance(ve, VideoEntry) and ve.filepath == iid), None)
                if match: selected_videos.append(match)
            if order == 'File Name (Asc)':
                selected_videos.sort(key=lambda x: Path(x.filepath).name.lower())
            elif order == 'File Name (Desc)':
                selected_videos.sort(key=lambda x: Path(x.filepath).name.lower(), reverse=True)
            dry_run = self.dry_run_var.get()
            upload_thumbnails = self.upload_thumbnails_var.get()
            skip_subtitles = self.skip_subs_var.get()
            pool_thumbnails = getattr(self, 'pool_thumbnails_var', tk.BooleanVar(value=False)).get()
            quota_info = estimate_batch_quota(
                "upload",
                selected_videos,
                scope_label=f"{len(selected_videos)} selected",
                dry_run=dry_run,
                update_schedule=self.update_schedule_var.get(),
                upload_thumbnails=upload_thumbnails,
                skip_subtitles=skip_subtitles,
                pool_thumbnails=pool_thumbnails,
            )
            slots = {}
            if self.update_schedule_var.get():
                try:
                    slots = self.plan_upload_schedule(selected_videos, order)
                    if not self.preview_upload_schedule(slots, dry_run, quota_info=quota_info):
                        self.process_button.config(state=tk.NORMAL)
                        return
                    if any(slot <= datetime.now(timezone.utc) and not entry.scheduled_at
                           for entry, slot in slots.items()):
                        raise ValueError("A publish time passed during preview. Choose a future time.")
                except (ValueError, OverflowError) as error:
                    self.update_status(f"Invalid upload schedule: {error}")
                    self.process_button.config(state=tk.NORMAL)
                    return
                selected_videos = list(slots)
            elif order == "Random":
                random.shuffle(selected_videos)
            if upload_thumbnails:
                for entry in selected_videos:
                    if len(entry.thumbnail_choices) > 1 and not entry.thumbnail_path:
                        match = self.choose_thumbnail(entry)
                        if match is None:
                            self.process_button.config(state=tk.NORMAL)
                            self.update_status("Choose a matched thumbnail or uncheck Upload Matched Thumbnails.")
                            return
                        entry.thumbnail_path = str(match)
                        entry.thumbnail_source = match.name
                        self.tree.set(entry.filepath, "thumb_file", match.name)
            if not dry_run and (quota_info["exceeds_shared"] or quota_info["exceeds_uploads"]):
                if not messagebox.askyesno("Quota Warning", quota_info["warning_text"]):
                    self.process_button.config(state=tk.NORMAL)
                    self.update_status("Upload cancelled due to quota estimate.")
                    return
            for entry in selected_videos:
                slot = slots.get(entry)
                entry.publishAt = format_utc_rfc3339(slot) if slot else None
            try:
                max_workers = max(1, min(MAX_PARALLEL_UPLOADS, int(self.parallel_uploads_var.get())))
            except (ValueError, AttributeError):
                max_workers = 1
            job_options = UploadJobOptions(
                video_entries=tuple(selected_videos),
                skip_subtitles=skip_subtitles,
                dry_run=dry_run,
                upload_thumbnails=upload_thumbnails,
                notify_subscribers=self.notify_subscribers_var.get(),
                max_workers=max_workers,
                pool_thumbnails=pool_thumbnails,
            )
            self.upload_running = True
            self.upload_progress.configure(value=0)
            self.upload_progress.pack(fill=tk.X, before=self.process_button)
            self.update_status(f"Preparing file 1 of {len(selected_videos)} • {Path(selected_videos[0].filepath).name}")
            for control in (self.load_for_upload_button, self.load_existing_button, self.select_cred_button, self.parallel_uploads_cb, self.pool_thumbnails_cb, self.move_selected_button):
                control.config(state=tk.DISABLED)
            threading.Thread(target=self.run_upload_processing, args=(job_options,), daemon=True).start()

    def show_batch_summary(self, summary: dict, *, block: bool = True):
        mode_label = "Upload" if summary.get("mode") == "upload" else "Update"
        dry_tag = "Dry Run " if summary.get("dry_run") else ""
        dialog = tk.Toplevel(self.root)
        dialog.title(f"{mode_label} {dry_tag}Summary")
        dialog.transient(self.root)

        outer = ttk.Frame(dialog, padding=10)
        outer.pack(fill=tk.BOTH, expand=True)

        header = ttk.Label(
            outer,
            text=f"{mode_label} {dry_tag}Summary • Duration: {format_duration_compact(summary.get('elapsed_seconds', 0.0))}",
            font=("", 10, "bold"),
        )
        header.pack(anchor="w", pady=(0, 4))

        metrics_lines = format_batch_summary_header_lines(summary)
        ttk.Label(outer, text="\n".join(metrics_lines), justify=tk.LEFT).pack(anchor="w", pady=(0, 8))

        if summary.get("quota_exceeded"):
            ttk.Label(outer, text="Stopped early: YouTube API quota exceeded.", foreground="red").pack(anchor="w", pady=(0, 6))
        elif summary.get("note"):
            ttk.Label(outer, text=summary["note"]).pack(anchor="w", pady=(0, 6))

        items = summary.get("items", [])
        table_frame = ttk.Frame(outer)
        table_frame.pack(fill=tk.BOTH, expand=True)
        listing = ttk.Treeview(
            table_frame,
            columns=("title", "target", "result"),
            show="headings",
            height=min(18, max(4, len(items))),
        )
        listing.heading("title", text="Title / File")
        listing.heading("target", text="Video / Link")
        listing.heading("result", text="Result")
        listing.column("title", width=260)
        listing.column("target", width=230)
        listing.column("result", width=330)
        y_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=listing.yview)
        listing.configure(yscrollcommand=y_scroll.set)
        y_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        listing.pack(fill=tk.BOTH, expand=True)
        for item in items:
            listing.insert("", tk.END, values=(item.get("title", ""), item.get("target", ""), item.get("result", "")))

        btn_frame = ttk.Frame(outer)
        btn_frame.pack(fill=tk.X, pady=(8, 0))
        copy_btn = ttk.Button(btn_frame, text="Copy Summary")

        def copy_summary():
            text = format_batch_summary_text(summary)
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            copy_btn.config(text="Copied!")
            dialog.after(2000, lambda: copy_btn.winfo_exists() and copy_btn.config(text="Copy Summary"))

        copy_btn.config(command=copy_summary)
        copy_btn.pack(side=tk.LEFT)
        ttk.Button(btn_frame, text="Close", command=dialog.destroy).pack(side=tk.RIGHT)

        if block:
            dialog.grab_set()
            self.root.wait_window(dialog)
        return dialog

    def _finish_update_ui(self, summary=None):
        selected = self.tree.selection()
        self.apply_filters()
        if selected:
            valid_iids = [iid for iid in selected if self.tree.exists(iid)]
            if valid_iids:
                self.tree.selection_set(valid_iids)
        self.process_button.config(state=tk.NORMAL)
        status_msg = summary.get("status_line", "Update process complete.") if summary else "Update process complete."
        self.update_status(status_msg)
        if summary:
            self.show_batch_summary(summary)

    def run_update_processing(self, processing_data):
        summary = None
        try:
            if self.service:
                summary = update_videos_on_youtube(self.service, processing_data)
            else:
                self.update_status("Error: Not authenticated.")
        except Exception as e:
            logger.error(f"Overall update process failed: {e}")
            self.update_status("Update process failed.")
        finally:
            self.root.after(100, self._finish_update_ui, summary)

    def run_upload_processing(self, job_options):
        completion_status = "Upload preview complete." if job_options.dry_run else "Upload process complete."
        summary_out = {}
        try:
            if self.service is None and not job_options.dry_run:
                completion_status = "Error: Not authenticated."
                return
            summary = upload_new_videos(
                self.service, job_options.video_entries, job_options.skip_subtitles,
                dry_run=job_options.dry_run,
                upload_thumbnails=job_options.upload_thumbnails,
                notify_subscribers=job_options.notify_subscribers,
                report=self.report_upload,
                summary_out=summary_out,
                max_workers=job_options.max_workers,
                pool_thumbnails=job_options.pool_thumbnails,
            )
            if job_options.dry_run:
                completion_status = summary_out.get("status_line", completion_status)
            else:
                completion_status = summary
        except Exception as e:
            logger.error(f"Overall upload process failed: {e}")
            completion_status = "Upload process failed."
        finally:
            def finish():
                self.upload_running = False
                self.process_button.config(state=tk.NORMAL)
                self.select_cred_button.config(state=tk.NORMAL)
                self.load_for_upload_button.config(state=tk.NORMAL)
                self.load_existing_button.config(state=tk.NORMAL if self.service else tk.DISABLED)
                self._update_ui_states()
                self.upload_progress.pack_forget()
                self.update_status(completion_status)
                self.update_quota_estimate()
                if summary_out:
                    self.show_batch_summary(summary_out)
            self.root.after(0, finish)

    def report_upload(self, entry, message, percent):
        result = entry.upload_result
        link = f"https://youtu.be/{entry.uploaded_video_id}" if entry.uploaded_video_id else ""
        def refresh():
            self._set_status_text(message)
            self.upload_progress.configure(value=percent)
            if self.tree.exists(entry.filepath):
                self.tree.set(entry.filepath, "status", result)
                self.tree.set(entry.filepath, "publish_at", link)
        self.root.after(0, refresh)

    def on_exit(self):
        if self.save_log_var.get():
            with open(LOG_FILE, 'w', encoding='utf-8') as f: f.write("\n".join(log_records))
        self.root.destroy()

def format_duration_compact(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    if seconds < 60:
        return f"{seconds:.1f}s"
    total_secs = int(round(seconds))
    if total_secs < 3600:
        return f"{total_secs // 60}m {total_secs % 60}s"
    return f"{total_secs // 3600}h {(total_secs % 3600) // 60}m {total_secs % 60}s"


def format_batch_summary_header_lines(summary: dict) -> list[str]:
    mode = summary.get("mode", "upload")
    if mode == "upload":
        primary = (
            f"Total: {summary.get('total', 0)}  |  "
            f"{'Planned (Dry Run)' if summary.get('dry_run') else 'Uploaded'}: "
            f"{summary.get('planned', 0) if summary.get('dry_run') else summary.get('succeeded', 0)}  |  "
            f"Scheduled: {summary.get('scheduled', 0)}  |  "
            f"Skipped: {summary.get('skipped', 0)}  |  "
            f"Failed: {summary.get('failed', 0)}"
        )
        attachments = (
            f"Thumbnails — uploaded: {summary.get('thumbnails_uploaded', 0)}, "
            f"failed: {summary.get('thumbnails_failed', 0)}, "
            f"skipped: {summary.get('thumbnails_skipped', 0)}\n"
            f"Subtitles — uploaded: {summary.get('subtitles_uploaded', 0)}, "
            f"failed: {summary.get('subtitles_failed', 0)}, "
            f"skipped: {summary.get('subtitles_skipped', 0)}"
        )
        lines = [primary, attachments]
        if summary.get("schedule_failures") or summary.get("attachment_failures"):
            lines.append(
                f"Schedule failures: {summary.get('schedule_failures', 0)}  |  "
                f"Attachment failures: {summary.get('attachment_failures', 0)}"
            )
        return lines

    primary = (
        f"Total: {summary.get('total', 0)}  |  "
        f"Succeeded: {summary.get('succeeded', 0)}  |  "
        f"Videos Updated: {summary.get('videos_updated', 0)}  |  "
        f"Skipped: {summary.get('skipped', 0)}  |  "
        f"Failed: {summary.get('failed', 0)}"
    )
    thumbs = (
        f"Thumbnails — uploaded: {summary.get('thumbnails_uploaded', 0)}, "
        f"failed: {summary.get('thumbnails_failed', 0)}, "
        f"skipped: {summary.get('thumbnails_skipped', 0)}"
    )
    return [primary, thumbs]


def format_batch_summary_text(summary: dict) -> str:
    mode_label = "Upload" if summary.get("mode") == "upload" else "Update"
    dry_tag = "Dry Run " if summary.get("dry_run") else ""
    lines = [
        f"=== {mode_label} {dry_tag}Summary ({format_duration_compact(summary.get('elapsed_seconds', 0.0))}) ===",
        *format_batch_summary_header_lines(summary),
    ]
    if summary.get("quota_exceeded"):
        lines.append("WARNING: Stopped early due to YouTube API quota exceeded.")
    if summary.get("note"):
        lines.append(f"Note: {summary['note']}")
    items = summary.get("items", [])
    if items:
        lines.append("")
        lines.append("Items:")
        for idx, item in enumerate(items, 1):
            lines.append(f"{idx}. {item.get('title', '')} | {item.get('target', '')} | {item.get('result', '')}")
    return "\n".join(lines)


def update_videos_on_youtube(service, processing_data):
    start_mono = _time.monotonic()
    videos = processing_data["videos"]; is_dry_run = processing_data["is_dry_run"]
    update_metadata = processing_data.get("update_metadata", True)
    upload_thumbnails = processing_data.get("upload_thumbnails", False)
    needs_video_update = bool(
        update_metadata
        or processing_data.get("update_schedule")
        or processing_data.get("remove_schedule")
        or processing_data.get("update_visibility")
    )

    def build_summary(success_count, videos_updated, thumbnails_uploaded, thumbnails_failed, thumbnails_skipped,
                      skipped_videos, failed_videos, items, quota_exceeded=False, note=""):
        elapsed = _time.monotonic() - start_mono
        prefix = "Dry run update" if is_dry_run else "Updated"
        status_line = (
            f"{prefix}: {videos_updated} video(s), {thumbnails_uploaded} thumbnail(s)"
            f" • Failed: {len(failed_videos)} • Skipped: {len(skipped_videos)}"
            f" • {format_duration_compact(elapsed)}"
        )
        if note:
            status_line = f"{note} ({format_duration_compact(elapsed)})"
        return {
            "mode": "update",
            "dry_run": is_dry_run,
            "elapsed_seconds": elapsed,
            "total": len(videos),
            "succeeded": success_count,
            "videos_updated": videos_updated,
            "thumbnails_uploaded": thumbnails_uploaded,
            "thumbnails_failed": thumbnails_failed,
            "thumbnails_skipped": thumbnails_skipped,
            "skipped": len(skipped_videos),
            "failed": len(failed_videos),
            "quota_exceeded": quota_exceeded,
            "note": note,
            "status_line": status_line,
            "items": items,
        }

    if not needs_video_update and not upload_thumbnails:
        logger.warning("No update actions enabled (Metadata, Schedule, Visibility, and Thumbnails are all unchecked).")
        return build_summary(0, 0, 0, 0, 0, [], [], [], note="No update actions enabled.")
    scheduled_utc_slots = []
    if processing_data.get("update_schedule"):
        try:
            delta = timedelta(hours=processing_data["interval_hours"], minutes=processing_data["interval_mins"])
            scheduled_utc_slots = step_local_schedule_to_utc(processing_data["start_time_str"], len(videos), delta)
        except ValueError:
            logger.error("Invalid date format.")
            return build_summary(0, 0, 0, 0, 0, [], [], [], note="Invalid date format.")
    
    success_count = 0; videos_updated = 0
    thumbnails_uploaded = 0; thumbnails_failed = 0; thumbnails_skipped = 0
    failed_videos = []; skipped_videos = []; items = []
    quota_exceeded = False
    
    for i, vd in enumerate(videos):
        target_link = f"https://youtu.be/{vd.video_id}"
        if not needs_video_update:
            thumb_path = getattr(vd, 'thumbnail_file_path', None)
            if not thumb_path:
                logger.info(f"({i+1}/{len(videos)}) Skipping '{vd.current_title}': no matched thumbnail.")
                skipped_videos.append(vd.original_title)
                thumbnails_skipped += 1
                items.append({"title": vd.current_title, "target": target_link, "result": "Skipped (no matched thumbnail)"})
                continue
            try:
                if upload_video_thumbnail(service, vd.video_id, thumb_path, is_dry_run=is_dry_run):
                    success_count += 1
                    thumbnails_uploaded += 1
                    items.append({
                        "title": vd.current_title,
                        "target": target_link,
                        "result": "DRY RUN: Thumbnail ready" if is_dry_run else "Thumbnail uploaded",
                    })
                else:
                    thumbnails_failed += 1
                    failed_videos.append(vd.original_title)
                    items.append({"title": vd.current_title, "target": target_link, "result": "Thumbnail failed (missing/empty/>2MB)"})
            except HttpError as e:
                logger.error(f"FAILED thumbnail upload for '{vd.current_title}': {e.reason}")
                thumbnails_failed += 1
                failed_videos.append(vd.original_title)
                items.append({"title": vd.current_title, "target": target_link, "result": f"Thumbnail failed: {e.reason}"})
                if 'quota' in str(e).lower() or 'quota' in getattr(e, 'reason', '').lower():
                    logger.error("Quota exceeded. Stopping update process.")
                    quota_exceeded = True
                    for rem in videos[i + 1:]:
                        items.append({"title": rem.current_title, "target": f"https://youtu.be/{rem.video_id}", "result": "Not attempted (quota exceeded)"})
                    break
            continue

        # Blank File Safety Guard (only when updating metadata from a local file)
        if update_metadata and vd.description_file_path and not getattr(vd, 'main_json_dict', None):
            if Path(vd.description_file_path).stat().st_size == 0:
                logger.warning(f"SKIPPING '{vd.original_title}': Matched file is blank (0 KB).")
                skipped_videos.append(vd.original_title)
                items.append({"title": vd.current_title, "target": target_link, "result": "Skipped (blank metadata)"})
                continue

        parts, body = [], {'id': vd.video_id}
        display_title = vd.current_title
        if update_metadata:
            try:
                snippet = prepare_update_snippet(vd, processing_data)
            except (ValueError, OSError) as error:
                logger.error("Skipping metadata update for '%s': %s", vd.original_title, error)
                failed_videos.append(vd.original_title)
                items.append({"title": vd.current_title, "target": target_link, "result": f"Metadata error: {error}"})
                continue
            body['snippet'] = snippet; parts.append('snippet')
            display_title = snippet['title']
        
        if update_metadata:
            status = {'publicStatsViewable': processing_data["public_stats_viewable"], 'embeddable': processing_data["allow_embedding"]}
            if processing_data["made_for_kids"] != 'dont_change':
                status['selfDeclaredMadeForKids'] = (processing_data["made_for_kids"] == 'yes')
        else:
            status = {}
            for k in ('embeddable', 'publicStatsViewable', 'selfDeclaredMadeForKids'):
                if k in vd.video_status:
                    status[k] = vd.video_status[k]

        for key in ('license', 'containsSyntheticMedia'):
            if key in vd.video_status:
                status[key] = vd.video_status[key]

        status['privacyStatus'] = vd.video_status.get('privacyStatus', 'private')
        if processing_data["update_schedule"]:
            # YouTube API rejects scheduling for videos that are already public or if the time is in the past.
            target_time = scheduled_utc_slots[i]
            current_privacy = vd.video_status.get('privacyStatus', '')
            if current_privacy == 'public':
                logger.warning(f"Skipping schedule update for '{vd.original_title}' (already {current_privacy}).")
            elif target_time < datetime.now(timezone.utc):
                logger.warning(f"Skipping schedule update for '{vd.original_title}' (calculated local time {format_local_datetime(target_time, include_offset=True)} is in the past).")
            else:
                status['publishAt'] = format_utc_rfc3339(target_time, milliseconds=True)
                status['privacyStatus'] = 'private'
        elif processing_data.get("remove_schedule"):
            status['privacyStatus'] = processing_data["visibility_to_set"] if processing_data["update_visibility"] else vd.video_status.get('privacyStatus', 'private')
        elif processing_data["update_visibility"]: 
            status['privacyStatus'] = processing_data["visibility_to_set"]
        elif vd.video_status.get('publishAt'):
            status['publishAt'] = vd.video_status['publishAt']
            
        body['status'] = status; parts.append('status')
        
        if is_dry_run:
            publish_local = format_local_datetime(status['publishAt'], include_offset=True) if status.get('publishAt') else None
            logger.info(f"DRY RUN ({i+1}/{len(videos)}): '{vd.original_title}' -> parts={','.join(parts)}, privacyStatus={status.get('privacyStatus')}, publishAt_local={publish_local}")
            item_parts = [f"DRY RUN: parts={','.join(parts)}, privacy={status.get('privacyStatus')}"]
            if processing_data["update_schedule"] and publish_local:
                item_parts.append(f"Scheduled {publish_local}")
            if upload_thumbnails:
                if getattr(vd, 'thumbnail_file_path', None):
                    if upload_video_thumbnail(service, vd.video_id, vd.thumbnail_file_path, is_dry_run=True):
                        thumbnails_uploaded += 1
                        item_parts.append("Thumbnail ready")
                    else:
                        thumbnails_failed += 1
                        item_parts.append("Thumbnail invalid")
                else:
                    thumbnails_skipped += 1
                    item_parts.append("Thumbnail skipped")
            videos_updated += 1
            success_count += 1
            items.append({"title": display_title, "target": target_link, "result": ", ".join(item_parts)})
            continue
        try:
            service.videos().update(part=",".join(parts), body=body).execute()
            vd.video_status['privacyStatus'] = status['privacyStatus']
            if 'publishAt' in status:
                vd.video_status['publishAt'] = status['publishAt']
            else:
                vd.video_status.pop('publishAt', None)
            if 'snippet' in body:
                vd.video_snippet.update(deepcopy(body['snippet']))
                vd.current_title = body['snippet']['title']
                vd.current_description = body['snippet'].get('description', '')
                vd.current_tags = body['snippet'].get('tags', [])
                vd.current_category_id = body['snippet']['categoryId']
            videos_updated += 1
            publish_local = format_local_datetime(status['publishAt'], include_offset=True) if (processing_data["update_schedule"] and status.get('publishAt')) else None
            if publish_local:
                logger.info(f"({i+1}/{len(videos)}) Updated '{display_title}' (parts={','.join(parts)}, privacy={status.get('privacyStatus')}, schedule={publish_local}).")
                item_parts = [f"Updated ({','.join(parts)})", f"Scheduled {publish_local}"]
            else:
                logger.info(f"({i+1}/{len(videos)}) Updated '{display_title}' (parts={','.join(parts)}, privacy={status.get('privacyStatus')}).")
                item_parts = [f"Updated ({','.join(parts)})"]
            item_ok = True
            if upload_thumbnails:
                thumb_path = getattr(vd, 'thumbnail_file_path', None)
                if thumb_path:
                    try:
                        if upload_video_thumbnail(service, vd.video_id, thumb_path, is_dry_run=False):
                            thumbnails_uploaded += 1
                            item_parts.append("Thumbnail uploaded")
                        else:
                            item_ok = False
                            thumbnails_failed += 1
                            failed_videos.append(vd.original_title)
                            item_parts.append("Thumbnail failed (missing/empty/>2MB)")
                    except HttpError as te:
                        item_ok = False
                        thumbnails_failed += 1
                        failed_videos.append(vd.original_title)
                        item_parts.append(f"Thumbnail failed: {te.reason}")
                        logger.error(f"FAILED thumbnail upload for '{display_title}': {te.reason}")
                        items.append({"title": display_title, "target": target_link, "result": ", ".join(item_parts)})
                        if 'quota' in str(te).lower() or 'quota' in getattr(te, 'reason', '').lower():
                            logger.error("Quota exceeded. Stopping update process.")
                            quota_exceeded = True
                            for rem in videos[i + 1:]:
                                items.append({"title": rem.current_title, "target": f"https://youtu.be/{rem.video_id}", "result": "Not attempted (quota exceeded)"})
                            break
                        continue
                else:
                    thumbnails_skipped += 1
                    item_parts.append("Thumbnail skipped")
            if item_ok:
                success_count += 1
            items.append({"title": display_title, "target": target_link, "result": ", ".join(item_parts)})
        except HttpError as e:
            logger.error(f"FAILED update: {e.reason}")
            failed_videos.append(vd.original_title)
            items.append({"title": display_title, "target": target_link, "result": f"Failed: {e.reason}"})
            if 'quota' in str(e).lower() or 'quota' in getattr(e, 'reason', '').lower():
                logger.error("Quota exceeded. Stopping update process.")
                quota_exceeded = True
                for rem in videos[i + 1:]:
                    items.append({"title": rem.current_title, "target": f"https://youtu.be/{rem.video_id}", "result": "Not attempted (quota exceeded)"})
                break

    summary = build_summary(
        success_count, videos_updated,
        thumbnails_uploaded, thumbnails_failed, thumbnails_skipped,
        skipped_videos, failed_videos, items, quota_exceeded=quota_exceeded,
    )
    logger.info("\n--- Update Process Summary ---")
    logger.info(f"Total processed: {len(videos)} (Duration: {format_duration_compact(summary['elapsed_seconds'])})")
    logger.info(f"Successfully completed: {success_count} (Videos updated: {videos_updated}, Thumbnails uploaded: {thumbnails_uploaded})")
    if thumbnails_failed: logger.error(f"Thumbnails failed: {thumbnails_failed}")
    if skipped_videos: logger.info(f"Skipped: {len(skipped_videos)}")
    if failed_videos:
        logger.error(f"Failed updates: {len(failed_videos)}")
        for fv in failed_videos: logger.error(f"  - {fv}")
    logger.info("------------------------------")
    return summary

class _FastUploadHTTPAdapter(requests.adapters.HTTPAdapter):
    """HTTPAdapter with a large socket write blocksize for high-throughput media streaming."""

    def init_poolmanager(self, connections, maxsize, block=False, **pool_kwargs):
        pool_kwargs["blocksize"] = UPLOAD_SOCKET_BLOCKSIZE
        return super().init_poolmanager(connections, maxsize, block=block, **pool_kwargs)


def _create_upload_session() -> requests.Session:
    session = requests.Session()
    adapter = _FastUploadHTTPAdapter(pool_connections=4, pool_maxsize=4)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


class _RequestsHttpResp(dict):
    """Minimal httplib2-compatible response wrapper for googleapiclient HttpError."""

    def __init__(self, resp):
        super().__init__({k.lower(): v for k, v in resp.headers.items()})
        self.status = int(resp.status_code)
        self.reason = resp.reason or ""


def _raise_requests_http_error(resp):
    raise HttpError(_RequestsHttpResp(resp), resp.content)


def _get_valid_bearer_token(creds, auth_lock, *, force_refresh=False) -> str:
    lock_ctx = auth_lock if auth_lock is not None else nullcontext()
    with lock_ctx:
        if force_refresh or not getattr(creds, "valid", False) or not getattr(creds, "token", None):
            creds.refresh(Request())
            if Path(TOKEN_FILE).exists() and hasattr(creds, "to_json"):
                try:
                    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
                        f.write(creds.to_json())
                except OSError:
                    pass
        return creds.token


class _ProgressFileSlice:
    """Sized file-slice reader that reports throttled byte progress and throughput."""

    def __init__(self, fh, offset, length, total, start_mono, on_progress, min_interval=0.2):
        self._fh = fh
        self._offset = offset
        self._length = length
        self._remaining = length
        self._total = total
        self._start_mono = start_mono
        self._on_progress = on_progress
        self._min_interval = min_interval
        self._last_report = 0.0
        self._fh.seek(offset)

    def __len__(self):
        return self._length

    def read(self, size=-1):
        if self._remaining <= 0:
            return b""
        to_read = self._remaining if (size is None or size < 0) else min(size, self._remaining)
        data = self._fh.read(to_read)
        if not data:
            self._remaining = 0
            return b""
        self._remaining -= len(data)
        sent = self._offset + (self._length - self._remaining)
        now = _time.monotonic()
        if self._on_progress and (self._remaining == 0 or (now - self._last_report) >= self._min_interval):
            self._last_report = now
            speed = sent / max(now - self._start_mono, 1e-6)
            self._on_progress(sent, self._total, speed)
        return data


def _parse_range_next_offset(range_header: str | None, fallback: int) -> int:
    if not range_header:
        return fallback
    match = re.search(r'bytes=\d+-(\d+)', range_header)
    return int(match.group(1)) + 1 if match else fallback


def _query_resumable_offset(session, upload_url, total, token, timeout):
    resp = session.put(
        upload_url,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Length": "0",
            "Content-Range": f"bytes */{total}",
        },
        timeout=timeout,
    )
    if resp.status_code in (200, 201):
        return ("complete", resp.json()["id"])
    if resp.status_code == 308:
        return ("offset", _parse_range_next_offset(resp.headers.get("Range"), 0))
    if resp.status_code == 401:
        return ("unauthorized", 0)
    _raise_requests_http_error(resp)


def _stream_resumable_upload(
    creds,
    filepath,
    body,
    notify_subscribers,
    on_progress,
    *,
    auth_lock=None,
    chunk_bytes=UPLOAD_STREAM_CHUNK_BYTES,
    session=None,
    upload_endpoint=YOUTUBE_RESUMABLE_UPLOAD_URL,
    max_retries=UPLOAD_MAX_RETRIES,
    backoff_base=1.0,
):
    total = Path(filepath).stat().st_size
    if total <= 0:
        raise ValueError(f"Video file '{filepath}' is empty.")
    mime_type = mimetypes.guess_type(str(filepath))[0] or "application/octet-stream"
    own_session = session is None
    active_session = session or _create_upload_session()
    timeout = (API_TIMEOUT_SECONDS, max(API_TIMEOUT_SECONDS, 300))

    try:
        params = {
            "uploadType": "resumable",
            "part": "snippet,status",
            "notifySubscribers": "true" if notify_subscribers else "false",
        }
        payload_bytes = json.dumps(body).encode("utf-8")
        token = _get_valid_bearer_token(creds, auth_lock)
        init_headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(total),
            "X-Upload-Content-Type": mime_type,
        }
        resp = active_session.post(upload_endpoint, params=params, headers=init_headers, data=payload_bytes, timeout=timeout)
        if resp.status_code == 401:
            token = _get_valid_bearer_token(creds, auth_lock, force_refresh=True)
            init_headers["Authorization"] = f"Bearer {token}"
            resp = active_session.post(upload_endpoint, params=params, headers=init_headers, data=payload_bytes, timeout=timeout)
        if not (200 <= resp.status_code < 300):
            _raise_requests_http_error(resp)
        upload_url = resp.headers.get("Location")
        if not upload_url:
            raise RuntimeError("YouTube resumable upload initiation did not return a Location header.")

        start_mono = _time.monotonic()
        offset = 0
        retries = 0
        with open(filepath, "rb") as fh:
            while offset < total:
                chunk_len = min(chunk_bytes, total - offset)
                end = offset + chunk_len - 1
                token = _get_valid_bearer_token(creds, auth_lock)
                slice_reader = _ProgressFileSlice(fh, offset, chunk_len, total, start_mono, on_progress)
                put_headers = {
                    "Authorization": f"Bearer {token}",
                    "Content-Length": str(chunk_len),
                    "Content-Range": f"bytes {offset}-{end}/{total}",
                    "Content-Type": mime_type,
                }
                try:
                    resp = active_session.put(upload_url, headers=put_headers, data=slice_reader, timeout=timeout)
                    if resp.status_code in (200, 201):
                        return resp.json()["id"]
                    if resp.status_code == 308:
                        offset = _parse_range_next_offset(resp.headers.get("Range"), end + 1)
                        retries = 0
                        continue
                    if resp.status_code == 401:
                        if retries >= max_retries:
                            _raise_requests_http_error(resp)
                        retries += 1
                        token = _get_valid_bearer_token(creds, auth_lock, force_refresh=True)
                        state, val = _query_resumable_offset(active_session, upload_url, total, token, timeout)
                        if state == "complete":
                            return val
                        if state == "offset":
                            offset = val
                        continue
                    if resp.status_code in (429, 500, 502, 503, 504):
                        if retries >= max_retries:
                            _raise_requests_http_error(resp)
                        retries += 1
                        _time.sleep(backoff_base * (2 ** (retries - 1)))
                        try:
                            token = _get_valid_bearer_token(creds, auth_lock)
                            state, val = _query_resumable_offset(active_session, upload_url, total, token, timeout)
                            if state == "complete":
                                return val
                            if state == "unauthorized":
                                token = _get_valid_bearer_token(creds, auth_lock, force_refresh=True)
                                state, val = _query_resumable_offset(active_session, upload_url, total, token, timeout)
                                if state == "complete":
                                    return val
                            if state == "offset":
                                offset = val
                        except requests.RequestException:
                            pass
                        continue
                    _raise_requests_http_error(resp)
                except requests.RequestException:
                    if retries >= max_retries:
                        raise
                    retries += 1
                    _time.sleep(backoff_base * (2 ** (retries - 1)))
                    try:
                        token = _get_valid_bearer_token(creds, auth_lock)
                        state, val = _query_resumable_offset(active_session, upload_url, total, token, timeout)
                        if state == "complete":
                            return val
                        if state == "offset":
                            offset = val
                    except requests.RequestException:
                        pass
        raise RuntimeError(f"Resumable upload ended before server returned video ID for '{filepath}'.")
    finally:
        if own_session:
            active_session.close()


def transfer_video(service, entry, body, notify_subscribers, show, *, auth_lock=None, service_lock=None, on_bytes=None):
    total = Path(entry.filepath).stat().st_size
    entry.upload_result = "Uploading video • 0%"
    show("Uploading video • 0%", 0)
    creds = getattr(getattr(service, '_http', None), 'credentials', None)
    if creds is not None and hasattr(creds, 'token') and callable(getattr(creds, 'refresh', None)):
        def handle_progress(sent, tot, speed_bps):
            percent = 100.0 * sent / max(tot, 1)
            mbps = speed_bps / (1024 * 1024)
            entry.upload_result = f"Uploading {percent:.0f}% • {mbps:.1f} MB/s"
            if on_bytes:
                on_bytes(sent, tot, mbps)
            else:
                show(f"Uploading • {percent:.0f}% • {sent:,} / {total:,} bytes ({mbps:.1f} MB/s)", percent)
        return _stream_resumable_upload(
            creds,
            entry.filepath,
            body,
            notify_subscribers,
            handle_progress,
            auth_lock=auth_lock,
        )

    lock_ctx = service_lock if service_lock is not None else nullcontext()
    media = MediaFileUpload(entry.filepath, chunksize=UPLOAD_STREAM_CHUNK_BYTES, resumable=True)
    start_mono = _time.monotonic()
    try:
        with lock_ctx:
            req = service.videos().insert(part='snippet,status', body=body, media_body=media,
                                          notifySubscribers=bool(notify_subscribers))
        resp = None
        while resp is None:
            with lock_ctx:
                progress, resp = req.next_chunk()
            if progress is not None:
                sent = progress.resumable_progress
                percent = 100 * sent / max(total, 1)
                mbps = (sent / max(_time.monotonic() - start_mono, 1e-6)) / (1024 * 1024)
                entry.upload_result = f"Uploading {percent:.0f}% • {mbps:.1f} MB/s"
                if on_bytes:
                    on_bytes(sent, total, mbps)
                else:
                    show(f"Uploading • {percent:.0f}% • {sent:,} / {total:,} bytes", percent)
        return resp["id"]
    finally:
        media.stream().close()


def upload_caption(service, video_id, path, language):
    media = MediaFileUpload(path, mimetype="application/octet-stream", resumable=False)
    try:
        service.captions().insert(
            part="snippet",
            body={"snippet": {"videoId": video_id, "language": language, "name": "Subtitles"}},
            media_body=media,
        ).execute()
    finally:
        media.stream().close()


def _finalize_pending_thumbnail(entry, outcomes, thumb_idx, label, message, report):
    entry.upload_result = ", ".join(outcomes)
    logger.info(f"https://youtu.be/{entry.uploaded_video_id} • {entry.upload_result}")
    if report:
        report(entry, f"{message} • {label}", 100)


def _upload_pending_thumbnail(service, entry, outcomes, thumb_idx, label, report, *, service_lock=None) -> tuple[int, bool]:
    if report:
        report(entry, f"Uploading thumbnail • {label}", 100)
    hit_quota = False
    try:
        lock_ctx = service_lock if service_lock is not None else nullcontext()
        with lock_ctx:
            ok = upload_video_thumbnail(service, entry.uploaded_video_id, entry.thumbnail_path)
        if not ok:
            raise ValueError("Image is missing, empty, or exceeds the size limit")
        entry.uploaded_attachments.add("Thumbnail")
        outcomes[thumb_idx] = "Thumbnail uploaded"
        failures = 0
    except Exception as error:
        failures = 1
        hit_quota = _is_quota_error(error)
        logger.error(f"Thumbnail failed for https://youtu.be/{entry.uploaded_video_id}: {error}")
        outcomes[thumb_idx] = "Thumbnail failed"
    _finalize_pending_thumbnail(entry, outcomes, thumb_idx, label, ", ".join(outcomes), report)
    return failures, hit_quota


def _abort_remaining_thumbnails(jobs, report) -> int:
    failures = 0
    for entry, outcomes, thumb_idx, label in jobs:
        outcomes[thumb_idx] = "Thumbnail failed"
        failures += 1
        _finalize_pending_thumbnail(entry, outcomes, thumb_idx, label, ", ".join(outcomes), report)
    return failures


def poll_and_upload_thumbnails(service, pending_thumbnails, report=None, *, poll_interval=10.0, timeout_seconds=300.0, service_lock=None, stop_event=None) -> int:
    """Wait until YouTube finishes processing uploaded videos before setting custom thumbnails."""
    if not pending_thumbnails:
        return 0
    failures = 0
    remaining = list(pending_thumbnails)
    start_mono = _time.monotonic()
    deadline = start_mono + timeout_seconds
    lock_ctx = service_lock if service_lock is not None else nullcontext()

    while remaining:
        if stop_event is not None and stop_event.is_set():
            failures += _abort_remaining_thumbnails(remaining, report)
            return failures

        item_map = {}
        list_supported = False
        try:
            with lock_ctx:
                videos_resource = service.videos()
                list_method = getattr(videos_resource, "list", None)
                if callable(list_method):
                    for idx in range(0, len(remaining), 50):
                        batch_ids = [entry.uploaded_video_id for entry, _, _, _ in remaining[idx:idx + 50]]
                        resp = list_method(part="processingDetails", id=",".join(batch_ids)).execute()
                        if isinstance(resp, dict) and "items" in resp:
                            list_supported = True
                            for item in resp.get("items", []):
                                if isinstance(item, dict) and "id" in item:
                                    item_map[item["id"]] = item
        except Exception as exc:
            if _is_quota_error(exc):
                logger.error("Quota exceeded while checking processing status. Stopping remaining thumbnails.")
                if stop_event is not None:
                    stop_event.set()
                failures += _abort_remaining_thumbnails(remaining, report)
                return failures
            logger.warning(f"Could not poll processingDetails ({exc}); attempting thumbnail uploads directly.")
            list_supported = False

        if not list_supported:
            for pos, job in enumerate(remaining):
                if stop_event is not None and stop_event.is_set():
                    failures += _abort_remaining_thumbnails(remaining[pos:], report)
                    return failures
                entry, outcomes, thumb_idx, label = job
                fail_inc, hit_quota = _upload_pending_thumbnail(service, entry, outcomes, thumb_idx, label, report, service_lock=service_lock)
                failures += fail_inc
                if hit_quota:
                    logger.error("Quota exceeded during thumbnail upload. Stopping remaining thumbnails.")
                    if stop_event is not None:
                        stop_event.set()
                    failures += _abort_remaining_thumbnails(remaining[pos + 1:], report)
                    return failures
            return failures

        still_waiting = []
        for pos, job in enumerate(remaining):
            if stop_event is not None and stop_event.is_set():
                failures += _abort_remaining_thumbnails(still_waiting + remaining[pos:], report)
                return failures
            entry, outcomes, thumb_idx, label = job
            item = item_map.get(entry.uploaded_video_id)
            if item is not None:
                if "processingDetails" not in item:
                    proc_status = "succeeded"
                else:
                    proc_status = (item.get("processingDetails") or {}).get("processingStatus")
            else:
                proc_status = "processing"

            if proc_status in (None, "succeeded"):
                fail_inc, hit_quota = _upload_pending_thumbnail(service, entry, outcomes, thumb_idx, label, report, service_lock=service_lock)
                failures += fail_inc
                if hit_quota:
                    logger.error("Quota exceeded during thumbnail upload. Stopping remaining thumbnails.")
                    if stop_event is not None:
                        stop_event.set()
                    failures += _abort_remaining_thumbnails(still_waiting + remaining[pos + 1:], report)
                    return failures
            elif proc_status in ("failed", "terminated"):
                failures += 1
                outcomes[thumb_idx] = "Thumbnail failed"
                logger.error(f"Thumbnail failed for https://youtu.be/{entry.uploaded_video_id}: YouTube processing status '{proc_status}'")
                _finalize_pending_thumbnail(entry, outcomes, thumb_idx, label, entry.upload_result or ", ".join(outcomes), report)
            else:
                still_waiting.append(job)

        if not still_waiting:
            break

        now_mono = _time.monotonic()
        if now_mono >= deadline:
            for pos, job in enumerate(still_waiting):
                entry, outcomes, thumb_idx, label = job
                logger.warning(f"Timed out after {timeout_seconds:.0f}s waiting for YouTube processing on {entry.uploaded_video_id}; attempting thumbnail upload anyway.")
                fail_inc, hit_quota = _upload_pending_thumbnail(service, entry, outcomes, thumb_idx, label, report, service_lock=service_lock)
                failures += fail_inc
                if hit_quota:
                    logger.error("Quota exceeded during thumbnail upload. Stopping remaining thumbnails.")
                    if stop_event is not None:
                        stop_event.set()
                    failures += _abort_remaining_thumbnails(still_waiting[pos + 1:], report)
                    return failures
            break

        elapsed = int(now_mono - start_mono)
        for entry, _, _, label in still_waiting:
            if report:
                report(entry, f"Waiting for YouTube processing ({elapsed}s) • {label}", 100)
        _time.sleep(min(poll_interval, max(0.0, deadline - _time.monotonic())))
        remaining = still_waiting

    return failures


def upload_new_videos(service, video_entries, skip_subtitles, move_files=False, *, dry_run=False, legacy_tag_cleanup=False, upload_thumbnails=False, notify_subscribers=False, report=None, summary_out=None, max_workers=1, pool_thumbnails=False):
    if service is None and not dry_run:
        raise ValueError("Not authenticated.")
    # The legacy move_files argument is accepted for callers that still pass it.
    start_mono = _time.monotonic()
    schedule_failures = 0
    attachment_failures = 0
    success_count = 0; planned_count = 0; failed_videos = []; skipped_videos = []
    pending_thumbnails = []
    quota_exceeded = False
    records = [None] * len(video_entries)

    workers = 1 if dry_run else max(1, min(int(max_workers or 1), len(video_entries) or 1))
    state_lock = threading.Lock()
    auth_lock = threading.Lock()
    service_lock = threading.Lock()
    stop_event = threading.Event()
    entry_sizes = {e: (Path(e.filepath).stat().st_size if Path(e.filepath).is_file() else 0) for e in video_entries}
    entry_sent_bytes = {e: 0 for e in video_entries}
    total_batch_bytes = max(sum(entry_sizes.values()), 1)
    active_entries = set()
    completed_count = 0

    def process_entry(index, e):
        nonlocal schedule_failures, attachment_failures, success_count, planned_count, quota_exceeded, completed_count
        if stop_event.is_set():
            records[index - 1] = {"entry": e, "outcomes": None, "result": "Not attempted (quota exceeded)"}
            return

        label = f"File {index} of {len(video_entries)} • {Path(e.filepath).name}"

        def report_aggregate(target_entry, fallback_stage, fallback_percent):
            if not report:
                return
            if workers <= 1:
                report(target_entry, f"{fallback_stage} • {label}", fallback_percent)
                return
            with state_lock:
                agg_sent = sum(entry_sent_bytes.values())
                agg_pct = min(100.0, 100.0 * agg_sent / total_batch_bytes)
                agg_mbps = (agg_sent / (1024 * 1024)) / max(_time.monotonic() - start_mono, 1e-6)
                active_n = len(active_entries)
                done_n = completed_count
            if active_n:
                msg = f"Uploading {active_n} active ({done_n}/{len(video_entries)} done) • {agg_pct:.0f}% • {agg_mbps:.1f} MB/s"
            else:
                msg = f"{fallback_stage} ({done_n}/{len(video_entries)} done) • {agg_pct:.0f}%"
            report(target_entry, msg, agg_pct)

        def show(stage, percent=0):
            report_aggregate(e, stage, percent)

        def on_bytes(sent, tot, file_mbps):
            if workers > 1:
                with state_lock:
                    entry_sent_bytes[e] = sent
            report_aggregate(e, f"Uploading • {100 * sent / max(tot, 1):.0f}%", 100 * sent / max(tot, 1))

        show("Preparing")
        try:
            if not e.uploaded_video_id and e.description_file_path and Path(e.description_file_path).stat().st_size == 0:
                logger.warning(f"SKIPPING upload of {e.filepath}: Metadata file is blank.")
                e.upload_result = "Skipped (blank metadata)"
                with state_lock:
                    entry_sent_bytes[e] = entry_sizes.get(e, 0)
                    skipped_videos.append(e.title)
                    completed_count += 1
                show(e.upload_result)
                records[index - 1] = {"entry": e, "outcomes": None, "result": e.upload_result}
                return
            if getattr(e, 'metadata_error', None):
                raise ValueError(e.metadata_error)
            snippet = {
                'title': validate_title(e.title),
                'description': sanitize_description(e.description),
                'categoryId': e.categoryId,
                'tags': prepare_tags(e.tags, legacy_cleanup=legacy_tag_cleanup),
            }
            status_body = {'privacyStatus': 'private', 'selfDeclaredMadeForKids': e.madeForKids}
            inline_schedule_target = None
            inline_schedule_missed = False
            if not e.uploaded_video_id and not e.scheduled_at and e.publishAt:
                try:
                    target = parse_iso_to_utc(e.publishAt)
                except ValueError as err:
                    raise ValueError(f"Invalid publishAt timestamp '{e.publishAt}': {err}") from err
                if target > datetime.now(timezone.utc):
                    # Fold future publishAt into videos.insert to save a 50-unit videos.update call.
                    status_body['publishAt'] = e.publishAt
                    inline_schedule_target = target
                else:
                    inline_schedule_missed = True

            body = {'snippet': snippet, 'status': status_body}
            logger.debug("Prepared upload body for %s: %s", e.filepath, body)
            if dry_run:
                planned_local = format_local_datetime(e.publishAt, include_offset=True) if e.publishAt else None
                logger.info(
                    "DRY RUN: file=%s | metadata=%s | thumbnail=%s | tags=%s | part=snippet,status | categoryId=%s | status=%s | planned_publish_local=%s | notifySubscribers=%s | skip_subtitles=%s | upload_thumbnails=%s | pool_thumbnails=%s",
                    e.filepath, e.description_file_path or e.description_source,
                    getattr(e, 'thumbnail_path', None) or getattr(e, 'thumbnail_source', 'None'),
                    snippet['tags'], snippet['categoryId'], body['status'], planned_local, bool(notify_subscribers), skip_subtitles, upload_thumbnails, pool_thumbnails,
                )
                with state_lock:
                    planned_count += 1
                thumb_flag = "yes" if upload_thumbnails and getattr(e, 'thumbnail_path', None) else "no"
                sub_flag = "yes" if not skip_subtitles and getattr(e, 'subtitle_path', None) else "no"
                records[index - 1] = {"entry": e, "outcomes": None, "result": f"DRY RUN • Thumbnail: {thumb_flag}, Subtitles: {sub_flag}"}
                return

            with state_lock:
                active_entries.add(e)
            try:
                if not e.uploaded_video_id:
                    e.uploaded_video_id = transfer_video(
                        service, e, body, notify_subscribers, show,
                        auth_lock=auth_lock, service_lock=service_lock,
                        on_bytes=on_bytes if workers > 1 else None,
                    )
                    if inline_schedule_target is not None:
                        e.scheduled_at = inline_schedule_target
                    with state_lock:
                        success_count += 1
                    logger.info(f"Uploaded: https://youtu.be/{e.uploaded_video_id}")
            finally:
                with state_lock:
                    active_entries.discard(e)
                    entry_sent_bytes[e] = entry_sizes.get(e, 0)

            e.upload_result = "Video uploaded"
            show(e.upload_result, 100)
            outcomes = []
            if e.scheduled_at:
                outcomes.append(f"Scheduled {format_local_datetime(e.scheduled_at, include_offset=True)}")
            elif inline_schedule_missed:
                with state_lock:
                    schedule_failures += 1
                outcomes.append("Needs rescheduling")
                logger.error(f"Needs rescheduling: https://youtu.be/{e.uploaded_video_id}: Publish time passed before upload")
            elif e.publishAt:
                show("Applying schedule", 100)
                try:
                    target = parse_iso_to_utc(e.publishAt)
                    if target <= datetime.now(timezone.utc):
                        raise ValueError("Publish time passed before scheduling")
                    status = {**body["status"], "publishAt": e.publishAt}
                    with service_lock:
                        service.videos().update(part="status", body={
                            "id": e.uploaded_video_id, "status": status,
                        }).execute()
                    e.scheduled_at = target
                    outcomes.append(f"Scheduled {format_local_datetime(target, include_offset=True)}")
                except Exception as error:
                    with state_lock:
                        schedule_failures += 1
                        if _is_quota_error(error):
                            quota_exceeded = True
                            stop_event.set()
                    outcomes.append("Needs rescheduling")
                    logger.error(f"Needs rescheduling: https://youtu.be/{e.uploaded_video_id}: {error}")

            per_video_thumb_idx = None
            if "Thumbnail" in e.uploaded_attachments:
                outcomes.append("Thumbnail uploaded")
            elif not upload_thumbnails or not e.thumbnail_path:
                outcomes.append("Thumbnail skipped")
            else:
                try:
                    _validate_local_thumbnail_file(e.thumbnail_path)
                    if stop_event.is_set():
                        with state_lock:
                            attachment_failures += 1
                        outcomes.append("Thumbnail failed")
                    else:
                        thumb_idx = len(outcomes)
                        outcomes.append("Thumbnail queued (waiting for processing)")
                        if pool_thumbnails:
                            with state_lock:
                                pending_thumbnails.append((e, outcomes, thumb_idx, label))
                        else:
                            per_video_thumb_idx = thumb_idx
                except Exception as error:
                    with state_lock:
                        attachment_failures += 1
                    logger.error(f"Thumbnail failed for https://youtu.be/{e.uploaded_video_id}: {error}")
                    outcomes.append("Thumbnail failed")

            if "Subtitles" in e.uploaded_attachments:
                outcomes.append("Subtitles uploaded")
            elif skip_subtitles or not e.subtitle_path:
                outcomes.append("Subtitles skipped")
            elif stop_event.is_set():
                with state_lock:
                    attachment_failures += 1
                outcomes.append("Subtitles failed")
            else:
                show("Uploading subtitles", 100)
                try:
                    with service_lock:
                        upload_caption(service, e.uploaded_video_id, e.subtitle_path, e.videoLanguage)
                    e.uploaded_attachments.add("Subtitles")
                    outcomes.append("Subtitles uploaded")
                except Exception as error:
                    with state_lock:
                        attachment_failures += 1
                        if _is_quota_error(error):
                            if not quota_exceeded:
                                logger.error("Quota exceeded during subtitle upload. Stopping remaining operations.")
                            quota_exceeded = True
                            stop_event.set()
                    logger.error(f"Subtitles failed for https://youtu.be/{e.uploaded_video_id}: {error}")
                    outcomes.append("Subtitles failed")

            if per_video_thumb_idx is not None:
                e.upload_result = ", ".join(outcomes)
                if stop_event.is_set():
                    outcomes[per_video_thumb_idx] = "Thumbnail failed"
                    with state_lock:
                        attachment_failures += 1
                else:
                    thumb_fail = poll_and_upload_thumbnails(
                        service,
                        [(e, outcomes, per_video_thumb_idx, label)],
                        report=report,
                        service_lock=service_lock,
                        stop_event=stop_event,
                    )
                    with state_lock:
                        attachment_failures += thumb_fail
                        if stop_event.is_set():
                            quota_exceeded = True

            e.upload_result = ", ".join(outcomes)
            logger.info(f"https://youtu.be/{e.uploaded_video_id} • {e.upload_result}")
            with state_lock:
                completed_count += 1
            show(e.upload_result, 100)
            records[index - 1] = {"entry": e, "outcomes": outcomes, "result": ""}
        except Exception as ex:
            e.upload_result = f"Upload failed: {ex}"
            logger.error(e.upload_result)
            with state_lock:
                entry_sent_bytes[e] = entry_sizes.get(e, 0)
                failed_videos.append(e.title)
                completed_count += 1
                if _is_quota_error(ex):
                    if not quota_exceeded:
                        logger.error("Quota exceeded. Stopping upload process.")
                    quota_exceeded = True
                    stop_event.set()
            show(e.upload_result)
            records[index - 1] = {"entry": e, "outcomes": None, "result": e.upload_result}

    if workers == 1:
        for index, e in enumerate(video_entries, 1):
            if stop_event.is_set():
                records[index - 1] = {"entry": e, "outcomes": None, "result": "Not attempted (quota exceeded)"}
                continue
            process_entry(index, e)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(process_entry, index, e) for index, e in enumerate(video_entries, 1)]
            for fut in futures:
                fut.result()

    for idx, rec in enumerate(records):
        if rec is None:
            records[idx] = {"entry": video_entries[idx], "outcomes": None, "result": "Not attempted (quota exceeded)"}

    if pending_thumbnails:
        if quota_exceeded or stop_event.is_set():
            attachment_failures += _abort_remaining_thumbnails(pending_thumbnails, report)
        else:
            attachment_failures += poll_and_upload_thumbnails(
                service,
                pending_thumbnails,
                report=report,
                service_lock=service_lock,
                stop_event=stop_event,
            )
            if stop_event.is_set():
                quota_exceeded = True

    scheduled_count = 0
    thumbs_up = thumbs_fail = thumbs_skip = 0
    subs_up = subs_fail = subs_skip = 0
    items = []
    for rec in records:
        ent = rec["entry"]
        outcomes_list = rec["outcomes"]
        if outcomes_list is not None:
            for token in outcomes_list:
                if token.startswith("Scheduled "):
                    scheduled_count += 1
                elif token == "Thumbnail uploaded":
                    thumbs_up += 1
                elif token == "Thumbnail failed":
                    thumbs_fail += 1
                elif token == "Thumbnail skipped":
                    thumbs_skip += 1
                elif token == "Subtitles uploaded":
                    subs_up += 1
                elif token == "Subtitles failed":
                    subs_fail += 1
                elif token == "Subtitles skipped":
                    subs_skip += 1
            row_result = ", ".join(outcomes_list)
        else:
            row_result = rec["result"] or ent.upload_result
        target_display = f"https://youtu.be/{ent.uploaded_video_id}" if ent.uploaded_video_id else Path(ent.filepath).name
        items.append({"title": ent.title, "target": target_display, "result": row_result})

    elapsed = _time.monotonic() - start_mono
    status_line = (
        f"Videos uploaded: {success_count} • Failed: {len(failed_videos)} • Skipped: {len(skipped_videos)}"
        f" • Needs rescheduling: {schedule_failures} • Attachment failures: {attachment_failures}"
        + (" • Select the affected rows and upload again to retry attachments." if attachment_failures else "")
    )
    dry_status_line = (
        f"Dry run preview: {planned_count} planned • Failed: {len(failed_videos)} • Skipped: {len(skipped_videos)}"
        f" • {format_duration_compact(elapsed)}"
    )
    summary = {
        "mode": "upload",
        "dry_run": dry_run,
        "elapsed_seconds": elapsed,
        "total": len(video_entries),
        "succeeded": success_count,
        "planned": planned_count,
        "scheduled": scheduled_count,
        "thumbnails_uploaded": thumbs_up,
        "thumbnails_failed": thumbs_fail,
        "thumbnails_skipped": thumbs_skip,
        "subtitles_uploaded": subs_up,
        "subtitles_failed": subs_fail,
        "subtitles_skipped": subs_skip,
        "skipped": len(skipped_videos),
        "failed": len(failed_videos),
        "schedule_failures": schedule_failures,
        "attachment_failures": attachment_failures,
        "quota_exceeded": quota_exceeded,
        "note": "",
        "status_line": dry_status_line if dry_run else f"{status_line} • {format_duration_compact(elapsed)}",
        "items": items,
    }
    if summary_out is not None:
        summary_out.clear()
        summary_out.update(summary)

    logger.info("\n--- Upload Process Summary ---")
    logger.info(f"Total processed: {len(video_entries)} (Duration: {format_duration_compact(elapsed)})")
    if dry_run: logger.info(f"Planned uploads (Dry Run): {planned_count}")
    logger.info(f"Successfully uploaded: {success_count} (Scheduled: {scheduled_count})")
    logger.info(f"Thumbnails -> uploaded: {thumbs_up}, failed: {thumbs_fail}, skipped: {thumbs_skip}")
    logger.info(f"Subtitles  -> uploaded: {subs_up}, failed: {subs_fail}, skipped: {subs_skip}")
    if skipped_videos: logger.info(f"Skipped (blank metadata): {len(skipped_videos)}")
    if failed_videos:
        logger.error(f"Failed uploads: {len(failed_videos)}")
        for fv in failed_videos: logger.error(f"  - {fv}")
    logger.info("------------------------------")

    return status_line

if __name__ == '__main__':
    MainApp()

