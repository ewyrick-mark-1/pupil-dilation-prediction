from types import SimpleNamespace

import numpy as np
import pytest
import sounddevice as sd

from fakes import FakeClock
from pupilrig.audio import AudioPlayer, dac_onset_ns


def test_dac_onset_adds_output_latency():
    assert dac_onset_ns(1_000_000_000, 10.0, 10.025) == (1_025_000_000, "dac")


def test_dac_onset_falls_back_when_host_api_reports_zero():
    assert dac_onset_ns(5, 0.0, 0.0) == (5, "callback_time")


def make_player(n_frames, channels=2):
    clock = FakeClock()
    clock.advance(1.0)
    events = []
    p = AudioPlayer(clock)
    data = np.arange(n_frames * channels, dtype=np.int16).reshape(n_frames, channels)
    p._prepare(data, lambda t, name, detail: events.append((t, name, detail)))
    return p, data, events


TI = SimpleNamespace(currentTime=2.0, outputBufferDacTime=2.03)


def test_callback_copies_audio_and_logs_onset_once():
    p, data, events = make_player(10)
    out = np.empty((4, 2), np.int16)
    p._callback(out, 4, TI, sd.CallbackFlags())
    assert (out == data[:4]).all()
    p._callback(out, 4, TI, sd.CallbackFlags())
    assert (out == data[4:8]).all()
    assert events == [(1_030_000_000, "audio_onset", "dac")]


def test_callback_pads_and_stops_at_end():
    p, data, events = make_player(6)
    out = np.empty((4, 2), np.int16)
    p._callback(out, 4, TI, sd.CallbackFlags())
    with pytest.raises(sd.CallbackStop):
        p._callback(out, 4, TI, sd.CallbackFlags())
    assert (out[:2] == data[4:6]).all() and (out[2:] == 0).all()


def test_finished_callback_distinguishes_end_from_stop():
    p, _, events = make_player(4)
    p._finished_cb()
    assert p.finished and events[-1][1] == "audio_end"
    p, _, events = make_player(4)
    p._stopping = True
    p._finished_cb()
    assert events[-1][1] == "audio_stopped"


def test_finished_callback_after_failure_logs_audio_error():
    p, _, events = make_player(4)
    p.error = "TypeError: boom"
    p._finished_cb()
    assert events[-1][1] == "audio_error"
    assert p.finished


def test_callback_exception_sets_error():
    p, _, events = make_player(4)
    p._data = None   # force a failure inside the callback
    with pytest.raises(sd.CallbackAbort):
        p._callback(np.empty((4, 2), np.int16), 4, TI, sd.CallbackFlags())
    assert p.error and "TypeError" in p.error


def test_stop_without_stream_is_noop():
    AudioPlayer(FakeClock()).stop()


def test_stop_is_idempotent_when_stream_stop_fails():
    class BadStream:
        closed = False

        def stop(self):
            raise RuntimeError("stop failed")

        def close(self):
            self.closed = True

    p = AudioPlayer(FakeClock())
    s = p._stream = BadStream()
    with pytest.raises(RuntimeError):
        p.stop()
    assert s.closed
    p.stop()   # stream already released: no-op
