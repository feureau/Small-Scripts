"""CUDA backend smoke test on real OBS MKV or WAV audio (§0)."""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path
from typing import Any

import soundfile as sf

from speech_edit_engine.asr_backends import (
    CrisperWhisperBackend,
    FasterWhisperBackend,
    ParakeetBackend,
)
from speech_edit_engine.cuda_utils import require_cuda
from speech_edit_engine.extract import extract_source_audio
from speech_edit_engine.probe import probe_media_file
from speech_edit_engine.schemas import SCHEMA_VERSION, write_json


def run_smoke_test(
    input_path: str | Path,
    duration_sec: float = 15.0,
    out_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run CUDA smoke tests for Faster Whisper and Parakeet TDT v3, plus CrisperWhisper cache check."""
    cuda_info = require_cuda()
    in_path = Path(input_path).resolve()

    with tempfile.TemporaryDirectory(prefix="speech_edit_smoke_") as tmp:
        tmp_dir = Path(tmp)
        if in_path.suffix.lower() in (".mkv", ".mp4", ".mov"):
            probed = probe_media_file(in_path, source_id="SMOKE_001", astats_sec=int(max(10, duration_sec)))
            extracted = extract_source_audio(probed, out_dir=tmp_dir, duration_sec=duration_sec)
            asr_wav = Path(extracted["asr_wav"])
        else:
            asr_wav = in_path
            probed = {"path": str(in_path)}

        audio, sr = sf.read(str(asr_wav), dtype="float32", always_2d=False)
        if audio.ndim > 1:
            audio = audio[:, 0]
        if duration_sec and len(audio) > int(duration_sec * sr):
            audio = audio[: int(duration_sec * sr)]

        # 1. Faster Whisper CUDA float16 smoke test
        t0 = time.perf_counter()
        fw = FasterWhisperBackend(
            model_id="deepdml/faster-whisper-large-v3-turbo-ct2",
            compute_type="float16",
            local_files_only=True,
        )
        fw_res = fw.transcribe_audio_slice(audio, sr=sr, offset_sec=0.0, padding_sec=0.25)
        fw_elapsed = round(time.perf_counter() - t0, 3)
        fw_report = {
            "status": "ok",
            "model_id": fw.model_id,
            "package_version": fw.package_version,
            "dtype": fw.compute_type,
            "runtime_sec": fw_elapsed,
            "vram_stats": fw.vram_stats,
            "word_count": len(fw_res["words"]),
            "sample_words": fw_res["words"][:8],
            "text": " ".join(w["raw_text"] for w in fw_res["words"]),
        }
        fw.unload()

        # 2. Parakeet TDT v3 CUDA FP32 smoke test
        t1 = time.perf_counter()
        pk = ParakeetBackend(model_id="nvidia/parakeet-tdt-0.6b-v3", local_files_only=True)
        pk_res = pk.transcribe_slice(audio, sr=sr, offset_sec=0.0)
        pk_elapsed = round(time.perf_counter() - t1, 3)
        pk_report = {
            "status": "ok",
            "model_id": pk.model_id,
            "transformers_version": pk.transformers_version,
            "dtype": pk.dtype,
            "runtime_sec": pk_elapsed,
            "vram_stats": pk.vram_stats,
            "word_count": len(pk_res["words"]),
            "sample_words": pk_res["words"][:8],
            "text": pk_res["text"],
        }
        pk.unload()

    # 3. CrisperWhisper + Nyra availability/license check
    cw_status = CrisperWhisperBackend.check_availability()

    report = {
        "schema_version": SCHEMA_VERSION,
        "input": str(in_path),
        "audio_duration_sec": round(len(audio) / sr, 3),
        "hf_home": os.environ.get("HF_HOME"),
        "cuda": cuda_info,
        "backends": {
            "faster_whisper": fw_report,
            "parakeet_tdt_v3": pk_report,
            "crisper_whisper": cw_status,
        },
    }
    if out_path is not None:
        write_json(out_path, report)
    return report
