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
            self.assertEqual(len(tl.tracks), 7)
            self.assertEqual(tl.tracks[0].name, "Video 1")
            self.assertEqual(len(tl.tracks[5]), 1)
            a5_meta = tl.tracks[5][0].metadata["Resolve_OTIO"]
            self.assertEqual(a5_meta["Channels"][0]["Source Track ID"], 4)
            self.assertEqual(a5_meta["Channels"][0]["Source Channel ID"], 0)

            edl_text = Path(outputs["edl"]).read_text(encoding="utf-8")
            self.assertIn("TITLE: demo", edl_text)
            self.assertIn("001  AX       B     C", edl_text)
            self.assertIn("01:00:00:00", edl_text)

            tree = ET.parse(outputs["xml"])
            root = tree.getroot()
            self.assertEqual(root.tag, "xmeml")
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


if __name__ == "__main__":
    unittest.main()
