import unittest
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from speech_edit_engine.timing import (
    frames_to_tc, tc_to_frames, frame_pair, parse_rate, map_cutlist_record_intervals,
)
from speech_edit_engine.schemas import write_json, read_json
from speech_edit_engine.export import export_all, export_broll_otio, export_broll_xml
from speech_edit_engine.broll import make_cue, build_broll_plan, gate_broll_export


def exercise(folder, clock, real=False):
    rates = ["24", "60", "120", "24000/1001", "60000/1001"]
    events = []
    for idx, rate in enumerate(rates):
        media = folder / (rate.split("/")[0] + ".mov")
        if not real:
            media.touch()
        n = round(Fraction(rate))
        events.append(dict(event_id=str(idx), source_id=str(idx), source_path=str(media),
                           src_rate=rate, src_in=n, src_out=n*3, total_src_frames=n*5,
                           playback_speed="1", a5_stream_ordinal=0, a5_channel=0,
                           a5_embedded_channel=1, text="Hello.", word_ids=[str(idx)],
                           words=[dict(word_id=str(idx), raw_text="Hello.", start_sec="1.1", end_sec="1.5")]))
    mapped = map_cutlist_record_intervals(events, clock)
    doc = dict(timing_version=2, record_fps=frame_pair(clock), events=mapped,
               sources=[dict(source_id=str(i), total_embedded_audio_channels=1) for i in range(5)],
               extractions=[], rejected_takes=[])
    project = folder / str(clock).replace("/", "_")
    path = project / "cutlist.json"
    write_json(path, doc)
    outputs = export_all(path, project, "mixed")
    assert read_json(outputs["edited_words"])["record_fps"] == frame_pair(clock)
    assert outputs["edl"] is None
    cue = make_cue(cue_idx=1, episode_code="A", source_path=events[0]["source_path"],
                   rec_in=0, rec_out=round(2*clock), src_in=24, src_rate=24, record_fps=clock)
    plan = build_broll_plan(doc, [], [cue], "mixed")
    otio = project / "combined.otio"
    xml = project / "combined.xml"
    export_broll_otio(plan, doc, otio, "mixed")
    export_broll_xml(plan, doc, xml, "mixed")
    result = gate_broll_export(plan, doc, otio, xml)
    assert result["ok"], result


class RateTests(unittest.TestCase):
    def test_drop(self):
        for rate in ["29.97", "59.94"]:
            for i in [0, 1799, 1800, 3599, 3600, 17982, 35964, 215784]:
                self.assertEqual(tc_to_frames(frames_to_tc(i, rate, True), rate), i)
        self.assertEqual(frames_to_tc(3600, "59.94", True), "00:01:00;04")
        self.assertEqual(parse_rate("119.88"), Fraction(120000,1001))
        self.assertEqual(parse_rate("2997/50"), Fraction(2997,50))

    def test_short(self):
        with self.assertRaisesRegex(ValueError, "collapses"):
            map_cutlist_record_intervals([dict(src_in=0,src_out=1,src_rate=120)],24)

    def test_exports(self):
        for clock in [24,60,120,Fraction(24000,1001),Fraction(60000,1001)]:
            with self.subTest(clock=clock), TemporaryDirectory() as folder:
                exercise(Path(folder), clock)

    def test_arbitrary_source(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            exercise(folder, 60)
            path = folder / "60" / "cutlist.json"
            doc = read_json(path)
            doc["events"][0]["src_rate"] = "19001/317"
            doc["events"] = map_cutlist_record_intervals(doc["events"], 60)
            write_json(path, doc)
            outputs = export_all(path, folder / "60", "odd")
            self.assertEqual(outputs["xml_status"], "unsupported")
            self.assertTrue(Path(outputs["otio"]).exists())

    def test_pairs(self):
        rates = list(map(Fraction, ("24000/1001","24","25","30000/1001","30","48000/1001",
                                    "48","50","60000/1001","60","100","120000/1001","120")))
        for s in rates:
            events = [dict(src_in=0, src_out=17+i%137, src_rate=str(s)) for i in range(1000)]
            for r in rates:
                total = 0
                for e in map_cutlist_record_intervals(events, r):
                    total += e["src_out"]
                    self.assertEqual(e["rec_out"], int(total*r/s + Fraction(1,2)))



    def test_reconform_and_guards(self):
        from speech_edit_engine.clocks import reconform, validate_edit
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            exercise(folder, 24)
            source = folder / "24" / "cutlist.json"
            dest = folder / "new.json"
            before = source.read_bytes()
            self.assertEqual(reconform(source, 60, dest)["frames"], 600)
            self.assertEqual(source.read_bytes(), before)
            with self.assertRaises(FileExistsError):
                reconform(source, 120, dest)
            updated = read_json(dest)
            validate_edit(updated)
            updated["record_fps"] = [120, 1]
            with self.assertRaises(ValueError):
                validate_edit(updated)

    def test_high_rate_movie(self):
        from speech_edit_engine.broll import mine_broll_cues
        words = [dict(word_id="w", raw_text="Movie", rec_in=60, rec_out=90)]
        batch = [dict(anchor="Movie", episode_code="A", src_in_sec=1)]
        lib = {"A": dict(src_fps="120/1", path="source.mov", total_frames=600)}
        cues, _ = mine_broll_cues(batch, words, lib, record_fps=60)
        c = cues[0]
        self.assertEqual((c["src_in"], c["src_out"], c["rec_out"]), (120,340,170))
        self.assertFalse(mine_broll_cues(batch, words, lib, ceilings_sec={"A":2}, record_fps=60)[0])

    def test_decoded_timestamps(self):
        import shutil
        import subprocess
        from speech_edit_engine.clocks import check_render, scan_video
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("FFmpeg tools unavailable")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.mkv"
            cmd = ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                   "testsrc2=size=96x64:rate=60000/1001:duration=1"]
            subprocess.run(cmd + ["-c:v", "ffv1", str(path)], check=True)
            # Matroska muxers may approximate the rate label at millisecond precision.
            self.assertEqual(scan_video(path, "59.94", "1/1000")["total_src_frames"], 60)
            exact = path.with_suffix(".mov")
            subprocess.run(cmd + ["-c:v", "mpeg4", str(exact)], check=True)
            check_render(exact, "59.94", 60)
            with self.assertRaises(ValueError):
                check_render(exact, 60, 60)
            subprocess.run(cmd + ["-vf", "select=not(eq(n\\,12))", "-fps_mode", "vfr",
                                  "-c:v", "ffv1", str(path)], check=True)
            with self.assertRaisesRegex(ValueError, "discontinuous"):
                scan_video(path, "60000/1001", "1/1000")


    def test_primary_rate_defaults_and_overrides(self):
        from speech_edit_engine.takes import apply_decisions
        from speech_edit_engine.clocks import delivery_plan
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = [dict(source_id=s, video=dict(src_rate_num=n, src_rate_den=d))
                       for s,n,d in [("unused",24,1),("short",120,1),("main",60000,1001)]]
            takes = [dict(source_id=s, take_id=str(i), src_in_frame=0, src_out_frame=n,
                          word_ids=[], text="Hello") for i,(s,n) in
                     enumerate([("short",120),("main",45),("main",45)])]
            write_json(root/"takes", dict(takes=takes))
            write_json(root/"evidence", dict(sources=sources))
            def create(**kwargs):
                return apply_decisions(root/"takes", None, root/"evidence", root/"cut", **kwargs)
            doc = create()
            self.assertEqual(doc["primary_source_id"], "main")
            self.assertEqual(doc["record_fps"], [60000,1001])
            self.assertEqual(doc["output_fps"], [60000,1001])
            self.assertEqual(create(record_fps=24)["output_fps"], [60000,1001])
            self.assertEqual(create(output_fps=24)["record_fps"], [60000,1001])
            self.assertEqual(create(primary_source_id="short")["output_fps"], [120,1])
            with self.assertRaises(ValueError):
                create(primary_source_id="unused")
            plan = delivery_plan(create(record_fps=60, output_fps=24))
            self.assertEqual((plan["record_frames"], plan["output_frames"]), (150,60))
