# Pupil recording rig — design

Date: 2026-11-21

## Purpose

Record pupil size while a participant listens to an audiobook in a Bigscreen
Beyond 2e, so pupil dilation can later be aligned to per-word surprisal
(Gehmacher et al.-style analysis). The participant runs sessions alone,
from inside the headset.

## Requirements

1. Log pupil data from VRCFaceTracking (VRCFT), which receives it from the
   Beyond 2e eye tracker.
2. Select an audio file and a session length; the session stops when the
   limit is reached.
3. A button on the Index controller logs self-caught mind wandering.
4. Controlled light: the headset display is the light source, so the rig
   renders its own constant-luminance scene for the whole session.
5. Every pupil sample is timestamped on the same clock as every other event,
   so it can be aligned to audio onset. Lag between sampling and arrival is
   corrected in post using sync flashes; the rig does no online correction.

## Architecture

One Python process. All timestamps come from one clock:
`time.perf_counter_ns()`.

Code lives in a new top-level `rig/` folder. Audio files go in `rig/stimuli/`
and output goes in `rig/sessions/`.

| Component | Responsibility | Depends on |
|---|---|---|
| `clock` | `now_ns()`: the only source of timestamps | — |
| `osc_listener` | Background thread. Receives VRCFT OSC packets, stamps each on arrival, and passes every eye-related parameter (pupil, openness, gaze) to the log. Tracks gaps. | `clock`, `event_log`, `python-osc` |
| `vr` | OpenVR wrapper. Draws the gray field and fixation dot, does the full-white sync flashes, shows the selector overlay (laser-pointer mouse events), polls controller buttons, and sends haptic pulses. | `clock`, `event_log`, `pyopenvr`, OpenGL |
| `audio` | Plays a file with `sounddevice`. Logs audio onset as the DAC time of the first buffer, converted to the `clock` timebase. Reports when the audio ends. | `clock`, `event_log`, `sounddevice`, `soundfile` |
| `event_log` | One writer thread fed by a queue. Writes `eye.csv` and `events.csv` and flushes about every 1 s. No producer ever blocks on disk I/O. | — |
| `session` | State machine and stop conditions. Drives the other components. | all of the above |

Threads: the VR render/input loop runs on the main thread. The OSC listener and
log writer each run on their own thread, and sounddevice runs its own callback
thread.

## Session flow

1. **SELECT.** Headset overlay panel listing the audio files in `rig/stimuli/`,
   session lengths of 10, 20, or 30 min or a custom value, and a Start button.
   It is operated with the Index laser pointer. If no OSC eye data has arrived
   yet, the panel shows a warning.
2. **ADAPT, 120 s.** Uniform mid-gray field with a fixation dot. The gray level
   is set in config. Pupil logging is already running.
3. **SYNC_FLASH.** Three full-white flashes, each 200 ms and 5 s apart. Each
   flash on and off is logged. In post, the pupillary light reflex in the
   logged data gives the end-to-end lag between sampling and arrival.
4. **AUDIO.** Playback with onset logged at DAC time.
   - Mind wandering: right-controller **B**. Each press is logged, a short
     haptic pulse confirms it, and the audio does not pause. Presses within
     1 s of the previous accepted press are ignored.
   - Stop conditions, whichever happens first: the session time limit, the
     audio ending, or a manual stop (hold left-controller menu for 2 s, or
     Esc on the desktop).
   - The time limit covers the AUDIO phase only. Adaptation, sync flashes, and
     the post-baseline add to it.
5. **POST_BASELINE, 30 s.** Gray field with the fixation dot. Skipped after a
   manual stop.
6. **DONE.** Files are flushed and the overlay shows "Session saved".

The rig never excludes data. Deciding which samples to drop around
mind-wandering presses (for example a 5–15 s window before each press, with a
sensitivity analysis) happens in post.

## Output format

Each session writes to `rig/sessions/<YYYY-MM-DD_HHMMSS>/`:

- `eye.csv`: `t_ns,param,value`. Long format with one row per received
  OSC value; every eye-related parameter is kept.
- `events.csv`: `t_ns,event,detail`. Events: state transitions,
  `flash_on`/`flash_off`, `audio_onset` (DAC time), `audio_end`,
  `mind_wander`, `osc_gap_start`/`osc_gap_end`, `session_end` with an
  `end_reason` of `time_limit`, `audio_end`, `manual`, `vr_lost` or
  `audio_error`.
- `session.json`: audio filename and SHA-256, chosen length, gray level, rig
  version (git commit), SteamVR/VRCFT info where available, and the wall-clock
  start time paired with `perf_counter_ns` taken at the same moment.

Resampling onto a fixed-rate grid happens in post. The rig assumes no fixed
sample rate.

## Error handling

| Failure | Behavior |
|---|---|
| No OSC packet for more than 2 s | Log a gap start/end event and keep the session running. During SELECT, the overlay shows a warning. |
| SteamVR or headset missing at launch | Exit with a clear message. No session folder is created. |
| SteamVR lost mid-session | Log `vr_lost`, stop the audio, flush, and end with `end_reason=vr_lost`. |
| Audio device error | Log the error, flush, and end with `end_reason=audio_error`. |
| Crash or kill | The flush cadence means at most about 1 s of data is lost. Rows already written remain valid CSV. |

Timestamps come from the clock, never from frame counts, so render hitches do
not affect timing.

## Known unknowns

The effective pupil sample rate from VRCFT is unknown. It depends on the
Beyond 2e tracker rate, the VRCFT module, VRCFT's update loop, whether OSC
sends only on value change, and any smoothing. VRCFT may also send only the
parameters the current VRChat avatar uses. If so, the rig needs an avatar OSC
config that lists the eye parameters. Pupil dynamics relevant here are below
about 4 Hz, so a steady rate of 30 Hz or more is enough. Irregular arrival,
long gaps, or coarse quantization would be the real problems.

## Build order and testing

0. **Probe script** (`rig/probe_osc.py`). Listens for 60 s with VRCFT running
   and reports: parameter names, packets per second per parameter, the
   distribution of gaps between arrivals, the value range and resolution, and
   whether pupil values respond to a bright or dark screen. If the results are
   unusable, revisit the data source (for example reading the tracker directly)
   before building the rest.
1. **Unit tests, no hardware.** Session state transitions and stop conditions
   using a fake clock, mind-wandering debounce, the 2 s hold-to-stop,
   `event_log` output format, and the OSC listener fed by a fake OSC sender.
2. **Hardware smoke test.** A 3-minute session with a short clip. The three
   sync flashes must appear as constrictions in `eye.csv`, B presses must
   appear in `events.csv`, and the session must end on its own.
3. **Audio onset check (optional).** Loop the audio output back to line-in and
   compare against the logged DAC onset.

## Out of scope

Live pupil plots, online lag correction, multiple participants or a
participant database, probe-caught mind wandering, and reading the tracker
without VRCFT (revisited only if the step 0 probe results are unusable).
