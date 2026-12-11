"""Regression tests for timeline/engine hardening against real session failure modes."""

from __future__ import annotations

import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from speech_edit_engine.align import align_words_to_script
from speech_edit_engine.audit import audit_timeline_items
from speech_edit_engine.probe import select_recommended_vocal_input
from speech_edit_engine.schemas import read_json, write_json
from speech_edit_engine.seams import refine_seams
from speech_edit_engine.takes import (
    detect_hallucination_or_empty_take,
    detect_tail_to_head_overlaps,
    validate_monotonic_source_order,
)


class HardeningRegressionTests(unittest.TestCase):
    def test_detects_hallucinations_and_empty_srt(self) -> None:
        # 1. Empty sidecar SRT
        r_empty = detect_hallucination_or_empty_take(
            {"norm_text": "thank you", "start_sec": 0.0, "end_sec": 1.5},
            sidecar_srt_size=0,
            script_anchor_hits=0,
        )
        self.assertIn("empty_sidecar_srt", r_empty)
        self.assertIn("whisper_outro_hallucination", r_empty)

        # 2. Outro hallucination ("to see the next video")
        r_outro = detect_hallucination_or_empty_take(
            {"norm_text": "to see the next video", "start_sec": 0.0, "end_sec": 1.6},
            sidecar_srt_size=249,
            script_anchor_hits=0,
        )
        self.assertIn("whisper_outro_hallucination", r_outro)

        # 3. Zero-duration stacked words ("to take a look at the top of the top")
        stacked_words = [
            {"word": "to", "start": 115.9, "end": 117.4},
            {"word": "take", "start": 117.49, "end": 117.50},
            {"word": "a", "start": 117.51, "end": 117.52},
            {"word": "look", "start": 117.53, "end": 117.53},
            {"word": "at", "start": 117.53, "end": 117.55},
        ]
        r_stack = detect_hallucination_or_empty_take(
            {"norm_text": "to take a look at", "start_sec": 115.9, "end_sec": 117.6},
            words=stacked_words,
            script_anchor_hits=0,
        )
        self.assertIn("stacked_zero_duration_words", r_stack)

        # 4. Unanchored micro-fragment ("the", 9 frames)
        r_micro = detect_hallucination_or_empty_take(
            {"norm_text": "the", "start_sec": 0.25, "end_sec": 0.62},
            script_anchor_hits=0,
        )
        self.assertIn("unanchored_micro_fragment", r_micro)

        # 5. Valid anchored speech passes clean
        r_ok = detect_hallucination_or_empty_take(
            {"norm_text": "alastor has a tail in the pilot", "start_sec": 1.0, "end_sec": 3.5},
            words=[{"word": "alastor", "start": 1.0, "end": 1.4}, {"word": "has", "start": 1.4, "end": 1.6}],
            sidecar_srt_size=120,
            script_anchor_hits=3,
        )
        self.assertEqual(r_ok, [])

    def test_detects_tail_to_head_repeats_and_k1_stutters(self) -> None:
        takes = [
            {
                "take_id": "T_0001",
                "norm_text": "it could be part of an arrangement that looks more like a collection of smoke",
            },
            {
                "take_id": "T_0002",
                "norm_text": "it could be part of an arrangement that looks more like a little collection of smoke",
            },
            {
                "take_id": "T_0003",
                "norm_text": "so imagine a",
            },
            {
                "take_id": "T_0004",
                "norm_text": "a plush alastor",
            },
            {
                "take_id": "T_0005",
                "norm_text": "very",
            },
            {
                "take_id": "T_0006",
                "norm_text": "very nice",
            },
        ]
        # Note: "very very" is in script_text_norm so T_0005->T_0006 must NOT be flagged, while "a a" is not
        overlaps = detect_tail_to_head_overlaps(
            takes,
            min_overlap_words=4,
            window_words=35,
            script_text_norm="so imagine a plush alastor very very nice",
        )
        types = [(o["take_id"], o["type"], o["phrase"]) for o in overlaps]
        self.assertIn(("T_0001", "multi_word_tail_to_head_repeat", "it could be part of an arrangement that looks more like a"), types)
        self.assertIn(("T_0003", "boundary_word_stutter", "a"), types)
        self.assertFalse(any(o["take_id"] == "T_0005" for o in overlaps))

    def test_monotonic_source_order_flags_teleported_clip(self) -> None:
        takes = [
            {"take_id": "T_0001", "source_id": "2026-12-07_07-50-02", "word_count": 50},
            {"take_id": "T_0002", "source_id": "2026-12-07_07-54-02", "word_count": 40},
            {"take_id": "T_0003", "source_id": "2026-12-07_07-51-00", "word_count": 4}, # teleported backwards!
            {"take_id": "T_0004", "source_id": "2026-12-07_14-18-28", "word_count": 30},
            {"take_id": "T_0005", "source_id": "2026-12-07_08-00-00", "word_count": 35},
        ]
        # Allow explicit pickup source 14-18-28
        anomalies = validate_monotonic_source_order(
            takes,
            allowed_pickup_sources={"2026-12-07_14-18-28"},
        )
        flagged_ids = [a["take_id"] for a in anomalies]
        self.assertIn("T_0003", flagged_ids)
        self.assertNotIn("T_0004", flagged_ids)
        self.assertNotIn("T_0005", flagged_ids)

    def test_ordered_alignment_drops_recall_when_line_is_missing(self) -> None:
        script_lines = [
            {"line_no": 1, "text": "Alastor has a tail in the hotel.", "tokens": ["alastor", "has", "a", "tail", "in", "the", "hotel"]},
            {"line_no": 2, "text": "Vox makes an announcement on television.", "tokens": ["vox", "makes", "an", "announcement", "on", "television"]},
            {"line_no": 3, "text": "Charlie listens carefully.", "tokens": ["charlie", "listens", "carefully"]},
        ]
        # Observed words skip line 2 entirely, even though scattered words appear
        obs_words = [
            {"word_id": f"w{i}", "raw_text": t}
            for i, t in enumerate(["alastor", "has", "a", "tail", "in", "the", "hotel", "charlie", "listens", "carefully"])
        ]
        res = align_words_to_script(obs_words, script_lines, min_line_score=60.0)
        matched_map = {a["line_no"]: a["matched"] for a in res["alignments"]}
        self.assertTrue(matched_map[1])
        self.assertFalse(matched_map[2])
        self.assertTrue(matched_map[3])

    def test_audit_timeline_items_catches_gaps_hallucinations_and_repeats(self) -> None:
        items = [
            {"name": "clipA.mkv", "start": 0, "end": 48, "left_offset": 0, "duration": 48},
            {"name": "clipB.mkv", "start": 50, "end": 98, "left_offset": 0, "duration": 48}, # 2f gap at start=50!
            {"name": "clipC.mkv", "start": 98, "end": 146, "left_offset": 0, "duration": 48},
        ]
        words_by_file = {
            "clipA.mkv": [
                {"word": w, "start": 0.1 * i, "end": 0.1 * i + 0.08}
                for i, w in enumerate(["it", "could", "be", "part", "of", "an", "arrangement"])
            ],
            "clipB.mkv": [
                {"word": w, "start": 0.1 * i, "end": 0.1 * i + 0.08}
                for i, w in enumerate(["it", "could", "be", "part", "of", "an", "arrangement"])
            ],
            "clipC.mkv": [
                {"word": w, "start": 0.1 * i, "end": 0.1 * i + 0.08}
                for i, w in enumerate(["to", "see", "the", "next", "video"])
            ],
        }
        report = audit_timeline_items(
            items,
            words_by_file,
            script_text="it could be part of an arrangement",
            sidecar_srt_sizes={"clipA.mkv": 100, "clipB.mkv": 100, "clipC.mkv": 249},
        )
        self.assertFalse(report["clean"])
        self.assertEqual(len(report["gaps"]), 1)
        self.assertEqual(len(report["cross_clip_repeats"]), 1)
        self.assertEqual(len(report["hallucinations"]), 1)

    def test_select_recommended_vocal_input_prefers_track6_raw_and_handles_1track(self) -> None:
        # 6-track OBS layout: Track 5 (ord 4) is normalized (-23 dB), Track 6 (ord 5) is raw (-40 dB)
        six_tracks = []
        for i in range(6):
            rms = -120.0
            if i == 4:
                rms = -23.5
            elif i == 5:
                rms = -40.0
            six_tracks.append(
                {
                    "stream_ordinal": i,
                    "embedded_channel_start": 1 + i * 2,
                    "channel_levels": [
                        {"channel": 0, "rms_db": rms, "peak_db": rms + 10.0, "embedded_resolve_channel": 1 + i * 2},
                        {"channel": 1, "rms_db": -120.0, "peak_db": -120.0, "embedded_resolve_channel": 2 + i * 2},
                    ],
                }
            )
        pick = select_recommended_vocal_input(six_tracks)
        self.assertIsNotNone(pick)
        self.assertEqual(pick["stream_ordinal"], 5)
        self.assertEqual(pick["embedded_resolve_channel"], 11)
        self.assertEqual(pick["selection_reason"], "obs_6track_raw_track6")

        # Fallback to Track 5 when Track 6 is silent (-120 dB)
        six_tracks[5]["channel_levels"][0]["rms_db"] = -120.0
        pick_fb = select_recommended_vocal_input(six_tracks)
        self.assertIsNotNone(pick_fb)
        self.assertEqual(pick_fb["stream_ordinal"], 4)
        self.assertEqual(pick_fb["embedded_resolve_channel"], 9)
        self.assertEqual(pick_fb["selection_reason"], "obs_6track_fallback_track5")

        # 1-track stereo recording picks Track 1 (ord 0)
        one_track = [
            {
                "stream_ordinal": 0,
                "embedded_channel_start": 1,
                "channel_levels": [
                    {"channel": 0, "rms_db": -26.0, "peak_db": -12.0, "embedded_resolve_channel": 1},
                    {"channel": 1, "rms_db": -28.0, "peak_db": -14.0, "embedded_resolve_channel": 2},
                ],
            }
        ]
        pick_1 = select_recommended_vocal_input(one_track)
        self.assertIsNotNone(pick_1)
        self.assertEqual(pick_1["stream_ordinal"], 0)
        self.assertEqual(pick_1["selection_reason"], "single_track_first_available")

    def test_refine_seams_waveform_anchored_padding_and_sentence_end_post_roll(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            wav_path = tmp_dir / "fb.wav"
            sr = 16000
            samples = np.zeros(sr * 5, dtype=np.int16)
            # Put speech energy at 1.0s..2.08s (frames 24..50), so frame 50 still has trailing consonant
            t0, t1 = int(1.0 * sr), int(2.08 * sr)
            samples[t0:t1] = 8000
            with wave.open(str(wav_path), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                wf.writeframes(samples.tobytes())

            cutlist_in = tmp_dir / "in.json"
            cutlist_out = tmp_dir / "out.json"
            write_json(
                cutlist_in,
                {
                    "extractions": [{"source_id": "SRC_1", "fullband_wav": str(wav_path)}],
                    "events": [
                        {
                            "event_id": "EV_1",
                            "source_id": "SRC_1",
                            "src_in": 24,
                            "src_out": 48,
                            "total_src_frames": 120,
                            "src_rate": "24/1",
                            "text": "Alastor has a tail.",
                        }
                    ],
                    "rejected_takes": [],
                },
            )
            res = refine_seams(cutlist_in, cutlist_out)
            ev = res["events"][0]
            # src_in=24 walked to 23 (floor) - 4f pre_roll = 19
            self.assertLessEqual(ev["src_in"], 20)
            # src_out=48 walked past trailing energy at 49..50, plus 6f sentence-end post-roll >= 56
            self.assertGreaterEqual(ev["src_out"], 55)


if __name__ == "__main__":
    unittest.main()
