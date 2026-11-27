"""Rig settings. Defaults live here; rig/config.json may override any of them."""
import json
from dataclasses import dataclass, fields
from pathlib import Path


@dataclass
class Config:
    gray_level: int = 128          # 0-255, background of every non-flash frame
    dot_level: int = 0             # 0-255, fixation dot
    dot_radius_deg: float = 0.3
    adapt_s: float = 120.0
    flash_count: int = 3
    flash_on_s: float = 0.2
    flash_interval_s: float = 5.0
    post_baseline_s: float = 30.0
    clock_sync_s: float = 10.0
    mw_debounce_s: float = 1.0
    stop_hold_s: float = 2.0
    gaze_gap_s: float = 2.0
    gaze_lost_s: float = 60.0
    default_minutes: int = 20
    audio_device: str | None = None   # substring of an output device name; None = WASAPI default
    system_volume: float | None = None   # Windows master volume (0-1) held during sessions; None = current
    bigscreen_settings: str = (r"C:\Program Files (x86)\Steam\steamapps\common"
                               r"\Bigscreen Beyond Driver\bin\beyond_settings.json")
    panel_flip_y: bool = True      # OpenVR overlay mouse y starts at the bottom


def load_config(path: Path) -> Config:
    if not path.exists():
        return Config()
    data = json.loads(path.read_text())
    unknown = set(data) - {f.name for f in fields(Config)}
    if unknown:
        raise ValueError(f"unknown config keys in {path}: {sorted(unknown)}")
    return Config(**data)
