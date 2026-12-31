"""Synthetic WAV tests for 5 ms RMS envelope, <=10s splitting, ghost speech, and seam refinement."""

import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import numpy as np
import soundfile as sf

from speech_edit_engine.audio_utils import (
    compute_rms_envelope_5ms,
    compute_thresholds,
    detect_ghost_speech_islands,
    detect_speech_chunks,
    generate_burst_map,
)
from speech_edit_engine.schemas import write_json
from speech_edit_engine.seams import refine_seams


def _make_sine(dur_sec: float, amp: float = 0.2, sr: int = 16000, freq: float = 300.0) -> np.ndarray:
    t = np.linspace(0, dur_sec, int(round(dur_sec * sr)), endpoint=False, dtype=np.float32)
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float32)


class TestAudioAndSeams(unittest.TestCase):
    def test_rms_chunking_and_recursive_split(self):
        sr = 16000
        rng = np.random.default_rng(42)
        noise = lambda d: (0.001 * rng.standard_normal(int(d * sr))).astype(np.float32)
        audio = np.concatenate(
            [
                noise(0.5),
                _make_sine(6.0, amp=0.25, sr=sr),
                noise(0.12),
                _make_sine(6.0, amp=0.25, sr=sr),
                noise(0.5),
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "long.wav"
            sf.write(str(wav), audio, sr, subtype="PCM_16")
            rms_db, _, _ = compute_rms_envelope_5ms(wav)
            th = compute_thresholds(rms_db)
            chunks = detect_speech_chunks(rms_db, Fraction(24000, 1001), th["th_core_db"], th["th_floor_db"])

            self.assertGreaterEqual(len(chunks), 2)
            for ch in chunks:
                self.assertLessEqual(ch["end_sec"] - ch["start_sec"], 10.05)

    def test_ghost_speech_and_burst_map(self):
        sr = 16000
        rng = np.random.default_rng(7)
        noise = lambda d: (0.001 * rng.standard_normal(int(d * sr))).astype(np.float32)
        audio = np.concatenate(
            [
                noise(0.5),
                _make_sine(1.0, amp=0.25, sr=sr),
                noise(0.5),
                _make_sine(0.5, amp=0.25, sr=sr),
                noise(0.5),
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "ghost.wav"
            sf.write(str(wav), audio, sr, subtype="PCM_16")
            rms_db, _, _ = compute_rms_envelope_5ms(wav)
            th = compute_thresholds(rms_db)
            words = [{"raw_text": "hello", "start_sec": 0.5, "end_sec": 1.5}]
            islands = detect_ghost_speech_islands(rms_db, words, 0.0, 3.0, th["th_core_db"])
            self.assertEqual(len(islands), 1)
            self.assertTrue(1.9 <= islands[0]["start_sec"] <= 2.1)

            bursts = generate_burst_map(rms_db, 0.0, 3.0, th["th_core_db"])
            self.assertGreaterEqual(len(bursts), 2)

    def test_seam_refinement_coalesces_short_pauses(self):
        sr = 16000
        rng = np.random.default_rng(9)
        noise = (0.001 * rng.standard_normal(int(4.0 * sr))).astype(np.float32)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wav = tmp_path / "fb.wav"
            sf.write(str(wav), noise, sr, subtype="PCM_16")

            cutlist_in = tmp_path / "in_cutlist.json"
            cutlist_out = tmp_path / "out_cutlist.json"
            write_json(
                cutlist_in,
                {
                    "schema_version": "1.0.0",
                    "record_fps": [24, 1],
                    "sources": [{"source_id": "SRC_001", "content_sha256_head_tail": "abc"}],
                    "extractions": [{"source_id": "SRC_001", "fullband_wav": str(wav)}],
                    "events": [
                        {
                            "event_id": "EV_0001",
                            "source_id": "SRC_001",
                            "source_path": "dummy.mkv",
                            "src_in": 10,
                            "src_out": 30,
                            "total_src_frames": 96,
                            "src_rate": "24/1",
                            "a5_stream_ordinal": 0,
                            "a5_channel": 0,
                            "text": "first",
                            "word_ids": ["W_1"],
                            "words": [],
                        },
                        {
                            "event_id": "EV_0002",
                            "source_id": "SRC_001",
                            "source_path": "dummy.mkv",
                            "src_in": 40,
                            "src_out": 60,
                            "total_src_frames": 96,
                            "src_rate": "24/1",
                            "a5_stream_ordinal": 0,
                            "a5_channel": 0,
                            "text": "second",
                            "word_ids": ["W_2"],
                            "words": [],
                        },
                    ],
                    "rejected_takes": [],
                },
            )
            refined = refine_seams(cutlist_in, cutlist_out)
            self.assertEqual(len(refined["events"]), 1)
            self.assertEqual(refined["events"][0]["text"], "first second")

    def test_seam_refinement_coalesces_negative_handle_overlap(self):
        sr = 16000
        rng = np.random.default_rng(11)
        noise = (0.001 * rng.standard_normal(int(4.0 * sr))).astype(np.float32)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wav = tmp_path / "fb.wav"
            sf.write(str(wav), noise, sr, subtype="PCM_16")

            cutlist_in = tmp_path / "in_cutlist.json"
            cutlist_out = tmp_path / "out_cutlist.json"
            write_json(
                cutlist_in,
                {
                    "schema_version": "1.0.0",
                    "record_fps": [24, 1],
                    "sources": [{"source_id": "SRC_001", "content_sha256_head_tail": "abc"}],
                    "extractions": [{"source_id": "SRC_001", "fullband_wav": str(wav)}],
                    "events": [
                        {
                            "event_id": "EV_0001",
                            "source_id": "SRC_001",
                            "source_path": "dummy.mkv",
                            "src_in": 10,
                            "src_out": 30,
                            "total_src_frames": 96,
                            "src_rate": "24/1",
                            "a5_stream_ordinal": 0,
                            "a5_channel": 0,
                            "text": "first",
                            "word_ids": ["W_1"],
                            "words": [],
                        },
                        {
                            "event_id": "EV_0002",
                            "source_id": "SRC_001",
                            "source_path": "dummy.mkv",
                            "src_in": 31,
                            "src_out": 60,
                            "total_src_frames": 96,
                            "src_rate": "24/1",
                            "a5_stream_ordinal": 0,
                            "a5_channel": 0,
                            "text": "second",
                            "word_ids": ["W_2"],
                            "words": [],
                        },
                    ],
                    "rejected_takes": [],
                },
            )
            refined = refine_seams(cutlist_in, cutlist_out)
            self.assertEqual(len(refined["events"]), 1)
            self.assertEqual(refined["events"][0]["text"], "first second")

    def test_60fps_refine_seams_respects_rej_guard_and_bridges_active_speech_gap(self):
        sr = 16000
        rng = np.random.default_rng(21)
        noise = lambda d: (0.001 * rng.standard_normal(int(round(d * sr)))).astype(np.float32)
        # 0..1s quiet, 1..2.5s active speech, 2.5..2.8s silence, 2.8..3.4s active rejected word,
        # 3.4..6.0s active speech (with 2.0s untranscribed speech in middle)
        audio = np.concatenate([
            noise(1.0),
            _make_sine(1.5, amp=0.25, sr=sr),
            noise(0.3),
            _make_sine(0.6, amp=0.25, sr=sr),
            _make_sine(2.6, amp=0.25, sr=sr),
            noise(0.5),
        ])
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wav = tmp_path / "fb60.wav"
            sf.write(str(wav), audio, sr, subtype="PCM_16")
            cutlist_in = tmp_path / "in60.json"
            cutlist_out = tmp_path / "out60.json"
            write_json(
                cutlist_in,
                {
                    "schema_version": "1.0.0",
                    "record_fps": [60, 1],
                    "sources": [{"source_id": "SRC_001", "content_sha256_head_tail": "abc"}],
                    "extractions": [{"source_id": "SRC_001", "fullband_wav": str(wav)}],
                    "events": [
                        {
                            "event_id": "EV_0001",
                            "source_id": "SRC_001",
                            "source_path": "dummy.mkv",
                            "src_in": 60,
                            "src_out": 150,
                            "total_src_frames": 390,
                            "src_rate": "60/1",
                            "a5_stream_ordinal": 0,
                            "a5_channel": 0,
                            "text": "Rowling.",
                            "word_ids": ["W_1"],
                            "words": [],
                        },
                        {
                            "event_id": "EV_0002",
                            "source_id": "SRC_001",
                            "source_path": "dummy.mkv",
                            "src_in": 204,
                            "src_out": 240,
                            "total_src_frames": 390,
                            "src_rate": "60/1",
                            "a5_stream_ordinal": 0,
                            "a5_channel": 0,
                            "text": "fiction.",
                            "word_ids": ["W_2"],
                            "words": [],
                        },
                        {
                            "event_id": "EV_0003",
                            "source_id": "SRC_001",
                            "source_path": "dummy.mkv",
                            "src_in": 345,  # 105f > 72f coalesce limit, active speech inside
                            "src_out": 360,
                            "total_src_frames": 390,
                            "src_rate": "60/1",
                            "a5_stream_ordinal": 0,
                            "a5_channel": 0,
                            "text": "suspects",
                            "word_ids": ["W_3"],
                            "words": [],
                        },
                    ],
                    "rejected_takes": [
                        {"take_id": "T_REJ", "source_id": "SRC_001", "src_in": 168, "src_out": 200, "text": "But"}
                    ],
                },
            )
            refined = refine_seams(cutlist_in, cutlist_out)
            # EV_0001 must stop >= 8 frames before rejected 'But' at 168 (<= 160)
            self.assertLessEqual(refined["events"][0]["src_out"], 160)
            # EV_0002 and EV_0003 must bridge across the active speech gap
            self.assertEqual(len(refined["events"]), 2)
            self.assertEqual(refined["events"][1]["text"], "fiction. suspects")


if __name__ == "__main__":
    unittest.main()
