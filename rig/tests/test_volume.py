import pytest

from pupilrig.volume import VolumeLock, pick_endpoint


class FakeEndpoint:
    """Mimics pycaw's IAudioEndpointVolume calls used by VolumeLock."""

    def __init__(self, level=0.5, muted=False, sticky=False):
        self.level, self.muted, self.sticky = level, muted, sticky

    def GetMasterVolumeLevelScalar(self):
        return self.level

    def SetMasterVolumeLevelScalar(self, level, ctx):
        if not self.sticky:
            self.level = level

    def GetMute(self):
        return int(self.muted)

    def SetMute(self, muted, ctx):
        self.muted = bool(muted)


def test_apply_sets_config_level_and_unmutes():
    ep = FakeEndpoint(level=0.8, muted=True)
    rec = VolumeLock(ep, 0.3).apply()
    assert ep.level == 0.3 and not ep.muted
    assert rec == {"level": 0.3, "from_config": True, "level_before": 0.8, "muted_before": True}


def test_apply_without_config_locks_current_level():
    ep = FakeEndpoint(level=0.47)
    rec = VolumeLock(ep, None).apply()
    assert ep.level == 0.47 and rec["level"] == 0.47 and rec["from_config"] is False


def test_apply_raises_if_the_level_does_not_take():
    with pytest.raises(RuntimeError):
        VolumeLock(FakeEndpoint(level=0.8, sticky=True), 0.3).apply()


def test_target_out_of_range_rejected():
    with pytest.raises(ValueError):
        VolumeLock(FakeEndpoint(), 1.5)
    with pytest.raises(ValueError):
        VolumeLock(FakeEndpoint(), -0.1)


def test_check_is_quiet_while_unchanged_then_reports_and_restores():
    ep = FakeEndpoint(level=0.5)
    lock = VolumeLock(ep, 0.4)
    lock.apply()
    assert lock.check() is None
    ep.level = 0.9
    assert lock.check() == "found level=0.900 muted=0; restored 0.400"
    assert ep.level == 0.4 and lock.check() is None
    ep.muted = True
    assert lock.check() == "found level=0.400 muted=1; restored 0.400"
    assert not ep.muted


def test_pick_endpoint_exact_then_truncated_prefix():
    names = ["Speakers (Realtek(R) Audio)", "Speakers (Razer Kraken V3 Pro)"]
    assert pick_endpoint(names, "Speakers (Realtek(R) Audio)") == 0
    assert pick_endpoint(names, "Speakers (Razer Kraken V3 Pro") == 1   # MME truncates to 31 chars
    with pytest.raises(ValueError):
        pick_endpoint(names, "Speakers (Logi Z407)")
    with pytest.raises(ValueError):
        pick_endpoint(names, "Speakers (R")                           # ambiguous prefix
