# Pupil analysis

Does a word's GPT-2 surprisal predict the pupil response to it while listening? Uses the rig sessions in
`../rig/sessions/` and the Natural Stories TextGrids + WAVs in `~/dev/naturalstories/audio/` (sparse clone of
`languageMIT/naturalstories` at `4700daa`; the WAVs' SHA-256 match each `session.json`).

Run everything from this folder with `../surprisal-rt/.venv/bin/python` (Python 3.9; needs `praat-parselmouth`).
Scripts in subfolders run as modules, e.g. `python -m plots.plot_raw ../rig/sessions/2026-11-27_120253`.
Figures go to `figures/` (not committed).

## Layout

| | |
|---|---|
| `load.py` | read a session folder: eye samples, events, session.json |
| `clean.py` | bad samples (closedness, spikes, blinks in either eye), combine eyes, 50 Hz grid |
| `prepare.py` | zero-phase 4 Hz low-pass, 0.05 Hz high-pass, 25 Hz |
| `textgrid.py`, `words.py` | words with rig-clock times, GPT-2 surprisal, length, frequency |
| `acoustics.py` | per-word loudness and pitch (Praat), their prominence, loudness envelope |
| `epochs.py` | snippets around events (event-related averages) |
| `deconv.py` | response kernel, design matrices, least squares, jackknife, held-out r |
| `model.py` | the fixed-shape model and the primary spec (`ALIGN`, `TMAX`, `PRESS_MASK`) |
| `data.py` | load all analysed sessions (02-10) ready for fitting |
| `primary.py` | **the primary analysis** and its robustness table |
| `demo.ipynb` | walkthrough of one session, then the fit on all nine |
| `plots/` | one figure per step: raw, flashes, cleaning, words, filtering, ERA, deconvolution, kernel, models, pauses, primary result |
| `explore/` | model exploration: controls, response timing, mind-wandering mask |
| `checks/` | robustness checks: prediction gain, preprocessing, per-session, acoustics, unigram, blinks, permutation, gaze |

## Primary analysis (fixed 2026-12-05)

Sessions 02-10; words time-locked to their end; Hoeks & Levelt response peaking at 1.2 s; predictors word +
centred surprisal; 15 s before to 5 s after each mind-wandering press removed. Surprisal +0.0020 mm/bit,
95% CI [+0.0004, +0.0036] (leave-one-session-out jackknife).
