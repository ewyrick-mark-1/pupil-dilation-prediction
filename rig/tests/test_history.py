import json

from pupilrig.history import recorded_status


def make_session(root, name, sha, events, session_json=True):
    d = root / name
    d.mkdir(parents=True)
    if session_json is True:
        (d / "session.json").write_text(json.dumps({"audio_sha256": sha}))
    elif session_json:
        (d / "session.json").write_text(session_json)
    if events is not None:
        rows = ["t_ns,event,detail"] + [f"1,{e},{x}" for e, x in events]
        (d / "events.csv").write_text("\n".join(rows) + "\n")


def test_complete_partial_and_unrecorded(tmp_path):
    make_session(tmp_path, "a", "A", [("state", "ADAPT"), ("audio_onset", ""), ("audio_end", ""),
                                      ("session_end", "audio_end")])
    make_session(tmp_path, "b", "B", [("audio_onset", ""), ("session_end", "manual")])
    make_session(tmp_path, "c", "C", [("state", "ADAPT"), ("session_end", "time_limit")])
    # time limit cut the story short: audio_stopped, never audio_end -> partial
    make_session(tmp_path, "d", "D", [("audio_onset", ""), ("audio_stopped", ""), ("session_end", "time_limit")])
    make_session(tmp_path, "e", "E", [("audio_onset", "")])   # crashed without session_end
    # story played to its end, then the headset was lost in the final baseline -> still complete
    make_session(tmp_path, "f", "F", [("audio_onset", ""), ("audio_end", ""), ("session_end", "vr_lost")])
    assert recorded_status(tmp_path) == {"A": "complete", "B": "partial", "D": "partial", "E": "partial",
                                         "F": "complete"}


def test_complete_wins_over_partial_in_any_order(tmp_path):
    make_session(tmp_path, "1", "A", [("audio_onset", ""), ("audio_end", ""), ("session_end", "audio_end")])
    make_session(tmp_path, "2", "A", [("audio_onset", ""), ("session_end", "manual")])
    make_session(tmp_path, "3", "B", [("audio_onset", ""), ("session_end", "manual")])
    make_session(tmp_path, "4", "B", [("audio_onset", ""), ("audio_end", ""), ("session_end", "time_limit")])
    assert recorded_status(tmp_path) == {"A": "complete", "B": "complete"}


def test_unreadable_sessions_are_skipped_with_a_warning(tmp_path, capsys):
    make_session(tmp_path, "bad_json", "X", [("audio_onset", "")], session_json="{not json")
    make_session(tmp_path, "no_events", "Y", None)
    make_session(tmp_path, "no_sha", "Z", [("audio_onset", "")], session_json="{}")
    make_session(tmp_path, "good", "G", [("audio_onset", ""), ("audio_end", ""), ("session_end", "audio_end")])
    assert recorded_status(tmp_path) == {"G": "complete"}
    out = capsys.readouterr().out
    assert out.count("warning") == 3
    for name in ("bad_json", "no_events", "no_sha"):
        assert name in out


def test_missing_sessions_dir(tmp_path):
    assert recorded_status(tmp_path / "nope") == {}
