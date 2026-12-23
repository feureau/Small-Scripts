import json
import tempfile
import unittest
from pathlib import Path

import opentimelineio as otio

from speech_edit_engine.audit import run_audit
from speech_edit_engine.export import export_otio
from speech_edit_engine.resolve_otio import compare_presenter, validate, write_resolve
from speech_edit_engine.speech_review import review, write_review
from speech_edit_engine.takes import apply_decisions


class Delivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.media = self.root / "GLITCH  - Zooble's & Blitzø： [episode] 🎪.mp4"
        self.media.touch()
        self.ev = dict(source_id="s", source_path=str(self.media), event_id="x",
                       src_rate="30/1", src_in=0, src_out=30, total_src_frames=60,
                       rec_in=0, rec_out=24)

    def test_windows_media_roundtrip_and_legacy(self):
        path = self.root / "export.otio"
        export_otio(dict(events=[self.ev], presenter_video_track=1), path, "test")
        t = otio.adapters.read_from_file(str(path))
        self.assertEqual(len(t.tracks), 7)
        self.assertEqual(t.tracks[0][0].name, self.media.name)
        self.assertEqual(validate(t, [str(self.media)])["links"], 1)
        with self.assertRaises(ValueError):
            validate(t, [])
        for c in t.find_clips():
            c.media_reference.target_url = self.media.as_uri()
        with self.assertRaises(ValueError):
            validate(t)
        self.assertEqual(write_resolve(t, self.root / "fixed.otio")["sources"], [str(self.media)])
        self.media.unlink()
        with self.assertRaises(ValueError):
            write_resolve(t, path)
        self.assertTrue(path.exists())

    def test_revision(self):
        e = self.ev
        s = dict(events=[e], fps="24/1", origin=0)
        self.assertEqual(compare_presenter(s, s), "matched")
        tail = dict(s, events=[dict(e, src_out=35, rec_out=28)])
        self.assertEqual(compare_presenter(s, tail), "extended_tail")
        shifted = dict(s, events=[dict(e, src_in=1, src_out=31)])
        self.assertEqual(compare_presenter(s, shifted), "reconform")
        self.assertEqual(compare_presenter(s, dict(s, origin=10)), "reconform")

    def test_protect_and_audit(self):
        def save(name, data):
            path = self.root / name
            path.write_text(json.dumps(data))
            return path
        take = dict(source_id="s", take_id="a", src_in_frame=0, src_out_frame=30,
                    word_ids=["w"], text="Thanks for watching and please subscribe!")
        word = dict(source_id="s", word_id="w", src_in_frame=23, src_out_frame=30, raw_text="subscribe")
        evidence = dict(words=[word], sources=[dict(source_id="s", path=str(self.media),
                        video=dict(src_rate_num=30, src_rate_den=1, total_src_frames=60))])
        dec = dict(reject_take_ids=["a"], reason="script mismatch")
        cut = apply_decisions(save("takes", dict(takes=[take])), save("dec", [dec]),
                              save("evidence", evidence), self.root / "cut")
        self.assertEqual(len(cut["events"]), 1)
        self.assertTrue(review(cut)[2])
        cut["speech_review_pending"] = []
        self.assertFalse(review(cut)[2])
        cut["events"][0]["src_out"] = 27
        self.assertEqual(review(cut)[2][0]["text"], "subscribe")
        self.assertTrue(any(x["type"] == "unresolved_speech" for x in
                            run_audit(save("cut", cut), run_parakeet=False)["hard_failures"]))
        write_review(cut, self.root)
        self.assertIn("subscribe", (self.root / "removed_speech_audit.csv").read_text(encoding="utf-8"))
        self.assertIn("Thanks", (self.root / "preserved_adlibs.json").read_text())
        self.assertIn("trimmed", (self.root / "ambiguous_takes.md").read_text())

    def test_explicit_adlib_removal(self):
        item = dict(self.ev, kind="adlib", text="Unique joke", reason="replaced")
        self.assertTrue(review(dict(rejected_takes=[item]))[2])
        item["review_evidence"] = "User requested removal of this line"
        self.assertFalse(review(dict(rejected_takes=[item]))[2])

    def test_outro_boundary_survives_padding(self):
        from speech_edit_engine.seams import refine_seams
        path = self.root / "plan.json"
        path.write_text(json.dumps(dict(events=[
            dict(self.ev, text="Final line."),
            dict(self.ev, text="Thanks for watching!", event_id="y", src_in=31, src_out=56)
        ])))
        a, b = refine_seams(path)["events"]
        self.assertEqual(a["src_out"], b["src_in"])
        self.assertIn(a["src_out"], (30, 31))
