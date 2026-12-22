"""Exercise the queue launch paths without opening Tk or changing real media."""
import ast
import copy
import os
from pathlib import Path
import unittest
from unittest.mock import Mock


class QueueTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((Path(__file__).parents[1] / "vid.py").read_text(encoding="utf-8-sig"))
        app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "VideoProcessorApp")
        start = next(n for n in app.body if isinstance(n, ast.FunctionDef) and n.name == "start_processing")
        self.dialog = Mock()
        self.threading = Mock()
        self.tracker = Mock()
        ns = dict(os=os, copy=copy, messagebox=self.dialog, threading=self.threading, BatchTracker=self.tracker)
        exec(compile(ast.Module(body=[start], type_ignores=[]), "vid.py", "exec"), ns)
        self.start = ns["start_processing"]
        self.gui = Mock()
        self.gui.hibernate_when_done_var.get.return_value = False
        self.gui.processing_jobs = [
            dict(video_path="a.mkv", options=dict(remux_only=True, remux_direct=True)),
            dict(video_path="a.mkv", options={}),
            dict(video_path="./a.mkv", options=dict(remux_only=True, remux_in_place=True)),
            dict(video_path="b.mkv", options=dict(remux_only=True)),
        ]

    def test_shared_input_both_launch_paths(self):
        for close in (True, False):
            self.gui.close_gui_var.get.return_value = close
            self.start(self.gui)
            batch = (self.gui._process_files_console.call_args.args[0] if close else
                     self.threading.Thread.call_args.kwargs["args"][0])
            self.assertEqual(batch, [self.gui.processing_jobs[i] for i in (1, 3, 0, 2)])
            self.assertIs(batch, self.tracker.call_args.args[0])
            self.assertEqual(self.dialog.mock_calls, [])

    def test_failed_validation_stops_batch(self):
        self.gui.validate_processing_settings.return_value = False
        self.start(self.gui)
        self.tracker.assert_not_called()
        self.threading.Thread.assert_not_called()
        self.gui._process_files_console.assert_not_called()
