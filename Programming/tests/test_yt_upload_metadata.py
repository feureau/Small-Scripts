"""Request-level uploader regressions; no GUI, authentication, or network calls."""

import copy
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yt


TAGS = ["Stolas", "Helluva Boss", "Stolas analysis"]


class FakeVideos:
    def __init__(self, *, upload_error=None):
        self.inserts = []
        self.updates = []
        self.events = []
        self.upload_error = upload_error
        self.chunks = iter([(None, None), (None, {"id": "fixture-video-id"})])
        self.request = SimpleNamespace(next_chunk=Mock(side_effect=self.next_chunk))

    def insert(self, *, part, body, media_body, notifySubscribers):
        self.events.append("insert")
        self.inserts.append({"part": part, "body": copy.deepcopy(body), "media_body": media_body})
        return self.request

    def next_chunk(self):
        self.events.append("next_chunk")
        if self.upload_error:
            raise self.upload_error
        result = next(self.chunks)
        if result[1] is not None:
            self.events.append("upload_succeeded")
        return result

    def update(self, *, part, body):
        self.updates.append({"part": part, "body": copy.deepcopy(body)})
        return SimpleNamespace(execute=Mock(return_value={"id": "existing-video-id"}))


class FakeService:
    def __init__(self, **kwargs):
        self.resource = FakeVideos(**kwargs)
        self.videos = Mock(return_value=self.resource)


class UploadMetadataTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.logger = self.patch("logger")
        self.media = self.patch("MediaFileUpload")
        self.move = self.patch("move_uploaded_files")
        self.authenticate = self.patch("get_authenticated_service")
        self.authenticate.side_effect = AssertionError("Tests must never authenticate")
        self.service = FakeService()

    def patch(self, name):
        patcher = patch.object(yt, name)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def entry(self, stem="episode", tags=TAGS, *, main_json=False):
        video = self.directory / f"{stem}.mp4"
        video.write_bytes(b"fake media; MediaFileUpload is mocked")
        metadata = {
            "title": "Stolas and Helluva Boss",
            "description": 'Approved copy.\nA "quotation" and a link: https://example.com/#chapter',
            "hashtags": ["#Stolas", "#HelluvaBoss"],
            "tags": list(tags),
        }
        sidecar = video.with_name(f"{stem}-youtube.json")
        if main_json:
            # An explicit mapping must win over adjacent metadata.
            sidecar.write_text(json.dumps({**metadata, "tags": ["Wrong sidecar"]}), encoding="utf-8")
            mapping = self.directory / "main.json"
            mapping.write_text(json.dumps([{**metadata, "filename": video.name}]), encoding="utf-8")
            return yt.VideoEntry(str(video), json.loads(mapping.read_text(encoding="utf-8")))
        sidecar.write_text(json.dumps(metadata), encoding="utf-8")
        return yt.VideoEntry(str(video))

    def messages(self, level="info"):
        messages = []
        for call in getattr(self.logger, level).call_args_list:
            message, *args = call.args
            messages.append(message % tuple(args) if args else message)
        return "\n".join(messages)

    def test_local_sidecar_tags_reach_insert_in_order_for_long_and_short_uploads(self):
        # Uploading uses the same entry contract for regular videos and Shorts.
        for stem in ("long-video", "shorts-video"):
            with self.subTest(stem=stem):
                entry = self.entry(stem)
                service = FakeService()
                yt.upload_new_videos(service, [entry], True, False)
                self.assertEqual(service.resource.inserts[0]["body"]["snippet"]["tags"], TAGS)

    def test_explicit_main_json_tags_reach_insert(self):
        entry = self.entry(main_json=True)
        self.assertEqual(entry.description_source, "main.json")
        yt.upload_new_videos(self.service, [entry], True, False)
        self.assertEqual(self.service.resource.inserts[0]["body"]["snippet"]["tags"], TAGS)

    def test_empty_tags_are_an_empty_list(self):
        entry = self.entry(tags=[])
        yt.upload_new_videos(self.service, [entry], True, False)
        self.assertEqual(self.service.resource.inserts[0]["body"]["snippet"]["tags"], [])

    def test_legacy_cleanup_is_preserved_in_request(self):
        entry = self.entry(tags=["  Stolas! ", "Helluva/Boss", "x" * 35, "", "中文", "same", "same"])
        yt.upload_new_videos(self.service, [entry], True, False, legacy_tag_cleanup=True)
        self.assertEqual(
            self.service.resource.inserts[0]["body"]["snippet"]["tags"],
            ["Stolas", "HelluvaBoss", "x" * 30, "same"],
        )

    def test_existing_status_metadata_and_resumable_settings_are_preserved(self):
        for scheduled, made_for_kids in ((None, False), ("2030-01-02T03:04:05Z", True)):
            with self.subTest(scheduled=scheduled):
                entry = self.entry()
                entry.publishAt = scheduled
                entry.madeForKids = made_for_kids
                entry.categoryId = "27"
                service = FakeService()
                yt.upload_new_videos(service, [entry], False, False)
                request = service.resource.inserts[0]
                self.assertEqual(request["part"], "snippet,status")
                self.assertEqual(request["body"], {
                    "snippet": {
                        "title": entry.title,
                        "description": entry.description,
                        "categoryId": "27",
                        "tags": TAGS,
                    },
                    "status": {
                        "privacyStatus": "private",
                        "selfDeclaredMadeForKids": made_for_kids,
                    },
                })
                self.media.assert_called_with(entry.filepath, chunksize=4 * 1024 * 1024, resumable=True)
                self.assertIs(request["media_body"], self.media.return_value)
                self.assertEqual(service.resource.request.next_chunk.call_count, 2)
                if scheduled:
                    self.assertEqual(service.resource.updates[0]["body"]["status"], {
                        "privacyStatus": "private", "publishAt": scheduled, "selfDeclaredMadeForKids": made_for_kids})
                else:
                    self.assertEqual(service.resource.updates, [])

    def test_thumbnail_match_priority_and_ambiguity(self):
        stem = "Clip_[HDR]_615b2535"
        entry = self.entry(stem=stem)
        self.assertEqual(entry.thumbnail_source, "No thumbnail found")
        def image(suffix):
            path = self.directory / (stem + suffix)
            path.write_bytes(b"image")
            return path

        image("0-cover.jpg")
        cover = image("-thumbnail_processed.jpg")
        self.assertEqual(yt.VideoEntry(entry.filepath).thumbnail_path, str(cover))
        other = image("_other.png")
        ambiguous = yt.VideoEntry(entry.filepath)
        self.assertIsNone(ambiguous.thumbnail_path)
        self.assertCountEqual(ambiguous.thumbnail_choices, [cover, other])
        sidecar_match = image("-youtube.jpg")
        self.assertEqual(yt.VideoEntry(entry.filepath).thumbnail_path, str(sidecar_match))
        exact = image(".jpeg")
        self.assertEqual(yt.VideoEntry(entry.filepath).thumbnail_path, str(exact))

    def test_schedule_plan_reuses_preview_order_and_subset_slots(self):
        entries = [self.entry(stem=f"Clip_{index}") for index in range(3)]
        app = SimpleNamespace(start_ent=Mock(), interval_hour_var=Mock(), interval_minute_var=Mock())
        app.start_ent.get.return_value = "2099-01-01 18:00"
        app.interval_hour_var.get.return_value = "0"
        app.interval_minute_var.get.return_value = "30"
        with patch.object(yt.random, "shuffle", side_effect=lambda items: items.reverse()) as shuffle:
            plan = yt.MainApp.plan_upload_schedule(app, entries.copy(), "Random")
            again = yt.MainApp.plan_upload_schedule(app, entries.copy(), "Random")
            retry = yt.MainApp.plan_upload_schedule(app, entries[:1], "Random")
        shuffle.assert_called_once()
        self.assertEqual(list(plan), entries[::-1])
        self.assertEqual(list(plan.items()), list(again.items()))
        self.assertEqual(retry[entries[0]], plan[entries[0]])
        self.assertEqual([slot.astimezone().strftime("%H:%M") for slot in plan.values()],
                         ["18:00", "18:30", "19:00"])
        app.start_ent.get.return_value = "2000-01-01 00:00"
        with self.assertRaisesRegex(ValueError, "future"):
            yt.MainApp.plan_upload_schedule(app, entries, "As is")

    def test_slow_upload_misses_slot_and_next_file_keeps_its_own(self):
        first = self.entry(stem="first")
        second = self.entry(stem="second")
        first.publishAt = "2030-01-02T03:00:00Z"
        second.publishAt = "2030-01-02T03:30:00Z"
        real_datetime = yt.datetime
        clock = [real_datetime.fromisoformat("2030-01-02T02:55:00+00:00")]
        def finish_transfer():
            clock[0] = real_datetime.fromisoformat("2030-01-02T03:05:00+00:00")
            return None, {"id": f"video-{len(self.service.resource.inserts)}"}
        self.service.resource.request.next_chunk.side_effect = finish_transfer
        with patch.object(yt, "datetime", wraps=real_datetime) as dt:
            dt.now.side_effect = lambda tz: clock[0]
            result = yt.upload_new_videos(self.service, [first, second], True)
        self.assertIn("Needs rescheduling: 1", result)
        self.assertIn("Needs rescheduling", first.upload_result)
        self.assertEqual(first.uploaded_video_id, "video-1")
        self.assertEqual(len(self.service.resource.updates), 1)
        update = self.service.resource.updates[0]["body"]
        self.assertEqual(update["id"], "video-2")
        self.assertEqual(update["status"]["publishAt"], second.publishAt)
        for request in self.service.resource.inserts:
            self.assertNotIn("publishAt", request["body"]["status"])

    def test_schedule_retry_targets_existing_id_and_runs_once_after_success(self):
        entry = self.entry()
        entry.publishAt = "2099-01-02T03:00:00Z"
        original_update = self.service.resource.update
        with patch.object(self.service.resource, "update", side_effect=RuntimeError("offline")):
            result = yt.upload_new_videos(self.service, [entry], True)
        self.assertIn("Needs rescheduling: 1", result)
        with patch.object(self.service.resource, "update", wraps=original_update) as update:
            yt.upload_new_videos(self.service, [entry], True)
            yt.upload_new_videos(self.service, [entry], True)
            update.assert_called_once()
        self.assertEqual(len(self.service.resource.inserts), 1)
        self.assertEqual(self.service.resource.updates[0]["body"]["id"], entry.uploaded_video_id)

    def test_progress_attachment_failure_and_retry_keep_one_video(self):
        entry = self.entry()
        path = Path(entry.filepath)
        thumbnail = path.with_suffix(".jpg")
        subtitle = path.with_suffix(".srt")
        thumbnail.write_bytes(b"image")
        subtitle.write_text("1", encoding="utf-8")
        entry = yt.VideoEntry(entry.filepath)
        self.service.resource.chunks = iter([
            (SimpleNamespace(resumable_progress=2), None), (None, {"id": "existing-id"}),
        ])
        self.service.thumbnails = Mock()
        self.service.thumbnails.return_value.set.return_value.execute.side_effect = [
            RuntimeError("thumbnail rejected"), {},
        ]
        self.service.captions = Mock()
        progress = Mock()
        before = {f.name: f.read_bytes() for f in self.directory.iterdir()}
        summary = yt.upload_new_videos(self.service, [entry], False, report=progress)
        self.assertIn("Videos uploaded: 1", summary)
        self.assertIn("Attachment failures: 1", summary)
        self.assertIn("Thumbnail failed", entry.upload_result)
        self.assertIn("Subtitles uploaded", entry.upload_result)
        self.assertTrue(any("2 /" in args[1] and 0 < args[2] < 100
                            for args, _ in progress.call_args_list))
        snippet = self.service.captions.return_value.insert.call_args.kwargs["body"]["snippet"]
        self.assertEqual(snippet, {"videoId": "existing-id", "language": "en", "name": "Subtitles"})
        summary = yt.upload_new_videos(self.service, [entry], False)
        self.assertIn("Attachment failures: 0", summary)
        self.assertEqual(self.service.thumbnails.return_value.set.call_count, 2)
        for args in self.service.thumbnails.return_value.set.call_args_list:
            self.assertEqual(args.kwargs["videoId"], "existing-id")
        self.service.captions.return_value.insert.assert_called_once()
        self.assertEqual(len(self.service.resource.inserts), 1)
        self.assertEqual(before, {f.name: f.read_bytes() for f in self.directory.iterdir()})

    def test_attachment_opt_out(self):
        entry = self.entry()
        Path(entry.filepath).with_suffix(".jpg").write_bytes(b"image")
        Path(entry.filepath).with_suffix(".srt").write_bytes(b"captions")
        entry = yt.VideoEntry(entry.filepath)
        self.service.thumbnails = Mock()
        self.service.captions = Mock()
        yt.upload_new_videos(self.service, [entry], True, upload_thumbnails=False)
        self.service.thumbnails.assert_not_called()
        self.service.captions.assert_not_called()
        self.assertEqual(entry.upload_result, "Thumbnail skipped, Subtitles skipped")

    def test_upload_failure_retains_sources_and_reports_no_success(self):
        entry = self.entry()
        service = FakeService(upload_error=RuntimeError("fixture upload failure"))
        yt.upload_new_videos(service, [entry], True)
        self.move.assert_not_called()
        self.assertTrue(Path(entry.filepath).is_file())
        self.assertTrue(Path(entry.description_file_path).is_file())
        self.assertIn("Successfully uploaded: 0", self.messages())
        self.assertNotIn("https://youtu.be/", self.messages())
        self.assertIn("fixture upload failure", self.messages("error"))

    def test_success_preserves_sources_even_for_legacy_move_argument(self):
        entry = self.entry()
        yt.upload_new_videos(self.service, [entry], True, True)
        self.move.assert_not_called()
        self.assertTrue(Path(entry.filepath).is_file())
        self.assertTrue(Path(entry.description_file_path).is_file())
        self.assertIn("Successfully uploaded: 1", self.messages())

    def test_dry_run_never_constructs_media_calls_api_or_moves_files(self):
        entry = self.entry()
        yt.upload_new_videos(self.service, [entry], False, True, dry_run=True)
        self.media.assert_not_called()
        self.service.videos.assert_not_called()
        self.service.resource.request.next_chunk.assert_not_called()
        self.move.assert_not_called()
        self.authenticate.assert_not_called()
        self.assertTrue(Path(entry.filepath).is_file())
        self.assertTrue(Path(entry.description_file_path).is_file())
        self.assertIn("Planned uploads (Dry Run): 1", self.messages())
        self.assertIn("Successfully uploaded: 0", self.messages())
        self.assertNotIn("https://youtu.be/", self.messages())

    def test_dry_run_without_service_prepares_the_exact_execution_body(self):
        for main_json in (False, True):
            with self.subTest(main_json=main_json):
                entry = self.entry(tags=["Stolas", "Helluva Boss"], main_json=main_json)
                entry.description += "\n\u4e2d\u6587"
                entry.publishAt = "2030-01-02T03:04:05Z"
                yt.upload_new_videos(None, [entry], True, True, dry_run=True)
                # DEBUG output exposes the full prepared body without verbose ordinary logs.
                prepared_body = self.logger.debug.call_args.args[-1]
                self.assertIsInstance(prepared_body, dict)
                self.assertIn(entry.filepath, self.messages())
                self.assertIn(entry.description_source, self.messages())
                self.assertIn("Stolas", self.messages())
                self.assertIn("snippet,status", self.messages())
                self.assertIn("2030-01-02T03:04:05Z", self.messages())
                self.media.assert_not_called()
                service = FakeService()
                yt.upload_new_videos(service, [entry], True, False)
                self.assertEqual(prepared_body, service.resource.inserts[0]["body"])
                self.media.reset_mock()

    def test_actual_upload_requires_service_before_constructing_media(self):
        with self.assertRaisesRegex(ValueError, "authenticated"):
            yt.upload_new_videos(None, [self.entry()], True)
        self.media.assert_not_called()
        self.authenticate.assert_not_called()
        self.move.assert_not_called()

    def test_blank_metadata_is_skipped_for_preview_and_execution(self):
        entry = self.entry()
        Path(entry.description_file_path).write_text("", encoding="utf-8")
        for dry_run in (False, True):
            with self.subTest(dry_run=dry_run):
                yt.upload_new_videos(self.service, [entry], True, True, dry_run=dry_run)
                self.assertIn("Skipped (blank metadata): 1", self.messages())
        self.media.assert_not_called()
        self.service.videos.assert_not_called()
        self.move.assert_not_called()

    def app_stub(self, entry, *, dry_run=False, service=None):
        # Call controller methods on a stub without constructing MainApp or Tk.
        app = SimpleNamespace(
            update_schedule_var=SimpleNamespace(get=lambda: False),
            app_mode="upload", service=service, videos_to_process=[entry],
            tree=Mock(), process_button=Mock(), root=Mock(), update_status=Mock(),
            schedule_order_var=Mock(), skip_subs_var=Mock(),
            upload_thumbnails_var=Mock(), notify_subscribers_var=Mock(), report_upload=Mock(),
            upload_progress=Mock(), load_for_upload_button=Mock(), load_existing_button=Mock(), select_cred_button=Mock(), dry_run_var=Mock(), run_upload_processing=Mock(),
        )
        app.tree.selection.return_value = (entry.filepath,)
        app.schedule_order_var.get.return_value = "As is"
        app.skip_subs_var.get.return_value = False
        app.upload_thumbnails_var.get.return_value = True
        app.notify_subscribers_var.get.return_value = False
        app.dry_run_var.get.return_value = dry_run
        app.root.after.side_effect = lambda delay, callback: callback()
        return app

    def test_gui_snapshots_selected_entries_and_options_before_worker_starts(self):
        for dry_run in (False, True):
            with self.subTest(dry_run=dry_run):
                entry = self.entry()
                app = self.app_stub(entry, dry_run=dry_run, service=self.service)
                with patch.object(yt.threading, "Thread") as thread:
                    yt.MainApp.start_processing_thread(app)
                    thread.return_value.start.assert_called_once()
                    options, = thread.call_args.kwargs["args"]
                self.assertEqual(options.video_entries, (entry,))
                self.assertIs(options.dry_run, dry_run)
                with self.assertRaises(AttributeError):
                    options.dry_run = not dry_run
                app.videos_to_process.clear()
                for variable in (app.skip_subs_var, app.notify_subscribers_var, app.dry_run_var):
                    variable.get.side_effect = AssertionError("Worker read a GUI variable")
                with patch.object(yt, "upload_new_videos") as upload:
                    yt.MainApp.run_upload_processing(app, options)
                    upload.assert_called_once_with(self.service, (entry,), False, dry_run=dry_run, upload_thumbnails=True, notify_subscribers=False, report=app.report_upload)
                for variable in (app.skip_subs_var, app.notify_subscribers_var, app.dry_run_var):
                    variable.get.assert_called_once()

    def test_scheduled_gui_dry_run_and_execution_share_confirmed_assignments(self):
        entries = [self.entry(stem="one"), self.entry(stem="two")]
        app = self.app_stub(entries[0], dry_run=True, service=self.service)
        app.videos_to_process = entries
        app.tree.selection.return_value = tuple(e.filepath for e in entries)
        app.update_schedule_var = SimpleNamespace(get=lambda: True)
        app.schedule_order_var.get.return_value = "Random"
        app.start_ent = SimpleNamespace(get=lambda: "2099-05-03 15:00")
        app.interval_hour_var = SimpleNamespace(get=lambda: "1")
        app.interval_minute_var = SimpleNamespace(get=lambda: "0")
        app.plan_upload_schedule = lambda items, order: yt.MainApp.plan_upload_schedule(app, items, order)
        app.preview_upload_schedule = Mock(return_value=True)
        with patch.object(yt.random, "shuffle", side_effect=lambda items: items.reverse()) as shuffle:
            for dry in (True, False):
                app.dry_run_var.get.return_value = dry
                with patch.object(yt.threading, "Thread") as thread:
                    yt.MainApp.start_processing_thread(app)
                options, = thread.call_args.kwargs["args"]
                plan, preview_only = app.preview_upload_schedule.call_args.args
                self.assertEqual(preview_only, dry)
                self.assertEqual(list(options.video_entries), list(plan))
                for entry in options.video_entries:
                    self.assertEqual(entry.publishAt, plan[entry].isoformat().replace("+00:00", "Z"))
                if dry:
                    yt.MainApp.run_upload_processing(app, options)
                    self.service.videos.assert_not_called()
        shuffle.assert_called_once()

    def test_worker_allows_preview_without_authentication(self):
        entry = self.entry()
        app = self.app_stub(entry, dry_run=True)
        options = yt.UploadJobOptions((entry,), False, dry_run=True)
        yt.MainApp.run_upload_processing(app, options)
        self.authenticate.assert_not_called()
        self.media.assert_not_called()
        self.move.assert_not_called()
        app.update_status.assert_called_with("Upload preview complete.")

    def test_worker_requires_authentication_for_actual_upload(self):
        entry = self.entry()
        app = self.app_stub(entry)
        options = yt.UploadJobOptions((entry,), False)
        with patch.object(yt, "upload_new_videos") as upload:
            yt.MainApp.run_upload_processing(app, options)
            upload.assert_not_called()
        app.update_status.assert_called_with("Error: Not authenticated.")
        app.process_button.config.assert_called_with(state=yt.tk.NORMAL)

    def update_options(self, entry, *, metadata):
        video = yt.VideoData(
            "existing-video-id", "Existing title",
            {"title": "Existing title", "description": "Existing copy", "tags": ["Existing tag"], "categoryId": "24"},
            {"privacyStatus": "private", "embeddable": True, "selfDeclaredMadeForKids": False},
        )
        video.description_file_path = entry.description_file_path
        return {
            "videos": [video], "is_dry_run": False, "update_metadata": metadata,
            "update_schedule": False, "remove_schedule": False,
            "update_visibility": not metadata, "visibility_to_set": "unlisted",
            "description_override": "", "tags_override": "", "category_id": None,
            "public_stats_viewable": False, "allow_embedding": True, "made_for_kids": "no",
        }

    def test_update_still_sends_tags_in_snippet(self):
        yt.update_videos_on_youtube(self.service, self.update_options(self.entry(), metadata=True))
        self.assertEqual(self.service.resource.updates[0]["body"]["snippet"]["tags"], TAGS)

    def test_status_only_update_omits_snippet(self):
        yt.update_videos_on_youtube(self.service, self.update_options(self.entry(), metadata=False))
        request = self.service.resource.updates[0]
        self.assertEqual(request["part"], "status")
        self.assertNotIn("snippet", request["body"])
        self.assertEqual(request["body"]["status"]["privacyStatus"], "unlisted")


if __name__ == "__main__":
    unittest.main()
