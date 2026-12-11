"""Mixed-rate 23.976 -> 24.000 timing unit tests (§4)."""

import unittest
from fractions import Fraction

from speech_edit_engine.timing import (
    NTSC_23976,
    RECORD_FPS,
    derive_source_frames_for_record_dur,
    frames_to_tc,
    map_cutlist_record_intervals,
    map_word_to_record,
    round_half_up,
    sec_to_srt_tc,
)


class TestTiming(unittest.TestCase):
    def test_24000_native_frames_to_24024_record_frames(self):
        events = [
            {
                "event_id": "EV_0001",
                "src_in": 0,
                "src_out": 24000,
                "total_src_frames": 24000,
                "src_rate": "24000/1001",
                "playback_speed": "1",
            }
        ]
        mapped = map_cutlist_record_intervals(events)
        self.assertEqual(mapped[0]["rec_in"], 0)
        self.assertEqual(mapped[0]["rec_out"], 24024)
        self.assertEqual(mapped[0]["rec_dur_frames"], 24024)

    def test_many_cut_cumulative_no_drift(self):
        events = [
            {
                "event_id": f"EV_{i:04d}",
                "src_in": i * 240,
                "src_out": (i + 1) * 240,
                "total_src_frames": 24000,
                "src_rate": NTSC_23976,
                "playback_speed": 1,
            }
            for i in range(100)
        ]
        mapped = map_cutlist_record_intervals(events)
        self.assertEqual(mapped[0]["rec_in"], 0)
        self.assertEqual(mapped[-1]["rec_out"], 24024)
        for i in range(len(mapped) - 1):
            self.assertEqual(mapped[i]["rec_out"], mapped[i + 1]["rec_in"])

    def test_oob_rejected_never_truncated(self):
        events = [
            {
                "event_id": "EV_OOB",
                "src_in": 10,
                "src_out": 105,
                "total_src_frames": 100,
                "src_rate": "24000/1001",
            }
        ]
        with self.assertRaisesRegex(ValueError, "exceeds total_src_frames"):
            map_cutlist_record_intervals(events)

    def test_round_half_up_deterministic(self):
        self.assertEqual(round_half_up(Fraction(1, 2)), 1)
        self.assertEqual(round_half_up(Fraction(3, 2)), 2)
        self.assertEqual(round_half_up(Fraction(4, 10)), 0)

    def test_word_anchor_mapping_and_clipping(self):
        mapped = map_word_to_record(
            word_start_sec="10.000",
            word_end_sec="10.500",
            t_source_in_sec="10.000",
            rec_in=100,
            rec_out=112,
        )
        self.assertEqual(mapped["rec_in"], 100)
        self.assertEqual(mapped["rec_out"], 112)
        self.assertFalse(mapped["clipped"])

        clipped = map_word_to_record(
            word_start_sec="9.900",
            word_end_sec="10.800",
            t_source_in_sec="10.000",
            rec_in=100,
            rec_out=110,
        )
        self.assertEqual(clipped["rec_in"], 100)
        self.assertEqual(clipped["rec_out"], 110)
        self.assertTrue(clipped["clipped"])

    def test_derive_source_frames_for_broll(self):
        s_in, s_out = derive_source_frames_for_record_dur(
            rec_dur_frames=240,
            src_in=100,
            src_rate=NTSC_23976,
            record_fps=RECORD_FPS,
            total_src_frames=500,
        )
        self.assertEqual(s_in, 100)
        self.assertEqual(s_out, 340)

    def test_timecode_formatters(self):
        self.assertEqual(frames_to_tc(86400, 24), "01:00:00:00")
        self.assertEqual(frames_to_tc(25, 24), "00:00:01:01")
        self.assertEqual(sec_to_srt_tc(3661.25), "01:01:01,250")


if __name__ == "__main__":
    unittest.main()
