import numpy as np
import pandas as pd

from acoustics import envelope
from deconv import KERNEL_TMAX, fit, held_out_r, jackknife, predictor, smear
from prepare import OUT_HZ

ALIGN, TMAX, PRESS_MASK = "end", 1.2, (15, 5)  # primary analysis spec, fixed 2026-12-05 (see primary.py)
PAUSE_S = 0.2  # a silence between words at least this long counts as a pause
MEASURES = ["word_len", "log_freq", "duration", "loudness_prominence", "pitch_prominence", "unigram"]  # per-word, centred
ALL_CONTROLS = ["word_len", "log_freq", "duration", "pause", "sentence end"]  # lexical and boundary controls
ACOUSTIC_CONTROLS = ["loudness_prominence", "pitch_prominence", "envelope"]  # check 12


def event_times(w, kind):
    """Times of non-word events: pause starts (silence >= PAUSE_S) or sentence ends (word ending in . ! ?)."""
    if kind == "pause":
        return w.end.shift(1)[w.start - w.end.shift(1) >= PAUSE_S]
    return w.end[w.text.str.contains(r"[.!?][\"']*$")]


def columns(t, w, align, mean, controls, tmax, surprisal=True):
    """Predictors for one session: word, surprisal (unless surprisal=False), then each control.
    Word measures are centred, so 'word' is the response to an average word."""
    names = ["word", *(["surprisal"] if surprisal else []), *controls]
    cols = [predictor(t, w[align], np.ones(len(w)), tmax)]
    if surprisal:
        cols.append(predictor(t, w[align], w.surprisal - mean.surprisal, tmax))
    for c in controls:
        if c in MEASURES:
            cols.append(predictor(t, w[align], w[c] - mean[c], tmax))
        elif c == "envelope":
            loudness = envelope(t, w)
            cols.append(smear(loudness - loudness.mean(), tmax) / OUT_HZ)  # / OUT_HZ: units mm per dB-second
        else:
            times = event_times(w, c)
            cols.append(predictor(t, times, np.ones(len(times)), tmax))
    return names, np.column_stack(cols)


def fit_model(data, align, controls, tmax=KERNEL_TMAX, surprisal=True):
    """Fit on all sessions and leaving each out. controls: names from ALL_CONTROLS or ACOUSTIC_CONTROLS.

    Returns (names, coef, loo[n_sessions, n_coef], centring means, held-out r per session).
    """
    for _, _, w in data:
        w["duration"] = w.end - w.start
    mean = pd.concat([w for _, _, w in data])[["surprisal", *MEASURES]].mean()
    built = [columns(t, w, align, mean, controls, tmax, surprisal) for t, _, w in data]  # (names, X) per session
    sessions = [(X, y) for (_, X), (_, y, _) in zip(built, data)]
    loo = jackknife(sessions)
    return built[0][0], fit(sessions), loo, mean, held_out_r(sessions, loo)
