import json

import pytest

from pupilrig.clock import Clock
from pupilrig.config import Config, load_config


def test_clock_is_monotonic_ns():
    c = Clock()
    a, b = c.now_ns(), c.now_ns()
    assert isinstance(a, int) and b >= a


def test_wall_clock_is_unix_ns():
    assert Clock().wall_ns() > 1_700_000_000 * 10**9


def test_defaults_when_no_file(tmp_path):
    cfg = load_config(tmp_path / "config.json")
    assert cfg == Config()
    assert cfg.adapt_s == 120.0 and cfg.flash_count == 3 and cfg.post_baseline_s == 30.0


def test_file_overrides_defaults(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"gray_level": 100, "adapt_s": 10}))
    cfg = load_config(p)
    assert cfg.gray_level == 100 and cfg.adapt_s == 10 and cfg.flash_count == 3


def test_unknown_key_rejected(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"grey_level": 100}))
    with pytest.raises(ValueError, match="grey_level"):
        load_config(p)


def test_audio_device_setting(tmp_path):
    assert Config().audio_device is None
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"audio_device": "Beyond"}))
    assert load_config(p).audio_device == "Beyond"


def test_bigscreen_settings_default_path():
    assert Config().bigscreen_settings == (r"C:\Program Files (x86)\Steam\steamapps\common"
                                           r"\Bigscreen Beyond Driver\bin\beyond_settings.json")
