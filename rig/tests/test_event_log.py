import csv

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
