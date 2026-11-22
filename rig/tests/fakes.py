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
