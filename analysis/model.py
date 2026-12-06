import numpy as np
import pandas as pd

from deconv import fit, jackknife, predictor

PAUSE_S = 0.2  # a silence between words at least this long counts as a pause
CONTROLS = ["word_len", "log_freq", "duration"]  # per-word measures besides surprisal


def columns(t, w, align, mean, controls):
    """Predictors for one session and their names. Word measures are centred, so 'word' is the response to an average word."""
    measures = ["surprisal", *CONTROLS] if controls else ["surprisal"]
    names = ["word", *measures]
    cols = [predictor(t, w[align], np.ones(len(w)))] + [predictor(t, w[align], w[m] - mean[m]) for m in measures]
    if controls:
        pause_starts = w.end.shift(1)[w.start - w.end.shift(1) >= PAUSE_S]
        sentence_ends = w.end[w.text.str.contains(r"[.!?][\"']*$")]
        names += ["pause", "sentence end"]
        cols += [predictor(t, pause_starts, np.ones(len(pause_starts))),
                 predictor(t, sentence_ends, np.ones(len(sentence_ends)))]
    return names, np.column_stack(cols)


def fit_model(data, align, controls):
    """Fit on all sessions and leaving each out: returns (names, coef, loo[n_sessions, n_coef]), plus the centring means."""
    for _, _, w in data:
        w["duration"] = w.end - w.start
    mean = pd.concat([w for _, _, w in data])[["surprisal", *CONTROLS]].mean()
    built = [columns(t, w, align, mean, controls) for t, _, w in data]  # (names, X) per session
    sessions = [(X, y) for (_, X), (_, y, _) in zip(built, data)]
    return built[0][0], fit(sessions), jackknife(sessions), mean
