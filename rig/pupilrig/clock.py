"""The rig's single timebase. Every timestamp in every output file comes from now_ns()."""
import time


class Clock:
    def now_ns(self) -> int:
        """Monotonic, high-resolution. Used for all t_ns columns."""
        return time.perf_counter_ns()

    def wall_ns(self) -> int:
        """Unix time. Only used to pair with now_ns() (clock_sync, session.json)."""
        return time.time_ns()
