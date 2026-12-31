import inspect
import unittest

from speech_edit_engine.probe import probe_inputs
from speech_edit_engine.resolve_assembly import (
    _extract_otio_media_url,
    _normalize_broll_entries,
    _normalize_gfx_entries,
    _timeline_matches_project,
    assemble_from_otio,
    assemble_resolve_project,
    build_append_record,
    default_drt_path,
    format_drt_timeline_name,
    verify_timeline_contiguity,
)


class _FakeTimeline:
    def __init__(self, name: str):
        self._name = name

    def GetName(self) -> str:
        return self._name


class _FakeItem:
    def __init__(self, start: int, end: int):
        self._start = start
        self._end = end

    def GetStart(self) -> int:
        return self._start

    def GetEnd(self) -> int:
        return self._end


class TestResolveAssembly(unittest.TestCase):
    def test_default_drt_is_hdr(self) -> None:
        self.assertEqual(default_drt_path(60).name, "1. Assembly 60p HDR.drt")
        self.assertEqual(default_drt_path(24).name, "1. Assembly 24p HDR.drt")
        self.assertEqual(default_drt_path(60, hdr=False).name, "1. Assembly 60p SDR.drt")

    def test_build_append_record_uses_exclusive_end_frame(self) -> None:
        rec = build_append_record("mpi", src_in=100, src_out=250, rec_in=0, start_frame=0, track_index=5, media_type=1)
        self.assertEqual(rec["startFrame"], 100)
        self.assertEqual(rec["endFrame"], 250)  # must NOT be 249

    def test_verify_timeline_contiguity_catches_1f_gap(self) -> None:
        v5_ok = [_FakeItem(0, 100), _FakeItem(100, 200)]
        a5_ok = [_FakeItem(0, 100), _FakeItem(100, 200)]
        v6_ok = [_FakeItem(10, 154), _FakeItem(154, 300), _FakeItem(500, 650)]
        self.assertTrue(verify_timeline_contiguity(v5_ok, a5_ok, v6_ok)["ok"])

        v5_bad = [_FakeItem(0, 99), _FakeItem(100, 200)]
        with self.assertRaises(AssertionError):
            verify_timeline_contiguity(v5_bad, a5_ok)

        v6_bad = [_FakeItem(10, 152), _FakeItem(154, 300)]
        with self.assertRaises(AssertionError):
            verify_timeline_contiguity(v5_ok, a5_ok, v6_bad)

    def test_format_drt_timeline_name(self) -> None:
        self.assertEqual(
            format_drt_timeline_name("1. Assembly 60p HDR", "2026-12-26 - Stolitz"),
            "1. 2026-12-26 - Stolitz 60p HDR",
        )
        self.assertEqual(
            format_drt_timeline_name("1. Assembly 60p HDR", "2026-12-26 - Stolitz", variant="top"),
            "1. 2026-12-26 - Stolitz 60p HDR-top",
        )
        self.assertEqual(
            format_drt_timeline_name("1. Assembly 60p HDR", "2026-12-26 - Stolitz", variant="bot"),
            "1. 2026-12-26 - Stolitz 60p HDR-bot",
        )
        self.assertEqual(
            format_drt_timeline_name("1. Assembly 60p HDR", "2026-12-26 - Stolitz", variant="vertbot"),
            "1. 2026-12-26 - Stolitz 60p HDR-vertbot",
        )
        self.assertEqual(
            format_drt_timeline_name("Custom HDR", "Proj"),
            "1. Proj Custom HDR",
        )

    def test_timeline_matches_project_rejects_unrelated_hdr(self) -> None:
        self.assertFalse(_timeline_matches_project(_FakeTimeline("1. Assembly 60p HDR"), "MyProj", "HDR"))
        self.assertFalse(_timeline_matches_project(_FakeTimeline("MyProj SDR"), "MyProj", "HDR"))
        self.assertTrue(_timeline_matches_project(_FakeTimeline("1. MyProj 60p HDR"), "MyProj", "HDR"))

    def test_extract_otio_media_url_supports_legacy_and_017_schema(self) -> None:
        self.assertEqual(
            _extract_otio_media_url({"media_reference": {"target_url": "file:///D:/a.mkv"}}),
            "file:///D:/a.mkv",
        )
        self.assertEqual(
            _extract_otio_media_url({"media_references": {"DEFAULT_MEDIA": {"target_url": "file:///D:/b.mp4"}}}),
            "file:///D:/b.mp4",
        )

    def test_broll_gain_default_is_zero_db_and_probe_defaults(self) -> None:
        self.assertEqual(inspect.signature(assemble_resolve_project).parameters["broll_gain_db"].default, 0.0)
        self.assertEqual(inspect.signature(assemble_from_otio).parameters["broll_gain_db"].default, 0.0)
        self.assertFalse(inspect.signature(assemble_from_otio).parameters["video_only_broll"].default)
        p_sig = inspect.signature(probe_inputs).parameters
        self.assertEqual(p_sig["astats_sec"].default, 20)
        self.assertEqual(p_sig["workers"].default, 4)

    def test_normalize_broll_and_gfx_entries_and_assemble_params(self) -> None:
        self.assertEqual(
            [c["id"] for c in _normalize_broll_entries({"clips": [{"id": "b", "rec_in": 20}, {"id": "a", "rec_in": 10}]})],
            ["a", "b"],
        )
        self.assertEqual(
            [c["id"] for c in _normalize_broll_entries({"cues": [{"id": "y", "rec_in": 5}]})],
            ["y"],
        )
        gfx_cards = _normalize_gfx_entries(
            {"cards": [{"id": "C1", "file_path": "X_OVL.mov", "in_sec": 2.0, "dur_sec": 4.5}]},
            fps=60.0,
        )
        self.assertEqual(gfx_cards[0]["rec_in"], 120)
        self.assertEqual(gfx_cards[0]["duration_frames"], 270)
        self.assertEqual(gfx_cards[0]["mode"], "OVL")

        ar_params = inspect.signature(assemble_resolve_project).parameters
        self.assertIn("checkerboard_plan_path", ar_params)
        self.assertIn("gfx_manifest_path", ar_params)


if __name__ == "__main__":
    unittest.main()
