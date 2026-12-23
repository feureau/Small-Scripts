"""B-roll intercut pipeline unit tests: mining, dedupe, coverage stats, gate, relocation."""

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from speech_edit_engine import broll
from speech_edit_engine.schemas import write_json


def _words():
    """Minimal edited_words.json-shaped word list (record clock at 24 fps)."""
    words = []
    t = 1
    for i, txt in enumerate(["has", "failed", "to", "kill", "Blitzo", "but", "he", "seems",
                             "quite", "pleased", "with", "how", "he", "handled", "it"], start=1):
        words.append({"word_id": f"W_{i:06d}", "event_id": "EV_0001", "rec_in": t, "rec_out": t + 10,
                      "raw_text": txt})
        t += 12
    return words


def _library():
    return {"S01E01": {"episode_code": "S01E01", "path": "X:/lib/S01E01.mp4", "dur_ms": 60000}}


class TestAnchorAndMine(unittest.TestCase):
    def test_find_anchor_span(self):
        words = _words()
        span = broll.find_anchor_span(words, "failed to kill")
        self.assertEqual(span, (13, 47))
        self.assertIsNone(broll.find_anchor_span(words, "zzz nonexistent qqq"))

    def test_mine_dedupes_and_validates(self):
        words = _words()
        lib = _library()
        batch = [
            {"anchor": "failed to kill", "episode_code": "S01E01", "src_in_sec": 10.0,
             "narration": "n1", "justification": "j1"},
            {"anchor": "failed to kill", "episode_code": "S01E01", "src_in_sec": 30.0,
             "narration": "n2", "justification": "j2"},  # overlap -> dropped
            {"anchor": "zzz nope", "episode_code": "S01E01", "src_in_sec": 5.0,
             "narration": "n3", "justification": "j3"},  # no anchor -> reported
        ]
        existing = [{"rec_in": 100, "rec_out": 110}]
        cues, report = broll.mine_broll_cues(batch, words, lib, existing_cues=existing)
        self.assertEqual(len(cues), 1)
        self.assertEqual(cues[0]["src_in"], 240)  # 10.0s * 24
        self.assertEqual(cues[0]["src_out"] - cues[0]["src_in"], cues[0]["rec_out"] - cues[0]["rec_in"])
        self.assertIn("zzz nope", report["no_anchor"])
        self.assertEqual(len(report["dropped_overlap"]), 1)

    def test_mine_protected_region_rejection(self):
        words = _words()
        lib = _library()
        batch = [{"anchor": "failed to kill", "episode_code": "S01E01", "src_in_sec": 10.0,
                  "narration": "n", "justification": "j"}]
        # anchor span is (13, 47); protect rec 40..200 -> overlap -> dropped
        cues, report = broll.mine_broll_cues(batch, words, lib, protected_regions=[(40, 200)])
        self.assertEqual(len(cues), 0)
        self.assertEqual(report["dropped_protected"], ["failed to kill"])

    def test_mine_ceiling_rejection(self):
        words = _words()
        lib = _library()
        batch = [{"anchor": "failed to kill", "episode_code": "S01E01", "src_in_sec": 59.0,
                  "narration": "n", "justification": "j"}]
        cues, report = broll.mine_broll_cues(batch, words, lib, ceilings_sec={"S01E01": 50.0})
        self.assertEqual(len(cues), 0)
        self.assertEqual(len(report["bound_problems"]), 1)


class TestMergeAndStats(unittest.TestCase):
    def test_merge_renumbers(self):
        base = [{"cue_idx": 5, "rec_in": 100, "rec_out": 200, "media_type": "video"}]
        new = [{"cue_idx": 0, "rec_in": 50, "rec_out": 100, "media_type": "video"}]
        merged = broll.merge_cues(base, new)
        self.assertEqual([c["cue_idx"] for c in merged], [1, 2])
        self.assertEqual([c["rec_in"] for c in merged], [50, 100])

    def test_coverage_stats(self):
        cues = [
            {"cue_idx": 1, "rec_in": 0, "rec_out": 100, "media_type": "video"},
            {"cue_idx": 2, "rec_in": 200, "rec_out": 250, "media_type": "video"},
        ]
        stats = broll.compute_coverage_stats(cues, total_rec_frames=400)
        self.assertEqual(stats["video_broll_frames"], 150)
        self.assertEqual(stats["camera_frames"], 250)
        self.assertAlmostEqual(stats["video_broll_pct"], 37.5)
        self.assertEqual(stats["longest_camera_stretch_s"], round(150 / 24, 1))  # tail gap 250..400
        self.assertEqual(stats["cutaway_count"], 2)


class TestRelocation(unittest.TestCase):
    def test_resolve_media_path_finds_basename(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sub = root / "02_Footage" / "Camera"
            sub.mkdir(parents=True)
            (sub / "clip.mkv").write_bytes(b"x")
            resolved = broll.resolve_media_path("Z:/nowhere/clip.mkv", root)
            self.assertEqual(Path(resolved).name, "clip.mkv")
            self.assertTrue(Path(resolved).exists())

    def test_resolve_cutlist_paths_rewrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "clip.mkv").write_bytes(b"x")
            cl = {"events": [{"source_path": "Z:/old/clip.mkv"}], "sources": []}
            broll.resolve_cutlist_paths(cl, root)
            self.assertTrue(Path(cl["events"][0]["source_path"]).exists())


class TestGateAndSheet(unittest.TestCase):
    def test_gate_detects_mismatch(self):
        # gate on a bogus path should fail cleanly, not crash
        res = broll.gate_broll_export({"cues": []}, {"events": []}, "nope.otio", "nope.xml")
        self.assertFalse(res["ok"])

    def test_render_spotting_sheet(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = {"stem": "demo", "assembly_fingerprint": "abc",
                    "coverage_stats": {"camera_pct": 60.0, "video_broll_pct": 40.0},
                    "cues": [{"cue_idx": 1, "rec_in": 0, "rec_out": 48, "src_in": 100, "src_out": 148,
                              "source_path": "X:/lib/S01E01.mp4", "episode_code": "S01E01",
                              "trigger_tag": "Proof Receipt", "editorial_justification": "j",
                              "narration_anchor": "failed to kill"}]}
            out = broll.render_spotting_sheet(plan, Path(tmp) / "sheet.md")
            text = out.read_text(encoding="utf-8")
            self.assertIn("demo", text)
            self.assertIn("failed to kill", text)
            self.assertIn("00:00:00:00 --> 00:00:02:00", text)


class TestCopyrightSafeAndAntiRepeat(unittest.TestCase):
    def test_interval_gap_catches_identical_and_overlapping_clips(self):
        # Negative separation proves overlap even though |b_in - a_out| = 2.69s >= 2.2s
        gap = broll.interval_gap_sec(5639.80, 5642.78, 5640.09, 5643.29, 1.0)
        self.assertLess(gap, 0.0)
        cues = [
            {"cue_idx": 1, "episode_code": "X_Men_2000", "source_path": "E:/Movies/X-Men (2000).mp4",
             "rec_in": 0, "rec_out": 179, "src_in": 135355, "src_out": 135427, "src_rate": "24/1", "record_fps": [60, 1]},
            {"cue_idx": 2, "episode_code": "X_Men_2000", "source_path": "E:/Movies/X-Men (2000).mp4",
             "rec_in": 179, "rec_out": 371, "src_in": 135362, "src_out": 135439, "src_rate": "24/1", "record_fps": [60, 1]},
        ]
        rep = broll.check_broll_repetitions(cues, window_clips=5, min_consec_gap_s=2.2, record_fps=60.0)
        self.assertFalse(rep["ok"])
        self.assertEqual(len(rep["consec_overlaps"]), 1)
        self.assertEqual(len(rep["window_overlaps"]), 1)

    def test_allocate_non_overlapping_slot_rotates_short_scene_windows(self):
        pool = [
            {"scene_id": "XM_plastic_prison_setup", "episode_code": "X_Men_2000",
             "src_start_s": 5639.8, "src_end_s": 5644.8},
            {"scene_id": "DOFP_xavier_erik", "episode_code": "DOFP_2014",
             "src_start_s": 3209.9, "src_end_s": 3254.9},
        ]
        lib = {
            "X_Men_2000": {"dur_ms": 6200000},
            "DOFP_2014": {"dur_ms": 8000000},
        }
        placed = []
        cursor = {}
        for i in range(3):
            res = broll.allocate_non_overlapping_slot(pool, 3.0, i * 3.0, placed, cursor, lib)
            self.assertIsNotNone(res)
            sc, s_in = res
            placed.append({
                "episode_code": sc["episode_code"], "scene_id": sc["scene_id"],
                "tl_rec_in_s": i * 3.0, "src_start_s": s_in, "src_end_s": s_in + 3.0,
            })
            cursor[sc["scene_id"]] = s_in + 6.6
        self.assertEqual(placed[0]["scene_id"], "XM_plastic_prison_setup")
        self.assertEqual(placed[1]["scene_id"], "DOFP_xavier_erik")
        self.assertEqual(placed[2]["scene_id"], "DOFP_xavier_erik")
        self.assertGreaterEqual(
            broll.interval_gap_sec(placed[1]["src_start_s"], placed[1]["src_end_s"],
                                   placed[2]["src_start_s"], placed[2]["src_end_s"], 1.0),
            2.2,
        )

    def test_chain_beat_to_micro_clips_respects_bounds_and_word_snapping(self):
        words = [{"rec_out": f} for f in range(60, 900, 45)]
        spans = broll.chain_beat_to_micro_clips(0, 900, words, min_clip_f=111, max_clip_f=204)
        self.assertEqual(spans[0][0], 0)
        self.assertEqual(spans[-1][1], 900)
        for i, (a, b) in enumerate(spans):
            self.assertGreaterEqual(b - a, 111)
            self.assertLessEqual(b - a, 204)
            if i > 0:
                self.assertEqual(spans[i - 1][1], a)

    def test_gate_broll_export_rejects_window_overlaps_and_excluded_paths(self):
        cues = [
            {"cue_idx": 1, "episode_code": "XM", "source_path": "E:/Movies/Doomsday - DO NOT USE/cam.mp4",
             "rec_in": 0, "rec_out": 240, "src_in": 100, "src_out": 196, "src_rate": "24/1", "record_fps": [60, 1]},
            {"cue_idx": 2, "episode_code": "AV", "source_path": "E:/Movies/Avengers.mp4",
             "rec_in": 240, "rec_out": 360, "src_in": 500, "src_out": 548, "src_rate": "24/1", "record_fps": [60, 1]},
            {"cue_idx": 3, "episode_code": "XM", "source_path": "E:/Movies/Doomsday - DO NOT USE/cam.mp4",
             "rec_in": 360, "rec_out": 480, "src_in": 120, "src_out": 216, "src_rate": "24/1", "record_fps": [60, 1]},
        ]
        rep = broll.check_broll_repetitions(
            cues, window_clips=5, min_consec_gap_s=2.2, max_clip_s=3.50,
            excluded_patterns=("doomsday", "do not use"), record_fps=60.0,
        )
        self.assertFalse(rep["ok"])
        self.assertEqual(len(rep["window_overlaps"]), 1)
        self.assertEqual(len(rep["duration_violations"]), 1)  # cue 1 is 4.0s > 3.50s
        self.assertEqual(len(rep["excluded_hits"]), 4)  # 2 cues x 2 patterns

    def test_propagate_atom_context_inherits_within_horizon_and_resets(self):
        atoms = [
            {"atom_idx": 0, "rec_in": 0, "text": "Scott Lang enters the kitchen"},
            {"atom_idx": 1, "rec_in": 600, "text": "He makes a cake"},        # +10s -> inherit Scott
            {"atom_idx": 2, "rec_in": 3600, "text": "She smiles"},            # +60s -> expired (>45s)
            {"atom_idx": 3, "rec_in": 3900, "text": "Thor lifts Stormbreaker"},
            {"atom_idx": 4, "rec_in": 4500, "text": "And he prays"},          # +10s from Thor -> inherit Thor
        ]
        def matcher(txt):
            low = txt.lower()
            if "scott" in low:
                return [{"scene_id": "AM_scott"}]
            if "thor" in low:
                return [{"scene_id": "DD_thor"}]
            return []
        ctx = broll.propagate_atom_context(atoms, matcher, horizon_s=45.0, record_fps=60.0)
        self.assertEqual(ctx[0][0]["scene_id"], "AM_scott")
        self.assertEqual(ctx[1][0]["scene_id"], "AM_scott")
        self.assertNotIn(2, ctx)
        self.assertEqual(ctx[3][0]["scene_id"], "DD_thor")
        self.assertEqual(ctx[4][0]["scene_id"], "DD_thor")

    def test_split_long_gaps_contextual_breaks_up_long_gaps(self):
        # 60s gap between beat 1 [0..300] and beat 2 [3900..4200] at 60fps
        atoms = [
            {"atom_idx": i, "rec_in": i * 180, "rec_out": (i + 1) * 180, "text": f"Scott line {i}", "is_outro": False}
            for i in range(25)
        ]
        beats = [
            {"rec_in": 0, "rec_out": 300, "dur_s": 5.0},
            {"rec_in": 3900, "rec_out": 4200, "dur_s": 5.0},
        ]
        atom_scenes = {i: [{"scene_id": "AM_scott", "characters_visible": ["scott"]}] for i in range(25)}
        res = broll.split_long_gaps_contextual(
            beats, atoms, atom_scenes, outro_rec_in=4500, max_gap_s=20.0, record_fps=60.0, start_after_frame=0
        )
        self.assertGreater(len(res), 2)
        for i in range(1, len(res)):
            gap_s = (res[i]["rec_in"] - res[i - 1]["rec_out"]) / 60.0
            self.assertLessEqual(gap_s, 22.0)

    def test_allocate_non_overlapping_slot_skips_missing_library_key(self):
        pool = [
            {"scene_id": "STALE_KEY", "episode_code": "Old_Renamed_Film_2025", "src_start_s": 10.0, "src_end_s": 50.0},
            {"scene_id": "VALID_KEY", "episode_code": "New_Film_2025", "src_start_s": 10.0, "src_end_s": 50.0},
        ]
        lib = {"New_Film_2025": {"dur_ms": 500000}}
        res = broll.allocate_non_overlapping_slot(pool, 3.0, 0.0, [], {}, lib)
        self.assertIsNotNone(res)
        self.assertEqual(res[0]["scene_id"], "VALID_KEY")

    def test_search_library_subtitles_and_allocate_non_overlapping_window(self):
        lib = {
            "S03E05": {
                "subtitles": [
                    {"start_ms": 866400, "end_ms": 868800, "text": "Vassago is incredible at drawing sigils"},
                    {"start_ms": 890000, "end_ms": 892100, "text": "And this one's named Franklin."},
                ]
            }
        }
        hits = broll.search_library_subtitles(lib, "S03E05", r"franklin", window_sec=(880.0, 900.0))
        self.assertEqual(len(hits), 1)
        self.assertAlmostEqual(hits[0]["start_s"], 890.0)

        used = {}
        t1 = broll.allocate_non_overlapping_window(used, "S03E05", 890.0, 3.0, 1600.0)
        t2 = broll.allocate_non_overlapping_window(used, "S03E05", 890.0, 3.0, 1600.0)
        self.assertEqual(t1, 890.0)
        self.assertIsNotNone(t2)
        self.assertGreaterEqual(broll.interval_gap_sec(t1, t1 + 3.0, t2, t2 + 3.0, 1.0), 2.6)


if __name__ == "__main__":
    unittest.main()
