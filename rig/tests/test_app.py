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
    folder, log = open_session(tmp_path / "sessions", clock, Config(), audio, tmp_path, 20, "2.7.4",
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
    folder, log = open_session(tmp_path / "sessions", FakeClock(), Config(), audio, tmp_path / "stimuli",
                               20, "x", {})
    log.close()
    info = json.loads((folder / "session.json").read_text())
    assert info["audio_file"] == "naturalstories_01.wav"
    assert info["audio_path"] == "naturalstories/naturalstories_01.wav"
