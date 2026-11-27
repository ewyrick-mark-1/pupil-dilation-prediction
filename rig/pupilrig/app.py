"""Main loop: startup checks, the start panel, then one session. Run with `python -m pupilrig` from rig/."""
import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from .buttons import EdgeDebouncer, HoldDetector
from .clock import Clock
from .config import load_config
from .event_log import EventLog
from .gaze_reader import (EYE_COLUMNS, FMT, NAME, GazeReader, GazeSourceMissing,
                          SharedMemoryView, check_samples, collect)
from .history import recorded_status
from .selector import Selector
from .session import AUDIO, DONE, SELECT, Session
from .volume import VolumeLock, open_endpoint

RIG_DIR = Path(__file__).resolve().parent.parent
AUDIO_EXTS = {".wav", ".flac", ".mp3", ".ogg"}
VOLUME_CHECK_NS = 1_000_000_000


def find_stimuli(folder):
    """Audio files anywhere under folder, sorted by path relative to it (case-insensitive)."""
    return sorted((p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXTS),
                  key=lambda p: p.relative_to(folder).as_posix().lower())


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


BIGSCREEN_TOP = ("refresh_rate", "brightness", "ipd_mm", "overdrive")
BIGSCREEN_ET = ("et_enabled", "et_smoothing_enabled", "et_smoothing_intensity", "et_blink_mode",
                "et_left_eye_enabled", "et_right_eye_enabled", "et_use_cpu", "et_selected_model",
                "et_publish_memmap", "et_require_steamvr_presence")


def read_bigscreen(path):
    """Whitelisted eye-tracking settings from Bigscreen's beyond_settings.json, or {"error": ...}.
    The file also holds an auth token (et_user_token): only the keys above are ever copied."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("top level is not an object")
        et = data.get("eyetracking")
        et = et if isinstance(et, dict) else {}
        out = {k: data[k] for k in BIGSCREEN_TOP if k in data}
        out.update({k: et[k] for k in BIGSCREEN_ET if k in et})
        return out
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"[:300]}


def bigscreen_warnings(settings):
    out = []
    if "error" in settings:
        out.append(f"warning: could not read Bigscreen settings: {settings['error']}")
        return out
    missing = [k for k in BIGSCREEN_TOP + BIGSCREEN_ET if k not in settings]
    if missing:
        out.append(f"warning: Bigscreen settings file lacks {', '.join(missing)} "
                   "(format changed?); session.json will not record them.")
    if settings.get("et_smoothing_enabled"):
        out.append("warning: Bigscreen eye-tracking smoothing is ON; it adds unmeasured lag to the pupil data.")
    return out


def _rig_commit():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=RIG_DIR, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def open_session(sessions_dir, clock, cfg, audio_path, stimuli_dir, minutes, steamvr, display_timing):
    start_wall, start_perf = clock.wall_ns(), clock.now_ns()
    folder = sessions_dir / datetime.fromtimestamp(start_wall / 1e9).strftime("%Y-%m-%d_%H%M%S")
    folder.mkdir(parents=True)
    bigscreen = read_bigscreen(cfg.bigscreen_settings)   # warnings were printed at startup
    info = {
        "audio_file": audio_path.name, "audio_path": audio_path.relative_to(stimuli_dir).as_posix(),
        "audio_sha256": _sha256(audio_path),
        "session_minutes": minutes, "gray_level": cfg.gray_level, "config": asdict(cfg),
        "rig_commit": _rig_commit(), "python": sys.version, "steamvr": steamvr, "display_timing": display_timing,
        "bigscreen": bigscreen,
        "shm_name": NAME, "shm_format": FMT,
        "start_wall_ns": start_wall, "start_perf_ns": start_perf,
    }
    (folder / "session.json").write_text(json.dumps(info, indent=2))
    return folder, EventLog(folder, EYE_COLUMNS)


def add_session_info(folder, extra):
    path = folder / "session.json"
    info = json.loads(path.read_text())
    info.update(extra)
    path.write_text(json.dumps(info, indent=2))


class FrameTracker:
    """Turns per-frame compositor results into events. flash_on/flash_off are stamped when the
    session asks for a mode; frame_shown is stamped when a frame in that mode was accepted."""

    def __init__(self):
        self._err = None
        self._shown = None

    def observe(self, err, mode, t_ns, running):
        """Returns [(t_ns, name, detail)]. Silent (and forgetful) while no session is running."""
        out = []
        if not running:
            self._err = self._shown = None
            return out
        if err is not None:
            if err != self._err:
                out.append((t_ns, "vr_frame_error", err))
        else:
            if self._err is not None:
                out.append((t_ns, "vr_frame_ok", ""))
            if mode != self._shown:
                self._shown = mode
                out.append((t_ns, "frame_shown", mode))
        self._err = err
        return out


class ProblemTracker:
    """Logs a problem string when it starts or changes, and `ok_name` when it clears."""

    def __init__(self, problem_name, ok_name):
        self._names = (problem_name, ok_name)
        self._problem = None

    def observe(self, problem, t_ns, running):
        """Returns [(t_ns, name, detail)]. Silent (and forgetful) while no session is running."""
        out = []
        if not running:
            self._problem = None
            return out
        if problem is not None:
            if problem != self._problem:
                out.append((t_ns, self._names[0], problem))
        elif self._problem is not None:
            out.append((t_ns, self._names[1], ""))
        self._problem = problem
        return out


def _gaze_warning(reader, now):
    if reader.latest is None or now - reader.last_change_ns > 2e9:
        return "No eye data - is the headset on and Bigscreen running?"
    if reader.latest[2] != 1:
        return "Eye tracking not valid - check headset fit."
    return ""


def _check_input(vr, clock, warning):
    """Console warning if controller input is inactive/erroring after ~1 s of frames."""
    end = clock.now_ns() + int(1e9)
    while clock.now_ns() < end:
        vr.frame()
        vr.buttons()
    if vr.input_problem:
        print(f"{warning} [{vr.input_problem}]")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pupilrig")
    ap.add_argument("--config", type=Path, default=RIG_DIR / "config.json")
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    clock = Clock()

    try:
        view = SharedMemoryView()
    except GazeSourceMissing as e:
        print(f"error: {e}")
        return 1
    problems = check_samples(collect(view, clock, 2.0), clock.wall_ns() // 1_000_000)
    if problems:
        print("error: eye data failed the startup check (has Bigscreen's layout changed?):")
        for p in problems:
            print(f"  - {p}")
        print(f"  last raw sample: {view.read().hex()}")
        return 1

    for w in bigscreen_warnings(read_bigscreen(cfg.bigscreen_settings)):
        print(w)
    if cfg.system_volume is None:
        print("warning: system_volume is not set in config.json, so each session locks Windows' volume "
              "at whatever it is when Start is pressed. Set it (0-1) to keep sessions identical.")

    from .audio import AudioPlayer
    from .vr import INPUT_WARNING, VR, VRUnavailable
    try:
        vr = VR(cfg)
    except VRUnavailable as e:
        print(f"error: {e}")
        return 1

    stimuli_dir = RIG_DIR / "stimuli"
    files = find_stimuli(stimuli_dir)
    reader = GazeReader(view, clock, gap_s=cfg.gaze_gap_s)
    audio = AudioPlayer(clock, cfg.audio_device)
    session = Session(cfg, clock, vr, audio)
    reader.start()

    try:
        recorded = recorded_status(RIG_DIR / "sessions")
        selector = Selector([p.relative_to(stimuli_dir).as_posix() for p in files],
                            minutes=cfg.default_minutes,
                            statuses=[recorded.get(_sha256(p)) for p in files])
        mw = EdgeDebouncer(int(cfg.mw_debounce_s * 1e9))
        hold = HoldDetector(int(cfg.stop_hold_s * 1e9))
        prev_mw = False
        volume, next_volume_check = None, 0
        frames = FrameTracker()
        inputs = ProblemTracker("input_problem", "input_ok")
        _check_input(vr, clock, INPUT_WARNING)
        vr.show_panel(selector.render())

        while True:
            now = clock.now_ns()
            events = vr.poll()
            if any(e[0] == "quit" for e in events):
                session.end("vr_lost")
                break

            if session.running:
                for e in events:
                    if e[0] == "vr_event":
                        session.log.event(clock.now_ns(), "vr_event", e[1])

            if session.state == SELECT:
                for e in events:
                    if e[0] != "click":
                        continue
                    if selector.click(e[1], e[2]):
                        path = files[selector.selected]
                        folder, log = open_session(RIG_DIR / "sessions", clock, cfg, path,
                                                   stimuli_dir,
                                                   selector.minutes, vr.runtime_version(),
                                                   vr.display_timing())
                        print(f"session folder: {folder}")
                        reader.set_sink(log.eye, log.event)
                        vr.hide_panel()
                        session.start(log, path, selector.minutes * 60)
                        extra = {"audio": audio.info}
                        if session.running:
                            try:
                                volume = VolumeLock(open_endpoint(audio.info["device"]), cfg.system_volume)
                                extra["system_volume"] = volume.apply()
                                session.log.event(clock.now_ns(), "system_volume", f"{volume.target:.3f}")
                            except Exception as e:
                                volume = None
                                msg = f"{type(e).__name__}: {e}"
                                extra["system_volume"] = {"error": msg}
                                session.end("audio_error", f"system volume: {msg}")
                        add_session_info(folder, extra)
                        break
                    vr.show_panel(selector.render())
                if session.state == SELECT:
                    warning = _gaze_warning(reader, now)
                    if warning != selector.warning:
                        selector.warning = warning
                        vr.show_panel(selector.render())

            mw_down, stop_down = vr.buttons()
            for t, name, detail in inputs.observe(vr.input_problem, now, session.running):
                session.log.event(t, name, detail)
            if session.state == AUDIO and mw_down and not prev_mw:
                if mw.accept(now):
                    session.mind_wander()
                else:
                    session.log.event(now, "mind_wander_ignored", "debounce")
            prev_mw = mw_down

            if hold.update(stop_down, now) or vr.esc_pressed():
                if session.state in (SELECT, DONE):
                    break
                session.manual_stop()

            if session.running and (reader.error is not None or not reader.is_alive()):
                session.end("crash", f"gaze reader failed: {reader.error!r}")
            if session.running and now - reader.last_change_ns > cfg.gaze_lost_s * 1e9:
                session.end("gaze_lost")
            if session.running and session.log.error is not None:
                session.end("crash", f"event log writer failed: {session.log.error!r}")

            if session.running and volume is not None and now >= next_volume_check:
                next_volume_check = now + VOLUME_CHECK_NS
                try:
                    found = volume.check()
                    if found:
                        session.log.event(now, "volume_changed", found)
                except Exception as e:
                    volume = None   # can no longer hold it: say so once, keep recording
                    session.log.event(now, "error", f"system volume check failed: {type(e).__name__}: {e}")

            session.tick()
            err = vr.frame()
            t_frame = clock.now_ns()
            if session.running:
                for t, name, detail in frames.observe(err, vr.mode, t_frame, True):
                    session.log.event(t, name, detail)
            else:
                frames.observe(err, vr.mode, t_frame, False)
    except BaseException as e:
        session.end("crash", f"{type(e).__name__}: {e}")
        raise
    finally:
        for name, step in (("reader.stop", reader.stop), ("audio.stop", audio.stop),
                           ("vr.shutdown", vr.shutdown), ("view.close", view.close)):
            try:
                step()
            except Exception as e:
                print(f"cleanup: {name} failed: {type(e).__name__}: {e}")
    return 0
