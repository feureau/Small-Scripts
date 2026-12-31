"""Canonical speech_evidence.json and backwards-compatible whisper_words_cache.json generator (§1.3-1.5)."""

from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path
from typing import Any

from speech_edit_engine.align import normalize_token
from speech_edit_engine.asr_backends import FasterWhisperBackend, ParakeetBackend
from speech_edit_engine.audio_utils import compute_rms_envelope_5ms, compute_thresholds, detect_speech_chunks
from speech_edit_engine.schemas import SCHEMA_VERSION, read_json, write_json
from speech_edit_engine.timing import NTSC_23976, parse_rate, to_decimal_str


def _load_whisper_fixes(fixes_path: str | Path | None) -> dict[str, str]:
    if not fixes_path:
        return {}
    p = Path(fixes_path)
    if not p.exists():
        return {}
    data = read_json(p)
    return {str(k).lower(): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def _resolve_backend(model_id: str) -> tuple[Any, str, str, str]:
    """Instantiate Parakeet (default) or FasterWhisper backend from model_id."""
    norm = (model_id or "").strip().lower()
    if norm in ("", "default", "parakeet") or "parakeet" in norm:
        resolved_id = "nvidia/parakeet-tdt-0.6b-v3" if norm in ("", "default", "parakeet") else model_id
        return ParakeetBackend(model_id=resolved_id, local_files_only=True), "parakeet_tdt_v3", resolved_id, "float32"
    return FasterWhisperBackend(model_id=model_id, compute_type="float16", local_files_only=True), "faster_whisper", model_id, "float16"


def transcribe_sources(
    probe_manifest_path: str | Path,
    extract_manifest_path: str | Path,
    out_evidence_path: str | Path,
    out_legacy_cache_path: str | Path | None = None,
    model_id: str = "nvidia/parakeet-tdt-0.6b-v3",
    language: str = "en",
    whisper_fixes_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run RMS-chunked CUDA ASR (Parakeet TDT v3 default) and emit speech_evidence.json + legacy adapter."""
    probe_data = read_json(probe_manifest_path)
    extract_data = read_json(extract_manifest_path)
    fixes = _load_whisper_fixes(whisper_fixes_path)

    src_by_id = {s["source_id"]: s for s in probe_data.get("sources", [])}
    ext_by_id = {e["source_id"]: e for e in extract_data.get("extractions", [])}

    backend, backend_name, resolved_model_id, compute_type = _resolve_backend(model_id)

    words_out: list[dict[str, Any]] = []
    chunks_out: list[dict[str, Any]] = []
    flags_out: list[dict[str, Any]] = []
    legacy_clips: dict[str, Any] = {}
    word_counter = 0

    try:
        for src_id, src_info in src_by_id.items():
            ext = ext_by_id.get(src_id)
            if not ext:
                continue

            v_info = src_info.get("video", {})
            src_fps = parse_rate(
                f"{v_info.get('src_rate_num', 24000)}/{v_info.get('src_rate_den', 1001)}"
            )

            rms_db, _, _ = compute_rms_envelope_5ms(ext["fullband_wav"])
            thresholds = compute_thresholds(rms_db)
            chunks = detect_speech_chunks(
                rms_db=rms_db,
                src_fps=src_fps,
                th_core=thresholds["th_core_db"],
                th_floor=thresholds["th_floor_db"],
            )

            asr_res = backend.transcribe_chunks(ext["asr_wav"], chunks, language=language)
            flags_out.extend(asr_res.get("flags", []))

            for ch in chunks:
                ch_copy = dict(ch)
                ch_copy["source_id"] = src_id
                ch_copy["thresholds"] = thresholds
                chunks_out.append(ch_copy)

            total_src_frames = v_info.get("total_src_frames")
            clip_legacy_words: list[dict[str, Any]] = []
            for w in asr_res["words"]:
                word_counter += 1
                raw_text = w["raw_text"]
                norm = fixes.get(raw_text.lower(), normalize_token(raw_text))
                s_sec = float(w["start_sec"])
                e_sec = float(w["end_sec"])
                src_in_f = math.floor(Fraction(str(s_sec)) * src_fps)
                src_out_f = max(src_in_f + 1, math.ceil(Fraction(str(e_sec)) * src_fps))
                if total_src_frames is not None:
                    tf = int(total_src_frames)
                    src_out_f = min(tf, src_out_f)
                    src_in_f = min(max(0, src_out_f - 1), src_in_f)

                w_entry = {
                    "word_id": f"W_{word_counter:06d}",
                    "source_id": src_id,
                    "raw_text": raw_text,
                    "normalized_text": norm,
                    "kind": "word",
                    "start_sec": to_decimal_str(s_sec, 6),
                    "end_sec": to_decimal_str(e_sec, 6),
                    "src_in_frame": src_in_f,
                    "src_out_frame": src_out_f,
                    "confidence": w.get("confidence"),
                    "hallucination_flagged": w.get("hallucination_flagged", False),
                    "phones": None,
                    "alignment_provenance": {
                        "backend": backend_name,
                        "model_id": resolved_model_id,
                        "compute_type": compute_type,
                    },
                }
                words_out.append(w_entry)
                clip_legacy_words.append(
                    {
                        "word": raw_text,
                        "start": s_sec,
                        "end": e_sec,
                        "probability": w.get("confidence"),
                    }
                )

            legacy_clips[src_info["filename"]] = {
                "source_id": src_id,
                "units": "source_relative_seconds",
                "src_fps": f"{src_fps.numerator}/{src_fps.denominator}",
                "words": clip_legacy_words,
            }
    finally:
        backend.unload()

    cache_key = hashlib.sha256(
        json.dumps(
            {
                "model_id": model_id,
                "language": language,
                "sources": [
                    {
                        "source_id": s["source_id"],
                        "sha": s["content_sha256_head_tail"],
                    }
                    for s in probe_data.get("sources", [])
                ],
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    evidence = {
        "schema_version": SCHEMA_VERSION,
        "cache_key": cache_key,
        "asr_backend": {
            "name": backend_name,
            "model_id": resolved_model_id,
            "compute_type": compute_type,
            "language": language,
        },
        "sources": probe_data.get("sources", []),
        "extractions": extract_data.get("extractions", []),
        "rms_chunks": chunks_out,
        "words": words_out,
        "flags": flags_out,
    }
    write_json(out_evidence_path, evidence)

    if out_legacy_cache_path is not None:
        legacy_payload = {
            "schema_version": SCHEMA_VERSION,
            "provenance": "raw_source_adapter_from_speech_evidence",
            "units": "source_relative_seconds",
            "clips": legacy_clips,
        }
        write_json(out_legacy_cache_path, legacy_payload)

    return evidence
