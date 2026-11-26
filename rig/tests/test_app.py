import hashlib
import json
import sys

from fakes import FakeClock
from pupilrig.app import FrameTracker, ProblemTracker, find_stimuli, open_session
from pupilrig.config import Config
from pupilrig.gaze_reader import EYE_COLUMNS, FMT


def test_find_stimuli_filters_and_sorts(tmp_path):
    for n in ["b.mp3", "a.WAV", "notes.txt", "c.flac"]:
        (tmp_path / n).write_bytes(b"x")
    assert [p.name for p in find_stimuli(tmp_path)] == ["a.WAV", "b.mp3", "c.flac"]


def test_find_stimuli_is_recursive_and_sorted_by_relative_path(tmp_path):
    for n in ["z.wav", "Beta/b.wav", "alpha/a.mp3", "alpha/sub/c.flac", "alpha/x.TextGrid"]:
        f = tmp_path / n
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"x")
    got = [p.relative_to(tmp_path).as_posix() for p in find_stimuli(tmp_path)]
    assert got == ["alpha/a.mp3", "alpha/sub/c.flac", "Beta/b.wav", "z.wav"]


def test_open_session_writes_metadata_and_log(tmp_path):
    audio = tmp_path / "story.wav"
    audio.write_bytes(b"abc")
    clock = FakeClock()
    folder, log = open_session(tmp_path / "sessions", clock, Config(bigscreen_settings=str(tmp_path / "none.json")),
                                 audio, tmp_path, 20, "2.7.4",
                                 {"display_frequency_hz": 90.0, "seconds_from_vsync_to_photons": 0.011})
    log.close()
    assert folder.parent == tmp_path / "sessions"
    info = json.loads((folder / "session.json").read_text())
    assert info["audio_file"] == "story.wav" and info["audio_path"] == "story.wav"
    assert info["audio_sha256"] == hashlib.sha256(b"abc").hexdigest()
    assert info["session_minutes"] == 20 and info["gray_level"] == 128
    assert info["shm_format"] == FMT and info["steamvr"] == "2.7.4"
    assert info["start_wall_ns"] == clock.wall_ns() and info["start_perf_ns"] == clock.now_ns()
    assert info["display_timing"] == {"display_frequency_hz": 90.0, "seconds_from_vsync_to_photons": 0.011}
    assert info["python"] == sys.version
    assert info["config"]["adapt_s"] == 120.0
    assert (folder / "eye.csv").read_text().splitlines()[0] == ",".join(EYE_COLUMNS)


def test_frame_tracker_logs_mode_changes_once_shown():
    ft = FrameTracker()
    assert ft.observe(None, "gray", 1, True) == [(1, "frame_shown", "gray")]
    assert ft.observe(None, "gray", 2, True) == []
    assert ft.observe(None, "white", 3, True) == [(3, "frame_shown", "white")]


def test_frame_tracker_does_not_confirm_a_refused_frame():
    ft = FrameTracker()
    ft.observe(None, "gray", 1, True)
    assert ft.observe("DoNotHaveFocus", "white", 2, True) == [(2, "vr_frame_error", "DoNotHaveFocus")]
    assert ft.observe("DoNotHaveFocus", "white", 3, True) == []
    assert ft.observe(None, "white", 4, True) == [(4, "vr_frame_ok", ""), (4, "frame_shown", "white")]


def test_frame_tracker_silent_when_not_running_and_restarts_per_session():
    ft = FrameTracker()
    assert ft.observe("err", "gray", 1, False) == []
    assert ft.observe(None, "gray", 2, False) == []
    assert ft.observe(None, "gray", 3, True) == [(3, "frame_shown", "gray")]


def test_problem_tracker_logs_start_change_and_clear():
    pt = ProblemTracker("input_problem", "input_ok")
    assert pt.observe(None, 1, True) == []
    assert pt.observe("inactive", 2, True) == [(2, "input_problem", "inactive")]
    assert pt.observe("inactive", 3, True) == []
    assert pt.observe("InputError", 4, True) == [(4, "input_problem", "InputError")]
    assert pt.observe(None, 5, True) == [(5, "input_ok", "")]
    assert pt.observe(None, 6, True) == []


def test_problem_tracker_silent_when_not_running_and_restarts_per_session():
    pt = ProblemTracker("input_problem", "input_ok")
    assert pt.observe("inactive", 1, False) == []
    assert pt.observe(None, 2, False) == []
    assert pt.observe("inactive", 3, True) == [(3, "input_problem", "inactive")]
    assert pt.observe("inactive", 4, False) == []
    assert pt.observe("inactive", 5, True) == [(5, "input_problem", "inactive")]


def test_add_session_info_merges_into_session_json(tmp_path):
    from pupilrig.app import add_session_info
    (tmp_path / "session.json").write_text(json.dumps({"a": 1}))
    add_session_info(tmp_path, {"audio": {"device": "X"}})
    assert json.loads((tmp_path / "session.json").read_text()) == {"a": 1, "audio": {"device": "X"}}


def test_open_session_records_audio_path_relative_to_stimuli(tmp_path):
    audio = tmp_path / "stimuli" / "naturalstories" / "naturalstories_01.wav"
    audio.parent.mkdir(parents=True)
    audio.write_bytes(b"abc")
    folder, log = open_session(tmp_path / "sessions", FakeClock(), Config(bigscreen_settings=str(tmp_path / "none.json")),
                               audio, tmp_path / "stimuli",
                               20, "x", {})
    log.close()
    info = json.loads((folder / "session.json").read_text())
    assert info["audio_file"] == "naturalstories_01.wav"
    assert info["audio_path"] == "naturalstories/naturalstories_01.wav"


BIGSCREEN_FULL = {
    "refresh_rate": 90, "brightness": 80, "ipd_mm": 63.5, "overdrive": True, "secret_top": "x",
    "eyetracking": {
        "et_enabled": True, "et_smoothing_enabled": False, "et_smoothing_intensity": 0.5,
        "et_blink_mode": 1, "et_left_eye_enabled": True, "et_right_eye_enabled": True,
        "et_use_cpu": False, "et_selected_model": "m1", "et_publish_memmap": True,
        "et_require_steamvr_presence": False,
        "et_user_token": "SECRET-TOKEN-123", "et_other": 5,
    },
}


def test_read_bigscreen_whitelists_and_never_copies_token(tmp_path):
    from pupilrig.app import read_bigscreen
    f = tmp_path / "beyond_settings.json"
    f.write_text(json.dumps(BIGSCREEN_FULL))
    out = read_bigscreen(f)
    assert out == {"refresh_rate": 90, "brightness": 80, "ipd_mm": 63.5, "overdrive": True,
                   "et_enabled": True, "et_smoothing_enabled": False, "et_smoothing_intensity": 0.5,
                   "et_blink_mode": 1, "et_left_eye_enabled": True, "et_right_eye_enabled": True,
                   "et_use_cpu": False, "et_selected_model": "m1", "et_publish_memmap": True,
                   "et_require_steamvr_presence": False}
    assert "SECRET-TOKEN-123" not in json.dumps(out)


def test_read_bigscreen_records_only_keys_present(tmp_path):
    from pupilrig.app import read_bigscreen
    f = tmp_path / "b.json"
    f.write_text(json.dumps({"brightness": 50, "eyetracking": {"et_enabled": True, "et_user_token": "T"}}))
    assert read_bigscreen(f) == {"brightness": 50, "et_enabled": True}
    f.write_text(json.dumps({"brightness": 50, "eyetracking": None}))
    assert read_bigscreen(f) == {"brightness": 50}


def test_read_bigscreen_error_never_raises_and_never_leaks(tmp_path):
    from pupilrig.app import read_bigscreen
    out = read_bigscreen(tmp_path / "missing.json")
    assert list(out) == ["error"] and out["error"]
    bad = tmp_path / "bad.json"
    bad.write_text('{"eyetracking": {"et_user_token": "SECRET-TOKEN-123"')   # truncated
    out = read_bigscreen(bad)
    assert list(out) == ["error"] and "SECRET-TOKEN-123" not in out["error"]
    bad.write_text("[1, 2]")
    assert list(read_bigscreen(bad)) == ["error"]


def test_bigscreen_warnings(tmp_path):
    from pupilrig.app import bigscreen_warnings
    from pupilrig.app import BIGSCREEN_ET, BIGSCREEN_TOP
    full = {k: 1 for k in BIGSCREEN_TOP + BIGSCREEN_ET} | {"et_smoothing_enabled": False}
    assert bigscreen_warnings(full) == []
    assert any("smoothing" in w for w in bigscreen_warnings(full | {"et_smoothing_enabled": True}))
    assert bigscreen_warnings({"error": "nope"}) == ["warning: could not read Bigscreen settings: nope"]


def test_bigscreen_warnings_name_missing_keys():
    from pupilrig.app import BIGSCREEN_ET, BIGSCREEN_TOP, bigscreen_warnings
    partial = {k: 0 for k in BIGSCREEN_TOP + BIGSCREEN_ET if k not in ("ipd_mm", "et_blink_mode")}
    out = bigscreen_warnings(partial)
    assert len(out) == 1 and "ipd_mm" in out[0] and "et_blink_mode" in out[0]


def test_open_session_does_not_repeat_startup_warnings(tmp_path, capsys):
    audio = tmp_path / "a.wav"
    audio.write_bytes(b"abc")
    folder, log = open_session(tmp_path / "sessions", FakeClock(),
                               Config(bigscreen_settings=str(tmp_path / "gone.json")), audio, tmp_path, 20, "x", {})
    log.close()
    assert "warning" not in capsys.readouterr().out


def test_open_session_records_bigscreen_settings(tmp_path):
    src = tmp_path / "beyond_settings.json"
    src.write_text(json.dumps(BIGSCREEN_FULL))
    audio = tmp_path / "story.wav"
    audio.write_bytes(b"abc")
    folder, log = open_session(tmp_path / "sessions", FakeClock(), Config(bigscreen_settings=str(src)),
                               audio, tmp_path, 20, "x", {})
    log.close()
    text = (folder / "session.json").read_text()
    info = json.loads(text)
    assert info["bigscreen"]["refresh_rate"] == 90 and info["bigscreen"]["et_smoothing_enabled"] is False
    assert "SECRET-TOKEN-123" not in text and "et_user_token" not in text


def test_open_session_records_bigscreen_error(tmp_path):
    audio = tmp_path / "story.wav"
    audio.write_bytes(b"abc")
    folder, log = open_session(tmp_path / "sessions", FakeClock(),
                               Config(bigscreen_settings=str(tmp_path / "gone.json")),
                               audio, tmp_path, 20, "x", {})
    log.close()
    assert list(json.loads((folder / "session.json").read_text())["bigscreen"]) == ["error"]
