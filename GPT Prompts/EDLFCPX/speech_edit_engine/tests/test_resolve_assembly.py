import pytest
from speech_edit_engine.resolve_assembly import (
    build_append_record,
    default_drt_path,
    verify_timeline_contiguity,
)


class _FakeItem:
    def __init__(self, start: int, end: int):
        self._start = start
        self._end = end

    def GetStart(self) -> int:
        return self._start

    def GetEnd(self) -> int:
        return self._end


def test_default_drt_is_hdr():
    assert default_drt_path(60).name == "1. Assembly 60p HDR.drt"
    assert default_drt_path(24).name == "1. Assembly 24p HDR.drt"
    assert default_drt_path(60, hdr=False).name == "1. Assembly 60p SDR.drt"


def test_build_append_record_uses_exclusive_end_frame():
    rec = build_append_record("mpi", src_in=100, src_out=250, rec_in=0, start_frame=0, track_index=5, media_type=1)
    assert rec["startFrame"] == 100
    assert rec["endFrame"] == 250  # must NOT be 249


def test_verify_timeline_contiguity_catches_1f_gap():
    v5_ok = [_FakeItem(0, 100), _FakeItem(100, 200)]
    a5_ok = [_FakeItem(0, 100), _FakeItem(100, 200)]
    v6_ok = [_FakeItem(10, 154), _FakeItem(154, 300), _FakeItem(500, 650)]
    assert verify_timeline_contiguity(v5_ok, a5_ok, v6_ok)["ok"] is True

    v5_bad = [_FakeItem(0, 99), _FakeItem(100, 200)]
    with pytest.raises(AssertionError):
        verify_timeline_contiguity(v5_bad, a5_ok)

    v6_bad = [_FakeItem(10, 152), _FakeItem(154, 300)]
    with pytest.raises(AssertionError):
        verify_timeline_contiguity(v5_ok, a5_ok, v6_bad)
