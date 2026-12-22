"""Exercise real stream-copy output on small temporary media."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import vid_remux as mux


def stream_hashes(path):
    return subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path),
                                    "-map", "0:v", "-map", "0:a", "-c", "copy",
                                    "-f", "streamhash", "-"])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class StreamCopyTests(unittest.TestCase):
    def test_direct_rejects_mp4(self):
        with self.assertRaisesRegex(ValueError, "existing MKV"):
            mux.validate(dict(video_path="test.mp4", options=dict(remux_direct=True, remux_lut=True)))

    def test_direct_edit(self):
        try:
            mux.editor_path()
        except ValueError as exc:
            self.skipTest(str(exc))
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "direct.mkv"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=24:d=2",
                            "-f", "lavfi", "-i", "sine=d=2", "-c:v", "libx264", "-x264-params",
                            "transfer=smpte2084:colorprim=bt2020:colormatrix=bt2020nc",
                            "-c:a", "aac", str(source)], check=True)
            original = stream_hashes(source)
            inode = source.stat().st_ino
            lut = Path(tmp) / "test.cube"
            lut.write_text("LUT_1D_SIZE 2\n0 0 0\n1 1 1\n")
            opts = dict(remux_direct=True, remux_lut=True, remux_skip=True, hdr_lut_file=str(lut))
            job = dict(video_path=str(source), options=opts)

            def run():
                return mux.inject(job, "ffprobe", lambda *_: [
                    dict(start_time=i, end_time=i+1, title=f"Part & #{i}") for i in range(2)])

            self.assertEqual(run(), str(source.resolve()))
            stamp = source.stat().st_mtime_ns
            run()
            self.assertEqual(stamp, source.stat().st_mtime_ns)
            lut.write_text("LUT_1D_SIZE 2\n1 1 1\n0 0 0\n")
            opts.update(remux_hdr=True, hdr_max_cll="1000,400",
                        hdr_master_display="G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,1)")
            job["chapter_edl_path"] = "test.edl"
            run()
            info = mux._probe(source, "ffprobe")
            self.assertEqual(source.stat().st_ino, inode)
            self.assertEqual(stream_hashes(source), original)
            self.assertEqual(sum(mux._cube(s) for s in info["streams"]), 1)
            self.assertEqual(info["chapters"][1]["tags"]["title"], "Part & #1")
            self.assertIn('"max_content": 1000', mux.json.dumps(info["streams"][0]["side_data_list"]))

    def test_lut_chapters_and_tracks(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = folder / "test.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=160x90:r=24:d=2",
                            "-f", "lavfi", "-i", "sine=d=2", "-map", "0:v", "-map", "1:a", "-map", "1:a",
                            "-c:v", "libx264", "-x264-params", "transfer=smpte2084:colorprim=bt2020:colormatrix=bt2020nc",
                            "-c:a", "aac", str(source)], check=True)
            original = stream_hashes(source)
            lut = folder / "test.cube"
            lut.write_text("LUT_1D_SIZE 2\n0 0 0\n1 1 1\n")
            sub = folder / "test-en.srt"
            sub.write_text("1\n00:00:00,100 --> 00:00:01,000\nHello\n")
            options = dict(remux_lut=True, hdr_lut_file=str(lut), remux_subtitle=True)
            job = dict(video_path=str(source), options=options, subtitle_path=str(sub), chapter_edl_path="test.edl")

            def run():
                return mux.remux(job, folder, "ffmpeg", "ffprobe", lambda *_: [
                    dict(start_time=i, end_time=i+1, title=f"Part #{i}") for i in range(2)])

            out = run()
            self.assertEqual(original, stream_hashes(out))
            self.assertEqual(original, stream_hashes(source))
            job.update(video_path=out, subtitle_path=None, chapter_edl_path=None)
            options.update(remux_skip=True)
            self.assertEqual(out, run())
            options.update(remux_in_place=True)
            lut.write_text("LUT_1D_SIZE 2\n1 1 1\n0 0 0\n")
            self.assertEqual(out, run())
            self.assertEqual(original, stream_hashes(out))
            info = mux._probe(out, "ffprobe")
            self.assertEqual(len(info["chapters"]), 2)
            self.assertEqual(sum(mux._cube(s) for s in info["streams"]), 1)
            self.assertEqual(sum(s["codec_type"] == "subtitle" for s in info["streams"]), 1)
