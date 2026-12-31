"""CUDA ASR backends: Faster Whisper (production baseline), Parakeet TDT v3 (audit), and gated CrisperWhisper."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from speech_edit_engine.cuda_utils import (
    ensure_cuda_dlls,
    free_cuda_memory,
    get_vram_stats,
    require_cuda,
    reset_peak_vram,
)


class FasterWhisperBackend:
    """CUDA float16 Faster Whisper backend with <=10s isolated-chunk transcription."""

    def __init__(
        self,
        model_id: str = "deepdml/faster-whisper-large-v3-turbo-ct2",
        compute_type: str = "float16",
        local_files_only: bool = True,
    ) -> None:
        self.cuda_info = require_cuda()
        ensure_cuda_dlls()
        from faster_whisper import __version__ as fw_version
        from faster_whisper import WhisperModel

        self.model_id = model_id
        self.compute_type = compute_type
        self.package_version = fw_version
        reset_peak_vram()
        self.model = WhisperModel(
            model_id,
            device="cuda",
            compute_type=compute_type,
            local_files_only=local_files_only,
        )
        self.vram_stats = get_vram_stats()

    def transcribe_audio_slice(
        self,
        audio: np.ndarray,
        sr: int = 16000,
        offset_sec: float = 0.0,
        padding_sec: float = 0.25,
        language: str = "en",
    ) -> dict[str, Any]:
        """Transcribe a single <=10s audio array with zero-silence padding."""
        pad_samples = int(round(padding_sec * sr))
        padded = np.concatenate(
            [
                np.zeros(pad_samples, dtype=np.float32),
                audio.astype(np.float32),
                np.zeros(pad_samples, dtype=np.float32),
            ]
        )
        segments, info = self.model.transcribe(
            padded,
            language=language,
            word_timestamps=True,
            vad_filter=False,
            condition_on_previous_text=False,
            repetition_penalty=1.0,
            no_repeat_ngram_size=0,
        )

        words: list[dict[str, Any]] = []
        flags: list[dict[str, Any]] = []
        raw_segments: list[dict[str, Any]] = []

        for seg in segments:
            seg_text = (seg.text or "").strip()
            seg_words = list(seg.words or [])
            mean_prob = (
                sum(float(getattr(w, "probability", 1.0)) for w in seg_words) / len(seg_words)
                if seg_words
                else 1.0
            )
            non_ascii_ratio = (
                sum(1 for ch in seg_text if ord(ch) > 127) / max(1, len(seg_text))
                if language == "en"
                else 0.0
            )
            hallucination_flag = (
                getattr(seg, "no_speech_prob", 0.0) > 0.60
                or getattr(seg, "avg_logprob", 0.0) < -1.0
                or getattr(seg, "compression_ratio", 1.0) > 2.4
                or non_ascii_ratio > 0.25
                or (0 < len(seg_words) <= 4 and mean_prob < 0.55)
            )
            if hallucination_flag:
                flags.append(
                    {
                        "type": "ambient_hallucination_flag",
                        "text": seg_text,
                        "offset_sec": round(offset_sec, 4),
                        "no_speech_prob": round(float(getattr(seg, "no_speech_prob", 0.0)), 4),
                        "avg_logprob": round(float(getattr(seg, "avg_logprob", 0.0)), 4),
                        "compression_ratio": round(float(getattr(seg, "compression_ratio", 1.0)), 4),
                        "mean_word_prob": round(mean_prob, 4),
                    }
                )

            raw_segments.append(
                {
                    "text": seg_text,
                    "start_sec": round(max(0.0, offset_sec + float(seg.start) - padding_sec), 6),
                    "end_sec": round(max(0.0, offset_sec + float(seg.end) - padding_sec), 6),
                    "avg_logprob": round(float(getattr(seg, "avg_logprob", 0.0)), 4),
                    "no_speech_prob": round(float(getattr(seg, "no_speech_prob", 0.0)), 4),
                }
            )

            for w in seg_words:
                w_start = max(0.0, offset_sec + float(w.start) - padding_sec)
                w_end = max(w_start, offset_sec + float(w.end) - padding_sec)
                words.append(
                    {
                        "raw_text": w.word.strip(),
                        "start_sec": round(w_start, 6),
                        "end_sec": round(w_end, 6),
                        "confidence": round(float(getattr(w, "probability", 1.0)), 4),
                        "hallucination_flagged": hallucination_flag,
                    }
                )

        return {
            "language": getattr(info, "language", language),
            "words": words,
            "segments": raw_segments,
            "flags": flags,
        }

    def transcribe_chunks(
        self,
        wav_path: str | Path,
        chunks: list[dict[str, Any]],
        language: str = "en",
        padding_sec: float = 0.25,
    ) -> dict[str, Any]:
        """Transcribe RMS-isolated <=10s chunks from a 16 kHz mono WAV."""
        audio, sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
        if audio.ndim > 1:
            audio = audio[:, 0]

        all_words: list[dict[str, Any]] = []
        all_segments: list[dict[str, Any]] = []
        all_flags: list[dict[str, Any]] = []

        for ch in chunks:
            s_sec = float(ch["start_sec"])
            e_sec = float(ch["end_sec"])
            s_idx = max(0, int(round(s_sec * sr)))
            e_idx = min(len(audio), int(round(e_sec * sr)))
            if e_idx <= s_idx:
                continue
            res = self.transcribe_audio_slice(
                audio[s_idx:e_idx],
                sr=sr,
                offset_sec=s_sec,
                padding_sec=padding_sec,
                language=language,
            )
            all_words.extend(res["words"])
            all_segments.extend(res["segments"])
            all_flags.extend(res["flags"])

        self.vram_stats = get_vram_stats()
        return {
            "backend": "faster_whisper",
            "model_id": self.model_id,
            "compute_type": self.compute_type,
            "package_version": self.package_version,
            "vram_stats": self.vram_stats,
            "words": all_words,
            "segments": all_segments,
            "flags": all_flags,
        }

    def unload(self) -> None:
        del self.model
        free_cuda_memory()


def _aggregate_parakeet_tokens_to_words(
    token_timestamps: list[dict[str, Any]],
    offset_sec: float = 0.0,
) -> list[dict[str, Any]]:
    """Aggregate subword token timestamps into words without inventing gaps."""
    words: list[dict[str, Any]] = []
    cur_text = ""
    cur_start: float | None = None
    cur_end: float | None = None

    for tok in token_timestamps:
        piece = str(tok.get("token", ""))
        if not piece:
            continue
        t_start = float(tok["start"]) + offset_sec
        t_end = max(t_start, float(tok["end"]) + offset_sec)

        starts_new_word = piece[0].isspace() or (cur_text == "")
        stripped = piece.strip()
        if not stripped:
            continue

        if starts_new_word:
            if cur_text:
                words.append(
                    {
                        "raw_text": cur_text,
                        "start_sec": round(cur_start or 0.0, 6),
                        "end_sec": round(cur_end or 0.0, 6),
                        "confidence": None,
                    }
                )
            cur_text = stripped
            cur_start = t_start
            cur_end = t_end
        else:
            cur_text += stripped
            cur_end = max(cur_end or t_end, t_end)

    if cur_text:
        words.append(
            {
                "raw_text": cur_text,
                "start_sec": round(cur_start or 0.0, 6),
                "end_sec": round(cur_end or 0.0, 6),
                "confidence": None,
            }
        )
    return words


def _clean_chunk_words(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop stacked <=20ms chunk-onset hallucinations and 1-frame duplicate lead-ins."""
    if not words:
        return []
    norm_fn = lambda s: "".join(ch for ch in s.lower() if ch.isalnum())
    drop_idx: set[int] = set()
    n = len(words)
    i = 0
    while i < n:
        dur_i = float(words[i]["end_sec"]) - float(words[i]["start_sec"])
        if dur_i <= 0.020:
            j = i + 1
            while j < n and (float(words[j]["end_sec"]) - float(words[j]["start_sec"])) <= 0.020 and abs(float(words[j]["start_sec"]) - float(words[i]["start_sec"])) <= 0.05:
                j += 1
            if j - i >= 2:
                drop_idx.update(range(i, j))
                i = j
                continue
            if i + 1 < n and (float(words[i + 1]["start_sec"]) - float(words[i]["end_sec"])) <= 0.35:
                if norm_fn(words[i]["raw_text"]) and norm_fn(words[i]["raw_text"]) == norm_fn(words[i + 1]["raw_text"]):
                    drop_idx.add(i)
        i += 1
    return [w for idx, w in enumerate(words) if idx not in drop_idx]


class ParakeetBackend:
    """CUDA FP32 nvidia/parakeet-tdt-0.6b-v3 backend for independent verification (§0, §5)."""

    def __init__(
        self,
        model_id: str = "nvidia/parakeet-tdt-0.6b-v3",
        local_files_only: bool = True,
    ) -> None:
        self.cuda_info = require_cuda()
        import torch
        import transformers
        from transformers import AutoProcessor, ParakeetForTDT

        self.model_id = model_id
        self.transformers_version = transformers.__version__
        self.dtype = "float32"

        reset_peak_vram()
        self.processor = AutoProcessor.from_pretrained(model_id, local_files_only=local_files_only)
        self.sampling_rate = int(getattr(self.processor.feature_extractor, "sampling_rate", 16000))
        self.model = (
            ParakeetForTDT.from_pretrained(model_id, local_files_only=local_files_only)
            .to("cuda")
            .eval()
        )
        self.vram_stats = get_vram_stats()

    def transcribe_slice(
        self,
        audio: np.ndarray,
        sr: int = 16000,
        offset_sec: float = 0.0,
    ) -> dict[str, Any]:
        """Run FP32 CUDA inference on a single audio array and decode token timings."""
        import torch

        if sr != self.sampling_rate:
            import librosa

            audio = librosa.resample(audio.astype(np.float32), orig_sr=sr, target_sr=self.sampling_rate)

        inputs = self.processor(
            audio.astype(np.float32),
            sampling_rate=self.sampling_rate,
            return_tensors="pt",
        )
        inputs = {
            k: v.to("cuda") if hasattr(v, "to") else v
            for k, v in inputs.items()
        }

        with torch.inference_mode():
            output = self.model.generate(**inputs, max_new_tokens=512, return_dict_in_generate=True)

        durations = getattr(output, "durations", None)
        if durations is not None:
            decoded, proc_timestamps = self.processor.decode(
                output.sequences,
                durations=durations,
                skip_special_tokens=True,
            )
            tok_ts = proc_timestamps[0] if proc_timestamps else []
            words = _aggregate_parakeet_tokens_to_words(tok_ts, offset_sec=offset_sec)
        else:
            decoded = self.processor.decode(output.sequences[0], skip_special_tokens=True)
            tok_ts = []
            words = []

        text = decoded[0] if isinstance(decoded, list) else str(decoded)
        self.vram_stats = get_vram_stats()
        return {
            "text": text.strip(),
            "words": words,
            "token_timestamps": tok_ts,
        }

    def transcribe_chunks(
        self,
        wav_path: str | Path,
        chunks: list[dict[str, Any]],
        language: str = "en",
        padding_sec: float = 0.25,
    ) -> dict[str, Any]:
        """Transcribe RMS-isolated <=10s chunks from a 16 kHz mono WAV using FP32 Parakeet."""
        audio, sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
        if audio.ndim > 1:
            audio = audio[:, 0]

        pad_samples = int(round(padding_sec * sr))
        pad_zeros = np.zeros(pad_samples, dtype=np.float32)
        all_words: list[dict[str, Any]] = []

        for ch in chunks:
            s_sec = float(ch["start_sec"])
            e_sec = float(ch["end_sec"])
            s_idx = max(0, int(round(s_sec * sr)))
            e_idx = min(len(audio), int(round(e_sec * sr)))
            if e_idx <= s_idx:
                continue
            padded = np.concatenate([pad_zeros, audio[s_idx:e_idx].astype(np.float32), pad_zeros])
            res = self.transcribe_slice(padded, sr=sr, offset_sec=s_sec - padding_sec)
            chunk_words = _clean_chunk_words(res["words"])
            # Tail recovery if >=1.2s chunk has >1.1s untranscribed high-RMS audio at the end
            if (e_sec - s_sec) >= 1.2 and chunk_words:
                last_end = float(chunk_words[-1]["end_sec"])
                if (e_sec - last_end) > 1.1:
                    tail_s = max(s_sec, last_end - 0.1)
                    ts_idx = max(0, int(round(tail_s * sr)))
                    if e_idx > ts_idx:
                        tail_slice = audio[ts_idx:e_idx].astype(np.float32)
                        tail_rms_db = float(20.0 * np.log10(np.sqrt(np.mean(tail_slice**2) + 1e-12)))
                        if tail_rms_db > -28.0:
                            rec_pad = np.zeros(int(round(0.35 * sr)), dtype=np.float32)
                            rec_res = self.transcribe_slice(
                                np.concatenate([rec_pad, tail_slice, rec_pad]),
                                sr=sr,
                                offset_sec=tail_s - 0.35,
                            )
                            for rw in _clean_chunk_words(rec_res["words"]):
                                if float(rw["start_sec"]) >= last_end - 0.05:
                                    chunk_words.append(rw)
            for w in chunk_words:
                w_start = max(0.0, float(w["start_sec"]))
                w_end = max(w_start, float(w["end_sec"]))
                all_words.append(
                    {
                        "raw_text": w["raw_text"],
                        "start_sec": round(w_start, 6),
                        "end_sec": round(w_end, 6),
                        "confidence": w.get("confidence"),
                        "hallucination_flagged": False,
                    }
                )

        all_words = _clean_chunk_words(all_words)

        self.vram_stats = get_vram_stats()
        return {
            "backend": "parakeet_tdt_v3",
            "model_id": self.model_id,
            "compute_type": self.dtype,
            "package_version": self.transformers_version,
            "vram_stats": self.vram_stats,
            "words": all_words,
            "segments": [],
            "flags": [],
        }

    def transcribe_wav_windows(
        self,
        wav_path: str | Path,
        window_sec: float = 25.0,
        stride_sec: float = 20.0,
    ) -> dict[str, Any]:
        """Transcribe a WAV file in overlapping windows on CUDA."""
        audio, sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
        if audio.ndim > 1:
            audio = audio[:, 0]

        win_samples = int(round(window_sec * sr))
        step_samples = int(round(stride_sec * sr))
        total = len(audio)
        windows_out: list[dict[str, Any]] = []

        pos = 0
        while pos < total:
            end = min(total, pos + win_samples)
            offset_sec = pos / sr
            res = self.transcribe_slice(audio[pos:end], sr=sr, offset_sec=offset_sec)
            windows_out.append(
                {
                    "window_start_sec": round(offset_sec, 4),
                    "window_end_sec": round(end / sr, 4),
                    "text": res["text"],
                    "words": res["words"],
                }
            )
            if end >= total:
                break
            pos += step_samples

        return {
            "backend": "parakeet_tdt_v3",
            "model_id": self.model_id,
            "dtype": self.dtype,
            "transformers_version": self.transformers_version,
            "vram_stats": self.vram_stats,
            "windows": windows_out,
        }

    def unload(self) -> None:
        del self.model
        free_cuda_memory()


class CrisperWhisperBackend:
    """Candidate verbatim + Nyra forced-alignment backend (gated on local weights & license)."""

    MODEL_ID = "nyralabs/CrisperWhisper2.0_large"
    ALIGNER_ID = "nyralabs/nyra_forced_aligner_en"

    @classmethod
    def check_availability(cls) -> dict[str, Any]:
        """Check local HF cache for CrisperWhisper weights and Nyra aligner without downloading."""
        hf_hub = os.environ.get("HF_HUB_CACHE") or (
            os.path.join(os.environ["HF_HOME"], "hub")
            if os.environ.get("HF_HOME")
            else os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub")
        )
        cw_dir = Path(hf_hub) / "models--nyralabs--CrisperWhisper2.0_large"
        nyra_dir = Path(hf_hub) / "models--nyralabs--nyra_forced_aligner_en"
        return {
            "model_id": cls.MODEL_ID,
            "aligner_id": cls.ALIGNER_ID,
            "license_notice": "Non-commercial research license (check HuggingFace LICENSE.md before commercial use)",
            "weights_cached": cw_dir.exists(),
            "aligner_cached": nyra_dir.exists(),
            "activation_status": "pending_weights_and_benchmark"
            if not (cw_dir.exists() and nyra_dir.exists())
            else "cached_pending_benchmark",
        }

    def __init__(self, allow_noncommercial: bool = False) -> None:
        if not allow_noncommercial:
            raise PermissionError(
                "CrisperWhisper2.0_large weights are under a non-commercial research license. "
                "Pass --allow-noncommercial only for non-commercial workflows."
            )
        status = self.check_availability()
        if not status["weights_cached"]:
            raise FileNotFoundError(
                f"{self.MODEL_ID} is not cached in HF_HOME. Offline editing forbids auto-downloading."
            )
        require_cuda()
        from crisperwhisper import CrisperWhisperModel

        self.model = CrisperWhisperModel(
            self.MODEL_ID,
            backend="transformers",
            device="cuda",
        )
