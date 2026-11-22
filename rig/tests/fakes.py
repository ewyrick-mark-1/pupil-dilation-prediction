"""Test doubles shared across the test files."""
import time

S = 1_000_000_000


class FakeClock:
    """Manually advanced clock. Wall clock starts at an arbitrary 2026 instant."""

    def __init__(self):
        self.t = 0
        self.wall0 = 1_795_000_000_000_000_000

    def advance(self, seconds):
        self.t += int(round(seconds * S))

    def now_ns(self):
        return self.t

    def wall_ns(self):
        return self.wall0 + self.t


def wait_for(predicate, timeout=2.0):
    """Poll predicate until true; fail the test if it never is."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(0.005)
    raise AssertionError("condition not met within timeout")


import struct

from pupilrig.gaze_reader import FMT


def pack_sample(ts, valid=1, left_mm=5.0, right_mm=5.5, left_closed=0.0, right_closed=0.0):
    """Bytes in Bigscreen's SharedGazeData layout."""
    return struct.pack(FMT, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.8,
                       ts, valid, left_closed, right_closed, left_mm, right_mm)


class FakeView:
    def __init__(self, raw):
        self.raw = raw

    def read(self):
        return self.raw
