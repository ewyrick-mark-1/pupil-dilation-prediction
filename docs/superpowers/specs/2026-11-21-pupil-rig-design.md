# Pupil recording rig — design

Date: 2026-11-21

## Purpose

Record pupil size while a participant listens to an audiobook in a Bigscreen
Beyond 2e, so pupil dilation can later be aligned to per-word surprisal
(Gehmacher et al.-style analysis). The participant runs sessions alone,
from inside the headset.

## Requirements

1. Log pupil data from the Beyond 2e eye tracker. The original plan was to go
   through VRCFaceTracking (VRCFT). The rig now reads Bigscreen's shared
   memory directly; see "Data source".
2. Select an audio file and a session length; the session stops when the
   limit is reached.
3. A button on the Index controller logs self-caught mind wandering.
4. Controlled light: the headset display is the light source, so the rig
   renders its own constant-luminance scene for the whole session.
5. Every pupil sample is timestamped on the same clock as every other event,
   so it can be aligned to audio onset. Lag between sampling and arrival is
   corrected in post using sync flashes; the rig does no online correction.

## Data source

Bigscreen's software writes eye data to a named shared-memory block,
`VRCFTMemmapData`. Their VRCFT module
([BigscreenVR/VRCFT-Beyond](https://github.com/BigscreenVR/VRCFT-Beyond),
`BeyondExtTrackingModule.cs`) only copies this block into VRCFT. The rig
reads the block directly, so it needs neither VRCFT, OSC nor VRChat.

Layout (`SharedGazeData`, sequential; Python `struct` format `=10fqi4f`,
68 bytes):

| Field | Type | Notes |
|---|---|---|
| `LeftEyeX/Y/Z`, `RightEyeX/Y/Z`, `CombinedX/Y/Z` | float32 | gaze direction vectors |
| `Confidence` | float32 | always 0.8 in testing; a placeholder |
| `Timestamp` | int64 | Unix epoch in ms, set when the block is written |
| `IsValid` | int32 | 1 = valid |
| `LeftEyeClosedAmount`, `RightEyeClosedAmount` | float32 | 0 = open, 1 = closed |
| `LeftEyePupilDiameterMm`, `RightEyePupilDiameterMm` | float32 | pupil diameter in mm |

Measured with a throwaway probe script on 2026-11-21 with the headset worn
(the script was removed once the findings were recorded here):

- **Rate.** About 60 Hz. The gaps between distinct `Timestamp` values fall
  into two groups: 14–17 ms (one frame) and 1–2 ms (an extra write within the
  same frame). That gives roughly 87–89 distinct values per second.
- **Values.** Pupil diameter has a median of about 5.5 mm. Readings are
  continuous rather than coarsely quantized. Blinks show as
  `ClosedAmount` > 0.5 together with pupil outliers.
- **Timestamp meaning.** We read each sample a median of 1 ms after its
  `Timestamp` (95th percentile 1.9 ms). That means `Timestamp` marks when the
  block was written, not when the camera captured the frame. The lag from
  camera to write is unknown, and the sync flashes measure it.
- **Out-of-order writes.** `Timestamp` sometimes goes backwards (about 26
  times in 10 s), and an older sample is republished. A second read
  immediately after the first never differs, so these are not torn reads; the
  writer itself does it. The rig logs every row it sees. Sorting and
  deduplicating by `Timestamp` happens in post.
- **Stability.** This is an undocumented interface built for Bigscreen's VRCFT
  module, and a Bigscreen software update could change the layout. The rig
  checks values at startup (see "Error handling").

## Architecture

One Python process. All timestamps come from one clock:
`time.perf_counter_ns()`.

Code lives in a new top-level `rig/` folder. Audio files go in `rig/stimuli/`
and output goes in `rig/sessions/`.

| Component | Responsibility | Depends on |
|---|---|---|
| `clock` | `now_ns()`: the only source of timestamps | — |
| `gaze_reader` | Background thread. Opens `VRCFTMemmapData` for reading and never creates it. Polls about every 0.5 ms and logs a row whenever the raw bytes change, stamped with `now_ns()`. Tracks gaps. The block name is a parameter so tests can pass their own. | `clock`, `event_log`, `ctypes` (kernel32) |
| `vr` | OpenVR wrapper. Draws the gray field and fixation dot, does the full-white sync flashes, shows the selector overlay (laser-pointer mouse events), polls controller buttons, and sends haptic pulses. | `clock`, `event_log`, `pyopenvr`, OpenGL |
| `audio` | Plays a file with `sounddevice`. Logs audio onset as the DAC time of the first buffer, converted to the `clock` timebase. Reports when the audio ends. | `clock`, `event_log`, `sounddevice`, `soundfile` |
| `event_log` | One writer thread fed by a queue. Writes `eye.csv` and `events.csv` and flushes about every 1 s. No producer ever blocks on disk I/O. | — |
| `session` | State machine and stop conditions. Drives the other components. | all of the above |

Threads: the VR render/input loop runs on the main thread. The gaze reader and
log writer each run on their own thread, and sounddevice runs its own callback
thread.

## Session flow

1. **SELECT.** Headset overlay panel listing the audio files in `rig/stimuli/`,
   session lengths of 10, 20, or 30 min (with −5/+5 min buttons for a custom
   value, 5–180 min), and a Start button.
   It is operated with the Index laser pointer. If the gaze reader has no valid
   samples, the panel shows a warning.
2. **ADAPT, 120 s.** Uniform mid-gray field with a fixation dot. The gray level
   is set in config. Pupil logging is already running.
3. **SYNC_FLASH, 15 s.** Three full-white flashes, each 200 ms, starting at
   0, 5 and 10 s, which leaves 5 s of gray after the last one so the pupil
   recovers before audio starts. Each
   flash on and off is logged. In post, the pupillary light reflex in the
   logged data gives the end-to-end lag between camera and log.
4. **AUDIO.** Playback with onset logged at DAC time.
   - Mind wandering: **A** on either controller. Each press is logged, a short
     haptic pulse confirms it, and the audio does not pause. Presses within
     1 s of the previous accepted press are ignored.
   - Stop conditions, whichever happens first: the session time limit, the
     audio ending, or a manual stop (hold **B** on either controller for 2 s, or
     Esc in the rig's desktop window). Index controllers have no menu button.
     After DONE, the same hold or Esc exits the app.
   - The time limit covers the AUDIO phase only. Adaptation, sync flashes, and
     the post-baseline and end flashes add to it.
5. **POST_BASELINE, 30 s.** Gray field with the fixation dot. Skipped after a
   manual stop.
6. **END_FLASH, 15 s.** The same three 200 ms flashes as SYNC_FLASH (at 0, 5
   and 10 s), logged as `flash_on`/`flash_off` with indices 3, 4 and 5 so they
   are distinguishable from the start flashes. They give a second lag
   measurement at the end of the session. Reached only after a natural end
   (audio end or time limit); a manual stop, VR loss, gaze loss or crash skips
   them. A manual stop during POST_BASELINE or END_FLASH ends the session with
   the audio phase's original end reason.
7. **DONE.** Files are flushed and the overlay shows "Session saved".

The rig never excludes data. Deciding which samples to drop around
mind-wandering presses (for example a 5–15 s window before each press, with a
sensitivity analysis) happens in post.

## Output format

Each session writes to `rig/sessions/<YYYY-MM-DD_HHMMSS>/`:

- `eye.csv`: one row per change in the shared-memory block. Columns:
  `t_ns`, `tracker_ts_ms`, `is_valid`, `left_pupil_mm`, `right_pupil_mm`,
  `left_closed`, `right_closed`, `left_x/y/z`, `right_x/y/z`,
  `combined_x/y/z`, `confidence`. Every field is kept, and out-of-order rows
  are kept as read.
- `events.csv`: `t_ns,event,detail`. Events: state transitions,
  `flash_on`/`flash_off`, `audio_onset` (DAC time), `audio_end`,
  `mind_wander`, `gaze_gap_start`/`gaze_gap_end`, `clock_sync` (every 10 s:
  detail is the wall-clock time in ns read at the same moment as `t_ns`, so
  `tracker_ts_ms` can be converted to `t_ns` accurately even if the wall clock
  drifts or steps during the session), `session_end` with an
  `end_reason` of `time_limit`, `audio_end`, `manual`, `vr_lost`,
  `gaze_lost`, `audio_error` or `crash` (an unexpected exception; the log
  is still flushed).
- `session.json`: audio filename and SHA-256, chosen length, gray level, rig
  version (git commit), SteamVR info, the shared-memory layout format string,
  and the wall-clock start time paired with `perf_counter_ns` taken at the same
  moment. The pairing lets `tracker_ts_ms` (wall clock) and `t_ns` be compared
  in post.

Sorting, deduplicating, removing blinks and resampling onto a fixed-rate grid
all happen in post. The rig assumes no fixed sample rate.

## Error handling

| Failure | Behavior |
|---|---|
| `VRCFTMemmapData` missing at launch | Exit with a message saying the Bigscreen software isn't running. No session folder is created. |
| Startup check fails (layout looks wrong) | During the first 2 s, the rig expects new `Timestamp` values, `IsValid` = 1 on most rows, pupil between 1 and 10 mm, and `Timestamp` within 5 s of the wall clock. If any check fails, exit and report what was read, so a changed layout shows up immediately. |
| No new data for more than 2 s | Log a gap start/end event and keep the session running. If no new data arrives for 60 s, end with `end_reason=gaze_lost`. During SELECT, the overlay shows a warning. |
| SteamVR or headset missing at launch | Exit with a clear message. No session folder is created. |
| SteamVR lost mid-session | Log `vr_lost`, stop the audio, flush, and end with `end_reason=vr_lost`. |
| Audio device error | Log the error, flush, and end with `end_reason=audio_error`. |
| Crash or kill | The flush cadence means at most about 1 s of data is lost. Rows already written remain valid CSV. |

Timestamps come from the clock, never from frame counts, so render hitches do
not affect timing.

## Build order and testing

0. **Probe (done).** A throwaway script confirmed the data source; the
   findings are in "Data source". The script has been deleted.
1. **Unit tests, no hardware.**
   - Session state transitions and stop conditions, using a fake clock.
   - Mind-wandering debounce and the 2 s hold-to-stop.
   - `event_log` output format.
   - The gaze reader against a test shared-memory block that a fake writer
     fills, created under a test-only name: rows are logged on change, gaps are
     detected, and the startup check rejects a bad layout.
2. **Hardware smoke test.** A 3-minute session with a short clip. The three
   sync flashes must appear as constrictions in `eye.csv`, A presses must
   appear in `events.csv`, and the session must end on its own.
3. **Audio onset check (optional).** Loop the audio output back to line-in and
   compare against the logged DAC onset.

## Out of scope

Live pupil plots, online lag correction, multiple participants or a
participant database, probe-caught mind wandering, and VRCFT/OSC support.
