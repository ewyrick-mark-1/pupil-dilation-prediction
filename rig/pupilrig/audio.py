"""Audio playback with onset stamped at the time the first buffer reaches the DAC."""
import sys
import time

import sounddevice as sd
import soundfile as sf


def dac_onset_ns(now_ns, current_time, dac_time):
    """Convert PortAudio's DAC time for the first buffer to the rig clock."""
    if current_time <= 0 or dac_time <= 0:
        return now_ns, "callback_time"
    return now_ns + round((dac_time - current_time) * 1e9), "dac"


def pick_output_device(devices, hostapis, wanted):
    """Index of the output device to use, or None for sounddevice's default.

    wanted: case-insensitive substring of a device name. Among matches, a WASAPI one wins.
    No wanted: WASAPI's default output device if that host API exists. Raises ValueError when
    `wanted` matches no output device."""
    wasapi = next((i for i, h in enumerate(hostapis) if "WASAPI" in h["name"]), None)
    if wanted:
        matches = [i for i, d in enumerate(devices)
                   if d["max_output_channels"] > 0 and wanted.lower() in d["name"].lower()]
        if not matches:
            raise ValueError(f"no audio output device matching {wanted!r}")
        return next((i for i in matches if devices[i]["hostapi"] == wasapi), matches[0])
    if wasapi is not None and hostapis[wasapi]["default_output_device"] >= 0:
        return hostapis[wasapi]["default_output_device"]
    return None


class AudioPlayer:
    def __init__(self, clock, device_name=None):
        self._clock = clock
        self._device_name = device_name
        self._device = None
        self._extra = None
        self.info = {}   # device / host API / rate / channels, for session.json
        self._stream = None
        self._data = None
        self._loaded = None
        self._pos = 0
        self._on_event = None
        self._onset_logged = False
        self._stopping = False
        self.finished = False
        self.error = None

    def load(self, path):
        """Decode the whole file and check the output device accepts it. Raises on failure.
        Call well before play(): decoding takes seconds and must not stall the render loop."""
        # Whole file in memory as int16: ~320 MB for 30 min stereo 44.1 kHz.
        data, samplerate = sf.read(str(path), dtype="int16", always_2d=True)
        devices, hostapis = sd.query_devices(), sd.query_hostapis()
        device = pick_output_device(devices, hostapis, self._device_name)
        info = devices[device if device is not None else sd.default.device[1]]
        self.info = {"device": info["name"], "host_api": hostapis[info["hostapi"]]["name"],
                     "samplerate": samplerate, "channels": data.shape[1]}
        # Shared-mode WASAPI only takes the device's mix rate unless it may convert.
        extra = sd.WasapiSettings(auto_convert=True) if "WASAPI" in self.info["host_api"] else None
        sd.check_output_settings(device=device, samplerate=samplerate, channels=data.shape[1],
                                 dtype="int16", extra_settings=extra)
        self._device, self._extra = device, extra
        self._loaded = data, samplerate

    def play(self, on_event):
        if self._loaded is None:
            raise RuntimeError("play() before load()")
        data, samplerate = self._loaded
        self._prepare(data, on_event)
        self._stream = sd.OutputStream(samplerate=samplerate, channels=data.shape[1], dtype="int16",
                                       device=self._device, extra_settings=self._extra,
                                       callback=self._callback, finished_callback=self._finished_cb)
        self._stream.start()
        on_event(self._clock.now_ns(), "audio_stream", f"latency={self._stream.latency}")

    def stop(self):
        if self._stream is None:
            return
        self._stopping = True
        stream, self._stream = self._stream, None   # released first so a failed stop() isn't retried forever
        try:
            stream.stop()
        finally:
            stream.close()

    def _prepare(self, data, on_event):
        self._data, self._pos, self._on_event = data, 0, on_event
        self._onset_logged = self._stopping = self.finished = False
        self.error = None

    def _callback(self, out, frames, time_info, status):
        try:
            now = self._clock.now_ns()
            if status:
                self._on_event(now, "audio_status", str(status))
            if not self._onset_logged:
                self._onset_logged = True
                t, source = dac_onset_ns(now, time_info.currentTime, time_info.outputBufferDacTime)
                self._on_event(t, "audio_onset", source)
            chunk = self._data[self._pos:self._pos + frames]
            n = len(chunk)
            out[:n] = chunk
            out[n:] = 0
            self._pos += n
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"
            raise sd.CallbackAbort from e
        if n < frames:
            raise sd.CallbackStop

    def _finished_cb(self):
        name = "audio_error" if self.error else "audio_stopped" if self._stopping else "audio_end"
        self._on_event(self._clock.now_ns(), name, self.error or "")
        self.finished = True   # after logging, so the main thread can't tear down the log first


if __name__ == "__main__":
    # Manual check: python -m pupilrig.audio path/to/file.wav  (plays up to 10 s)
    from .clock import Clock

    clock = Clock()
    t0 = clock.now_ns()
    player = AudioPlayer(clock)
    player.load(sys.argv[1])
    print(player.info)
    player.play(lambda t, name, detail: print(f"{(t - t0) / 1e6:10.2f} ms  {name} {detail}"))
    try:
        while not player.finished and clock.now_ns() - t0 < 10e9:
            time.sleep(0.05)
    finally:
        player.stop()
