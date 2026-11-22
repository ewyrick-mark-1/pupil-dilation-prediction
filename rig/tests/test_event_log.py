import csv

import pytest

from fakes import wait_for
from pupilrig.event_log import EventLog


def read(path):
    with open(path, newline="") as f:
        return list(csv.reader(f))


def test_writes_headers_rows_and_events(tmp_path):
    log = EventLog(tmp_path / "s", ["t_ns", "a", "b"])
    log.eye((1, 2.5, 3))
    log.event(10, "state", "ADAPT")
    log.event(11, "mind_wander")
    log.close()
    assert read(tmp_path / "s" / "eye.csv") == [["t_ns", "a", "b"], ["1", "2.5", "3"]]
    assert read(tmp_path / "s" / "events.csv") == [
        ["t_ns", "event", "detail"], ["10", "state", "ADAPT"], ["11", "mind_wander", ""]]


def test_calls_after_close_are_dropped(tmp_path):
    log = EventLog(tmp_path, ["t_ns"])
    log.close()
    log.eye((1,))
    log.event(1, "late")
    log.close()  # second close is a no-op
    assert read(tmp_path / "eye.csv") == [["t_ns"]]


def test_rows_reach_disk_before_close(tmp_path):
    log = EventLog(tmp_path, ["t_ns"], flush_every_s=0.05)
    log.eye((7,))
    import time
    time.sleep(0.3)
    assert read(tmp_path / "eye.csv") == [["t_ns"], ["7"]]
    log.close()


class _FailingClose:
    """Delegates everything to a real file, but close() closes it and then raises."""

    def __init__(self, f):
        self._f = f

    def __getattr__(self, name):
        return getattr(self._f, name)

    def close(self):
        self._f.close()
        raise OSError("disk full")


def test_close_failure_is_surfaced_and_events_file_still_closed(tmp_path):
    log = EventLog(tmp_path, ["t_ns"])
    ev_file = log._ev_f
    log._eye_f = _FailingClose(log._eye_f)
    with pytest.raises(RuntimeError, match="event log writer failed"):
        log.close()
    assert ev_file.closed is True


def test_writer_failure_is_surfaced_not_silent(tmp_path):
    log = EventLog(tmp_path, ["t_ns"])
    log.eye(5)  # an int is not iterable, so csv writerow raises in the writer thread
    wait_for(lambda: log.error is not None)
    log.eye((1,))  # must not raise once the writer has failed
    log.event(1, "x")
    with pytest.raises(RuntimeError, match="event log writer failed"):
        log.close()
    log.close()  # second close is a no-op and does not raise again
    assert read(tmp_path / "eye.csv") == [["t_ns"]]
