import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "pupil_player", Path(__file__).resolve().parent.parent / "tools" / "pupil_player.py")
player = importlib.util.module_from_spec(spec)
spec.loader.exec_module(player)


def _put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return player._sha256(path)


def test_resolve_audio_prefers_audio_path(tmp_path):
    _put(tmp_path / "ns" / "a.wav", b"x")
    sha = _put(tmp_path / "other" / "a.wav", b"x")
    info = {"audio_file": "a.wav", "audio_path": "other/a.wav", "audio_sha256": sha}
    assert player.resolve_audio(info, tmp_path) == tmp_path / "other" / "a.wav"


def test_resolve_audio_falls_back_to_search_for_old_sessions(tmp_path, capsys):
    sha = _put(tmp_path / "ns" / "a.wav", b"x")
    assert player.resolve_audio({"audio_file": "a.wav", "audio_sha256": sha}, tmp_path) == tmp_path / "ns" / "a.wav"
    assert player.resolve_audio({"audio_file": "gone.wav", "audio_sha256": sha}, tmp_path) is None
    moved = {"audio_file": "a.wav", "audio_path": "x/a.wav", "audio_sha256": sha}
    assert player.resolve_audio(moved, tmp_path) == tmp_path / "ns" / "a.wav"
    assert "x/a.wav is missing" in capsys.readouterr().out


def test_resolve_audio_never_pairs_a_same_named_different_file(tmp_path, capsys):
    _put(tmp_path / "corpus1" / "a.wav", b"other recording")
    sha = _put(tmp_path / "corpus2" / "a.wav", b"the one played")
    assert player.resolve_audio({"audio_file": "a.wav", "audio_sha256": sha}, tmp_path) == tmp_path / "corpus2" / "a.wav"
    assert "corpus1" in capsys.readouterr().out
    (tmp_path / "corpus2" / "a.wav").unlink()
    assert player.resolve_audio({"audio_file": "a.wav", "audio_sha256": sha}, tmp_path) is None


def test_resolve_audio_name_with_glob_characters(tmp_path):
    sha = _put(tmp_path / "ns" / "take[1].wav", b"x")
    assert player.resolve_audio({"audio_file": "take[1].wav", "audio_sha256": sha}, tmp_path) == tmp_path / "ns" / "take[1].wav"


def test_find_textgrid_beside_audio_then_old_layout(tmp_path):
    audio = tmp_path / "s.wav"
    audio.write_bytes(b"x")
    assert player.find_textgrid(audio, "s.wav") is None
    (tmp_path / "s.TextGrid").write_text("x")
    assert player.find_textgrid(audio, "s.wav") == tmp_path / "s.TextGrid"
    assert player.find_textgrid(None, "naturalstories_03.wav") == player.NS_AUDIO / "3_aligned.TextGrid"
