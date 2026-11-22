"""Controller button logic, independent of OpenVR."""


class EdgeDebouncer:
    """Accept a press unless it comes within min_interval_ns of the last accepted one."""

    def __init__(self, min_interval_ns: int):
        self._min = min_interval_ns
        self._last = None

    def accept(self, now_ns: int) -> bool:
        if self._last is not None and now_ns - self._last < self._min:
            return False
        self._last = now_ns
        return True


class HoldDetector:
    """Fires once when a button has been held continuously for hold_ns."""

    def __init__(self, hold_ns: int):
        self._hold = hold_ns
        self._since = None
        self._fired = False

    def update(self, pressed: bool, now_ns: int) -> bool:
        if not pressed:
            self._since, self._fired = None, False
            return False
        if self._since is None:
            self._since = now_ns
        if not self._fired and now_ns - self._since >= self._hold:
            self._fired = True
            return True
        return False


def bits(mask: int) -> list:
    return [i for i in range(64) if mask >> i & 1]
