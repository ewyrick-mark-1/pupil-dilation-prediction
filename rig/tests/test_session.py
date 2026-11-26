import pytest

from fakes import FakeAudio, FakeClock, FakeLog, FakeVR
from pupilrig.config import Config
from pupilrig.session import ADAPT, AUDIO, DONE, END_FLASH, POST_BASELINE, SELECT, SYNC_FLASH, Session

CFG = Config(adapt_s=1.0, flash_count=3, flash_on_s=0.2, flash_interval_s=1.0,
             post_baseline_s=1.0, clock_sync_s=10.0)


def make(audio=None, cfg=CFG):
    clock, vr, audio, log = FakeClock(), FakeVR(), audio or FakeAudio(), FakeLog()
    return Session(cfg, clock, vr, audio), clock, vr, audio, log


def run_for(session, clock, seconds, step=0.05):
    for _ in range(int(round(seconds / step))):
        clock.advance(step)
        session.tick()


def to_audio(s, clock, log, limit_s=5.0):
    s.start(log, "story.wav", limit_s)
    run_for(s, clock, 1.0 + 3.0 + 0.05)   # adapt + 3 flash intervals + one tick
    assert s.state == AUDIO


def test_start_enters_adapt_with_gray_and_clock_sync():
    s, clock, vr, audio, log = make()
    assert s.state == SELECT and not s.running
    s.start(log, "story.wav", 60)
    assert s.state == ADAPT and s.running
    assert vr.modes == ["gray"]
    assert log.names() == ["clock_sync", "state"]
    assert log.details("clock_sync") == [str(clock.wall_ns())]
    assert log.details("state") == [ADAPT]


def test_adapt_then_three_flashes_then_audio():
    s, clock, vr, audio, log = make()
    s.start(log, "story.wav", 60)
    run_for(s, clock, 1.0)
    assert s.state == SYNC_FLASH
    run_for(s, clock, 3.05)
    assert s.state == AUDIO and audio.played == "story.wav"
    assert log.details("flash_on") == ["0", "1", "2"]
    assert log.details("flash_off") == ["0", "1", "2"]
    assert vr.modes == ["gray", "white", "gray", "white", "gray", "white", "gray"]
    on = [e[0] for e in log.events if e[1] == "flash_on"]
    off = [e[0] for e in log.events if e[1] == "flash_off"]
    for a, b in zip(on, off):
        assert 0.15e9 <= b - a <= 0.25e9


def test_time_limit_then_post_baseline_then_done():
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log, limit_s=2.0)
    run_for(s, clock, 2.0)
    assert s.state == POST_BASELINE and audio.stops == 1 and s.end_reason == "time_limit"
    run_for(s, clock, 1.0)
    assert s.state == END_FLASH and s.running and not log.closed
    run_for(s, clock, 3.05)
    assert s.state == DONE and not s.running
    assert log.details("session_end") == ["time_limit"]
    assert log.closed and vr.modes[-1] == "saved"


def test_audio_end_ends_audio_phase():
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log)
    audio.finished = True
    s.tick()
    assert s.state == POST_BASELINE and s.end_reason == "audio_end"


def test_manual_stop_during_audio_skips_baseline():
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log)
    s.manual_stop()
    assert s.state == DONE and log.details("session_end") == ["manual"] and log.closed


def test_manual_stop_during_baseline_keeps_original_reason():
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log, limit_s=0.5)
    run_for(s, clock, 0.5)
    assert s.state == POST_BASELINE
    s.manual_stop()
    assert s.state == DONE and log.details("session_end") == ["time_limit"]
    assert "flash_on" not in log.names()[log.names().index("audio_phase_end"):]


def test_manual_stop_during_flash_turns_flash_off():
    s, clock, vr, audio, log = make()
    s.start(log, "story.wav", 60)
    run_for(s, clock, 1.1)
    assert vr.modes[-1] == "white"
    s.manual_stop()
    assert vr.modes[-1] == "saved" and s.state == DONE


def test_mind_wander_only_counts_during_audio():
    s, clock, vr, audio, log = make()
    s.start(log, "story.wav", 60)
    assert not s.mind_wander()
    run_for(s, clock, 4.05)
    assert s.mind_wander() and s.mind_wander()
    assert log.details("mind_wander") == ["1", "2"] and vr.haptics == 2


def test_audio_is_loaded_at_start_not_at_audio_onset():
    s, clock, vr, audio, log = make()
    s.start(log, "story.wav", 60)
    assert audio.loaded == "story.wav" and audio.played is None


def test_audio_load_failure_ends_session_immediately():
    s, clock, vr, audio, log = make(audio=FakeAudio(load_fail=RuntimeError("bad file")))
    s.start(log, "story.wav", 60)
    assert s.state == DONE and not s.running
    assert log.names() == ["clock_sync", "error", "state", "session_end"]
    assert log.details("session_end") == ["audio_error"]
    assert "bad file" in log.details("error")[0]
    assert audio.stops >= 1 and vr.modes == ["saved"] and log.closed


def test_audio_play_failure_ends_session():
    s, clock, vr, audio, log = make(audio=FakeAudio(fail=RuntimeError("no device")))
    s.start(log, "story.wav", 60)
    run_for(s, clock, 4.05)
    assert s.state == DONE
    assert log.details("session_end") == ["audio_error"]
    assert "no device" in log.details("error")[0]


def test_audio_error_during_playback_ends_session():
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log)
    audio.error = "device lost"
    s.tick()
    assert s.state == DONE and log.details("session_end") == ["audio_error"]


@pytest.mark.parametrize("reason", ["vr_lost", "gaze_lost", "crash"])
def test_end_reasons(reason):
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log)
    s.end(reason)
    assert s.state == DONE and log.details("session_end") == [reason] and audio.stops >= 1


def test_end_and_stop_are_noops_outside_a_running_session():
    s, clock, vr, audio, log = make()
    s.end("vr_lost")
    s.manual_stop()
    s.tick()
    assert s.state == SELECT and log.events == []
    to_audio(s, clock, log)
    s.end("manual")
    s.end("crash")
    assert log.details("session_end") == ["manual"]


def test_clock_sync_every_interval():
    s, clock, vr, audio, log = make(cfg=Config(adapt_s=100.0, clock_sync_s=10.0))
    s.start(log, "story.wav", 60)
    run_for(s, clock, 35.0, step=0.5)
    syncs = [e for e in log.events if e[1] == "clock_sync"]
    assert len(syncs) == 4
    assert all(int(d) == clock.wall0 + t for t, _, d in syncs)


class SavedModeFailsVR(FakeVR):
    def set_mode(self, mode):
        if mode == "saved":
            raise RuntimeError("compositor gone")
        super().set_mode(mode)


class StopFailsAudio(FakeAudio):
    def stop(self):
        raise OSError("device lost")


def test_end_survives_vr_set_mode_failure():
    clock, vr, audio, log = FakeClock(), SavedModeFailsVR(), FakeAudio(), FakeLog()
    s = Session(CFG, clock, vr, audio)
    to_audio(s, clock, log)
    s.end("vr_lost")
    assert s.state == DONE and log.details("session_end") == ["vr_lost"] and log.closed
    assert any("compositor gone" in d for d in log.details("error"))
    assert audio.stops >= 1


def test_manual_stop_survives_audio_stop_failure():
    s, clock, vr, audio, log = make(audio=StopFailsAudio())
    to_audio(s, clock, log)
    s.manual_stop()
    assert s.state == DONE and log.details("session_end") == ["manual"] and log.closed
    assert any("device lost" in d for d in log.details("error"))
    assert vr.modes[-1] == "saved"


def test_audio_phase_end_records_how_audio_ended():
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log, limit_s=0.5)
    run_for(s, clock, 0.5)
    assert log.details("audio_phase_end") == ["time_limit"]
    s.end("vr_lost")
    assert log.details("audio_phase_end") == ["time_limit"] and log.details("session_end") == ["vr_lost"]


def test_manual_stop_mid_flash_balances_flash_off():
    s, clock, vr, audio, log = make()
    s.start(log, "story.wav", 60)
    run_for(s, clock, 1.1)
    assert vr.modes[-1] == "white"
    s.manual_stop()
    assert log.details("flash_on") == ["0"] and log.details("flash_off") == ["0"]
    names = log.names()
    assert names.index("flash_off") < names.index("session_end")


def test_full_run_has_end_flashes_continuing_the_index():
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log, limit_s=2.0)
    run_for(s, clock, 2.0)
    assert s.state == POST_BASELINE
    run_for(s, clock, 1.0)
    assert s.state == END_FLASH
    run_for(s, clock, 3.05)
    assert s.state == DONE
    assert log.details("flash_on") == ["0", "1", "2", "3", "4", "5"]
    assert log.details("flash_off") == ["0", "1", "2", "3", "4", "5"]
    assert vr.modes == ["gray"] + ["white", "gray"] * 6 + ["saved"]
    assert log.details("state")[-3:] == [POST_BASELINE, END_FLASH, DONE]
    assert log.details("session_end") == ["time_limit"]
    on = [e[0] for e in log.events if e[1] == "flash_on"]
    off = [e[0] for e in log.events if e[1] == "flash_off"]
    for a, b in zip(on, off):
        assert 0.15e9 <= b - a <= 0.25e9
    end_flash_t0 = next(e[0] for e in log.events if e[1] == "state" and e[2] == END_FLASH)
    assert 0 <= on[3] - end_flash_t0 <= 0.1e9


def test_audio_end_reason_preserved_through_end_flashes():
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log)
    audio.finished = True
    s.tick()
    run_for(s, clock, 1.0 + 3.05)
    assert s.state == DONE and log.details("session_end") == ["audio_end"]
    assert log.details("flash_on") == ["0", "1", "2", "3", "4", "5"]


def test_manual_stop_during_end_flashes_keeps_reason_and_balances_flash():
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log, limit_s=0.5)
    run_for(s, clock, 0.5 + 1.0 + 0.1)
    assert s.state == END_FLASH and vr.modes[-1] == "white"
    s.manual_stop()
    assert s.state == DONE and log.details("session_end") == ["time_limit"]
    assert log.details("flash_on")[-1] == "3" and log.details("flash_off")[-1] == "3"
    assert vr.modes[-1] == "saved" and log.closed


@pytest.mark.parametrize("reason", ["vr_lost", "gaze_lost", "crash"])
def test_abnormal_end_during_post_baseline_skips_end_flashes(reason):
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log, limit_s=0.5)
    run_for(s, clock, 0.5)
    assert s.state == POST_BASELINE
    s.end(reason)
    assert s.state == DONE and log.details("session_end") == [reason]
    assert log.details("flash_on") == ["0", "1", "2"]


def test_abnormal_end_during_end_flashes_is_immediate():
    s, clock, vr, audio, log = make()
    to_audio(s, clock, log, limit_s=0.5)
    run_for(s, clock, 0.5 + 1.0 + 0.1)
    assert s.state == END_FLASH
    s.end("gaze_lost")
    assert s.state == DONE and log.details("session_end") == ["gaze_lost"]
