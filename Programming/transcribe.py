"""
transcribe_ultimate_v5.py
-------------------------
Production-Grade Transcription Pipeline
Default backend: faster-whisper (large-v3-turbo) on CUDA.

Changelog v5:
- Default model: nvidia/parakeet-tdt-0.6b-v3 (aliases: default, parakeet).
  Other aliases: turbo, large-v2, large-v3, distil, medium, small,
           qwen3-asr-0.6b, qwen3-asr-1.7b.
- Smart compute type: float16 on CUDA, auto-fallback to int8 on CUBLAS errors.
- Strict GPU/CUDA enforcement: exits on CPU-only environments.
- Optional Qwen3-ASR backend (env: QWEN_ASR_ALIGNER). Never falls back to Whisper.
- Use -m parakeet for NVIDIA Parakeet TDT v3 (Transformers with ParakeetForTDT).
- Audio pipeline stages: isolate (Demucs), enhance (dynaudnorm),
  cl (compressor+limiter).
  IMPORTANT: "cl" is appended to the pipeline by default in main(); there is
  currently no CLI flag to disable it.
- Rescue pass: ON by default (--rescue-missed / --no-rescue-missed). Runs a
  second no-VAD transcription and merges likely-missed segments.
- Post-processing chain (applied in this order):
    1. resegment_by_phrase          -- rebuilds segments from word timestamps
    2. sanitize_subtitle_segments   -- hallucination / repetition cleanup
    3. split_long_subtitle_segments -- enforces max_duration / max_words
    4. normalize_timeline           -- removes overlap, enforces min_duration
    5. (optional) apply_diarization -- pyannote speaker labels
- Silero VAD (--use_vad) is used for word-timestamp snapping, not for
  gating transcription. Whisper's own VAD is controlled by --vad_filter.
- Diarization is midpoint-based: each subtitle gets one speaker, no splitting.
- Debug logging via --debug-log writes per-run .log next to the output.

Dependencies:
  pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124
  pip install faster-whisper yt-dlp tqdm av demucs silero-vad pyannote.audio
  pip install nvidia-cublas-cu12 nvidia-cudnn-cu12
  # Optional Qwen3-ASR backend:
  pip install qwen-asr
  # When using --model qwen3-asr-*, set:
  #   QWEN_ASR_ALIGNER=Qwen/Qwen3-ASR-Aligner
"""

import sys
import os
import argparse
import glob
import urllib.parse
import torch
import gc
import shutil
import yt_dlp
import subprocess
from tqdm import tqdm
import warnings
import numpy as np
import av  # PyAV
import re
import json
import traceback
from datetime import datetime
from collections import Counter
import contextlib
import io
import threading
import time

# Suppress warnings
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

# --- DLL Injection for Windows ---
if sys.platform == "win32":
    import site
    packages_dirs = site.getsitepackages()
    if site.ENABLE_USER_SITE:
        packages_dirs.append(site.getusersitepackages())

    try:
        torch_lib_path = os.path.join(os.path.dirname(torch.__file__), "lib")
        if os.path.exists(torch_lib_path):
            os.add_dll_directory(torch_lib_path)
            if torch_lib_path not in os.environ['PATH']:
                os.environ['PATH'] = torch_lib_path + os.pathsep + os.environ['PATH']
    except Exception: pass

    for base in set(packages_dirs):
        if not base or not os.path.exists(base): continue
        nvidia_path = os.path.join(base, "nvidia")
        if os.path.exists(nvidia_path):
            for subfolder in os.listdir(nvidia_path):
                bin_path = os.path.join(nvidia_path, subfolder, "bin")
                if os.path.exists(bin_path):
                    try:
                        os.add_dll_directory(bin_path)
                        if bin_path not in os.environ['PATH']:
                            os.environ['PATH'] = bin_path + os.pathsep + os.environ['PATH']
                    except Exception: pass

from faster_whisper import WhisperModel
from pyannote.audio import Pipeline

# --- Configuration ---
DEFAULT_MODEL_KEY = "nvidia/parakeet-tdt-0.6b-v3"
MODEL_ALIASES = {
    "parakeet": DEFAULT_MODEL_KEY,
    "default": DEFAULT_MODEL_KEY,
    "large-v2": "large-v2",
    "large-v3": "large-v3",
    "turbo": "deepdml/faster-whisper-large-v3-turbo-ct2",
    "distil": "Systran/faster-distil-whisper-large-v3",
    "medium": "medium",
    "small": "small",
    "qwen3-asr-0.6b": "Qwen/Qwen3-ASR-0.6B",
    "qwen3-asr-1.7b": "Qwen/Qwen3-ASR-1.7B"
}

DEFAULT_TASK = "transcribe"
DEFAULT_VAD_THRESHOLD = 0.1
DEFAULT_VAD_MIN_SILENCE_MS = 300
DEFAULT_WHISPER_VAD_THRESHOLD = 0.05
DEFAULT_WHISPER_VAD_MIN_SILENCE_MS = 500
DEFAULT_MIN_SUB_DURATION = 0.7
DEFAULT_MAX_REPEAT_RUN = 20
DEFAULT_PHRASE_PAUSE_SPLIT_S = 0.85
DEFAULT_MAX_SUB_DURATION = 7.0
DEFAULT_MAX_SUB_WORDS = 18

# Global State
transcription_model = None
current_model_path = None
current_model_backend = None
current_qwen_aligner = None
PREFERRED_COMPUTE_TYPE = "auto" 

vad_model = None
vad_utils = None
_ydl_pbar = None
CURRENT_LOG_FILE = None

SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".flac", ".m4a", ".aac", ".ogg", ".wma", ".mp4", ".mkv", ".mov", ".avi", ".wmv", ".m4v", ".webm"}

# Words that must never be the last token of a subtitle segment.
# Kept intentionally broad across EN/PT so the guard fires before a split.
HANGING_START_WORDS = {
    # Indonesian clause-final particles that must stay attached to the preceding word
    # and never open a new subtitle segment.
    "loh", "lho", "nih", "tuh", "dong", "sih", "deh", "lah", "kan", "kok",
}


HANGING_TAIL_WORDS = {
    # Articles / determiners / demonstratives (EN)
    "a", "an", "the", "this", "that", "these", "those",
    "my", "your", "his", "her", "its", "our", "their",
    "some", "any", "each", "every", "no", "both", "either", "neither",
    # Conjunctions / subordinators (EN)
    "and", "or", "but", "so", "yet", "nor", "if", "than", "as",
    "because", "since", "while", "when", "where", "which", "who", "whom",
    "whose", "although", "though", "unless", "until", "whether",
    # Prepositions (EN)
    "of", "to", "in", "on", "at", "by", "for", "with", "from",
    "into", "onto", "over", "under", "about", "against", "between",
    "through", "during", "before", "after", "above", "below",
    "upon", "within", "without", "toward", "towards", "across",
    # Auxiliary / copula / modal (EN)
    "is", "are", "was", "were", "am", "be", "been", "being",
    "do", "does", "did", "have", "has", "had",
    "will", "would", "shall", "should", "can", "could",
    "may", "might", "must",
    # Negatives (EN)
    "not", "never",
    # Articles / determiners (PT)
    "o", "os", "um", "uma", "uns", "umas",
    "este", "esta", "estes", "estas", "esse", "essa", "esses", "essas",
    "isso", "isto", "aquilo", "aquele", "aquela", "aqueles", "aquelas",
    "meu", "minha", "meus", "minhas", "seu", "sua", "seus", "suas",
    "nosso", "nossa", "nossos", "nossas", "dele", "dela", "deles", "delas",
    # Conjunctions / subordinators (PT)
    "e", "ou", "mas", "porém", "porem", "porque", "pois", "se",
    "que", "como", "quando", "onde", "enquanto", "embora", "caso", "logo",
    # Prepositions (PT)
    "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas",
    "para", "pra", "por", "com", "sem", "sob", "sobre", "entre",
    "até", "ate", "desde", "contra", "durante", "após", "apos", "ante",
    # Auxiliary / copula (PT)
    "é", "eh", "são", "sao", "era", "eram", "foi", "foram",
    "ser", "sendo", "sido", "está", "esta", "estão", "estao",
    "estava", "estavam", "estar", "tem", "têm", "tinha", "tinham",
    "ter", "tendo", "vai", "vão", "vao", "ir", "iria", "iriam",
    "pode", "podem", "podia", "podiam", "deve", "devem", "devia", "deviam",
    # Negatives (PT)
    "não", "nao", "nunca", "jamais", "nem",
    # Articles / determiners / classifiers (ID)
    # Note: 'ini' and 'itu' are post-nominal in Indonesian ("rumah itu", "orang ini")
    # and legitimately end phrases/clauses, so they must NOT be in HANGING_TAIL_WORDS.
    "si", "sang", "para", "sebuah", "seorang", "seekor",
    "suatu", "tiap", "setiap", "beberapa", "berbagai",
    # Conjunctions / subordinators (ID)
    "dan", "atau", "tapi", "tetapi", "namun", "karena", "sebab", "sehingga",
    "supaya", "agar", "jika", "kalau", "kalo", "bila", "apabila", "meskipun",
    "walaupun", "bahwa", "yang", "saat", "ketika", "waktu", "padahal", "sambil",
    "seraya", "sewaktu", "setelah", "sesudah", "sebelum",
    # Prepositions (ID)
    "di", "ke", "dari", "pada", "kepada", "dalam", "dengan", "untuk", "buat",
    "oleh", "tentang", "mengenai", "antara", "terhadap", "sampai", "sejac", "sejak",
    "bagi", "demi", "atas", "bawah", "samping", "depan", "belakang",
    # Auxiliary / copula / aspect / modals (ID)
    # Note: 'lagi' is omitted because it frequently appears phrase-finally ("lebih gawat lagi").
    "adalah", "ialah", "merupakan", "akan", "bisa", "dapat", "harus", "mesti",
    "perlu", "sudah", "telah", "belum", "sedang", "hendak", "mau",
    "boleh", "mampu",
    # Negatives (ID)
    "tidak", "tak", "nggak", "gak", "ndak", "bukan", "jangan",
}


class PipelineAction(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if not hasattr(namespace, 'pipeline'):
            setattr(namespace, 'pipeline', [])
        if self.const is True:
            setattr(namespace, self.dest, True)
            if self.dest not in namespace.pipeline:
                namespace.pipeline.append(self.dest)
        elif self.const is False:
            setattr(namespace, self.dest, False)
            if self.dest in namespace.pipeline:
                namespace.pipeline.remove(self.dest)

def is_media_file(filepath: str) -> bool:
    return os.path.splitext(filepath)[1].lower() in SUPPORTED_EXTENSIONS

def is_text_file(filepath: str) -> bool:
    try:
        with open(filepath, 'rb') as f:
            chunk = f.read(1024)
        return b'\x00' not in chunk
    except Exception:
        return False

def clean_url(url: str) -> str:
    try:
        parsed = urllib.parse.urlparse(url)
        domain = parsed.netloc.lower()
        if "youtube.com" in domain or "m.youtube.com" in domain:
            query = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            allowed = {'v', 't', 'list', 'index'}
            new_query = {k: v for k, v in query.items() if k in allowed}
            return parsed._replace(query=urllib.parse.urlencode(new_query, doseq=True)).geturl()
        elif "youtu.be" in domain:
            return url.split('?')[0]
        return url
    except Exception:
        return url

def set_log_file(path: str):
    global CURRENT_LOG_FILE
    CURRENT_LOG_FILE = path

def log_event(message: str):
    if not CURRENT_LOG_FILE:
        return
    try:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        with open(CURRENT_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {message}\n")
    except Exception:
        pass

def resolve_model_backend(model_path: str) -> str:
    if model_path == MODEL_ALIASES["parakeet"]:
        return "parakeet"
    if isinstance(model_path, str) and model_path.lower().startswith("qwen/"):
        return "qwen"
    return "whisper"

def resolve_model_alias(model_alias: str) -> str:
    """Resolve model aliases case-insensitively."""
    if not isinstance(model_alias, str):
        return model_alias
    key = model_alias.strip()
    low = key.lower()
    return MODEL_ALIASES.get(key, MODEL_ALIASES.get(low, key))

def get_hf_cache_dir() -> str:
    """Return Hugging Face hub cache directory."""
    cache_override = os.environ.get("HUGGINGFACE_HUB_CACHE", "").strip()
    if cache_override:
        return cache_override
    hf_home = os.environ.get("HF_HOME", "").strip()
    if hf_home:
        return os.path.join(hf_home, "hub")
    return os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub")

def list_downloaded_models_from_cache() -> list[str]:
    """List downloaded model ids from Hugging Face cache folder."""
    hub_dir = get_hf_cache_dir()
    if not os.path.isdir(hub_dir):
        return []
    out = []
    try:
        for name in os.listdir(hub_dir):
            if not name.startswith("models--"):
                continue
            # models--org--repo -> org/repo
            model_id = name[len("models--"):].replace("--", "/")
            snaps = os.path.join(hub_dir, name, "snapshots")
            if os.path.isdir(snaps):
                out.append(model_id)
    except Exception:
        return []
    return sorted(set(out))

def _model_id_to_cache_dirname(model_id: str) -> str:
    return "models--" + model_id.replace("/", "--")

def _candidate_model_ids_for_cache_lookup(model_or_alias: str) -> list[str]:
    """Generate likely HF model ids for a user-provided alias/name."""
    resolved = resolve_model_alias(model_or_alias)
    candidates = []
    if isinstance(resolved, str) and resolved.strip():
        candidates.append(resolved.strip())
        low = resolved.strip().lower()
        # faster-whisper short names commonly resolve to Systran repos in cache.
        if "/" not in low and low not in {"tiny", "tiny.en", "base", "base.en"}:
            candidates.append(f"Systran/faster-whisper-{low}")
    # Keep order and uniqueness.
    seen = set()
    out = []
    for c in candidates:
        k = c.lower()
        if k not in seen:
            out.append(c)
            seen.add(k)
    return out

def delete_model_cache(model_or_alias: str) -> tuple[int, list[str]]:
    """Delete cached directories for a model alias/id.
    Returns (deleted_count, deleted_paths).
    """
    hub_dir = get_hf_cache_dir()
    if not os.path.isdir(hub_dir):
        return 0, []

    deleted = []
    candidate_ids = _candidate_model_ids_for_cache_lookup(model_or_alias)
    candidate_dirnames = {_model_id_to_cache_dirname(mid).lower() for mid in candidate_ids}
    # Also match by tail repo name to catch vendor differences.
    candidate_tails = {mid.split("/")[-1].lower() for mid in candidate_ids}

    for name in os.listdir(hub_dir):
        full = os.path.join(hub_dir, name)
        if not os.path.isdir(full) or not name.startswith("models--"):
            continue
        lname = name.lower()
        repo_tail = lname.split("--")[-1]
        if lname in candidate_dirnames or repo_tail in candidate_tails:
            try:
                shutil.rmtree(full)
                deleted.append(full)
            except Exception:
                pass
    return len(deleted), deleted

def print_model_catalog():
    print("Model Catalog")
    print("   Use with: --model <name-or-path>\n")

    downloadable = sorted(set(MODEL_ALIASES.values()))
    alias_rows = sorted(MODEL_ALIASES.items(), key=lambda kv: kv[0].lower())

    print("Available aliases (ready to use):")
    for alias, target in alias_rows:
        print(f"  - {alias:16s} -> {target}")

    print("\nAvailable model targets (download/use):")
    for m in downloadable:
        print(f"  - {m}")

    cached = list_downloaded_models_from_cache()
    hub_dir = get_hf_cache_dir()
    print(f"\nDownloaded/cached models in: {hub_dir}")
    if cached:
        for m in cached:
            print(f"  - {m}")
    else:
        print("  (none found)")

    print("\nExamples:")
    print("  transcribe.py --model turbo <file>")
    print("  transcribe.py --model large-v3 <file>")
    print("  transcribe.py --model Qwen/Qwen3-ASR-1.7B <file>")
    print("  transcribe.py --model-delete turbo")
    print("  transcribe.py --model-redownload turbo")

# --- yt-dlp Integration ---
class YdlTqdmLogger:
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): print(f"   ❌ {msg}")

def ydl_progress_hook(d):
    global _ydl_pbar
    if d['status'] == 'downloading':
        total = d.get('total_bytes') or d.get('total_bytes_estimate')
        downloaded = d.get('downloaded_bytes', 0)
        if total:
            if _ydl_pbar is None:
                _ydl_pbar = tqdm(total=total, unit='B', unit_scale=True, desc="   Downloading", leave=False, dynamic_ncols=True)
            _ydl_pbar.n = downloaded
            _ydl_pbar.refresh()
    elif d['status'] == 'finished':
        if _ydl_pbar is not None:
            _ydl_pbar.close()
            _ydl_pbar = None

def download_audio(url: str, output_dir: str = None) -> str:
    print(f"⬇️  Downloading audio from: {url}")
    log_event(f"download_audio start url={url}")
    target_dir = output_dir if output_dir else os.getcwd()
    global _ydl_pbar
    _ydl_pbar = None
    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{'key': 'FFmpegExtractAudio','preferredcodec': 'mp3','preferredquality': '192'}],
        'outtmpl': os.path.join(target_dir, '%(title)s [%(id)s].%(ext)s'),
        'noplaylist': True, 'quiet': True, 'no_warnings': True,
        'logger': YdlTqdmLogger(), 'progress_hooks': [ydl_progress_hook],
        'extractor_args': {'youtube': {'player_client': ['android', 'web']}},
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            vid_id = info.get('id', '')
            possible_files = glob.glob(os.path.join(target_dir, f"*{vid_id}*.mp3"))
            if possible_files:
                final_filename = max(possible_files, key=os.path.getmtime)
                print(f"   ✅ Downloaded: {os.path.basename(final_filename)}")
                log_event(f"download_audio success file={final_filename}")
                return final_filename
            else:
                print(f"   ⚠️ Download reported success but file not found.")
                log_event("download_audio warning success reported but file not found")
                return None
    except Exception as e:
        print(f"   ❌ Download failed: {e}")
        log_event(f"download_audio error={e}\n{traceback.format_exc()}")
        return None

def collect_input_files(paths_or_patterns):
    files = set()
    urls = set()
    if not paths_or_patterns:
        print("🔍 Scanning current directory for media files...")
        for ext in SUPPORTED_EXTENSIONS:
            for path in glob.glob(f"**/*{ext}", recursive=True):
                files.add(os.path.abspath(path))
    else:
        for pattern in paths_or_patterns:
            if pattern.startswith("http://") or pattern.startswith("https://"):
                urls.add(clean_url(pattern))
                continue
            expanded = glob.glob(pattern, recursive=True)
            candidate_paths = expanded if expanded else ([pattern] if os.path.exists(pattern) else [])
            for path in candidate_paths:
                path = os.path.abspath(path)
                if os.path.isfile(path):
                    if is_media_file(path): files.add(path)
                    elif path.lower().endswith(('.txt', '.lst')) and is_text_file(path):
                        try:
                            with open(path, 'r', encoding='utf-8') as f:
                                for line in f:
                                    if line.strip().startswith("http"): urls.add(clean_url(line.strip()))
                        except Exception: pass
    all_items = sorted(list(urls)) + sorted(list(files))
    if not all_items: print("⚠️ No supported media files or URLs found.")
    return all_items

def format_srt_time(seconds: float) -> str:
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    milliseconds = min(int((seconds - int(seconds)) * 1000), 999)
    return f"{int(hours):02}:{int(minutes):02}:{int(seconds):02},{milliseconds:03}"

def get_audio_duration_seconds(file_path: str) -> float:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", file_path],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0 and result.stdout.strip():
            return max(0.0, float(result.stdout.strip()))
    except Exception:
        pass
    return 0.0

# --- Validation & Processing ---
def has_valid_audio_track(file_path: str) -> bool:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=codec_type",
             "-of", "default=noprint_wrappers=1:nokey=1", file_path],
            capture_output=True, text=True, timeout=30
        )
        return result.returncode == 0 and "audio" in result.stdout
    except Exception:
        return False

def extract_audio_to_wav(input_path: str, output_dir: str = None, track: int = None, keep_stereo: bool = False) -> str:
    try:
        wd = output_dir if output_dir else os.path.dirname(input_path)
        base_name = os.path.splitext(os.path.basename(input_path))[0]
        temp_wav = os.path.join(wd, f"{base_name}_base.wav")

        duration = get_audio_duration_seconds(input_path)

        audio_map = f"0:a:{max(0, track - 1)}" if track is not None else "0:a:0"

        if keep_stereo:
            # Preserve channels and use a higher sample rate so spatial cues
            # survive through Demucs/enhance/CL. Downmix happens later, right
            # before transcription (Whisper still needs mono 16 kHz).
            ar_out, ac_out = "44100", "2"
        else:
            ar_out, ac_out = "16000", "1"

        cmd = ["ffmpeg", "-y", "-v", "error", "-progress", "pipe:1",
               "-i", input_path, "-map", audio_map, "-ar", ar_out, "-ac", ac_out, temp_wav]

        with tqdm(total=duration if duration > 0 else None, unit='s',
                  desc="   Extracting", dynamic_ncols=True, leave=False) as pbar:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     universal_newlines=True, encoding='utf-8', errors='replace')
            last_time = 0.0
            for line in proc.stdout:
                if line.startswith("out_time_us="):
                    current_time = int(line.strip().split("=")[1]) / 1_000_000
                    # Clamp against reported duration: ffmpeg's out_time_us
                    # can drift slightly past it on some containers.
                    if duration > 0:
                        current_time = min(current_time, duration)
                    delta = current_time - last_time
                    if delta > 0 and duration > 0:
                        delta = min(delta, pbar.total - pbar.n)
                        if delta > 0:
                            pbar.update(delta)
                    last_time = current_time
            proc.wait()

        if proc.returncode != 0:
            raise subprocess.CalledProcessError(proc.returncode, cmd)

        log_event(f"extract_audio_to_wav success input={input_path} output={temp_wav}")
        return temp_wav
    except Exception as e:
        print(f"   ⚠️ Audio extraction failed: {e}")
        log_event(f"extract_audio_to_wav error input={input_path} error={e}\n{traceback.format_exc()}")
        return None

def extract_audio_chunk_to_wav(input_path: str, start_s: float, duration_s: float, output_path: str) -> bool:
    try:
        subprocess.run([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{start_s:.3f}",
            "-t", f"{duration_s:.3f}",
            "-i", input_path,
            "-ar", "16000", "-ac", "1",
            output_path
        ], check=True)
        return os.path.exists(output_path)
    except Exception as e:
        log_event(f"extract_audio_chunk_to_wav error start={start_s} dur={duration_s} err={e}")
        return False

def isolate_audio_with_demucs(input_path: str, output_dir: str = None, model="htdemucs_ft", shifts=2) -> str:
    try:
        print(f"   🎸 Isolating vocals with Demucs ({model})...")
        wd = output_dir if output_dir else os.path.dirname(input_path)
        base_name = os.path.splitext(os.path.basename(input_path))[0]
        cmd = [sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", model, "-d", "cuda" if torch.cuda.is_available() else "cpu", "--shifts", str(shifts), "--overlap", "0.25", "--float32", "-o", wd, input_path]
        subprocess.run(cmd, check=True)
        expected_output = os.path.join(wd, model, base_name, "vocals.wav")
        final_wav = os.path.join(wd, f"{base_name}_isolated.wav")
        if os.path.exists(expected_output):
            if os.path.exists(final_wav): os.remove(final_wav)
            os.rename(expected_output, final_wav)
            try: shutil.rmtree(os.path.join(wd, model, base_name))
            except Exception: pass
            try: os.rmdir(os.path.join(wd, model))
            except Exception: pass
            gc.collect()
            log_event(f"isolate_audio_with_demucs success input={input_path} output={final_wav} model={model} shifts={shifts}")
            return final_wav
        return None
    except Exception as e:
        print(f"   ⚠️ Demucs Failed: {e}")
        log_event(f"isolate_audio_with_demucs error input={input_path} error={e}\n{traceback.format_exc()}")
        return None

def preprocess_audio(input_path: str, output_dir: str = None) -> str:
    try:
        print(f"   🔊 Enhancing audio (DynAudNorm)...")
        wd = output_dir if output_dir else os.path.dirname(input_path)
        temp_wav = os.path.join(wd, f"{os.path.splitext(os.path.basename(input_path))[0]}_enhanced.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", input_path, "-af", "dynaudnorm=f=200:g=5:m=40:p=0.95", "-ar", "16000", "-ac", "1", temp_wav], check=True)
        log_event(f"preprocess_audio success input={input_path} output={temp_wav}")
        return temp_wav
    except Exception as e:
        print(f"   ⚠️ Enhancement Failed: {e}")
        log_event(f"preprocess_audio error input={input_path} error={e}\n{traceback.format_exc()}")
        return None

def apply_compression_limiter(input_path: str, output_dir: str = None, **kwargs) -> str:
    try:
        print(f"   🔊 Applying Compression/Limiter...")
        wd = output_dir if output_dir else os.path.dirname(input_path)
        temp_wav = os.path.join(wd, f"{os.path.splitext(os.path.basename(input_path))[0]}_cl.wav")
        filters = [f"acompressor=threshold={kwargs.get('threshold', 0.125)}:ratio={kwargs.get('ratio', 2.0)}:attack=20:release=250:makeup=1", "alimiter=level_in=1:level_out=1:limit=0.99:attack=5:release=50:asc=0:level=1"]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", input_path, "-af", ",".join(filters), "-ar", "16000", "-ac", "1", temp_wav], check=True)
        log_event(f"apply_compression_limiter success input={input_path} output={temp_wav} threshold={kwargs.get('threshold', 0.125)} ratio={kwargs.get('ratio', 2.0)}")
        return temp_wav
    except Exception as e:
        print(f"   ⚠️ Compression Failed: {e}")
        log_event(f"apply_compression_limiter error input={input_path} error={e}\n{traceback.format_exc()}")
        return None


def _resolve_prompt_arg(val: str | None) -> str | None:
    """Resolve inline prompt/hotwords text, or read UTF-8 file content when prefixed with '@'."""
    if not val:
        return None
    s = val.strip()
    if s.startswith("@") and len(s) > 1:
        fpath = s[1:].strip()
        if os.path.isfile(fpath):
            with open(fpath, "r", encoding="utf-8") as f:
                text = " ".join(f.read().split())
            return text or None
    return s or None


def normalize_audio_peak_linear(input_path: str, output_dir: str = None, target_peak_db: float = -3.0) -> str | None:
    """Boost quiet audio linearly to target_peak_db without dynamic compression."""
    try:
        res = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", input_path, "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
        m = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", res.stderr or "")
        if not m:
            return None
        max_vol = float(m.group(1))
        gain_db = float(target_peak_db) - max_vol
        if gain_db < 1.0:
            log_event(f"normalize_audio_peak_linear skipped max_vol={max_vol} target={target_peak_db}")
            return None
        print(f"   🔊 Linear Peak Gain: {gain_db:+.1f} dB (max_volume {max_vol:.1f} -> {target_peak_db:.1f} dBFS)...")
        wd = output_dir if output_dir else os.path.dirname(input_path)
        out_wav = os.path.join(wd, f"{os.path.splitext(os.path.basename(input_path))[0]}_peaknorm.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", input_path, "-af", f"volume={gain_db:.2f}dB", out_wav],
            check=True
        )
        log_event(f"normalize_audio_peak_linear success input={input_path} output={out_wav} gain_db={gain_db:.2f}")
        return out_wav
    except Exception as e:
        print(f"   ⚠️ Linear Gain Normalization Failed: {e}")
        log_event(f"normalize_audio_peak_linear error input={input_path} error={e}\n{traceback.format_exc()}")
        return None


def apply_whisperx_alignment(audio_path: str, data: dict, language_code: str = None) -> tuple[dict, bool]:
    """Refine word-level timestamps using WhisperX wav2vec2 phoneme forced alignment."""
    raw_segments = data.get("segments", [])
    if not raw_segments:
        return data, False

    lang = (language_code or data.get("language") or "en").strip().lower()
    # Map ISO/dialect codes if needed; whisperx expects short codes like 'en', 'id', 'zh'.
    if "-" in lang:
        lang = lang.split("-", 1)[0]

    align_input = []
    orig_meta = []
    for seg in raw_segments:
        txt = (seg.get("text") or "").strip()
        s = float(seg.get("start", 0.0))
        e = float(seg.get("end", s))
        if not txt or e <= s:
            continue
        align_input.append({"text": txt, "start": s, "end": e})
        orig_meta.append({
            "avg_logprob": seg.get("avg_logprob", -1.2),
            "no_speech_prob": seg.get("no_speech_prob", 0.0),
            "compression_ratio": seg.get("compression_ratio", 1.5),
            "orig_words": seg.get("words", []),
        })

    if not align_input:
        return data, False

    try:
        import whisperx
    except Exception as e:
        print(f"   ⚠️ WhisperX not available ({e}); keeping native word timestamps.")
        log_event(f"apply_whisperx_alignment unavailable err={e}")
        return data, False

    device = "cuda" if torch.cuda.is_available() else "cpu"
    align_model = None
    prev_cudnn = torch.backends.cudnn.enabled
    try:
        print(f"   🎯 Running WhisperX phoneme forced alignment ({lang}, {device})...")
        audio_arr = whisperx.load_audio(audio_path)
        try:
            # Avoid PyTorch cu130 vs injected nvidia-cudnn-cu12 sublibrary mismatch in Conv1D layers
            torch.backends.cudnn.enabled = False
            align_model, metadata = whisperx.load_align_model(language_code=lang, device=device)
            aligned_raw = whisperx.align(
                align_input, align_model, metadata, audio_arr, device, return_char_alignments=False
            )
        except Exception as cuda_err:
            if device == "cuda":
                print(f"   ⚠️ WhisperX CUDA alignment fallback to CPU ({cuda_err})...")
                log_event(f"apply_whisperx_alignment cuda fallback err={cuda_err}")
                if align_model is not None:
                    del align_model
                    align_model = None
                    gc.collect()
                    torch.cuda.empty_cache()
                device = "cpu"
                align_model, metadata = whisperx.load_align_model(language_code=lang, device="cpu")
                aligned_raw = whisperx.align(
                    align_input, align_model, metadata, audio_arr, "cpu", return_char_alignments=False
                )
            else:
                raise
        finally:
            torch.backends.cudnn.enabled = prev_cudnn
        aligned_segs = aligned_raw.get("segments", []) if isinstance(aligned_raw, dict) else []
        if not aligned_segs:
            print("   ⚠️ WhisperX returned 0 aligned segments; keeping original timestamps.")
            return data, False

        no_space_langs = {"ja", "zh", "yue", "ko", "th"}
        norm_segments = []
        total_words = 0
        for idx, seg in enumerate(aligned_segs):
            seg_start = float(seg.get("start", 0.0))
            seg_end = float(seg.get("end", seg_start))
            seg_text = (seg.get("text") or "").strip()
            if not seg_text:
                continue

            raw_words = seg.get("words") or []
            clean_words = []
            prev_t = seg_start
            n_words = max(1, len(raw_words))
            for wi, w in enumerate(raw_words):
                wtxt = str(w.get("word", "") or "").strip()
                if not wtxt:
                    continue
                ws = w.get("start")
                we = w.get("end")
                if ws is None or (isinstance(ws, float) and np.isnan(ws)):
                    ws = prev_t
                if we is None or (isinstance(we, float) and np.isnan(we)):
                    we = min(seg_end, max(float(ws), seg_start + (seg_end - seg_start) * ((wi + 1) / n_words)))
                ws_f = float(ws)
                we_f = max(ws_f, float(we))
                prev_t = we_f

                # resegment_by_phrase merges tokens lacking leading whitespace for space-delimited scripts.
                stored_word = wtxt if lang in no_space_langs else f" {wtxt}"
                w_entry = {"start": ws_f, "end": we_f, "word": stored_word}
                if "score" in w and w["score"] is not None and not (isinstance(w["score"], float) and np.isnan(w["score"])):
                    w_entry["probability"] = float(w["score"])
                clean_words.append(w_entry)
                total_words += 1

            meta = orig_meta[min(idx, len(orig_meta) - 1)] if orig_meta else {}
            norm_segments.append({
                "start": seg_start,
                "end": max(seg_start, seg_end),
                "text": seg_text,
                "avg_logprob": float(seg.get("avg_logprob", meta.get("avg_logprob", -1.2))),
                "no_speech_prob": float(meta.get("no_speech_prob", 0.0)),
                "compression_ratio": float(meta.get("compression_ratio", 1.5)),
                "words": clean_words,
            })

        out = dict(data)
        out["segments"] = norm_segments
        print(f"      ↳ Phoneme-aligned {total_words} words across {len(norm_segments)} segments.")
        log_event(f"apply_whisperx_alignment success lang={lang} segments={len(norm_segments)} words={total_words}")
        return out, True
    except Exception as e:
        print(f"   ⚠️ WhisperX alignment failed ({e}); keeping native timestamps.")
        log_event(f"apply_whisperx_alignment error err={e}\n{traceback.format_exc()}")
        return data, False
    finally:
        if align_model is not None:
            del align_model
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()


def export_word_timestamps_json(
    word_source_data: dict,
    segmented_data: dict,
    json_path: str,
    source_file: str,
    audio_source: str,
    model_name: str,
    aligned_with_whisperx: bool = False,
) -> bool:
    """Write word-by-word timestamps plus phrase-level segments to JSON."""
    def _serialize_word(w: dict, fallback_start: float) -> dict | None:
        wt = (w.get("word") or "").strip()
        if not wt:
            return None
        ws = round(float(w.get("start", fallback_start)), 3)
        we = round(max(ws, float(w.get("end", ws))), 3)
        item = {"word": wt, "start": ws, "end": we}
        prob = w.get("probability", w.get("score"))
        if prob is not None:
            item["probability"] = round(float(prob), 4)
        return item

    try:
        os.makedirs(os.path.dirname(os.path.abspath(json_path)), exist_ok=True)
        flat_words = []
        for s_idx, seg in enumerate(word_source_data.get("segments", [])):
            seg_s = float(seg.get("start", 0.0))
            for w in seg.get("words", []):
                entry = _serialize_word(w, seg_s)
                if not entry:
                    continue
                flat_words.append({"index": len(flat_words), **entry, "segment_index": s_idx})

        out_segments = []
        for idx, seg in enumerate(segmented_data.get("segments", []), 1):
            seg_s = float(seg.get("start", 0.0))
            seg_words = [
                item for item in (_serialize_word(w, seg_s) for w in seg.get("words", []))
                if item is not None
            ]
            out_segments.append({
                "id": idx,
                "start": round(seg_s, 3),
                "end": round(float(seg.get("end", 0.0)), 3),
                "text": (seg.get("text") or "").strip(),
                "words": seg_words,
            })

        dur = float(word_source_data.get("duration") or 0.0)
        if dur <= 0.0:
            for candidate_src in (source_file, audio_source):
                if candidate_src and os.path.isfile(candidate_src):
                    dur = get_audio_duration_seconds(candidate_src)
                    if dur > 0.0:
                        break
        dur = round(dur, 3)

        source_fp = None
        if source_file and os.path.isfile(source_file):
            try:
                st = os.stat(source_file)
                source_fp = {
                    "file": os.path.basename(source_file),
                    "size": st.st_size,
                    "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                    "duration": dur if dur > 0.0 else None,
                }
            except Exception:
                source_fp = None

        payload = {
            "source_file": os.path.abspath(source_file),
            "audio_source": os.path.abspath(audio_source) if audio_source else None,
            "source_fingerprint": source_fp,
            "model": model_name,
            "language": word_source_data.get("language") or None,
            "duration": dur,
            "aligned_with_whisperx": bool(aligned_with_whisperx),
            "word_count": len(flat_words),
            "words": flat_words,
            "segments": out_segments,
        }
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        log_event(f"export_word_timestamps_json success path={json_path} words={len(flat_words)} segments={len(out_segments)}")
        return True
    except Exception as e:
        print(f"   ⚠️ Failed writing word JSON ({json_path}): {e}")
        log_event(f"export_word_timestamps_json error path={json_path} err={e}\n{traceback.format_exc()}")
        return False

# --- VAD ---
def load_vad_model():
    global vad_model, vad_utils
    if vad_model is None:
        try:
            vad_model, vad_utils = torch.hub.load(repo_or_dir='snakers4/silero-vad', model='silero_vad', trust_repo=True)
        except Exception: return False
    return True

def detect_true_speech_regions(audio_path: str, threshold=DEFAULT_VAD_THRESHOLD, min_silence_duration_ms=100):
    global vad_model, vad_utils
    if not load_vad_model(): return []

    use_cuda = torch.cuda.is_available()
    if use_cuda:
        try:
            vad_model = vad_model.to('cuda')
        except Exception:
            use_cuda = False

    (get_speech_timestamps, _, _, _, _) = vad_utils
    try:
        with av.open(audio_path) as container:
            audio_stream = container.streams.audio[0]
            resampler = av.AudioResampler(format='fltp', layout='mono', rate=16000)
            frames = []
            for frame in container.decode(audio_stream):
                frame.pts = None
                for rf in resampler.resample(frame):
                    frames.append(rf.to_ndarray())
        if not frames: return []
        wav_np = np.concatenate(frames, axis=1)
        wav = torch.from_numpy(wav_np)
        if wav.dim() > 1 and wav.shape[0] == 1: wav = wav.squeeze(0)
        if wav.dim() == 0: return []

        if use_cuda:
            torch.backends.cudnn.enabled = False
            wav_cuda = wav.to('cuda')
            timestamps = get_speech_timestamps(
                wav_cuda,
                vad_model,
                threshold=threshold,
                min_silence_duration_ms=min_silence_duration_ms
            )
            del wav_cuda
            torch.backends.cudnn.enabled = True
        else:
            timestamps = get_speech_timestamps(
                wav,
                vad_model,
                threshold=threshold,
                min_silence_duration_ms=min_silence_duration_ms
            )

        del wav
        merged = []
        for ts in timestamps:
            start, end = ts['start'] / 16000, ts['end'] / 16000
            if merged and (start - merged[-1][1] <= 0.2): merged[-1][1] = end
            else: merged.append([start, end])
        log_event(f"silero_vad regions={len(merged)} threshold={threshold} min_silence_ms={min_silence_duration_ms} audio={audio_path}")
        return merged
    except Exception as e:
        print(f"   VAD Error: {e}")
        log_event(f"silero_vad error audio={audio_path} error={e}\n{traceback.format_exc()}")
        return []

def snap_to_vad(word_start, word_end, regions):
    # Whisper typically stretches the *start* of the word backwards into preceding silence.
    # Because of this, a single word might incorrectly overlap multiple early static/noise regions.
    # By searching the speech regions in reverse, we lock onto the chunk where the word
    # actually ends (which is when it was actually spoken), ignoring any earlier noise chunks.
    for start, end in reversed(regions):
        if max(word_start, start) < min(word_end, end):
            return max(word_start - 0.1, start), min(word_end + 0.1, end)
            
    # Fallback to proximity checking
    for start, end in reversed(regions):
        if abs(word_start - end) < 0.2: return word_start, word_end 
        if abs(word_end - start) < 0.2: return word_start, word_end
        
    return word_start, word_end

# --- Processing Logic ---
def ensure_model_loaded(model_alias):
    global transcription_model, current_model_path, current_model_backend, current_qwen_aligner, PREFERRED_COMPUTE_TYPE
    model_path = resolve_model_alias(model_alias)
    backend = resolve_model_backend(model_path)
    qwen_aligner = os.environ.get("QWEN_ASR_ALIGNER", "").strip() if backend == "qwen" else None
    
    # Don't reload if already loaded
    if (
        transcription_model is not None
        and current_model_path == model_path
        and current_model_backend == backend
        and (backend != "qwen" or current_qwen_aligner == qwen_aligner)
    ):
        return

    if transcription_model is not None:
        transcription_model = None
        current_qwen_aligner = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    # --- STRICT GPU/CUDA ENFORCEMENT ---
    if not torch.cuda.is_available():
        print("\n❌ CRITICAL ERROR: CUDA (GPU acceleration) is not available!")
        print("   The script is configured to strictly run on GPU to prevent extremely slow processing.")
        print("   This fallback typically happens because a standard 'pip install' overwrote your CUDA-enabled PyTorch.")
        print("\n   To resolve this immediately, please run:")
        print("   pip install --force-reinstall torch torchaudio --index-url https://download.pytorch.org/whl/cu124")
        print("   (Or ensure your CUDA toolkit and drivers are correctly configured.)")
        sys.exit(1)

    device = "cuda"
    # -----------------------------------
    
    # Determine Compute Type
    if PREFERRED_COMPUTE_TYPE == "auto":
        compute_type = "float16" if device == "cuda" else "int8"
    else:
        compute_type = PREFERRED_COMPUTE_TYPE

    if backend == "parakeet":
        from huggingface_hub import snapshot_download
        from huggingface_hub.errors import LocalEntryNotFoundError
        from transformers import ParakeetForTDT, ParakeetProcessor

        print(f"Loading Parakeet '{model_path}' on {device}...")
        try:
            source = snapshot_download(model_path, local_files_only=True)
        except LocalEntryNotFoundError:
            source = model_path
        processor = ParakeetProcessor.from_pretrained(source)
        model = ParakeetForTDT.from_pretrained(source).to(device).eval()
        transcription_model = (processor, model)
        current_model_path = model_path
        current_model_backend = backend
    elif backend == "whisper":
        print(f"🚀 Loading Whisper model '{model_path}' on {device} ({compute_type})...")
        print("   ⏳ If this is first run for this model, it may download model files.")
        log_event(f"ensure_model_loaded backend=whisper path={model_path} device={device} compute_type={compute_type}")
        
        try:
            transcription_model = WhisperModel(model_path, device=device, compute_type=compute_type)
            current_model_path = model_path
            current_model_backend = backend
        except Exception as e:
            err_str = str(e).lower()
            
            # 1. Catch Brotli/Download Corruption specifically
            if "brotli" in err_str or "end of file" in err_str or "invalid header" in err_str:
                print("\n❌ CRITICAL ERROR: Model file is corrupted.")
                print(f"   Please delete the HuggingFace cache folder for: {model_path}")
                print(f"   Path: {os.path.join(os.path.expanduser('~'), '.cache', 'huggingface', 'hub')}")
                sys.exit(1)

            # 2. Handle Compute Type mismatch (Float16 not supported)
            if "compute type" in err_str or "cublas" in err_str:
                if compute_type == "float16":
                    print("   ⚠️  Float16 failed, switching to int8 globally...")
                    PREFERRED_COMPUTE_TYPE = "int8" # Remember this decision
                    try:
                        transcription_model = WhisperModel(model_path, device=device, compute_type="int8")
                        current_model_path = model_path
                        current_model_backend = backend
                        return
                    except Exception as inner_e:
                        # If int8 also fails, check for corruption again
                        if "brotli" in str(inner_e).lower():
                            print("\n❌ CRITICAL ERROR: Model file is corrupted (detected during int8 fallback).")
                            print(f"   Please delete the HuggingFace cache folder for: {model_path}")
                            sys.exit(1)
                        raise inner_e # Real error
            raise e
    else:
        print(f"🚀 Loading Qwen3-ASR model '{model_path}' on {device}...")
        print("   ⏳ If this is first run for this model, it may download model files.")
        log_event(f"ensure_model_loaded backend=qwen path={model_path} device={device} aligner={qwen_aligner}")
        if not qwen_aligner:
            raise RuntimeError(
                "Qwen mode requires forced aligner at model initialization. "
                "Set env var QWEN_ASR_ALIGNER (example: Qwen/Qwen3-ASR-Aligner)."
            )
        try:
            from qwen_asr import Qwen3ASRModel
        except Exception as e:
            raise RuntimeError(
                "Qwen backend selected but qwen-asr is not installed. "
                "Install with: pip install qwen-asr"
            ) from e
        try:
            # qwen-asr handles device/dtype internally.
            transcription_model = Qwen3ASRModel.from_pretrained(model_path, forced_aligner=qwen_aligner)
            current_model_path = model_path
            current_model_backend = backend
            current_qwen_aligner = qwen_aligner
        except Exception as e:
            raise RuntimeError(f"Failed to load Qwen model '{model_path}': {e}") from e

@torch.inference_mode()
def transcribe_parakeet(source, language):
    from faster_whisper.audio import decode_audio

    processor, model = transcription_model
    rate = 16000
    audio = decode_audio(source, sampling_rate=rate)
    duration = len(audio) / rate
    segments = []
    # Give boundary words context on both sides. Each window owns words by midpoint.
    stride = 30 * rate
    for left in tqdm(range(0, len(audio), stride), desc="Parakeet"):
        start = max(0, left - 2 * rate)
        chunk = audio[start:left + stride + 2 * rate]
        inputs = processor(chunk, sampling_rate=rate, return_tensors="pt")
        output = model.generate(**inputs.to(model.device))
        _, offsets = processor.decode(
            output.sequences.cpu(), durations=output.durations.cpu(), skip_special_tokens=True
        )
        words = []
        space = True
        for part in offsets[0]:
            token = part["token"]
            if token.strip():
                begin = start / rate + part["start"]
                end = min(duration, start / rate + part["end"])
                if space or token[0].isspace():
                    # The subtitle formatter concatenates words with their leading spaces.
                    words.append({"word": " " + token.strip(), "start": begin, "end": end})
                else:
                    words[-1]["word"] += token.strip()
                    words[-1]["end"] = end
            space = token.endswith(" ")
        kept = []
        for word in words:
            midpoint = (word["start"] + word["end"]) / 2
            if left / rate <= midpoint < (left + stride) / rate and word["start"] < duration:
                word["end"] = min(duration, max(word["end"], word["start"] + 0.08))
                kept.append(word)
        if kept:
            segments.append({
                "start": kept[0]["start"], "end": kept[-1]["end"],
                "text": "".join(w["word"] for w in kept).strip(), "words": kept,
            })
    return {"segments": segments, "duration": duration, "language": language}


def resegment_by_phrase(data: dict, pause_split_s: float = DEFAULT_PHRASE_PAUSE_SPLIT_S) -> dict:
    """Re-segment transcription data so each SRT entry contains one complete phrase/sentence.
    Uses word-level timestamps to split on punctuation and natural speech pauses."""
    
    # Heuristic Fix for Whisper Attention Stretching:
    # Whisper often stretches the *start* of the very first word in a segment
    # backwards across any preceding background noise or silence.
    # Clamp only the first word of a segment (or a word preceded by a real pause)
    # so we never create artificial mid-sentence gaps inside continuous speech.
    MAX_WORD_DURATION = 1.0
    for seg in data.get('segments', []):
        seg_words = seg.get('words', [])
        for idx_w, w in enumerate(seg_words):
            if w['end'] - w['start'] > MAX_WORD_DURATION:
                if idx_w == 0 or (w['start'] - seg_words[idx_w - 1]['end']) > 0.25:
                    w['start'] = max(w['start'], w['end'] - MAX_WORD_DURATION)

    # Flatten all words from all segments, merging subword fragments
    # (e.g. " 2" + "%", " AI" + "-associated") that lack leading whitespace
    # so word counts and token normalization operate on true whole words.
    # Safeguard: if NO token across the input starts with whitespace (e.g.
    # after reloading a stripped _words.json), treat every token as a word.
    raw_tokens = [
        dict(w)
        for seg in data.get('segments', [])
        for w in seg.get('words', [])
        if w.get('word', '') and w.get('word', '').strip()
    ]
    has_leading_space = any(w['word'][0].isspace() for w in raw_tokens)

    merged_words = []
    for w in raw_tokens:
        raw = w.get('word', '')
        if merged_words and has_leading_space and not raw[0].isspace():
            prev_w = merged_words[-1]
            prev_w['word'] = prev_w['word'] + raw
            prev_w['end'] = max(float(prev_w.get('end', 0.0)), float(w.get('end', 0.0)))
        else:
            merged_words.append(w)

    # Post-alignment cleanup:
    # 1. Split fused comma tokens like "figures,Junker" or "45.9%,whether"
    #    (only when comma is followed by a letter so numbers like "1,000" stay intact).
    # 2. Collapse consecutive identical bare-word stutters/echoes (e.g. "this This", "which which").
    all_words = []
    for w in merged_words:
        txt = w['word'].strip()
        m = re.fullmatch(r"([^\s,]+,)([A-Za-z][^\s]*)", txt)
        parts = [m.group(1), m.group(2)] if m else [txt]
        if len(parts) == 2:
            s_t = float(w.get('start', 0.0))
            e_t = float(w.get('end', s_t))
            mid = round((s_t + e_t) / 2.0, 3)
            w1 = dict(w); w1['word'] = ' ' + parts[0]; w1['end'] = mid
            w2 = dict(w); w2['word'] = ' ' + parts[1]; w2['start'] = mid
            candidates = [w1, w2]
        else:
            w1 = dict(w); w1['word'] = ' ' + parts[0]
            candidates = [w1]

        for cw in candidates:
            if all_words:
                prev_txt = all_words[-1]['word'].strip()
                curr_txt = cw['word'].strip()
                if (
                    re.fullmatch(r"[A-Za-z]+", prev_txt)
                    and re.fullmatch(r"[A-Za-z]+", curr_txt)
                    and prev_txt.lower() == curr_txt.lower()
                    and (float(cw.get('start', 0.0)) - float(all_words[-1].get('end', 0.0))) <= 0.35
                ):
                    all_words[-1]['end'] = max(float(all_words[-1].get('end', 0.0)), float(cw.get('end', 0.0)))
                    continue
            all_words.append(cw)

    if not all_words:
        # Some segments can come back without word timestamps.
        # Preserve original segment text instead of returning an empty SRT.
        fallback_segments = []
        for seg in data.get('segments', []):
            text = (seg.get('text') or '').strip()
            if not text:
                continue
            start = seg.get('start', 0.0)
            end = seg.get('end', start)
            fallback_segments.append({
                'start': start,
                'end': end,
                'text': text,
                'words': seg.get('words', [])
            })
        return {'segments': fallback_segments}

    # Prefer sentence-level boundaries. Commas are soft boundaries.
    hard_end_chars = {'.', '!', '?', ';', ':'}
    weak_tail_tokens = {
        "e", "mas", "que", "de", "do", "da", "dos", "das",
        "pra", "para", "com", "se", "em", "no", "na", "nos", "nas",
        "and", "or", "but", "that", "of", "in", "on", "at", "to", "for", "as",
        "dan", "atau", "tapi", "tetapi", "yang", "di", "ke", "dari", "pada",
        "dalam", "dengan", "untuk", "buat", "karena", "sebab", "kalau", "kalo",
        "jika", "bahwa", "si"
    }
    discourse_starters = {
        "entao", "então", "agora", "enfim", "porem", "porém",
        "porque", "pois", "só", "aí",
        "but", "so", "however", "then", "now", "because", "yet",
        "padahal", "tapi", "tetapi", "namun", "jadi", "nah", "terus", "lalu",
        "kemudian", "lagian", "lagipula", "malah", "malahan", "soalnya",
        "karena", "sebab", "sebenarnya", "sebetulnya", "bahkan", "selain",
        "sementara", "sedangkan", "meskipun", "walaupun", "apalagi", "makanya"
    }
    clause_end_particles = {
        "loh", "lho", "kok", "kan", "nih", "tuh", "dong", "sih", "deh", "lah"
    }
    capitalized_sentence_starters = discourse_starters | {
        # Indonesian pronouns / demonstratives / common sentence openers (never proper nouns)
        "saya", "aku", "gue", "gua", "kita", "kami", "kamu", "kau", "lu", "lo",
        "dia", "ia", "mereka", "ini", "itu", "orang", "hal",
        "kalau", "kalo", "jika", "bila", "apabila", "waktu", "saat", "ketika", "pas",
        "coba", "jangan", "mending", "mendingan", "biar", "supaya", "agar",
        "harusnya", "seharusnya", "sebisanya", "mungkin", "memang", "emang",
        "barusan", "tadi", "kemarin", "sekarang", "besok", "oke", "ok", "ya", "iya",
        # English / Portuguese non-proper sentence openers (excluding 'I' which is always capitalized)
        "you", "he", "she", "it", "we", "they", "this", "that", "these", "those",
        "there", "here", "what", "why", "how", "when", "where", "who",
        "although", "though", "if", "unless", "until", "while", "since",
        "let's", "lets", "okay", "well", "except", "despite",
        "eu", "tu", "você", "voce", "ele", "ela", "nós", "nos", "eles", "elas",
        "isso", "isto", "aquilo", "quando", "como", "onde", "embora", "enquanto",
    }
    # Multi-word conversational clause/sentence openers for unpunctuated 30s Whisper windows
    unpunctuated_bigram_starters = {
        ("now", "let's"), ("now", "lets"), ("now", "the"), ("now", "if"), ("now", "what"),
        ("now", "we"), ("now", "you"), ("now", "it"), ("now", "it's"), ("now", "in"),
        ("okay", "let's"), ("okay", "lets"), ("ok", "let's"), ("ok", "lets"),
        ("well", "now"), ("well", "let's"), ("well", "if"),
        ("let's", "change"), ("let's", "say"), ("let's", "add"), ("let's", "take"),
        ("let's", "look"), ("let's", "see"), ("lets", "change"), ("lets", "say"),
        ("which", "is"), ("which", "means"), ("and", "so"), ("and", "now"),
        ("and", "then"), ("but", "now"), ("but", "if"), ("but", "when"),
    }

    def _norm_token(t: str) -> str:
        t = (t or "").strip().lower()
        t = re.sub(r"[^\wÀ-ÖØ-öø-ÿ']", "", t)
        return t

    def _is_title_case_word(t: str) -> bool:
        """True for Title-Case words ('Padahal', 'Now', 'Oke?'), False for acronyms ('AI', 'US', 'IMF') and 1-letter 'I'."""
        alpha = "".join(ch for ch in (t or "").strip() if ch.isalpha())
        return len(alpha) >= 2 and alpha[0].isupper() and alpha[1:].islower()

    new_segments = []
    current_words = []

    def process_and_add_phrase(words_list):
        if not words_list: return
        
        # 2. Heuristic Fix for DTW rogue alignment gaps:
        # If Whisper aligned a word to early background noise, there will be a massive 
        # time gap between that word and the rest of the sentence. We sweep these 
        # rogue early words forward to rest naturally right before the real speech.
        for i in range(len(words_list) - 2, -1, -1):
            w_curr = words_list[i]
            w_next = words_list[i+1]
            if w_next['start'] - w_curr['end'] > 1.5:
                # Gap is excessively large. Pull current word forward.
                dur = w_curr['end'] - w_curr['start']
                w_curr['end'] = w_next['start'] - 0.05
                w_curr['start'] = max(0.0, w_curr['end'] - dur)
                
        phrase_text = ''.join(w['word'] for w in words_list).strip()
        if phrase_text:
            new_segments.append({
                'start': words_list[0]['start'],
                'end': words_list[-1]['end'],
                'text': phrase_text,
                'words': list(words_list)
            })

    for i, word in enumerate(all_words):
        if i > 0 and current_words:
            prev = all_words[i - 1]
            gap = float(word.get("start", 0.0)) - float(prev.get("end", 0.0))
            word_raw = word.get("word", "")
            next_norm = _norm_token(word_raw)
            prev_norm = _norm_token(prev.get("word", ""))
            prev_is_hanging = prev_norm in HANGING_TAIL_WORDS
            is_cap_start = _is_title_case_word(word_raw)
            after_norm = _norm_token(all_words[i + 1].get("word", "")) if (i + 1 < len(all_words)) else ""

            # Split when there is a real pause between spoken words.
            # Require a larger pause when the current phrase is still very short,
            # which helps avoid dangling words at subtitle starts/ends.
            pause_threshold = pause_split_s
            if len(current_words) <= 2:
                pause_threshold = max(pause_split_s, 1.20)
            elif len(current_words) <= 5:
                pause_threshold = max(pause_split_s, 1.00)

            # A very large pause is almost certainly a real sentence boundary.
            # In that case, allow the split even after a function word, since
            # blocking it would only push the boundary to a worse location.
            big_gap = gap >= max(pause_split_s * 1.5, 1.20)

            # Do not split on a pause if the previous word is a function word
            # (article, preposition, conjunction, auxiliary) -- it cannot end
            # a line, unless the pause is emphatically sentence-level.
            if gap >= pause_threshold and (not prev_is_hanging or big_gap):
                process_and_add_phrase(current_words)
                current_words = []
            # Additional clause boundary split for long run-ons with light pauses.
            elif len(current_words) >= 10 and gap >= 0.45 and not prev_is_hanging:
                process_and_add_phrase(current_words)
                current_words = []
            # Discourse-starter split after enough context.
            elif (len(current_words) >= 6 and gap >= 0.08
                  and next_norm in discourse_starters
                  and not prev_is_hanging):
                process_and_add_phrase(current_words)
                current_words = []
            # Unpunctuated sentence boundary: Whisper frequently drops periods
            # in conversational speech (especially after final particles like
            # 'loh', 'kok', 'nih', 'kan' or demonstratives like 'itu', 'ini')
            # while still capitalizing the first word of the new sentence.
            elif (len(current_words) >= 3 and not prev_is_hanging and is_cap_start
                  and (prev_norm in clause_end_particles
                       or (len(current_words) >= 4 and next_norm in capitalized_sentence_starters))):
                process_and_add_phrase(current_words)
                current_words = []
            # Unpunctuated lowercase 30s Whisper window: split on multi-word
            # conversational clause openers ("now let's", "okay let's", "well now", etc.)
            # once the current clause is already substantial.
            elif (len(current_words) >= 6 and not prev_is_hanging
                  and (next_norm, after_norm) in unpunctuated_bigram_starters
                  and prev_norm not in {"well", "okay", "ok", "and", "but", "so", "right", "just"}):
                process_and_add_phrase(current_words)
                current_words = []
            # Clause-final particle followed by a noticeable pause.
            elif (len(current_words) >= 5 and prev_norm in clause_end_particles
                  and gap >= 0.25 and next_norm not in clause_end_particles):
                process_and_add_phrase(current_words)
                current_words = []

        current_words.append(word)
        text = word['word'].strip()

        if text and text[-1] in hard_end_chars:
            process_and_add_phrase(current_words)
            current_words = []
            continue

        # Optional comma split: only when phrase is already substantial and
        # there is at least a slight natural pause after the comma.
        if text and text[-1] == ',' and i < len(all_words) - 1:
            next_word = all_words[i + 1]
            comma_gap = float(next_word.get("start", 0.0)) - float(word.get("end", 0.0))
            last_norm = _norm_token(text)
            next_norm = _norm_token(next_word.get("word", ""))
            # Avoid splitting right after weak connectors.
            tail_is_weak = last_norm in weak_tail_tokens
            # Split more assertively to avoid paragraph-long lines:
            # - substantial clause + tiny pause, or
            # - medium clause + clearer pause.
            if not tail_is_weak and (
                (len(current_words) >= 8 and comma_gap >= 0.06) or
                (len(current_words) >= 5 and comma_gap >= 0.12) or
                (len(current_words) >= 6 and next_norm in discourse_starters and comma_gap >= 0.04)
            ):
                process_and_add_phrase(current_words)
                current_words = []

    # Remaining words with no trailing punctuation
    process_and_add_phrase(current_words)

    return {'segments': new_segments}

diarization_pipeline = None

def apply_diarization(wav_path: str, segments_data: dict, hf_token: str) -> dict:
    global diarization_pipeline

    if not hf_token:
        print("   Skipping diarization: --hf-token is required")
        log_event("apply_diarization skipped: no hf_token provided")
        return segments_data

    if torch.cuda.is_available():
        gc.collect()
        torch.cuda.empty_cache()

    if diarization_pipeline is None:
        print("   Loading Pyannote Diarization pipeline...")
        try:
            diarization_pipeline = Pipeline.from_pretrained(
                "pyannote/speaker-diarization-3.1",
                token=hf_token
            )
            if torch.cuda.is_available():
                diarization_pipeline.to(torch.device("cuda"))
        except Exception as e:
            print(f"   Failed to load diarization pipeline: {e}")
            log_event(f"apply_diarization pipeline load error: {e}")
            return segments_data

    print("   Running speaker diarization...")
    log_event(f"apply_diarization start file={wav_path}")
    try:
        diarization = diarization_pipeline(wav_path)

        for seg in segments_data.get("segments", []):
            seg_start = seg["start"]
            seg_end = seg["end"]
            mid_point = seg_start + ((seg_end - seg_start) / 2)

            best_speaker = ""
            for turn, _, speaker in diarization.itertracks(yield_label=True):
                if turn.start <= mid_point <= turn.end:
                    best_speaker = speaker
                    break

            if best_speaker:
                seg["speaker"] = best_speaker

        print("   Diarization complete.")
        log_event("apply_diarization success")
    except Exception as e:
        print(f"   Diarization failed: {e}")
        log_event(f"apply_diarization error={e}")

    if torch.cuda.is_available():
        gc.collect()
        torch.cuda.empty_cache()

    return segments_data

def export_word_srt(data: dict, path: str) -> bool:
    cues = []
    for segment in data.get("segments", []):
        for word in segment.get("words", []):
            text = (word.get("word") or "").strip()
            if not text:
                continue
            start = max(0.0, word["start"])
            end = max(start + 0.002, word["end"])
            cues.append({"start": start, "end": end, "text": text})
    if not cues and any(seg.get("text", "").strip() for seg in data.get("segments", [])):
        print("   No word timestamps available for word SRT.")
        return False
    return convert_data_to_srt({"segments": cues}, path)


def audit_subtitle_warnings(segmented_data: dict, word_source_data: dict | None = None, print_alerts: bool = True) -> list[str]:
    """Non-blocking QA scanner for render/alignment issues to alert the user:
    1. Repeated-take / duplicate phrase spans (8+ word n-grams >= 10s apart).
    2. Abrupt mid-sentence cuts before a >= 1.5s gap.
    3. Numeric/symbol tokens with collapsed durations (< 0.12s).
    """
    warnings: list[str] = []
    segs = segmented_data.get("segments", []) or []

    def _fmt(sec: float) -> str:
        s = max(0, int(sec))
        return f"{s // 60:02d}:{s % 60:02d}"

    # 1. Repeated-take detection (8-word n-grams >= 10s apart)
    token_stream: list[tuple[str, float]] = []
    for seg in segs:
        st = float(seg.get("start", 0.0))
        for tok in (seg.get("text") or "").split():
            norm = re.sub(r"[^a-z0-9]", "", tok.lower())
            if norm:
                token_stream.append((norm, st))

    N = 8
    seen: dict[tuple[str, ...], float] = {}
    reported_repeat_ts: list[tuple[float, float]] = []
    for i in range(len(token_stream) - N + 1):
        gram = tuple(t for t, _ in token_stream[i : i + N])
        t_now = token_stream[i][1]
        if gram in seen:
            t_prev = seen[gram]
            if (t_now - t_prev) >= 10.0:
                if not any(abs(t_prev - p) < 20.0 and abs(t_now - n) < 20.0 for p, n in reported_repeat_ts):
                    reported_repeat_ts.append((t_prev, t_now))
                    snippet = " ".join(gram)
                    warnings.append(
                        f"Possible repeated take: '{snippet}...' at {_fmt(t_prev)} and {_fmt(t_now)}"
                    )
        else:
            seen[gram] = t_now

    # 2. Abrupt mid-sentence cuts before a long pause (>= 1.5s)
    weak_cut_words = {
        "of", "to", "in", "on", "at", "for", "with", "from", "by", "as",
        "and", "or", "but", "each", "the", "a", "an", "that", "this",
        "their", "his", "her", "our", "your", "its", "into", "against",
        "between", "about", "actual", "some", "very",
    }
    for i in range(len(segs) - 1):
        txt = (segs[i].get("text") or "").strip()
        if not txt or txt[-1] in ".?!\"'":
            continue
        gap = float(segs[i + 1].get("start", 0.0)) - float(segs[i].get("end", 0.0))
        last_word = re.sub(r"[^a-z0-9]", "", txt.split()[-1].lower())
        if gap >= 1.5 and last_word in weak_cut_words:
            warnings.append(
                f"Possible abrupt cut at {_fmt(float(segs[i].get('end', 0.0)))} "
                f"(gap {gap:.1f}s): \"...{' '.join(txt.split()[-5:])}\""
            )

    # 3. Collapsed numeric/symbol durations (< 0.12s)
    src_words: list[dict] = []
    if word_source_data:
        for seg in word_source_data.get("segments", []) or []:
            src_words.extend(seg.get("words", []) or [])
        if not src_words:
            src_words = list(word_source_data.get("words", []) or [])
    short_nums = []
    for w in src_words:
        wt = (w.get("word") or "").strip()
        dur = float(w.get("end", 0.0)) - float(w.get("start", 0.0))
        if re.search(r"[\d%$]", wt) and dur < 0.12:
            short_nums.append(f"{wt!r}({dur*1000:.0f}ms@{_fmt(float(w.get('start', 0.0)))})")
    if short_nums:
        sample = ", ".join(short_nums[:8])
        more = f" (+{len(short_nums) - 8} more)" if len(short_nums) > 8 else ""
        warnings.append(
            f"Short numeric/symbol durations (<120ms): {len(short_nums)} token(s): {sample}{more}"
        )

    if print_alerts and warnings:
        print("\n   ⚠️  [ALERT] Subtitle / Edit QA Warnings:")
        for msg in warnings:
            print(f"      - {msg}")
        print("")

    return warnings


def convert_data_to_srt(data: dict, srt_path: str):
    try:
        with open(srt_path, 'w', encoding='utf-8') as f:
            idx = 1
            for seg in data.get('segments', []):
                text = seg['text'].strip()
                if not text: continue
                start, end = format_srt_time(seg['start']), format_srt_time(seg['end'])
                speaker = seg.get("speaker", "")
                if speaker:
                    text = f"[{speaker}] {text}"
                f.write(f"{idx}\n{start} --> {end}\n{text}\n\n")
                idx += 1
        return True
    except Exception: return False

def sanitize_subtitle_segments(
    data: dict,
    min_duration: float = DEFAULT_MIN_SUB_DURATION,
    max_repeat_run: int = DEFAULT_MAX_REPEAT_RUN
) -> dict:
    segments = sorted(
        list(data.get("segments", [])),
        key=lambda s: (float(s.get("start", 0.0)), float(s.get("end", 0.0)))
    )
    if not segments:
        return data

    norm_counts = Counter()
    sig_counts = Counter()
    for seg in segments:
        norm = _normalize_text_for_compare((seg.get("text") or "").strip())
        if norm:
            norm_counts[norm] += 1
            sig = _text_signature(norm)
            if sig:
                sig_counts[sig] += 1

    # Detect likely hallucinated loops (short phrases repeated many times).
    dominant_norms = {
        n for n, c in norm_counts.items()
        if c >= 5 and len(n.split()) <= 8 and len(n) <= 45
    }
    # Also catch repeated long promo loops by signature.
    dominant_sigs = {s for s, c in sig_counts.items() if c >= 3}

    cleaned = []
    last_norm = None
    repeat_run = 0

    for seg in segments:
        text = (seg.get("text") or "").strip()
        if not text:
            continue

        norm = _normalize_text_for_compare(text)

        # Drop standalone dominant-loop lines.
        if norm in dominant_norms:
            continue
        if _text_signature(norm) in dominant_sigs:
            continue

        # Drop near-duplicate short lines that occur within 1 second.
        if cleaned:
            prev = cleaned[-1]
            prev_norm = _normalize_text_for_compare(prev.get("text", ""))
            if norm and norm == prev_norm and (float(seg.get("start", 0.0)) - prev["start"]) <= 1.0:
                continue
            # Drop single-word boundary echo cues (e.g. "...agreement." followed by "agreement.")
            norm_words = norm.split()
            prev_words = prev_norm.split()
            if (
                len(norm_words) == 1
                and prev_words
                and norm_words[0] == prev_words[-1]
                and (float(seg.get("start", 0.0)) - float(prev.get("end", 0.0))) <= 1.0
            ):
                continue

        if norm and norm == last_norm:
            repeat_run += 1
        else:
            repeat_run = 1
            last_norm = norm

        # Guard against catastrophic repetition loops (e.g., hundreds of "Vamos.")
        if repeat_run > max_repeat_run:
            continue

        start = float(seg.get("start", 0.0))
        end = float(seg.get("end", start))
        if end < start:
            end = start

        cleaned.append({
            "start": start,
            "end": end,
            "text": text,
            "words": seg.get("words", [])
        })

    if not cleaned:
        return {"segments": []}

    # N-gram hallucination detection: drop segments dominated by repeating substrings
    halluc_ngrams = _detect_hallucination_ngrams(cleaned, ngram_size=4, threshold=15)
    if halluc_ngrams:
        cleaned = [
            seg for seg in cleaned
            if _segment_hallucination_ratio(seg, halluc_ngrams) < 0.6
        ]

    if not cleaned:
        return {"segments": []}

    # Enforce readable minimum durations by extending end time
    # without crossing into the next segment start.
    for i in range(len(cleaned)):
        cur = cleaned[i]
        desired_end = cur["start"] + min_duration
        if cur["end"] < desired_end:
            if i < len(cleaned) - 1:
                next_start = cleaned[i + 1]["start"]
                cur["end"] = min(desired_end, max(cur["end"], next_start - 0.02))
            else:
                cur["end"] = desired_end
        if cur["end"] <= cur["start"]:
            cur["end"] = cur["start"] + 0.20

    cleaned.sort(key=lambda s: (s["start"], s["end"]))

    # Merge tiny orphan fragments into neighboring segments so lines start/end cleanly.
    # Guard with timing so genuine standalone short utterances are preserved.
    MERGE_GAP_MAX = 1.0  # was 0.35 -- allows genuine intra-sentence pauses

    def _is_fragment_text(t: str) -> bool:
        s = (t or "").strip().lower()
        if not s:
            return True
        tokens = re.findall(r"\w+", s, flags=re.UNICODE)
        if not tokens:
            return True

        # Legitimate one-word replies must survive.
        common_standalone = {
            "yes", "no", "ok", "okay", "right", "sure", "thanks", "thank",
            "sorry", "please", "hello", "hi", "hey", "bye", "wait",
            "sim", "não", "nao", "oi", "olá", "ola", "tchau", "obrigado",
            "obrigada", "valeu", "beleza",
            "ya", "iya", "tidak", "enggak", "nggak", "gak", "bukan", "oke",
            "ok", "halo", "hai", "makasih", "terima kasih", "maaf", "permisi",
            "tolong", "tunggu", "sebentar", "siap", "paham", "ngerti"
        }
        if len(tokens) == 1 and tokens[0] in common_standalone:
            return False

        # Any other single-token segment is an orphan.
        if len(tokens) == 1:
            return True

        # Two tokens or fewer with no sentence-ending punctuation.
        if len(tokens) <= 2 and s[-1] not in ".!?":
            return True

        # Hanging tail on a SHORT phrase indicates a genuine orphan.
        # Longer phrases were already vetted by resegment_by_phrase and
        # are legitimate standalone lines even if they end on a function
        # word (e.g. "For example when Vox said that").
        if len(tokens) <= 4 and tokens[-1] in HANGING_TAIL_WORDS:
            return True

        return False

    merged = []
    i = 0
    while i < len(cleaned):
        cur = cleaned[i]
        txt = (cur.get("text") or "").strip()
        if _is_fragment_text(txt):
            cur_start = float(cur.get("start", 0.0))
            cur_end = float(cur.get("end", cur_start))
            if merged:
                prev = merged[-1]
                prev_end = float(prev.get("end", 0.0))
                if (cur_start - prev_end) <= MERGE_GAP_MAX:
                    prev["text"] = f"{prev.get('text', '').rstrip()} {txt}".strip()
                    prev["end"] = max(prev_end, cur_end)
                    # Also merge word timestamps so split_long_subtitle_segments
                    # (which rebuilds text from words) doesn't drop the fragment.
                    cur_words = list(cur.get("words", []) or [])
                    if cur_words:
                        prev["words"] = list(prev.get("words", []) or []) + cur_words
                    i += 1
                    continue
            if i + 1 < len(cleaned):
                nxt = cleaned[i + 1]
                nxt_start = float(nxt.get("start", 0.0))
                if (nxt_start - cur_end) <= MERGE_GAP_MAX:
                    nxt["text"] = f"{txt} {nxt.get('text', '').lstrip()}".strip()
                    nxt["start"] = min(nxt_start, cur_start)
                    # Also merge word timestamps so split_long_subtitle_segments
                    # (which rebuilds text from words) doesn't drop the fragment.
                    cur_words = list(cur.get("words", []) or [])
                    if cur_words:
                        nxt["words"] = cur_words + list(nxt.get("words", []) or [])
                    i += 1
                    continue
        merged.append(cur)
        i += 1

    cleaned = merged
    cleaned = dedupe_cross_segment_boundaries({"segments": cleaned}).get("segments", cleaned)
    return {"segments": cleaned}

def split_long_subtitle_segments(
    data: dict,
    max_duration: float = DEFAULT_MAX_SUB_DURATION,
    max_words: int = DEFAULT_MAX_SUB_WORDS
) -> dict:
    segments = sorted(
        list(data.get("segments", [])),
        key=lambda s: (float(s.get("start", 0.0)), float(s.get("end", 0.0)))
    )
    if not segments:
        return {"segments": []}

    out = []
    split_chars = {".", "!", "?", ";", ":", ","}

    def flush_chunk(chunk_words):
        if not chunk_words:
            return
        text = "".join(w.get("word", "") for w in chunk_words).strip()
        if not text:
            return
        out.append({
            "start": float(chunk_words[0].get("start", 0.0)),
            "end": float(chunk_words[-1].get("end", float(chunk_words[0].get("start", 0.0)))),
            "text": text,
            "words": list(chunk_words)
        })

    for seg in segments:
        text = (seg.get("text") or "").strip()
        words = seg.get("words", []) or []
        start = float(seg.get("start", 0.0))
        end = float(seg.get("end", start))

        if not text:
            continue

        # If word timestamps are unavailable, do a conservative text chunk split.
        if not words:
            toks = text.split()
            if len(toks) <= max_words and (end - start) <= max_duration:
                out.append({**seg, "start": start, "end": end, "text": text})
                continue
            i = 0
            while i < len(toks):
                j = min(len(toks), i + max_words)
                chunk = " ".join(toks[i:j]).strip()
                if chunk:
                    frac_start = start + (end - start) * (i / max(1, len(toks)))
                    frac_end = start + (end - start) * (j / max(1, len(toks)))
                    out.append({"start": frac_start, "end": max(frac_end, frac_start + 0.2), "text": chunk, "words": []})
                i = j
            continue

        # Word-aware split with punctuation preference.
        cur = []
        for idx, w in enumerate(words):
            cur.append(w)
            cur_start = float(cur[0].get("start", start))
            cur_end = float(cur[-1].get("end", cur_start))
            cur_dur = max(0.0, cur_end - cur_start)
            cur_count = len(cur)
            wtxt = str(w.get("word", "")).strip()

            # split at punctuation once chunk is substantial
            if (
                wtxt and wtxt[-1] in split_chars and
                (cur_count >= max(6, max_words // 2) or cur_dur >= max_duration * 0.65)
            ):
                flush_chunk(cur)
                cur = []
                continue

            # hard guard split
            words_remaining_after = len(words) - 1 - idx
            if (cur_count >= max_words or cur_dur >= max_duration) and not (
                0 < words_remaining_after <= 2 and cur_dur < max_duration * 1.10
            ):
                if len(cur) == 1:
                    flush_chunk(cur)
                    cur = []
                else:
                    chosen = None
                    # prefer latest punctuation boundary inside current chunk, but not too skewed
                    for j in range(len(cur) - 3, 2, -1):
                        tw = str(cur[j].get("word", "")).strip()
                        if tw and tw[-1] in split_chars:
                            chosen = j + 1
                            break
                    if chosen is None:
                        # Prefer splitting near the balanced midpoint of the remaining words
                        total_rem = len(cur) + words_remaining_after
                        if total_rem <= int(max_words * 1.6):
                            mid = max(4, min(len(cur) - 4, total_rem // 2))
                        else:
                            mid = len(cur) // 2

                        clause_break_before = {
                            "but", "because", "since", "while", "when", "if", "although", "though", "unless", "until",
                            "so", "however", "yet", "which", "where", "now", "okay", "ok", "well", "let's", "lets",
                            "despite", "except",
                            "mas", "porém", "porem", "porque", "pois", "quando", "enquanto", "embora", "se", "caso", "então", "entao",
                            "tapi", "tetapi", "namun", "padahal", "soalnya", "karena", "sebab", "kalau", "kalo", "jika", "bila",
                            "apabila", "ketika", "saat", "waktu", "lalu", "kemudian", "terus", "maka", "makanya", "sedangkan",
                            "sementara", "meskipun", "walaupun", "agar", "supaya", "biar", "sehingga", "sampai", "lagian", "malah"
                        }
                        clause_break_after = {
                            "loh", "lho", "kok", "kan", "nih", "tuh", "dong", "sih", "deh", "lah"
                        }
                        # Tier 2: coordinating conjunctions, predicate auxiliaries (after a >=5-word subject),
                        # and heavier prepositions that introduce adjunct clauses/phrases.
                        tier2_words = {
                            "and", "or", "with", "without", "before", "after", "through", "into", "between",
                            "during", "against", "under", "over", "behind", "across", "toward", "towards", "upon", "within",
                            "e", "ou", "com", "sem", "para", "pra", "por", "como", "que",
                            "dan", "atau", "dengan", "tanpa", "untuk", "buat", "yang", "adalah", "akan", "bisa", "sudah", "belum", "sedang"
                        }
                        predicate_aux = {
                            "is", "are", "was", "were", "has", "have", "had", "will", "would", "can", "could", "should", "may", "might", "must"
                        }
                        # Tier 3: lighter prepositions (excluding 'of', articles, and object pronouns
                        # which bind tightly to the preceding noun/verb).
                        tier3_words = {
                            "in", "to", "for", "on", "at", "by", "from",
                            "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas",
                            "di", "ke", "dari", "pada", "dalam", "tidak", "gak", "nggak", "si"
                        }
                        # Tight bigrams that must never be split across two subtitle segments
                        tight_pairs = {
                            ("as", "if"), ("as", "though"), ("as", "well"), ("even", "if"), ("even", "though"),
                            ("so", "that"), ("such", "that"), ("in", "order"), ("according", "to"), ("due", "to"),
                            ("up", "to"), ("prior", "to"), ("close", "to"), ("next", "to"), ("thanks", "to"),
                            ("short", "of"), ("part", "of"), ("bunch", "of"), ("amount", "of"), ("lot", "of"),
                            ("lots", "of"), ("loads", "of"), ("some", "of"), ("all", "of"), ("most", "of"),
                            ("majority", "of"), ("cost", "of"), ("price", "of"), ("world", "of"), ("bank", "of"),
                            ("out", "of"), ("instead", "of"), ("because", "of"), ("kind", "of"), ("sort", "of"),
                            ("priced", "at"), ("look", "at"), ("looking", "at"), ("based", "in"), ("based", "on"),
                            ("trying", "to"), ("started", "to"), ("starting", "to"), ("going", "to"), ("want", "to"),
                            ("need", "to"), ("needs", "to"), ("have", "to"), ("has", "to"), ("had", "to"),
                            ("used", "to"), ("able", "to"), ("continue", "to"), ("come", "to"), ("borrows", "to"),
                            ("well", "now"), ("right", "now"), ("just", "now"),
                        }

                        min_side = min(4, max(2, len(cur) // 3))
                        low_j = max(min_side, len(cur) // 4)
                        high_j = min(len(cur) - min_side, (len(cur) * 3) // 4 + 1)
                        if low_j >= high_j:
                            low_j = 2
                            high_j = len(cur) - 1

                        best_score = 999
                        for j in range(low_j, high_j):
                            prev_tok = _norm_token(str(cur[j - 1].get("word", "")))
                            if prev_tok in HANGING_TAIL_WORDS:
                                continue
                            tw = _norm_token(str(cur[j].get("word", "")))
                            if tw in HANGING_START_WORDS:
                                continue
                            if (prev_tok, tw) in tight_pairs:
                                continue
                            if tw in clause_break_before or prev_tok in clause_break_after:
                                score = abs(j - mid) - 100
                                if score < best_score:
                                    best_score = score
                                    chosen = j
                            elif tw in tier2_words or (j >= 5 and tw in predicate_aux):
                                score = abs(j - mid) - 30
                                if score < best_score:
                                    best_score = score
                                    chosen = j
                            elif tw in tier3_words:
                                score = abs(j - mid)
                                if score < best_score:
                                    best_score = score
                                    chosen = j
                        if chosen is None:
                            # Last resort: walk outwards from mid and pick the
                            # first position whose preceding word is not hanging.
                            for off in range(0, len(cur)):
                                found = False
                                for j in (mid - off, mid + off):
                                    if min_side <= j <= len(cur) - min_side:
                                        prev_tok = _norm_token(str(cur[j - 1].get("word", "")))
                                        start_tok = _norm_token(str(cur[j].get("word", "")))
                                        if (prev_tok not in HANGING_TAIL_WORDS
                                                and start_tok not in HANGING_START_WORDS
                                                and (prev_tok, start_tok) not in tight_pairs):
                                            chosen = j
                                            found = True
                                            break
                                if found:
                                    break
                        if chosen is None:
                            chosen = max(1, mid)
                    left = cur[:chosen]
                    right = cur[chosen:]
                    flush_chunk(left)
                    cur = right

        flush_chunk(cur)

    return {"segments": out}



def _tokenize_for_dedup(text: str):
    """Split into word-like tokens, preserving trailing punctuation."""
    return [t for t in (text or "").split() if t]


def dedupe_cross_segment_boundaries(data: dict) -> dict:
    """If segment N+1 starts with the same word(s) segment N ended with,
    strip the duplicate words from N+1 and collapse the timing gap.
    Operates word-by-word on whitespace tokens."""
    segs = list(data.get("segments", []))
    if len(segs) < 2:
        return data

    def norm(w):
        return w.strip().lower().strip(".,!?;:")

    out = [segs[0]]
    for i in range(1, len(segs)):
        prev = out[-1]
        cur = dict(segs[i])
        prev_tokens = _tokenize_for_dedup(prev.get("text", ""))
        cur_tokens = _tokenize_for_dedup(cur.get("text", ""))

        max_k = min(len(prev_tokens), len(cur_tokens))
        k = 0
        for cand in range(max_k, 0, -1):
            if [norm(w) for w in prev_tokens[-cand:]] == [norm(w) for w in cur_tokens[:cand]]:
                k = cand
                break

        if k > 0:
            remaining = cur_tokens[k:]
            if not remaining:
                # Entire segment was a duplicate; drop it.
                continue
            new_text = " ".join(remaining)
            cur["text"] = new_text
            # Drop the corresponding leading word timestamps if present.
            words = list(cur.get("words", []) or [])
            if len(words) >= k:
                cur["words"] = words[k:]
            # Collapse the gap: start of this segment becomes end of prev.
            try:
                prev_end = float(prev.get("end", 0.0))
                if prev_end > 0 and float(cur.get("start", 0.0)) > prev_end:
                    cur["start"] = prev_end
            except Exception:
                pass
        out.append(cur)

    return {"segments": out}



def _norm_token(t: str) -> str:
    """Lowercase and strip punctuation from a single token for comparison."""
    t = (t or "").strip().lower()
    t = re.sub(r"[^\wÀ-ÖØ-öø-ÿ]", "", t)
    return t


def _normalize_text_for_compare(text: str) -> str:
    t = (text or "").lower().strip()
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"[^\w\s]", "", t)
    return t

def _text_signature(norm_text: str) -> str:
    """Stable signature for repeated boilerplate lines.
    Uses first tokens + length bucket so long repeated promo text is caught even with small variations.
    """
    if not norm_text:
        return ""
    tokens = norm_text.split()
    if len(tokens) < 5:
        return ""
    prefix = " ".join(tokens[:9])
    length_bucket = len(tokens) // 4
    return f"{prefix}::{length_bucket}"


def _detect_hallucination_ngrams(segments: list, ngram_size: int = 4, threshold: int = 15) -> set:
    """Find N-grams that repeat excessively across all segments."""
    ngram_counter = Counter()
    for seg in segments:
        norm = _normalize_text_for_compare((seg.get("text") or "").strip())
        words = norm.split()
        for i in range(len(words) - ngram_size + 1):
            ngram_counter[tuple(words[i:i + ngram_size])] += 1
    return {ng for ng, c in ngram_counter.items() if c >= threshold}


def _segment_hallucination_ratio(seg: dict, halluc_ngrams: set, ngram_size: int = 4) -> float:
    """Fraction of a segment's words that participate in hallucination N-grams."""
    norm = _normalize_text_for_compare((seg.get("text") or "").strip())
    words = norm.split()
    if len(words) < ngram_size:
        return 0.0
    halluc_positions = set()
    for i in range(len(words) - ngram_size + 1):
        if tuple(words[i:i + ngram_size]) in halluc_ngrams:
            for j in range(i, i + ngram_size):
                halluc_positions.add(j)
    return len(halluc_positions) / max(1, len(words))


def _segment_quality(seg: dict) -> float:
    txt = (seg.get("text") or "").strip()
    if not txt:
        return -10.0
    avg_logprob = float(seg.get("avg_logprob", -1.2))
    no_speech_prob = float(seg.get("no_speech_prob", 0.0))
    compression_ratio = float(seg.get("compression_ratio", 1.5))
    # Higher is better. Penalize likely hallucination signatures.
    return avg_logprob - (0.8 * no_speech_prob) - (0.15 * max(0.0, compression_ratio - 2.2))

def _build_suspicious_windows(segments: list, window_s: float = 45.0) -> set:
    if not segments:
        return set()
    buckets = {}
    for s in segments:
        start = float(s.get("start", 0.0))
        end = float(s.get("end", start))
        txt = (s.get("text") or "").strip()
        norm = _normalize_text_for_compare(txt)
        b = int(start // window_s)
        if b not in buckets:
            buckets[b] = {"count": 0, "short": 0, "norms": Counter(), "micro": 0}
        buckets[b]["count"] += 1
        if len(norm.split()) <= 3:
            buckets[b]["short"] += 1
        if norm:
            buckets[b]["norms"][norm] += 1
        if (end - start) < 0.35:
            buckets[b]["micro"] += 1

    bad = set()
    for b, m in buckets.items():
        total = max(1, m["count"])
        top_repeat = m["norms"].most_common(1)[0][1] if m["norms"] else 0
        short_ratio = m["short"] / total
        micro_ratio = m["micro"] / total
        repeat_ratio = top_repeat / total
        if (total >= 8 and repeat_ratio > 0.35 and short_ratio > 0.50) or (total >= 8 and micro_ratio > 0.45):
            bad.add(b)
    return bad

def normalize_timeline(data: dict, min_duration: float = DEFAULT_MIN_SUB_DURATION) -> dict:
    segs = sorted(list(data.get("segments", [])), key=lambda s: (float(s.get("start", 0.0)), float(s.get("end", 0.0))))
    if not segs:
        return {"segments": []}
    out = []
    prev_end = 0.0
    for seg in segs:
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        start = float(seg.get("start", 0.0))
        end = float(seg.get("end", start))
        start = max(start, prev_end - 0.05)
        if end <= start:
            end = start + min_duration
        out.append({**seg, "start": start, "end": end, "text": text})
        prev_end = end

    for i in range(len(out)):
        desired_end = out[i]["start"] + min_duration
        if i < len(out) - 1:
            next_start = out[i + 1]["start"]
            out[i]["end"] = max(out[i]["end"], min(desired_end, max(out[i]["start"] + 0.20, next_start - 0.02)))
        else:
            out[i]["end"] = max(out[i]["end"], desired_end)
    return {"segments": out}





def merge_missed_segments(primary: dict, rescue: dict) -> dict:
    p = sorted(list(primary.get("segments", [])), key=lambda x: (x.get("start", 0.0), x.get("end", 0.0)))
    r = sorted(list(rescue.get("segments", [])), key=lambda x: (x.get("start", 0.0), x.get("end", 0.0)))
    if not p:
        return {"segments": r}
    if not r:
        return {"segments": p}

    def overlap_ratio(a, b):
        inter = max(0.0, min(a["end"], b["end"]) - max(a["start"], b["start"]))
        if inter <= 0:
            return 0.0
        dur = max(0.001, b["end"] - b["start"])
        return inter / dur

    existing_norm = {_normalize_text_for_compare(s.get("text", "")) for s in p}
    bad_windows = _build_suspicious_windows(p)
    adds = []
    for seg in r:
        txt = (seg.get("text") or "").strip()
        if len(txt) < 3:
            continue
        bucket = int(float(seg.get("start", 0.0)) // 45.0)
        norm = _normalize_text_for_compare(txt)
        if norm and norm in existing_norm and bucket not in bad_windows:
            continue
        max_ov = 0.0
        best_overlap_seg = None
        for ps in p:
            ov = overlap_ratio(ps, seg)
            if ov > max_ov:
                max_ov = ov
                best_overlap_seg = ps

        # In suspicious windows, prefer rescue when it has better confidence score.
        if max_ov >= 0.30 and bucket in bad_windows and best_overlap_seg is not None:
            if _segment_quality(seg) > _segment_quality(best_overlap_seg) + 0.08:
                best_overlap_seg["text"] = seg.get("text", best_overlap_seg.get("text", ""))
                best_overlap_seg["start"] = min(float(best_overlap_seg.get("start", 0.0)), float(seg.get("start", 0.0)))
                best_overlap_seg["end"] = max(float(best_overlap_seg.get("end", 0.0)), float(seg.get("end", 0.0)))
                best_overlap_seg["avg_logprob"] = seg.get("avg_logprob", best_overlap_seg.get("avg_logprob", -1.2))
                best_overlap_seg["no_speech_prob"] = seg.get("no_speech_prob", best_overlap_seg.get("no_speech_prob", 0.0))
                best_overlap_seg["compression_ratio"] = seg.get("compression_ratio", best_overlap_seg.get("compression_ratio", 1.5))
            continue

        if max_ov < 0.30:
            adds.append(seg)

    merged = sorted(p + adds, key=lambda x: (x.get("start", 0.0), x.get("end", 0.0)))
    log_event(f"merge_missed_segments primary={len(p)} rescue={len(r)} suspicious_windows={len(bad_windows)} added={len(adds)} merged={len(merged)}")
    return {"segments": merged}

def run_transcription(file_path: str, args: argparse.Namespace) -> tuple[bool, str]:
    global transcription_model
    base_name = os.path.splitext(os.path.basename(file_path))[0]
    final_srt_path = os.path.join(args.output_dir if args.output_dir else os.path.dirname(file_path), f"{base_name}.srt")

    print(f"🎤 Processing: {base_name}")
    model_path = resolve_model_alias(args.model)
    backend = resolve_model_backend(model_path)
    log_event(f"run_transcription start file={file_path} model={args.model} model_path={model_path} backend={backend} lang={args.lang} task={args.task} "
              f"vad_filter={args.vad_filter} whisper_vad_threshold={args.whisper_vad_threshold} "
              f"whisper_vad_min_silence_ms={args.whisper_vad_min_silence_ms} "
              f"use_vad={args.use_vad} silero_vad_threshold={args.vad_threshold} "
              f"silero_vad_min_silence_ms={args.vad_min_silence_ms} pipeline={getattr(args, 'pipeline', [])}")

    transcription_source = file_path
    temp_files = []

    if not file_path.lower().endswith(".wav"):
        base_wav = extract_audio_to_wav(
            file_path, args.output_dir,
            track=getattr(args, 'track', None),
            keep_stereo=getattr(args, 'keep_stereo', False),
        )
        if base_wav:
            transcription_source = base_wav
            temp_files.append(base_wav)
        elif getattr(args, 'track', None) is not None:
            return False, f"Failed to extract audio track {args.track} from {file_path}"

    _stereo_downmixed = False

    def _downmix_to_mono_16k(src: str) -> str:
        """Downmix an arbitrary audio file to mono 16 kHz."""
        if not src or not os.path.isfile(src):
            return None
        out = os.path.join(
            os.path.dirname(src),
            os.path.splitext(os.path.basename(src))[0] + "_mono16k.wav"
        )
        try:
            subprocess.run([
                "ffmpeg", "-y", "-v", "error",
                "-i", src,
                "-af", "pan=mono|c0=0.5*c0+0.5*c1",
                "-ar", "16000", "-ac", "1",
                out
            ], check=True)
            if os.path.exists(out):
                return out
        except Exception as e:
            log_event(f"downmix_to_mono_16k failed: {e}")
        return None

    for step in getattr(args, 'pipeline', []):
        new_source = None
        if step == 'isolate' and args.isolate:
            new_source = isolate_audio_with_demucs(transcription_source, args.output_dir, model=getattr(args, 'demucs_model', "htdemucs_ft"), shifts=getattr(args, 'demucs_shifts', 2))
        elif step == 'enhance' and args.enhance:
            new_source = preprocess_audio(transcription_source, args.output_dir)
        elif step == 'cl' and args.cl:
            # With --keep-stereo we ran the earlier stages on stereo, but CL
            # was calibrated for mono 16 kHz. Downmix before CL so the
            # compression curve matches the default pipeline.
            if (getattr(args, 'keep_stereo', False)
                    and not _stereo_downmixed):
                mono = _downmix_to_mono_16k(transcription_source)
                if mono:
                    transcription_source = mono
                    temp_files.append(mono)
                    _stereo_downmixed = True
                    log_event(f"keep_stereo pre-CL downmix -> {mono}")
            new_source = apply_compression_limiter(transcription_source, args.output_dir, threshold=getattr(args, 'cl_threshold', 0.125), ratio=getattr(args, 'cl_ratio', 2.0))

        if new_source and os.path.exists(new_source):
            transcription_source = new_source
            temp_files.append(new_source)

    norm_peak_target = getattr(args, "normalize_peak", None)
    if norm_peak_target is not None and os.path.isfile(transcription_source):
        norm_wav = normalize_audio_peak_linear(transcription_source, args.output_dir, target_peak_db=norm_peak_target)
        if norm_wav and os.path.exists(norm_wav):
            transcription_source = norm_wav
            temp_files.append(norm_wav)

    resolved_initial_prompt = _resolve_prompt_arg(getattr(args, "initial_prompt", None))
    resolved_hotwords = _resolve_prompt_arg(getattr(args, "hotwords", None))

    cleaned_data = None

    def _normalize_qwen_result(result):
        segments_out = []
        if isinstance(result, dict):
            if isinstance(result.get("segments"), list):
                source_segments = result.get("segments")
            elif isinstance(result.get("timestamps"), list):
                source_segments = result.get("timestamps")
            elif isinstance(result.get("chunks"), list):
                source_segments = result.get("chunks")
            else:
                source_segments = []
        elif isinstance(result, list) and result and hasattr(result[0], "text") and hasattr(result[0], "time_stamps"):
            # qwen-asr ASRTranscription objects
            source_segments = []
            for item in result:
                ts = getattr(item, "time_stamps", None)
                txt = str(getattr(item, "text", "") or "").strip()
                if not txt:
                    continue
                if not ts:
                    source_segments.append({"text": txt})
                    continue
                if isinstance(ts, list):
                    for ent in ts:
                        if isinstance(ent, dict):
                            source_segments.append({
                                "start": ent.get("start", ent.get("begin", ent.get("from", 0.0))),
                                "end": ent.get("end", ent.get("stop", ent.get("to", 0.0))),
                                "text": str(ent.get("text", txt) or "").strip()
                            })
                        elif isinstance(ent, (list, tuple)) and len(ent) >= 3:
                            source_segments.append({"start": ent[0], "end": ent[1], "text": str(ent[2] or "").strip()})
                else:
                    source_segments.append({"text": txt})
        elif isinstance(result, list):
            source_segments = result
        else:
            source_segments = []

        for seg in source_segments:
            if not isinstance(seg, dict):
                continue
            text = str(seg.get("text", "") or "").strip()
            if not text:
                continue
            start = seg.get("start", seg.get("begin", seg.get("from", 0.0)))
            end = seg.get("end", seg.get("stop", seg.get("to", start)))
            try:
                start = float(start)
                end = float(end)
            except Exception:
                continue
            words = []
            raw_words = seg.get("words", seg.get("tokens", []))
            if isinstance(raw_words, list):
                for w in raw_words:
                    if not isinstance(w, dict):
                        continue
                    wtxt = str(w.get("word", w.get("text", "")) or "")
                    ws = w.get("start", w.get("begin", start))
                    we = w.get("end", w.get("stop", end))
                    try:
                        ws = float(ws)
                        we = float(we)
                    except Exception:
                        continue
                    words.append({"start": ws, "end": we, "word": wtxt})

            segments_out.append({
                "start": start,
                "end": end,
                "text": text,
                "avg_logprob": float(seg.get("avg_logprob", -1.2)),
                "no_speech_prob": float(seg.get("no_speech_prob", 0.0)),
                "compression_ratio": float(seg.get("compression_ratio", 1.5)),
                "words": words
            })

        if not segments_out and isinstance(result, dict):
            if str(result.get("text", "")).strip():
                raise RuntimeError("Qwen returned text without timestamps. Enable timestamp output in qwen-asr.")
        if not segments_out and isinstance(result, list):
            txt_parts = [str(getattr(x, "text", "")).strip() for x in result if hasattr(x, "text")]
            if any(txt_parts):
                raise RuntimeError("Qwen returned text without timestamps. This qwen-asr build may not support timestamp output for your config.")
        return {"segments": segments_out}

    def try_transcribe_whisper(vad_filt):
        vad_params = dict(
            min_silence_duration_ms=args.whisper_vad_min_silence_ms,
            threshold=args.whisper_vad_threshold
        )
        tx_kwargs = dict(
            language=args.lang, task=args.task,
            vad_filter=vad_filt,
            vad_parameters=vad_params,
            beam_size=args.beam_size, best_of=args.best_of, temperature=args.temperature,
            word_timestamps=True,
            condition_on_previous_text=False,
            repetition_penalty=1.1,
            no_repeat_ngram_size=4
        )
        if resolved_initial_prompt:
            tx_kwargs["initial_prompt"] = resolved_initial_prompt
        if resolved_hotwords:
            tx_kwargs["hotwords"] = resolved_hotwords
        segments, info = transcription_model.transcribe(transcription_source, **tx_kwargs)
        res = {
            "segments": [],
            "language": getattr(info, "language", args.lang),
            "duration": float(getattr(info, "duration", 0.0) or 0.0),
        }
        with tqdm(total=round(info.duration, 2), unit='s', desc="   Whisper", dynamic_ncols=True, leave=False) as pbar:
            for seg in segments:
                words_list = []
                if seg.words:
                    for w in seg.words:
                        w_start = min(max(w.start, seg.start), seg.end)
                        w_end = min(max(w.end, seg.start), seg.end)
                        if w_end < w_start:
                            w_end = w_start
                        w_dict = {"start": w_start, "end": w_end, "word": w.word}
                        prob = getattr(w, "probability", None)
                        if prob is not None:
                            w_dict["probability"] = float(prob)
                        words_list.append(w_dict)
                res["segments"].append({
                    "start": seg.start,
                    "end": seg.end,
                    "text": seg.text,
                    "avg_logprob": getattr(seg, "avg_logprob", -1.2),
                    "no_speech_prob": getattr(seg, "no_speech_prob", 0.0),
                    "compression_ratio": getattr(seg, "compression_ratio", 1.5),
                    "words": words_list
                })
                pbar.update(seg.end - pbar.n)
            pbar.update(info.duration - pbar.n)
        log_event(f"try_transcribe done vad_filter={vad_filt} segments={len(res['segments'])} duration={round(info.duration, 2)}")
        return res

    def try_transcribe_qwen(vad_filt):
        aligner_name = os.environ.get("QWEN_ASR_ALIGNER", "").strip()
        log_event(f"try_transcribe_qwen aligner_env={aligner_name}")
        total_duration = get_audio_duration_seconds(transcription_source)
        if total_duration <= 0:
            # Fallback to single-shot if duration probe fails.
            result = transcription_model.transcribe(
                audio=transcription_source,
                context="",
                language=args.lang,
                return_time_stamps=True
            )
            normalized = _normalize_qwen_result(result)
            if not normalized["segments"]:
                raise RuntimeError("Qwen returned no timestamped segments.")
            log_event(f"try_transcribe_qwen done(single) segments={len(normalized['segments'])}")
            return normalized

        chunk_s = 60.0
        overlap_s = 1.5
        merged_segments = []
        tmp_qwen_chunks = []
        processed = 0.0

        with tqdm(total=round(total_duration, 2), unit='s', desc="   Qwen", dynamic_ncols=True, leave=False) as pbar:
            chunk_index = 0
            while processed < total_duration:
                start = max(0.0, processed - (overlap_s if chunk_index > 0 else 0.0))
                remaining = total_duration - start
                dur = min(chunk_s + (overlap_s if chunk_index > 0 else 0.0), remaining)
                chunk_path = os.path.join(
                    args.output_dir if args.output_dir else os.path.dirname(transcription_source),
                    f"{base_name}_qwen_chunk_{chunk_index:04d}.wav"
                )
                if not extract_audio_chunk_to_wav(transcription_source, start, dur, chunk_path):
                    raise RuntimeError(f"Failed to extract chunk {chunk_index} ({start:.2f}s +{dur:.2f}s)")
                tmp_qwen_chunks.append(chunk_path)

                # qwen-asr/transformers can spam per-chunk generation notices to stdout,
                # which visually breaks tqdm rendering. Silence only this call's stdout.
                with contextlib.redirect_stdout(io.StringIO()):
                    result = transcription_model.transcribe(
                        audio=chunk_path,
                        context="",
                        language=args.lang,
                        return_time_stamps=True
                    )
                normalized = _normalize_qwen_result(result)

                # Shift chunk-local timestamps to file timeline and trim overlap duplicates.
                trim_before = processed - 0.2 if chunk_index > 0 else -1.0
                for seg in normalized.get("segments", []):
                    seg_start = float(seg.get("start", 0.0)) + start
                    seg_end = float(seg.get("end", seg_start)) + start
                    if seg_end <= trim_before:
                        continue
                    seg["start"] = max(seg_start, 0.0)
                    seg["end"] = max(seg_end, seg["start"])
                    merged_segments.append(seg)

                next_processed = min(total_duration, processed + chunk_s)
                delta = max(0.0, next_processed - processed)
                # Prevent tqdm overflow/clamp warnings from float drift/overshoot.
                if pbar.n + delta > pbar.total:
                    delta = max(0.0, pbar.total - pbar.n)
                if delta > 0:
                    pbar.update(delta)
                processed = next_processed
                chunk_index += 1
            # Explicitly land on 100% to avoid fractional residue.
            if pbar.n < pbar.total:
                pbar.update(pbar.total - pbar.n)

        for tmp in tmp_qwen_chunks:
            if not args.keep:
                try:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                except Exception:
                    pass

        if not merged_segments:
            raise RuntimeError("Qwen returned no timestamped segments.")
        merged_segments.sort(key=lambda s: (s.get("start", 0.0), s.get("end", 0.0)))
        log_event(f"try_transcribe_qwen done(chunked) segments={len(merged_segments)} duration={round(total_duration,2)} chunks={int((total_duration + chunk_s - 1)//chunk_s)}")
        return {"segments": merged_segments}

    def try_transcribe(vad_filt):
        if backend == "parakeet":
            # Whisper's CUDA 12 DLLs can conflict with PyTorch's cuDNN on Windows.
            with torch.backends.cudnn.flags(enabled=False) if os.name == "nt" else contextlib.nullcontext():
                return transcribe_parakeet(transcription_source, args.lang)
        if backend == "qwen":
            return try_transcribe_qwen(vad_filt)
        return try_transcribe_whisper(vad_filt)

    # --keep-stereo fallback downmix: only if no CL stage already collapsed
    # the signal to mono. Handles the case where --no-cl is combined with
    # --keep-stereo.
    if (getattr(args, 'keep_stereo', False)
            and not _stereo_downmixed
            and os.path.isfile(transcription_source)):
        mono_path = _downmix_to_mono_16k(transcription_source)
        if mono_path:
            temp_files.append(mono_path)
            transcription_source = mono_path
            _stereo_downmixed = True
            log_event(f"keep_stereo pre-Whisper downmix -> {mono_path}")

    try:
        ensure_model_loaded(args.model)
        cleaned_data = try_transcribe(args.vad_filter)
    except Exception as e:
        print(f"   ⚠️  Model Error: {e}")
        log_event(f"transcribe primary model error={e}\n{traceback.format_exc()}")
        # Fallback Logic (Whisper only; Qwen must not silently switch backends)
        if backend == "whisper":
            for fb in ["large-v3", "large-v2"]:
                if args.model == fb:
                    continue
                print(f"   ⚠️  Switching to fallback: {fb}")
                try:
                    ensure_model_loaded(fb)
                    cleaned_data = try_transcribe(True)
                    if cleaned_data:
                        break
                except Exception as fb_e:
                    log_event(f"fallback model={fb} failed error={fb_e}\n{traceback.format_exc()}")
                    pass
        else:
            return False, f"{backend.capitalize()} transcription failed: {e}"

    if not cleaned_data: return False, "Transcription failed"

    detected_lang = cleaned_data.get("language") or args.lang
    detected_dur = float(cleaned_data.get("duration") or 0.0) or get_audio_duration_seconds(transcription_source)

    if args.rescue_missed and (not args.vad_filter or backend == "parakeet"):
        print("   >> Rescue pass skipped (primary VAD is already off; a second pass would be identical).")
    elif args.rescue_missed:
        print("   🛟 Running rescue pass (no Whisper VAD) for quiet/missed lines...")
        try:
            rescue_data = try_transcribe(False)
            before_count = len(cleaned_data.get("segments", []))
            cleaned_data = merge_missed_segments(cleaned_data, rescue_data)
            after_count = len(cleaned_data.get("segments", []))
            if after_count > before_count:
                print(f"      ↳ Recovered {after_count - before_count} additional segments.")
            else:
                print("      ↳ No additional segments recovered.")
        except Exception as e:
            print(f"      ⚠️ Rescue pass failed: {e}")
            log_event(f"rescue pass error={e}\n{traceback.format_exc()}")

    whisperx_aligned = False
    if getattr(args, "whisperx_align", False):
        cleaned_data, whisperx_aligned = apply_whisperx_alignment(
            transcription_source,
            cleaned_data,
            language_code=detected_lang
        )

    if args.use_vad and not whisperx_aligned:
        print("   🔍 Aligning with Silero VAD...")
        true_regions = detect_true_speech_regions(
            transcription_source,
            args.vad_threshold,
            args.vad_min_silence_ms
        )
        if true_regions:
            c = 0
            for seg in cleaned_data["segments"]:
                for w in seg.get("words", []):
                    old_s = w["start"]
                    w["start"], w["end"] = snap_to_vad(w["start"], w["end"], true_regions)
                    if w["start"] != old_s: c += 1
            print(f"      ↳ Aligned {c} words.")

    word_source_data = {
        "language": detected_lang,
        "duration": detected_dur,
        "segments": [
            {**seg, "words": [dict(w) for w in seg.get("words", [])]}
            for seg in cleaned_data.get("segments", [])
        ],
    }

    # Re-segment so each SRT entry is one phrase/sentence
    cleaned_data = resegment_by_phrase(cleaned_data, pause_split_s=args.phrase_pause_split_s)
    cleaned_data = sanitize_subtitle_segments(
        cleaned_data,
        min_duration=args.min_sub_duration,
        max_repeat_run=args.max_repeat_run
    )
    cleaned_data = split_long_subtitle_segments(
        cleaned_data,
        max_duration=getattr(args, "max_sub_duration", DEFAULT_MAX_SUB_DURATION),
        max_words=getattr(args, "max_sub_words", DEFAULT_MAX_SUB_WORDS),
    )
    cleaned_data = normalize_timeline(cleaned_data, min_duration=args.min_sub_duration)

    if getattr(args, 'diarize', False):
        cleaned_data = apply_diarization(
            transcription_source,
            cleaned_data,
            getattr(args, 'hf_token', None)
        )

    word_json_arg = getattr(args, "word_json", None)
    if word_json_arg:
        out_dir = args.output_dir if args.output_dir else os.path.dirname(file_path)
        if word_json_arg == "__AUTO__":
            json_dir = out_dir
            for candidate_root in (
                os.path.abspath(out_dir),
                os.path.dirname(os.path.abspath(out_dir)),
                os.path.dirname(os.path.dirname(os.path.abspath(file_path))),
            ):
                transcripts_dir = os.path.join(candidate_root, "03_Transcripts")
                if os.path.isdir(transcripts_dir):
                    json_dir = transcripts_dir
                    break
            json_path = os.path.join(json_dir, f"{base_name}_words.json")
        elif os.path.isdir(word_json_arg) or word_json_arg.endswith(("/", "\\")):
            json_path = os.path.join(word_json_arg, f"{base_name}_words.json")
        else:
            json_path = word_json_arg
        if export_word_timestamps_json(
            word_source_data,
            cleaned_data,
            json_path,
            source_file=file_path,
            audio_source=transcription_source,
            model_name=resolve_model_alias(args.model),
            aligned_with_whisperx=whisperx_aligned,
        ):
            print(f"   🧩 Word JSON: {json_path}")

    success = convert_data_to_srt(cleaned_data, final_srt_path)
    if success:
        qa_warnings = audit_subtitle_warnings(cleaned_data, word_source_data, print_alerts=True)
        for _w in qa_warnings:
            log_event(f"ALERT file={file_path} {_w}")
    result_message = final_srt_path
    if success and getattr(args, "word_srt", False):
        word_path = os.path.splitext(final_srt_path)[0] + "_words.srt"
        success = export_word_srt(word_source_data, word_path)
        if success:
            print(f"   Word SRT: {word_path}")
        else:
            result_message = f"Failed to export word SRT: {word_path}"
    if success and getattr(args, "seo", False) and (detected_lang or "").split("-")[0].lower() == "en":
        en_srt_path = os.path.join(os.path.dirname(final_srt_path), f"{base_name}-en.srt")
        if os.path.abspath(en_srt_path) != os.path.abspath(final_srt_path):
            shutil.copyfile(final_srt_path, en_srt_path)
            print(f"   📄 English sidecar: {en_srt_path}")
    log_event(f"run_transcription finished success={success} output={final_srt_path} final_segments={len(cleaned_data.get('segments', []))}")

    if not args.keep:
        for tmp in temp_files:
            try:
                if os.path.exists(tmp): os.remove(tmp)
            except Exception: pass

    return success, result_message

def main():
    global PREFERRED_COMPUTE_TYPE
    parser = argparse.ArgumentParser(description="Whisper Transcription Ultimate V5")
    parser.add_argument('--version', action='version', version='%(prog)s 5.0')
    parser.add_argument("files", nargs="*", help="Files/URLs to process")
    parser.add_argument("-u", "--url", action="append", help="URLs")
    parser.add_argument("-o", "--output_dir", type=str)
    parser.add_argument(
        "-m", "--model", type=str, default=None,
        help=(
            "Model alias/path (default: parakeet). Supported aliases: "
            "default, large-v2, large-v3, turbo, distil, medium, small, "
            "parakeet (NVIDIA TDT v3, automatic language), qwen3-asr-0.6b, qwen3-asr-1.7b"
        )
    )
    parser.add_argument("--model-delete", type=str, help="Delete downloaded cache for a model alias/id and exit")
    parser.add_argument("--model-redownload", type=str, help="Delete cache for model alias/id, then load/download it and exit")
    parser.add_argument("-t", "--track", type=int, default=None, help="Audio track number to transcribe")
    parser.add_argument("-l", "--lang", type=str)
    parser.add_argument("--task", type=str, default=DEFAULT_TASK)
    parser.add_argument("--precision", type=str, default="auto", choices=["auto", "float16", "int8", "float32"], help="Force compute type")

    parser.add_argument("-hq", "--high-quality", action="store_true", help="Enable large-v3 + isolate + enhance + limiter")
    parser.add_argument("-cl", "--compression-limiter", action=PipelineAction, nargs=0, const=True, dest="cl")
    parser.add_argument("--no-cl", action="store_true", dest="no_cl",
                        help="Disable the compression/limiter stage (otherwise forced on by default)")
    parser.add_argument("--keep-stereo", action="store_true", dest="keep_stereo",
                        help="Preserve stereo through pipeline stages; downmix to mono only before "
                             "transcription. Improves rear/spatial content and lets Demucs use stereo input.")
    parser.add_argument("-e", "--enhance", action=PipelineAction, nargs=0, const=True, dest="enhance")
    parser.add_argument("-i", "--isolate", action=PipelineAction, nargs=0, const=True, dest="isolate")
    parser.add_argument("-k", "--keep", action="store_true", help="Keep temp files")
    parser.add_argument("-c", "--clipboard", action="store_true")
    parser.add_argument("--low-volume-mode", action="store_true", help="Bias toward keeping quiet speech (less aggressive Whisper VAD)")
    parser.add_argument("--rescue-missed", action=argparse.BooleanOptionalAction, default=True, help="Run a second no-VAD pass and merge likely-missed lines")

    parser.add_argument("--use_vad", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--whisper_vad_threshold", type=float, default=DEFAULT_WHISPER_VAD_THRESHOLD)
    parser.add_argument("--whisper_vad_min_silence_ms", type=int, default=DEFAULT_WHISPER_VAD_MIN_SILENCE_MS)
    parser.add_argument("--min_sub_duration", type=float, default=DEFAULT_MIN_SUB_DURATION)
    parser.add_argument("--max_sub_duration", type=float, default=DEFAULT_MAX_SUB_DURATION, help="Maximum subtitle segment duration in seconds before forced split")
    parser.add_argument("--max_sub_words", type=int, default=DEFAULT_MAX_SUB_WORDS, help="Maximum words per subtitle segment before forced split")
    parser.add_argument(
        "--phrase_pause_split_s",
        type=float,
        default=DEFAULT_PHRASE_PAUSE_SPLIT_S,
        help="Split subtitle phrase when inter-word pause is at least this many seconds."
    )
    parser.add_argument("--max_repeat_run", type=int, default=DEFAULT_MAX_REPEAT_RUN)
    parser.add_argument("--vad_threshold", type=float, default=DEFAULT_VAD_THRESHOLD)
    parser.add_argument("--vad_min_silence_ms", type=int, default=DEFAULT_VAD_MIN_SILENCE_MS)
    parser.add_argument("--vad_filter", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--beam_size", type=int, default=5)
    parser.add_argument("--best_of", type=int, default=5)
    parser.add_argument("--temperature", type=float, default=0)
    parser.add_argument("--cl_threshold", type=float, default=0.125)
    parser.add_argument("--cl_ratio", type=float, default=2.0)
    parser.add_argument("--demucs_model", type=str, default="htdemucs_ft")
    parser.add_argument("--demucs_shifts", type=int, default=2)
    parser.add_argument("--initial-prompt", type=str, default=None, help="Initial prompt text (or @path/to/file.txt) for Whisper proper nouns/style")
    parser.add_argument("--hotwords", type=str, default=None, help="Boosted hotwords string (or @path/to/file.txt) for faster-whisper")
    parser.add_argument("--word-srt", action="store_true", help="Also write <name>_words.srt with one timed word per cue")
    parser.add_argument("--word-json", nargs="?", const="__AUTO__", default=None, help="Export word-level timestamps JSON (auto path if omitted, or specify .json file/dir)")
    parser.add_argument("--whisperx-align", action=argparse.BooleanOptionalAction, default=None, help="Refine word timestamps via WhisperX wav2vec2 phoneme forced alignment")
    parser.add_argument("--normalize-peak", type=float, default=None, help="Linear peak gain target in dBFS (e.g. -3.0) before transcription without dynamic compression")
    parser.add_argument("--seo", action="store_true", help="SEO pipeline preset: parakeet + --whisperx-align + --word-json (no compression/limiter; pass --normalize-peak -3.0 if audio is quiet)")
    parser.add_argument("--debug-log", action=argparse.BooleanOptionalAction, default=False, help="Write detailed per-run debug log")

    parser.add_argument("-d", "--diarize", action="store_true", help="Enable speaker diarization via pyannote.audio")
    parser.add_argument("--hf-token", type=str, default=os.environ.get("HF_TOKEN"), help="HuggingFace token for pyannote.audio (defaults to HF_TOKEN env var)")

    args = parser.parse_args()

    if isinstance(args.model, str) and args.model.strip().lower() == "list":
        print_model_catalog()
        return

    if args.model_delete:
        deleted_count, deleted_paths = delete_model_cache(args.model_delete)
        print(f"Model cache delete request: {args.model_delete}")
        if deleted_count:
            print(f"   Deleted {deleted_count} cache folder(s):")
            for p in deleted_paths:
                print(f"   - {p}")
        else:
            print("   No matching cached model folders found.")
        return

    if args.model_redownload:
        model_req = args.model_redownload
        deleted_count, deleted_paths = delete_model_cache(model_req)
        print(f"Model re-download request: {model_req}")
        if deleted_count:
            print(f"   Deleted {deleted_count} cache folder(s):")
            for p in deleted_paths:
                print(f"   - {p}")
        else:
            print("   No existing cache found, proceeding with fresh load/download.")

        PREFERRED_COMPUTE_TYPE = args.precision
        target = resolve_model_alias(model_req)
        print(f"   Loading/downloading: {target}")
        try:
            ensure_model_loaded(target)
            print("✅ Re-download/load completed.")
        except Exception as e:
            print(f"❌ Re-download/load failed: {e}")
            sys.exit(1)
        return
    
    PREFERRED_COMPUTE_TYPE = args.precision

    if not hasattr(args, 'pipeline'): args.pipeline = []

    # Compression/Limiter is OFF by default. It was originally force-enabled
    # to boost quiet voices, but with --keep-stereo it damages the stereo-
    # preserved signal more than it helps and can cause Whisper
    # hallucinations. Use -cl / --compression-limiter to enable it.
    if getattr(args, 'no_cl', False):
        # --no-cl explicitly disables even if -cl was also passed.
        args.cl = False
        if 'cl' in args.pipeline:
            args.pipeline.remove('cl')
    # If the user passed -cl, PipelineAction has already added it to
    # args.pipeline and set args.cl = True. Otherwise leave CL off.

    if args.seo:
        if args.model is None:
            args.model = DEFAULT_MODEL_KEY
        if args.whisperx_align is None:
            args.whisperx_align = True
        if args.word_json is None:
            args.word_json = "__AUTO__"
    else:
        if args.model is None:
            args.model = "large-v3" if args.high_quality else DEFAULT_MODEL_KEY
        if args.whisperx_align is None:
            args.whisperx_align = False

    if resolve_model_alias(args.model) == MODEL_ALIASES["parakeet"]:
        if args.task != "transcribe" or args.high_quality:
            parser.error("Parakeet supports transcription only. --high-quality requires Whisper.")

    if args.high_quality:
        args.model = "large-v3"
        args.isolate = True
        args.enhance = True
        args.cl = True
        args.use_vad = True  # CHANGED: We want VAD enabled in HQ to snap timestamps!
        if 'isolate' not in args.pipeline: args.pipeline.append('isolate')
        if 'enhance' not in args.pipeline: args.pipeline.append('enhance')
        if 'cl' not in args.pipeline: args.pipeline.append('cl')

    if args.low_volume_mode:
        # Keep quieter speech by making Whisper's pre-transcription VAD less aggressive.
        # This does not disable Silero timestamp snapping.
        args.vad_filter = True
        args.whisper_vad_threshold = min(args.whisper_vad_threshold, 0.15)
        args.whisper_vad_min_silence_ms = max(args.whisper_vad_min_silence_ms, 700)

    pipeline_priority = {'isolate': 1, 'enhance': 2, 'cl': 3}
    args.pipeline.sort(key=lambda x: pipeline_priority.get(x, 99))

    if args.url:
        for u in args.url: args.files.append(u)

    if args.clipboard:
        if sys.platform == 'win32':
            try:
                cb = subprocess.check_output(['powershell', '-NoProfile', '-Command', 'Get-Clipboard'], text=True).strip()
                if cb.startswith(('http', 'www')): args.files.append(cb)
                else:
                    if not args.files:
                        print("❌ Clipboard does not contain a URL and no files were specified.")
                        sys.exit(1)
            except Exception: pass

    files_to_process = collect_input_files(args.files)
    if not files_to_process: return

    if args.output_dir: os.makedirs(args.output_dir, exist_ok=True)

    if args.debug_log:
        log_dir = args.output_dir if args.output_dir else os.getcwd()
        log_name = f"transcribe_debug_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        log_path = os.path.join(log_dir, log_name)
        set_log_file(log_path)
        log_event("=== Transcription run started ===")
        log_event(f"cwd={os.getcwd()}")
        log_event(f"python={sys.version}")
        log_event(f"argv={' '.join(sys.argv)}")
        log_event(f"args={vars(args)}")
        log_event(f"files_to_process_count={len(files_to_process)}")
        print(f"📝 Debug log: {log_path}")

    print(f"🚀 Starting Batch: {len(files_to_process)} files using {args.model}")
    print(f"   Pipeline: {' -> '.join(args.pipeline) if args.pipeline else 'Direct'}")
    log_event(f"batch start model={args.model} pipeline={args.pipeline if args.pipeline else ['Direct']}")

    success_c = 0
    for i, fpath in enumerate(files_to_process, 1):
        print(f"\n--- [{i}/{len(files_to_process)}] ---")
        try:
            target = fpath
            is_tmp = False
            if fpath.startswith("http"):
                dl = download_audio(fpath, args.output_dir)
                if not dl: continue
                target = dl
                is_tmp = True

            ok, msg = run_transcription(target, args)
            if ok:
                print(f"✅ Finished: {os.path.basename(msg)}")
                success_c += 1
            else:
                print(f"❌ Failed: {msg}")

            if is_tmp and not args.keep and os.path.exists(target):
                os.remove(target)
                
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
        except KeyboardInterrupt:
            print("\n🛑 Stopped by user."); sys.exit(0)
        except Exception as e:
            print(f"❌ Critical: {e}")
            log_event(f"critical file={fpath} error={e}\n{traceback.format_exc()}")

    print(f"\nDone. {success_c}/{len(files_to_process)} successful.")
    log_event(f"batch finished success={success_c}/{len(files_to_process)}")
    log_event("=== Transcription run finished ===")

if __name__ == "__main__":
    main()
