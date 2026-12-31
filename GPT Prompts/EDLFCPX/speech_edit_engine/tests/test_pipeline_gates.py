"""Regression tests for script ranking/resync alignment, wide repeats, caption diff, ripple cues, and project gates."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from speech_edit_engine.align import align_words_to_script, parse_script_lines, rank_script_candidates
from speech_edit_engine.captions import check_rendered_captions
from speech_edit_engine.gate import gate_project
from speech_edit_engine.ripple import bind_cues_to_words, inspect_gfx_gaps, ripple_cues
from speech_edit_engine.schemas import compute_revision_fingerprint, write_json
from speech_edit_engine.takes import scan_wide_repeated_ngrams


class TestPipelineGates(unittest.TestCase):
    def test_resync_alignment_handles_unrecorded_46_line_intro(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            script_lines_raw = [f"Intro unrecorded line number {i} about marvel heroes" for i in range(1, 47)]
            spoken_lines_raw = [f"Actual recorded commentary line {i} about hero balance" for i in range(47, 121)]
            sp = tdir / "script.txt"
            sp.write_text("\n".join(script_lines_raw + spoken_lines_raw), encoding="utf-8")

            parsed = parse_script_lines(sp)
            words = []
            for idx, ln in enumerate(spoken_lines_raw):
                for tok in ln.split():
                    words.append({"word_id": f"W_{len(words)+1:05d}", "raw_text": tok})

            res = align_words_to_script(words, parsed, min_line_score=55.0)
            spoken_matched = sum(1 for a in res["alignments"][46:] if a["matched"])
            self.assertGreaterEqual(spoken_matched, 68)  # >90% of spoken lines 47..120 matched

    def test_rank_script_candidates_picks_recording_manuscript(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            right = tdir / "Win_Rate_Forecast_Teleprompter.txt"
            wrong = tdir / "Revised_Teleprompter.txt"
            right.write_text("Winston has a weaker bubble that takes longer to come back.", encoding="utf-8")
            wrong.write_text("Blizzard removed the knockback from Reinhardt hammer.", encoding="utf-8")
            words = [{"raw_text": w} for w in "Winston has a weaker bubble that takes longer to come back".split()]
            ranked = rank_script_candidates(words, [wrong, right])
            self.assertEqual(ranked[0]["name"], right.name)
            self.assertGreater(ranked[0]["spoken_bigram_recall"], 0.9)

    def test_scan_wide_repeated_ngrams_catches_45s_paragraph_repeat(self) -> None:
        p1 = "we have got an unusually nice comparison between genji and shion".split()
        filler = [f"filler{i}" for i in range(40)]
        words = []
        t = 140.0
        for tok in p1 + filler + p1:
            words.append({"raw_text": tok, "rec_start_sec": t})
            t += 0.5
        hits = scan_wide_repeated_ngrams(words, n=6, min_sep_sec=2.0)
        self.assertEqual(len(hits), 1)
        self.assertIn("we have got an unusually nice", hits[0]["phrase"])

    def test_check_rendered_captions_catches_dropped_closing_clause(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            srt = tdir / "rendered.srt"
            srt.write_text(
                "1\n00:00:00,500 --> 00:00:02,000\nWhat heroes can accomplish against each\n\n"
                "2\n00:00:06,500 --> 00:00:08,500\nThanks for watching see you next season.\n",
                encoding="utf-8",
            )
            ew = tdir / "edited_words.json"
            spoken = [
                ("What", 0.5, 0.7), ("heroes", 0.7, 1.0), ("can", 1.0, 1.2), ("accomplish", 1.2, 1.5),
                ("against", 1.5, 1.8), ("each", 1.8, 2.0),
                ("other", 2.1, 2.4), ("than", 2.5, 2.7), ("on", 2.7, 2.9), ("how", 2.9, 3.2),
                ("many", 3.2, 3.5), ("green", 3.5, 3.9), ("numbers", 3.9, 4.4), ("they", 4.4, 4.7),
                ("got", 4.7, 5.0), ("in", 5.0, 5.2), ("the", 5.2, 5.4), ("update", 5.4, 5.9),
                ("Thanks", 6.5, 6.9), ("for", 6.9, 7.1), ("watching", 7.1, 7.6),
            ]
            write_json(ew, {
                "record_fps": [60, 1],
                "words": [{"raw_text": txt, "rec_start_sec": s, "rec_end_sec": e} for txt, s, e in spoken],
            })
            res = check_rendered_captions(srt, ew, gap_check_sec=2.5)
            self.assertFalse(res["ok"])
            self.assertEqual(len(res["dropped_spans"]), 1)
            self.assertIn("green numbers", res["dropped_spans"][0]["missing_text"])

    def test_bind_ripple_and_inspect_gfx_gaps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            ew1 = tdir / "ew1.json"
            ew2 = tdir / "ew2.json"
            man = tdir / "cues.json"
            write_json(ew1, {
                "revision_fingerprint": "fp1",
                "record_fps": [60, 1],
                "words": [
                    {"word_id": "W_1", "raw_text": "Winston", "rec_in": 60, "rec_out": 90},
                    {"word_id": "W_2", "raw_text": "Duplicate", "rec_in": 3000, "rec_out": 3060},
                    {"word_id": "W_3", "raw_text": "Genji", "rec_in": 6000, "rec_out": 6060},
                ],
            })
            write_json(man, {
                "fps": 60,
                "cues": [
                    {"id": "MG_01", "rec_in": 70, "rec_out": 250, "duration_frames": 180, "startSec": 1.17, "endSec": 4.17},
                    {"id": "MG_DUP", "rec_in": 3010, "rec_out": 3190, "duration_frames": 180, "startSec": 50.17, "endSec": 53.17},
                    {"id": "MG_02", "rec_in": 6012, "rec_out": 6252, "duration_frames": 240, "startSec": 100.2, "endSec": 104.2},
                ],
            })
            bind_cues_to_words(man, ew1)
            gaps = inspect_gfx_gaps(man, ew1, min_stretch_sec=3.0)
            self.assertGreaterEqual(gaps["stretch_count"], 2)

            write_json(ew2, {
                "revision_fingerprint": "fp2",
                "record_fps": [60, 1],
                "words": [
                    {"word_id": "W_1", "raw_text": "Winston", "rec_in": 60, "rec_out": 90},
                    {"word_id": "W_3", "raw_text": "Genji", "rec_in": 3271, "rec_out": 3331},
                ],
            })
            rip = ripple_cues(man, ew2)
            self.assertEqual(rip["shifted_count"], 1)
            self.assertEqual(len(rip["orphaned_cues"]), 1)
            self.assertEqual(rip["orphaned_cues"][0]["id"], "MG_DUP")

    def test_gate_project_enforces_llm_signoff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp)
            tr = pdir / "03_Transcripts"
            tr.mkdir(parents=True)
            cutlist = {
                "schema_version": "1.0.0",
                "primary_source_id": "SRC_1",
                "primary_fps": [60, 1],
                "record_fps": [60, 1],
                "output_fps": [60, 1],
                "timing_version": 2,
                "events": [{
                    "event_id": "EV_1",
                    "source_id": "SRC_1",
                    "src_in": 0,
                    "src_out": 120,
                    "rec_in": 0,
                    "rec_out": 120,
                    "total_src_frames": 240,
                    "src_rate": "60/1",
                    "playback_speed": "1",
                    "a5_stream_ordinal": 0,
                    "a5_channel": 0,
                }],
            }
            fp = compute_revision_fingerprint(cutlist)
            cutlist["revision_fingerprint"] = fp
            write_json(tr / "demo_cutlist.json", cutlist)
            write_json(tr / "edited_words.json", {
                "revision_fingerprint": fp,
                "record_fps": [60, 1],
                "words": [{"word_id": "W_1", "raw_text": "Hello", "rec_in": 0, "rec_out": 30}],
            })

            fail_res = gate_project(pdir, stage="v5")
            self.assertFalse(fail_res["ok"])
            self.assertTrue(any("llm_full_readthrough" in f for f in fail_res["failures"]))

            write_json(tr / "edit_findings.json", {
                "findings": [],
                "llm_full_readthrough": {"revision_fingerprint": fp, "status": "approved"},
            })
            ok_res = gate_project(pdir, stage="v5")
            self.assertTrue(ok_res["ok"], ok_res)

    def test_exclude_word_ids_caption_drop_and_script_diff_gate(self) -> None:
        from speech_edit_engine.takes import apply_decisions, diff_words_against_script

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            sp = tdir / "script.txt"
            sp.write_text("Her understanding of the problem is clear. In the first book Harry suspects Snape.", encoding="utf-8")

            ev_p = tdir / "speech_evidence.json"
            cand_p = tdir / "take_candidates.json"
            dec_p = tdir / "decisions.json"
            out_cl = tdir / "out_cutlist.json"

            words = [
                {"word_id": "W_1", "source_id": "SRC_1", "raw_text": "Her", "normalized_text": "her", "src_in_frame": 10, "src_out_frame": 25},
                {"word_id": "W_2", "source_id": "SRC_1", "raw_text": "d", "normalized_text": "d", "src_in_frame": 24, "src_out_frame": 30},
                {"word_id": "W_3", "source_id": "SRC_1", "raw_text": "understanding", "normalized_text": "understanding", "src_in_frame": 42, "src_out_frame": 80},
                {"word_id": "W_4", "source_id": "SRC_1", "raw_text": "the", "normalized_text": "the", "src_in_frame": 85, "src_out_frame": 86},
                {"word_id": "W_5", "source_id": "SRC_1", "raw_text": "important", "normalized_text": "important", "src_in_frame": 86, "src_out_frame": 110},
            ]
            write_json(ev_p, {
                "sources": [{"source_id": "SRC_1", "path": "x.mkv", "video": {"src_rate_num": 60, "src_rate_den": 1, "total_src_frames": 200}}],
                "extractions": [],
                "words": words,
            })
            write_json(cand_p, {
                "takes": [
                    {"take_id": "T_1", "source_id": "SRC_1", "word_ids": ["W_1", "W_2", "W_3"], "src_in_frame": 10, "src_out_frame": 80, "text": "Her d understanding"},
                    {"take_id": "T_2", "source_id": "SRC_1", "word_ids": ["W_4", "W_5"], "src_in_frame": 85, "src_out_frame": 110, "text": "the important"},
                ]
            })
            write_json(dec_p, {
                "decisions": [
                    {"take_id": "T_1", "keep_take_ids": ["T_1"], "exclude_word_ids": ["W_2"], "reason": "stumble phoneme"},
                    {"take_id": "T_2", "keep_take_ids": ["T_2"], "caption_drop_word_ids": ["W_4"], "reason": "1-frame hallucination"},
                ]
            })
            cl = apply_decisions(cand_p, dec_p, ev_p, out_cl)
            self.assertEqual(len(cl["events"]), 3)
            self.assertEqual(cl["events"][2]["text"], "important")
            self.assertEqual(len(cl["rejected_takes"]), 1)
            self.assertEqual(cl["rejected_takes"][0]["src_in"], 24)

            diff_res = diff_words_against_script(
                [
                    {"word_id": "W_1", "raw_text": "Her", "rec_in": 10},
                    {"word_id": "W_3", "raw_text": "understanding", "rec_in": 42},
                    {"word_id": "W_X", "raw_text": "What", "rec_in": 50},
                    {"word_id": "W_Y", "raw_text": "do", "rec_in": 60},
                    {"word_id": "W_Z", "raw_text": "you", "rec_in": 70},
                    {"word_id": "W_W", "raw_text": "got", "rec_in": 80},
                ],
                sp,
            )
            self.assertTrue(any("What do you got" in x["spoken_text"] for x in diff_res["unscripted_insertions"]))
            self.assertTrue(any("Harry suspects" in x["script_text"] for x in diff_res["dropped_script_spans"]))


if __name__ == "__main__":
    unittest.main()
