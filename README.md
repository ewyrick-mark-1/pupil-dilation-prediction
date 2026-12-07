# Pupil dilation and GPT-2 surprisal

Does a listener's pupil track how surprising each word is to GPT-2? One listener, nine Natural Stories passages,
pupil diameter from a Bigscreen Beyond 2e eye tracker, and a deconvolution regression of the pupil on each word.

## Result

Each bit of GPT-2 surprisal adds **+0.0020 mm** to the word's pupil response, which peaks 1.2 s after the word
ends (95% CI [0.0004, 0.0036], leave-one-session-out jackknife; held-out r = 0.069).

<img src="assets/primary_result.png" width="420" alt="Fitted pupil response to a predictable vs a surprising word">

Shifting the words out of sync with the pupil (1,000 circular shifts) never matches the real effect (p = 0.001).
It holds when each acoustic, lexical, unigram, blink, gaze or preprocessing control is added.

<img src="assets/check_permutation.png" width="560" alt="Permutation null centred on zero; the real effect lies beyond every shift">

Small: surprisal accounts for about 5% of the pupil's moment-to-moment spread. Reliable on average, too small to
read from single words. One listener, who was also the experimenter.

## Layout

| | |
|---|---|
| `rig/` | VR rig: plays the audio, logs pupil and events on one clock; recorded sessions |
| `analysis/` | cleaning, word alignment, deconvolution model, robustness checks, figures; `demo.ipynb` walks through it |
| `surprisal-rt/` | GPT-2 surprisal for Natural Stories; reproduces the surprisal–reading-time effect |
| `paper-code/` | Oh & Schuler (2023) code and the Pythia checkpoint sweep |

## Run

```
cd analysis
../surprisal-rt/.venv/bin/python primary.py   # primary result and robustness table
```
