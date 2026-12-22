"""End-to-end Mode A export & structural audit validation test (§4, §5)."""

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import opentimelineio as otio

from speech_edit_engine.audit import run_audit
from speech_edit_engine.export import export_all
from speech_edit_engine.schemas import read_json, write_json
from speech_edit_engine.timing import map_cutlist_record_intervals


class TestExportAndPipeline(unittest.TestCase):
    def test_mode_a_export_otio_edl_xml_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            proj_dir = tmp_path / "proj"
            proj_dir.mkdir()
            media_path = tmp_path / "sample.mkv"
            media_path.write_bytes(b"0" * 1024)

            events = map_cutlist_record_intervals(
                [
                    {
                        "event_id": "EV_0001",
                        "source_id": "SRC_001",
                        "source_path": str(media_path),
                        "src_in": 24,
                        "src_out": 240,
                        "total_src_frames": 1000,
                        "src_rate": "24000/1001",
                        "playback_speed": "1",
                        "a5_stream_ordinal": 4,
                        "a5_channel": 0,
                        "a5_embedded_channel": 9,
                        "text": "Hello world.",
                        "word_ids": ["W_000001", "W_000002"],
                        "words": [
                            {"word_id": "W_000001", "raw_text": "Hello", "start_sec": "1.050", "end_sec": "1.400"},
                            {"word_id": "W_000002", "raw_text": "world.", "start_sec": "1.420", "end_sec": "1.900"},
                        ],
                    }
                ]
            )

            cutlist_path = proj_dir / "03_Transcripts" / "demo_cutlist.json"
            write_json(
                cutlist_path,
                {
                    "schema_version": "1.0.0",
                    "record_fps": [24, 1],
                    "sources": [
                        {
                            "source_id": "SRC_001",
                            "content_sha256_head_tail": "deadbeef",
                            "total_embedded_audio_channels": 12,
                            "video": {"total_src_frames": 1000, "ntsc_flag": True},
                        }
                    ],
                    "extractions": [],
                    "events": events,
                    "rejected_takes": [],
                },
            )

            outputs = export_all(cutlist_path, proj_dir, stem="demo")

            tl = otio.adapters.read_from_file(outputs["otio"])
            self.assertEqual(tl.metadata["Resolve_OTIO"]["Resolve OTIO Meta Version"], "1.0")
            self.assertEqual(len(tl.tracks), 11)
            self.assertEqual(len(tl.tracks[4]), 1)
            self.assertEqual(tl.tracks[4][0].source_range, tl.tracks[9][0].source_range)
            self.assertTrue((Path(outputs["speech_review"]) / "removed_speech_audit.csv").exists())
            self.assertEqual(tl.tracks[4].name, "Video 5")
            self.assertEqual(len(tl.tracks[9]), 1)
            a5_meta = tl.tracks[9][0].metadata["Resolve_OTIO"]
            self.assertEqual(a5_meta["Channels"][0]["Source Track ID"], 4)
            self.assertEqual(a5_meta["Channels"][0]["Source Channel ID"], 0)

            edl_text = Path(outputs["edl"]).read_text(encoding="utf-8")
            self.assertIn("TITLE: demo", edl_text)
            self.assertIn("001  AX       B     C", edl_text)
            self.assertIn("01:00:00:00", edl_text)

            # Frame-exact record-side check: rec positions must be the canonical
            # round_half_up(24 * cumulative elapsed seconds), not source-frame sums.
            from fractions import Fraction
            from speech_edit_engine.timing import round_half_up
            cum = Fraction(0, 1)
            exp_positions = []
            for ev in events:
                cum += Fraction(ev["src_out"] - ev["src_in"], 1) / Fraction(int(ev["src_rate"].split("/")[0]), int(ev["src_rate"].split("/")[1]))
                exp_positions.append(round_half_up(24 * cum))
            # canonical positions must equal what map_cutlist_record_intervals produced
            self.assertEqual([e["rec_out"] for e in events], exp_positions)
            import re as _re
            edl_events = [l for l in edl_text.splitlines() if _re.match(r"^\d{3}", l)]
            self.assertEqual(len(edl_events), 1)
            cols = edl_events[0].split()[4:8]
            def tc2f(tc):
                h, m, sec, f = map(int, tc.split(":"))
                return h * 86400 + m * 1440 + sec * 24 + f
            self.assertEqual(tc2f(cols[2]) - 86400, events[0]["rec_in"])
            self.assertEqual(tc2f(cols[3]) - 86400, events[0]["rec_out"])
            self.assertEqual(tc2f(cols[3]) - tc2f(cols[2]), events[0]["rec_dur_frames"])

            tree = ET.parse(outputs["xml"])
            root = tree.getroot()
            self.assertEqual(root.tag, "xmeml")
            seq_el = root.find("sequence")
            self.assertEqual(int(seq_el.findtext("duration")), exp_positions[-1])
            v_cis = [c for c in seq_el.findall(".//clipitem") if (c.get("id") or "").startswith("clipitem-v-")]
            a_cis = [c for c in seq_el.findall(".//clipitem") if (c.get("id") or "").startswith("clipitem-a5-")]
            self.assertEqual(len(v_cis), 1)
            self.assertEqual(len(a_cis), 1)
            self.assertEqual(int(v_cis[0].findtext("start")), 0)
            self.assertEqual(int(v_cis[0].findtext("end")), exp_positions[0])
            self.assertEqual(int(a_cis[0].findtext("start")), 0)
            self.assertEqual(int(a_cis[0].findtext("end")), exp_positions[0])
            for tr in root.findall(".//track"):
                children = list(tr)
                self.assertEqual(children[-2].tag, "enabled")
                self.assertEqual(children[-1].tag, "locked")
            a5_track_idx = root.find(".//audio/track[5]/clipitem/sourcetrack/trackindex")
            self.assertIsNotNone(a5_track_idx)
            self.assertEqual(a5_track_idx.text, "9")

            ew = read_json(outputs["edited_words"])
            self.assertEqual(ew["revision_fingerprint"], outputs["revision_fingerprint"])
            self.assertEqual(ew["word_count"], 2)
            self.assertTrue(Path(outputs["edited_srt"]).exists())

            audit_res = run_audit(
                cutlist_path,
                out_findings_path=proj_dir / "03_Transcripts" / "edit_findings.json",
                run_parakeet=False,
            )
            self.assertEqual(audit_res["hard_failure_count"], 0)


class TestReviseAndVerify(unittest.TestCase):
    """rewrite-cutlist canonicalizes record positions; verify-export reads deliverables back;
    exporters reject cutlists whose rec fields disagree with the canonical clock."""

    def _make_cutlist(self, tmp_path: Path, n_events: int = 3) -> Path:
        proj_dir = tmp_path / "proj"
        proj_dir.mkdir(exist_ok=True)
        media = tmp_path / "sample.mkv"
        media.write_bytes(b"0" * 1024)
        events = []
        for i in range(n_events):
            events.append({
                "event_id": f"EV_{i+1:04d}",
                "source_id": "SRC_001",
                "source_path": str(media),
                "src_in": 24 + i * 100,
                "src_out": 124 + i * 100,
                "total_src_frames": 5000,
                "src_rate": "24000/1001",
                "playback_speed": "1",
                "a5_stream_ordinal": 4,
                "a5_channel": 0,
                "a5_embedded_channel": 9,
                "text": f"Line {i+1}.",
                "words": [],
            })
        events = map_cutlist_record_intervals(events)
        path = proj_dir / "03_Transcripts" / "demo_cutlist.json"
        write_json(path, {
            "schema_version": "1.0.0",
            "record_fps": [24, 1],
            "sources": [{"source_id": "SRC_001", "content_sha256_head_tail": "deadbeef",
                         "total_embedded_audio_channels": 12,
                         "video": {"total_src_frames": 5000, "ntsc_flag": True}}],
            "extractions": [],
            "events": events,
            "rejected_takes": [],
        })
        return path

    def test_rewrite_cutlist_recomputes_and_verify_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cutlist_path = self._make_cutlist(tmp_path)
            from speech_edit_engine.revise import rewrite_cutlist
            res = rewrite_cutlist(cutlist_path, {
                "remove_events": ["EV_0002"],
                "removal_reason": "false start, re-recorded",
                "set_ranges": {"EV_0001": {"src_out": 120}},
            }, tmp_path / "out.json")
            self.assertEqual(res["event_count"], 2)
            self.assertEqual(res["removed_count"], 1)
            out = read_json(tmp_path / "out.json")
            # record positions must be canonical cumulative
            self.assertEqual(out["events"][0]["rec_in"], 0)
            self.assertEqual(out["events"][0]["src_out"], 120)  # retime applied
            self.assertGreater(out["events"][1]["rec_in"], 0)
            # rejected take recorded
            self.assertEqual(len(out["rejected_takes"]), 1)

            # export then verify-export gate
            outputs = export_all(tmp_path / "out.json", tmp_path / "proj", stem="demo")
            from speech_edit_engine.verify import verify_export
            gate = verify_export(tmp_path / "out.json", tmp_path / "proj", stem="demo", check_media=False)
            self.assertTrue(gate["ok"], gate["failures"])

    def test_exporters_reject_corrupted_rec_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cutlist_path = self._make_cutlist(tmp_path)
            # simulate the exact bug: rec_in/rec_out overwritten with source values
            cl = read_json(cutlist_path)
            for ev in cl["events"]:
                ev["rec_in"] = ev["src_in"]
                ev["rec_out"] = ev["src_out"]
            bad_path = tmp_path / "bad.json"
            write_json(bad_path, cl)
            from speech_edit_engine.export import export_edl
            with self.assertRaises(ValueError):
                export_edl(cl, tmp_path / "bad.edl", "demo")
            from speech_edit_engine.export import export_xml
            with self.assertRaises(ValueError):
                export_xml(cl, tmp_path / "bad.xml", "demo")


if __name__ == "__main__":
    unittest.main()
