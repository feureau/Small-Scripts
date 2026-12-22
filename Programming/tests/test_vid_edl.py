"""Headless regression tests for vid.py's external chapter EDL support."""
import ast
import json
import os
import re
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

PROGRAMMING = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROGRAMMING))

# Avoid loading the GUI, GPU libraries and encoder configuration.
tree = ast.parse((PROGRAMMING / "vid.py").read_text(encoding="utf-8-sig"))
names = {"companion_stems", "chapter_edl_suffix", "find_chapter_edls", "get_edl_chapters", "job_display_name"}
functions = ast.Module(body=[node for node in tree.body
                             if isinstance(node, ast.FunctionDef) and node.name in names],
                       type_ignores=[])
namespace = dict(os=os, re=re, json=json, Fraction=Fraction, FFPROBE_CMD="ffprobe")
exec(compile(functions, "vid.py", "exec"), namespace)
app = next(node for node in tree.body if isinstance(node, ast.ClassDef)
           and node.name == "VideoProcessorApp")
build_paths = next(node for node in app.body if isinstance(node, ast.FunctionDef)
                   and node.name == "_build_output_sub_paths")
folder_defaults = {
    "DEFAULT_GROUP_BY_EDL_SUFFIX", "DEFAULT_GROUP_BY_VIDEO", "DEFAULT_GROUP_BY_PRESET",
    "DEFAULT_GROUP_BY_DR", "DEFAULT_GROUP_BY_LANGUAGE", "DEFAULT_SUBFOLDER_BY_SUBTITLE",
    "DEFAULT_SINGLE_OUTPUT_DIR_NAME",
}
folder_nodes = [node for node in tree.body if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id in folder_defaults
                        for target in node.targets)]
exec(compile(ast.Module(body=folder_nodes + [build_paths], type_ignores=[]),
             "vid.py", "exec"), namespace)


def marker(index, tc, title):
    return (f"{index:03d} 001 V C {tc} {tc} {tc} {tc}\n"
            f" |C:ResolveColorBlue |M:{title} |D:1\n")


class ExternalChapterTests(unittest.TestCase):
    def test_group_by_edl_suffix(self):
        build = namespace["_build_output_sub_paths"]
        app = SimpleNamespace(_get_resolution_subfolder_name=lambda *args: "1080p",
                              _get_dynamic_range_subfolder_name=lambda *args: "HDR",
                              _get_language_subfolder_name=lambda *args: "en")
        options = {"subfolder_mode": "resolution", "group_by_edl_suffix": True}
        job = {"video_path": "Essay-top.mov",
               "chapter_edl_path": "Essay-top-shorts-3min.edl"}
        self.assertEqual(build(app, options, job, "vertical"),
                         ["1080p", "HDR", "en", "shorts-3min"])
        self.assertEqual(build(app, options, {"video_path": "Essay-top.mov"}, "vertical"),
                         ["1080p", "HDR", "en"])
        self.assertEqual(build(app, dict(options, group_by_edl_suffix=False), job, "vertical"),
                         ["1080p", "HDR", "en"])
        self.assertEqual(build(app, dict(options, subfolder_override="Custom"), job, "vertical"),
                         ["Custom"])

    def test_suffix_only_in_job_name(self):
        suffix = namespace["chapter_edl_suffix"]
        self.assertEqual(suffix("Essay-top.mov", "Essay-top-shorts.edl"), "-shorts")
        self.assertEqual(suffix("Essay-top.mov", "Essay-top-shorts-3min.edl"), "-shorts-3min")
        self.assertEqual(suffix("Essay-top.mov", "Essay-top.edl"), "")
        self.assertIsNone(suffix("Essay-top.mov", "Another-video-shorts.edl"))
        job = {"video_path": "Essay-top.mov", "chapter_edl_path": "Essay-top-shorts-3min.edl",
               "display_tag": "(-en)", "preset_name": "Vertical"}
        self.assertEqual(namespace["job_display_name"](job),
                         "Essay-top.mov (-en) [EDL: -shorts-3min] [Vertical]")

    def test_discover_two_independent_edls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("Essay-top-shorts.edl", "Essay-top-shorts-3min.EDL",
                         "Essay-topical-shorts.edl", "Essay-bot-shorts.edl"):
                (root / name).touch()
            video = root / "Essay-top.mov"
            find = namespace["find_chapter_edls"]
            self.assertEqual(len(find(str(video), "*")), 2)
            self.assertEqual(len(find(str(video), "-shorts")), 1)
            self.assertEqual(len(find(str(video), "-shorts,-shorts-3min")), 2)
            self.assertEqual(find(str(video), ""), [])

    def test_frame_accurate_chaining(self):
        namespace["safe_ffprobe"] = lambda *args: SimpleNamespace(stdout=json.dumps({
            "streams": [{"r_frame_rate": "24000/1001"}],
            "format": {"duration": "180"},
        }))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Essay-top-shorts.edl"
            path.write_text("FCM: NON-DROP FRAME\n" +
                            marker(1, "00:00:00:00", "First") +
                            marker(2, "00:01:00:00", "Second"), encoding="utf-8")
            chapters = namespace["get_edl_chapters"]("Essay-top.mov", str(path))
            self.assertEqual(len(chapters), 2)
            self.assertAlmostEqual(chapters[0]["end_time"], 60.06)
            self.assertEqual(chapters[1]["start_time"], chapters[0]["end_time"])
            self.assertEqual(chapters[1]["end_time"], 180)
            self.assertEqual(chapters[1]["title"], "Second")

    def test_invalid_edl_never_becomes_full_video_job(self):
        namespace["safe_ffprobe"] = lambda *args: SimpleNamespace(stdout=json.dumps({
            "streams": [{"r_frame_rate": "24"}], "format": {"duration": "60"},
        }))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.edl"
            path.write_text(marker(1, "00:02:00:00", "Outside"), encoding="utf-8")
            with self.assertRaises(ValueError):
                namespace["get_edl_chapters"]("Essay-top.mov", str(path))


if __name__ == "__main__":
    unittest.main()
