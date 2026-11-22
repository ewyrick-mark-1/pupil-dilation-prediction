from pupilrig.buttons import EdgeDebouncer, HoldDetector, bits

S = 1_000_000_000


def test_debouncer_ignores_presses_within_interval_of_last_accepted():
    d = EdgeDebouncer(1 * S)
    assert d.accept(0)
    assert not d.accept(S // 2)
    assert not d.accept(S - 1)        # still measured from the accepted press at 0
    assert d.accept(S)
    assert not d.accept(S + 10)


def test_hold_fires_once_after_threshold():
    h = HoldDetector(2 * S)
    assert not h.update(True, 0)
    assert not h.update(True, S)
    assert h.update(True, 2 * S)
    assert not h.update(True, 3 * S)  # still held: no repeat


def test_release_resets_hold():
    h = HoldDetector(2 * S)
    h.update(True, 0)
    assert not h.update(False, S)
    assert not h.update(True, int(1.5 * S))
    assert not h.update(True, int(3.4 * S))
    assert h.update(True, int(3.5 * S))


def test_bits():
    assert bits(0) == []
    assert bits(0b10) == [1]
    assert bits((1 << 33) | 1) == [0, 33]
