"""Windows master volume of the playback device: set at session start, held for the session.

The rig plays through Windows' shared audio path, so the master volume slider scales what is
heard. VolumeLock sets it (and unmutes) when a session starts, and check() restores it if
anything changes it mid-session, reporting what it found so the change is logged.
"""
import warnings

TOLERANCE = 0.005


class VolumeLock:
    def __init__(self, endpoint, target=None):
        """endpoint: pycaw IAudioEndpointVolume (or a fake). target: 0-1 scalar, or None to lock
        whatever level Windows is at when apply() runs."""
        if target is not None and not 0.0 <= target <= 1.0:
            raise ValueError(f"system_volume must be between 0 and 1, got {target}")
        self._ep, self.target, self._from_config = endpoint, target, target is not None

    def _read(self):
        return float(self._ep.GetMasterVolumeLevelScalar()), bool(self._ep.GetMute())

    def _set(self):
        self._ep.SetMasterVolumeLevelScalar(self.target, None)
        self._ep.SetMute(0, None)

    def _ok(self, level, muted):
        return abs(level - self.target) <= TOLERANCE and not muted

    def apply(self):
        """Sets the level and unmutes. Returns the record for session.json; raises if it didn't take."""
        level0, muted0 = self._read()
        if self.target is None:
            self.target = level0
        self._set()
        level, muted = self._read()
        if not self._ok(level, muted):
            raise RuntimeError(f"Windows volume stayed at {level:.3f} (muted={muted}) after setting "
                               f"{self.target:.3f}")
        return {"level": self.target, "from_config": self._from_config,
                "level_before": level0, "muted_before": muted0}

    def check(self):
        """None while the level holds; otherwise restores it and returns what was found."""
        level, muted = self._read()
        if self._ok(level, muted):
            return None
        self._set()
        return f"found level={level:.3f} muted={int(muted)}; restored {self.target:.3f}"


def pick_endpoint(names, device_name):
    """Index of the endpoint whose friendly name is device_name (sounddevice's name for the playback
    device). MME truncates names to 31 characters, so a unique prefix match is also accepted."""
    exact = [i for i, n in enumerate(names) if n == device_name]
    if len(exact) == 1:
        return exact[0]
    prefix = [i for i, n in enumerate(names) if n.startswith(device_name)]
    if len(prefix) == 1:
        return prefix[0]
    raise ValueError(f"cannot identify the Windows endpoint for {device_name!r} among {names}")


def open_endpoint(device_name):
    """pycaw IAudioEndpointVolume of the active output device named device_name."""
    from pycaw.constants import DEVICE_STATE, EDataFlow
    from pycaw.pycaw import AudioUtilities

    col = AudioUtilities.GetDeviceEnumerator().EnumAudioEndpoints(
        EDataFlow.eRender.value, DEVICE_STATE.ACTIVE.value)
    devices = []
    with warnings.catch_warnings():   # pycaw warns about unreadable optional device properties
        warnings.simplefilter("ignore")
        for i in range(col.GetCount()):
            devices.append(AudioUtilities.CreateDevice(col.Item(i)))
    return devices[pick_endpoint([d.FriendlyName for d in devices], device_name)].EndpointVolume
