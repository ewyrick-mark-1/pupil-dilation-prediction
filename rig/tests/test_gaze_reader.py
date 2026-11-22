import mmap
import time
import uuid

import pytest

from fakes import FakeClock, FakeView, pack_sample, wait_for
from pupilrig.clock import Clock
from pupilrig.gaze_reader import (EYE_COLUMNS, SIZE, GazeReader, GazeSourceMissing,
                                  SharedMemoryView, check_samples, collect, parse)


def test_parse_reorders_to_eye_columns():
    row = parse(pack_sample(1234, valid=1, left_mm=4.5, right_mm=6.0, left_closed=0.25))
    assert len(row) == len(EYE_COLUMNS) - 1 == 16
    assert row[0] == 1234 and row[1] == 1
    assert row[2] == 4.5 and row[3] == 6.0 and row[4] == 0.25
    assert row[-1] == pytest.approx(0.8)


def test_view_reads_named_shared_memory():
    name = f"pupilrig-test-{uuid.uuid4().hex}"
    mm = mmap.mmap(-1, SIZE, tagname=name)
    try:
        mm[:] = pack_sample(42)
        view = SharedMemoryView(name)
        assert parse(view.read())[0] == 42
        mm[:] = pack_sample(43)
        assert parse(view.read())[0] == 43
        view.close()
    finally:
        mm.close()


def test_view_missing_raises():
    with pytest.raises(GazeSourceMissing):
        SharedMemoryView(f"pupilrig-missing-{uuid.uuid4().hex}")


def test_reader_logs_each_change_once_and_reports_gaps():
    clock = FakeClock()
    view = FakeView(pack_sample(1000))
    rows, events = [], []
    r = GazeReader(view, clock, gap_s=2.0, poll_s=0.001)
    r.set_sink(rows.append, lambda t, name, detail: events.append(name))
    r.start()
    try:
        wait_for(lambda: len(rows) == 1)
        time.sleep(0.05)
        assert len(rows) == 1                      # unchanged bytes are not re-logged
        assert rows[0][1] == 1000 and r.latest == rows[0]
        clock.advance(3.0)
        wait_for(lambda: events == ["gaze_gap_start"])
        view.raw = pack_sample(1016)
        wait_for(lambda: len(rows) == 2 and events == ["gaze_gap_start", "gaze_gap_end"])
        assert rows[1][0] == clock.now_ns() and rows[1][1] == 1016
        assert r.last_change_ns == clock.now_ns() and not r.in_gap
    finally:
        r.stop()


def test_reader_without_sink_still_tracks_latest():
    clock = FakeClock()
    r = GazeReader(FakeView(pack_sample(5)), clock, poll_s=0.001)
    r.start()
    try:
        wait_for(lambda: r.latest is not None and r.latest[1] == 5)
    finally:
        r.stop()


def test_collect_returns_distinct_rows():
    rows = collect(FakeView(pack_sample(9)), Clock(), 0.05)
    assert len(rows) == 1 and rows[0][1] == 9


def good_rows(n=120, wall_ms=1_795_000_000_000):
    return [(i, wall_ms - 2000 + i * 16, 1, 5.0, 5.5) + (0.0,) * 12 for i in range(n)]


def test_check_accepts_plausible_data():
    assert check_samples(good_rows(), 1_795_000_000_000) == []


def test_check_rejects_too_few_samples():
    assert any("distinct" in p for p in check_samples(good_rows(n=3), 1_795_000_000_000))


def test_check_rejects_mostly_invalid():
    rows = [r[:2] + (0,) + r[3:] for r in good_rows()]
    assert any("IsValid" in p for p in check_samples(rows, 1_795_000_000_000))


def test_check_rejects_implausible_pupil():
    rows = [r[:3] + (0.01, 0.02) + r[5:] for r in good_rows()]
    assert any("pupil" in p for p in check_samples(rows, 1_795_000_000_000))


def test_check_rejects_timestamp_far_from_wall_clock():
    assert any("wall clock" in p for p in check_samples(good_rows(), 1_795_000_100_000))


def test_reader_stores_exception_and_exits():
    class BadView:
        def read(self):
            raise OSError("view gone")

    r = GazeReader(BadView(), FakeClock(), poll_s=0.001)
    r.start()
    wait_for(lambda: not r.is_alive())
    assert isinstance(r.error, OSError) and "view gone" in str(r.error)


def test_reader_stores_sink_failure():
    def bad_eye(row):
        raise RuntimeError("disk full")

    r = GazeReader(FakeView(pack_sample(1)), FakeClock(), poll_s=0.001)
    r.set_sink(bad_eye, lambda *a: None)
    r.start()
    wait_for(lambda: not r.is_alive())
    assert "disk full" in str(r.error)
