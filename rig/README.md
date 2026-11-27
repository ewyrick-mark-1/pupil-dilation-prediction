# Pupil recording rig

Plays an audiobook in the Bigscreen Beyond 2e and records pupil diameter, with
mind-wandering presses, all on one clock. Design:
`docs/superpowers/specs/2026-11-21-pupil-rig-design.md`.

## Setup (once)

Requires Python >= 3.11 (3.13 is what it was developed on).

```powershell
cd rig
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Put audio files (`.wav`, `.flac`, `.mp3`, `.ogg`) in `rig/stimuli/`, in subfolders
such as `stimuli/naturalstories/` (a same-stem `.TextGrid` beside the audio is optional). They
are not committed. The start panel lists them by relative path, 8 per page (`<` `>`),
with a filled circle if that exact file (by SHA-256) once played to its natural end (`audio_end`) and an
outline circle if audio started but was cut short (time limit, manual stop, error).

## Stimuli

The audio is the Natural Stories corpus (Futrell et al. 2021; CC BY-NC-SA
4.0), cloned next to this repo:

```powershell
git clone https://github.com/languageMIT/naturalstories ..\..\naturalstories
```

Pinned commit: `4700daad696e942f5aba23c957a7423d0de66612` (2025-05-13,
"update alignment").

- Audio: `naturalstories/audio/1.wav` … `10.wav`. Each is mono, 16-bit,
  44.1 kHz, and 4.5–6.5 min long, about 56 min in total. They live in
  `rig/stimuli/naturalstories/` as `naturalstories_NN.wav`, each with its
  `naturalstories_NN.TextGrid` beside it: plain copies of `audio/N.wav` and
  `audio/N_aligned.TextGrid`, unchanged so their SHA-256 matches (see `SOURCE.md` there).
- Word timings: `naturalstories/audio/N_aligned.TextGrid`. These have
  `words` and `phones` tiers. Word labels are `WORD / story.position`,
  sometimes with a `.word` suffix (`IF / 1.1`, `ADMIRAL / 9.344.word`;
  about 12% have the suffix, and a few labels per story match neither
  form, so check them when parsing). story.position matches
  `item`.`zone` in `surprisal-rt/data/processed_wordinfo.tsv` and the
  codes in `naturalstories/words.tsv`.
- Word onset on the rig clock = `audio_onset` t_ns (events.csv) + the
  word's TextGrid `xmin` × 1e9. `session.json` records the SHA-256 of the
  file that was played.

## Run a session

1. Start SteamVR with the Beyond connected and Bigscreen's software running.
   VRCFT and VRChat are **not** needed.
2. `cd rig` then `.venv\Scripts\python -m pupilrig`
3. In the headset, pick a file and length on the panel and press Start.

Phases: 2 min gray adaptation → 3 white sync flashes (15 s) → audio → 30 s
gray baseline → 3 white end flashes (15 s, indices 3-5 in `events.csv`) → "Session saved".
A manual stop during the baseline or end flashes still ends the session with the audio phase's reason.

| Control | Action |
|---|---|
| **A**, either hand | Mind wandering (haptic pulse confirms; presses within 1 s are ignored) |
| Hold **B** 2 s, either hand, or Esc in the desktop window | Stop now. After "Session saved", exits. On the start panel only **Esc** exits: while the clickable panel is up, SteamVR's laser pointer takes the controllers and the rig's A/B actions go inactive. |

## Output: `rig/sessions/<YYYY-MM-DD_HHMMSS>/`

- `eye.csv`: one row per change in Bigscreen's shared memory. `t_ns` is the
  rig clock; `tracker_ts_ms` is Bigscreen's own (wall-clock, write-time)
  stamp. Rows are as read, so sort/dedupe by `tracker_ts_ms` in post.
- `events.csv`: not strictly sorted by `t_ns` (e.g. `audio_onset` is stamped
  at DAC time, which is in the future of the callback that logs it): sort in
  post. Events:
  - `state`; `clock_sync` (wall ns paired with `t_ns`, every 10 s).
  - `flash_on`/`flash_off`: when the session asked for the mode. `frame_shown`
    (detail = `gray`/`white`): when a frame in a new mode was accepted by the
    compositor (stamped just after submit; use this for flash timing).
  - `audio_stream` (detail = `latency=<s>`), `audio_onset` (detail `dac` or
    `callback_time`), `audio_end`/`audio_stopped`, `audio_error`,
    `audio_status` (PortAudio underrun/overflow flags), `audio_phase_end`
    (detail = why audio ended: `audio_end`/`time_limit`).
  - `system_volume` (detail = the Windows master volume locked at Start, 0-1);
    `volume_changed` (detail = level/mute found and the level restored; checked every second).
  - `mind_wander`; `mind_wander_ignored` (A pressed during audio but
    rejected by the 1 s debounce).
  - `gaze_gap_start`/`gaze_gap_end`.
  - `vr_frame_error` (SteamVR compositor refused a frame, e.g. dashboard open;
    first of each streak) / `vr_frame_ok` (streak ended). Both only while a
    session is running.
  - `input_problem` (controller input unusable: detail = the OpenVR InputError,
    `actions inactive (bindings not applied?)` or `haptic: ...`; logged when it
    starts or changes) / `input_ok` (cleared). Both only while a session is
    running. Inactive also happens when no controller is connected.
  - `vr_event` (detail = OpenVR event: `VREvent_DashboardActivated`/
    `Deactivated`, `VREvent_InputFocusCaptured`/`Released`, and
    `VREvent_TrackedDeviceUserInteractionStarted`/`Ended` for the headset =
    worn / removed).
  - `error`, `session_end` (detail = end reason).
- `session.json`: audio file, `audio_path` (relative to `stimuli/`) + SHA-256, a `bigscreen`
  block (whitelisted eye-tracking settings from `beyond_settings.json`, never the token), settings, rig commit, Python version,
  start time pair, HMD display frequency and vsync-to-photons time, the
  audio device, host API, sample rate and channels, and `system_volume` (locked level, whether it
  came from config, and the level/mute found before locking).

## Settings

Defaults are in `pupilrig/config.py`. Override any of them in
`rig/config.json` (not committed), e.g. `{"gray_level": 110, "adapt_s": 60}`.

Audio goes to the Windows WASAPI default output device if there is one
(otherwise sounddevice's default). Set `audio_device` to a substring of a
device name (e.g. `"Beyond"`) to pick another; a name matching nothing stops
the session with `audio_error`.

Volume: set `system_volume` (Windows master volume, 0-1) in `rig/config.json` once you have picked a
comfortable level, and never change it. At Start the rig sets the playback device to that level,
unmutes it, and restores it if anything changes it mid-session (logged as `volume_changed`). Without
it, each session locks whatever level Windows is at (a startup warning says so). If the volume cannot
be set, the session ends with `audio_error`. Turn off Windows audio enhancements (Settings > Sound >
the output device > Audio enhancements: Off) and use the same headphones every session: the rig cannot
see either.

## Hardware checks

- `python -m pupilrig.vr`: gray + dot, a flash every 5 s, the panel, and printed
  `A down` / `B down` lines (A buzzes) from the SteamVR Input actions. The
  menu never advances and the flash repeats: it is a loop, not a session.
  Buttons are SteamVR Input actions (`pupilrig/input/`), with default Index
  bindings. To rebind, open SteamVR's controller-binding UI for this app
  (Settings > Controllers > Manage Controller Bindings). If A/B do nothing
  (a `warning: controller actions inactive` line is printed, or `input_problem`
  is logged), reset this app's bindings to default there.
- `python -m pupilrig.audio stimuli/<file>`: plays 10 s and prints the onset
  source (`dac` expected).
- The spec's loopback onset check (audio onset vs. what is really heard) is
  required once for every audio setup (device, host API or driver change).

## If startup fails

- *shared memory not found*: Bigscreen's software isn't running.
- *failed the startup check*: the headset is off/not fitted, or a Bigscreen
  update changed the shared-memory layout. The raw bytes are printed;
  compare them against `FMT` in `pupilrig/gaze_reader.py` and
  BigscreenVR/VRCFT-Beyond's `SharedGazeData`.
