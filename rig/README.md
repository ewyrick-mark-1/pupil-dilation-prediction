# Pupil recording rig

Plays an audiobook in the Bigscreen Beyond 2e and records pupil diameter, with
mind-wandering presses, all on one clock. Design:
`docs/superpowers/specs/2026-11-21-pupil-rig-design.md`.

## Setup (once)

```powershell
cd rig
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Put audio files (`.wav`, `.flac`, `.mp3`, `.ogg`) in `rig/stimuli/`. They
are not committed.

## Run a session

1. Start SteamVR with the Beyond connected and Bigscreen's software running.
   VRCFT and VRChat are **not** needed.
2. `cd rig` then `.venv\Scripts\python -m pupilrig`
3. In the headset, pick a file and length on the panel and press Start.

Phases: 2 min gray adaptation → 3 white sync flashes (15 s) → audio → 30 s
gray baseline → "Session saved".

| Control | Action |
|---|---|
| Right **B** | Mind wandering (haptic pulse confirms; presses within 1 s are ignored) |
| Hold left **B** 2 s, or Esc in the desktop window | Stop now. On the panel or after "Session saved", exits. |

## Output: `rig/sessions/<YYYY-MM-DD_HHMMSS>/`

- `eye.csv`: one row per change in Bigscreen's shared memory. `t_ns` is the
  rig clock; `tracker_ts_ms` is Bigscreen's own (wall-clock, write-time)
  stamp. Rows are as read, so sort/dedupe by `tracker_ts_ms` in post.
- `events.csv`: `state`, `clock_sync` (wall ns paired with `t_ns`, every
  10 s), `flash_on`/`flash_off`, `audio_onset` (DAC time),
  `audio_end`/`audio_stopped`, `mind_wander`, `gaze_gap_start`/`gaze_gap_end`,
  `vr_frame_error` (SteamVR compositor refused a frame, e.g. dashboard open;
  first of each streak) / `vr_frame_ok` (streak ended), `vr_event` (detail =
  OpenVR event: `VREvent_DashboardActivated`/`Deactivated`,
  `VREvent_InputFocusCaptured`/`Released`, and `VREvent_TrackedDeviceUserInteractionStarted`/
  `Ended` for the headset = worn / removed), `error`, `session_end` (detail = end reason).
- `session.json`: audio file + SHA-256, settings, rig commit, start time pair.

## Settings

Defaults are in `pupilrig/config.py`. Override any of them in
`rig/config.json` (not committed), e.g. `{"gray_level": 110, "adapt_s": 60}`.

## Hardware checks

- `python -m pupilrig.vr`: gray + dot, a flash every 5 s, the panel, and the
  printed button bits. Use it if a SteamVR update changes button mapping
  (set `mw_button_bit` / `stop_button_bit` in config).
- `python -m pupilrig.audio stimuli/<file>`: plays 10 s and prints the onset
  source (`dac` expected).

## If startup fails

- *shared memory not found*: Bigscreen's software isn't running.
- *failed the startup check*: the headset is off/not fitted, or a Bigscreen
  update changed the shared-memory layout. The raw bytes are printed;
  compare them against `FMT` in `pupilrig/gaze_reader.py` and
  BigscreenVR/VRCFT-Beyond's `SharedGazeData`.
