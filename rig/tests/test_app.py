import hashlib
import json

from fakes import FakeClock
from pupilrig.app import find_stimuli, open_session
from pupilrig.config import Config
from pupilrig.gaze_reader import EYE_COLUMNS, FMT


def test_find_stimuli_filters_and_sorts(tmp_path):
    for n in ["b.mp3", "a.WAV", "notes.txt", "c.flac"]:
        (tmp_path / n).write_bytes(b"x")
    assert [p.name for p in find_stimuli(tmp_path)] == ["a.WAV", "b.mp3", "c.flac"]


def test_open_session_writes_metadata_and_log(tmp_path):
    audio = tmp_path / "story.wav"
    audio.write_bytes(b"abc")
    clock = FakeClock()
    folder, log = open_session(tmp_path / "sessions", clock, Config(), audio, 20, "2.7.4")
    log.close()
    assert folder.parent == tmp_path / "sessions"
    info = json.loads((folder / "session.json").read_text())
    assert info["audio_file"] == "story.wav"
    assert info["audio_sha256"] == hashlib.sha256(b"abc").hexdigest()
    assert info["session_minutes"] == 20 and info["gray_level"] == 128
    assert info["shm_format"] == FMT and info["steamvr"] == "2.7.4"
    assert info["start_wall_ns"] == clock.wall_ns() and info["start_perf_ns"] == clock.now_ns()
    assert info["config"]["adapt_s"] == 120.0
    assert (folder / "eye.csv").read_text().splitlines()[0] == ",".join(EYE_COLUMNS)
