import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "pupil_player", Path(__file__).resolve().parent.parent / "tools" / "pupil_player.py")
player = importlib.util.module_from_spec(spec)
spec.loader.exec_module(player)


def test_resolve_audio_prefers_audio_path(tmp_path):
    (tmp_path / "ns").mkdir()
    (tmp_path / "ns" / "a.wav").write_bytes(b"x")
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "a.wav").write_bytes(b"x")
    info = {"audio_file": "a.wav", "audio_path": "other/a.wav"}
    assert player.resolve_audio(info, tmp_path) == tmp_path / "other" / "a.wav"


def test_resolve_audio_falls_back_to_recursive_search_for_old_sessions(tmp_path):
    (tmp_path / "ns").mkdir()
    (tmp_path / "ns" / "a.wav").write_bytes(b"x")
    assert player.resolve_audio({"audio_file": "a.wav"}, tmp_path) == tmp_path / "ns" / "a.wav"
    assert player.resolve_audio({"audio_file": "gone.wav"}, tmp_path) is None
    assert player.resolve_audio({"audio_file": "a.wav", "audio_path": "x/a.wav"}, tmp_path) == tmp_path / "ns" / "a.wav"


def test_find_textgrid_beside_audio_then_old_layout(tmp_path):
    audio = tmp_path / "s.wav"
    audio.write_bytes(b"x")
    assert player.find_textgrid(audio, "s.wav") is None
    (tmp_path / "s.TextGrid").write_text("x")
    assert player.find_textgrid(audio, "s.wav") == tmp_path / "s.TextGrid"
    assert player.find_textgrid(None, "naturalstories_03.wav") == player.NS_AUDIO / "3_aligned.TextGrid"
