import numpy as np
from scipy.stats import t as t_dist

from prepare import OUT_HZ

LAGS = np.arange(-1 * OUT_HZ, 3 * OUT_HZ + 1)  # samples, -1 s to +3 s around each event


def audio_only(t, pupil, events):
    """NaN outside the audio (onset to end, plus the last words' responses), so adaptation and flashes aren't fit."""
    start = events.t_s[events.event == "audio_onset"].item()
    end = events.t_s[events.event == "audio_end"].item() + LAGS[-1] / OUT_HZ
    return np.where((t >= start) & (t <= end), pupil, np.nan)


def design(t, groups):
    """FIR design matrix: one column per (group, lag); column (g, k) counts group-g events that happened k samples ago.

    t is an even OUT_HZ grid; groups is a list of event-time arrays (s, same clock as t).
    """
    X = np.zeros((len(t), len(groups) * len(LAGS)), dtype=np.float32)
    for g, times in enumerate(groups):
        i = np.round((np.asarray(times) - t[0]) * OUT_HZ).astype(int)
        for j, lag in enumerate(LAGS):
            rows = i + lag
            rows = rows[(rows >= 0) & (rows < len(t))]
            np.add.at(X[:, g * len(LAGS) + j], rows, 1)
    return X


def fit(sessions):
    """Least-squares response curves pooled over sessions, each session with its own constant.

    sessions: list of (t, pupil, groups). Returns curves[n_groups, n_lags] in mm.
    """
    Xs, ys = [], []
    for s, (t, pupil, groups) in enumerate(sessions):
        X = design(t, groups)
        const = np.zeros((len(t), len(sessions)), dtype=np.float32)
        const[:, s] = 1
        Xs.append(np.hstack([X, const]))
        ys.append(pupil)
    X, y = np.vstack(Xs), np.concatenate(ys)
    ok = ~np.isnan(y)
    coef = np.linalg.lstsq(X[ok], y[ok], rcond=None)[0]
    return coef[: -len(sessions)].reshape(-1, len(LAGS))


def jackknife(sessions):
    """The fit leaving out each session in turn: returns loo[n_sessions, n_groups, n_lags]."""
    return np.array([fit(sessions[:i] + sessions[i + 1:]) for i in range(len(sessions))])


def jackknife_ci(loo):
    """Half-width of the 95% interval from leave-one-out estimates (jackknife standard error x t quantile)."""
    n = len(loo)
    se = np.sqrt((n - 1) / n * ((loo - loo.mean(axis=0)) ** 2).sum(axis=0))
    return se * t_dist.ppf(0.975, n - 1)
