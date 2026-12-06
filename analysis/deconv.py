import numpy as np
from scipy.stats import t as t_dist

from prepare import OUT_HZ

LAGS = np.arange(-1 * OUT_HZ, 3 * OUT_HZ + 1)  # samples, -1 s to +3 s around each event
KERNEL_N, KERNEL_TMAX = 10.1, 0.93  # Hoeks & Levelt (1993) pupil response: shape n, peak time (s)


def pupil_kernel(t, tmax=KERNEL_TMAX):
    """Standard pupil response to a brief event (Erlang gamma t^n e^(-n t / tmax)), peak 1 at tmax, 0 before t=0."""
    t = np.clip(np.asarray(t, dtype=float), 0, None)
    return (t / tmax) ** KERNEL_N * np.exp(KERNEL_N * (1 - t / tmax))


def audio_only(t, pupil, events):
    """NaN outside the audio (onset to end, plus the last words' responses), so adaptation and flashes aren't fit."""
    start = events.t_s[events.event == "audio_onset"].item()
    end = events.t_s[events.event == "audio_end"].item() + LAGS[-1] / OUT_HZ
    return np.where((t >= start) & (t <= end), pupil, np.nan)


def mask_presses(t, pupil, events, before, after):
    """NaN from `before` s before to `after` s after each mind-wandering press (drift noticed, then the press itself)."""
    pupil = pupil.copy()
    for press in events.t_s[events.event == "mind_wander"]:
        pupil[(t >= press - before) & (t <= press + after)] = np.nan
    return pupil


def design(t, groups, lags=LAGS):
    """FIR design matrix: one column per (group, lag); column (g, k) counts group-g events that happened k samples ago.

    t is an even OUT_HZ grid; groups is a list of event-time arrays (s, same clock as t).
    """
    X = np.zeros((len(t), len(groups) * len(lags)), dtype=np.float32)
    for g, times in enumerate(groups):
        i = np.round((np.asarray(times) - t[0]) * OUT_HZ).astype(int)
        for j, lag in enumerate(lags):
            rows = i + lag
            rows = rows[(rows >= 0) & (rows < len(t))]
            np.add.at(X[:, g * len(lags) + j], rows, 1)
    return X


def smear(signal, tmax=KERNEL_TMAX):
    """Convolve a signal on the OUT_HZ grid with pupil_kernel: the pupil trace it would drive."""
    return np.convolve(signal, pupil_kernel(np.arange(0, 8, 1 / OUT_HZ), tmax))[: len(signal)]  # 8 s covers tmax up to ~2.5 s


def predictor(t, times, values, tmax=KERNEL_TMAX):
    """One model column: an impulse of size `values` at each event time, convolved with pupil_kernel."""
    impulses = np.zeros(len(t))
    i = np.round((np.asarray(times) - t[0]) * OUT_HZ).astype(int)
    ok = (i >= 0) & (i < len(t))
    np.add.at(impulses, i[ok], np.asarray(values, dtype=float)[ok])
    return smear(impulses, tmax)


def fit(sessions):
    """Least squares pooled over sessions, each session with its own constant.

    sessions: list of (X, pupil), X with one column per predictor. Returns one coefficient per column of X.
    """
    Xs, ys = [], []
    for s, (X, pupil) in enumerate(sessions):
        const = np.zeros((len(pupil), len(sessions)), dtype=np.float32)
        const[:, s] = 1
        Xs.append(np.hstack([X, const]))
        ys.append(pupil)
    X, y = np.vstack(Xs), np.concatenate(ys)
    ok = ~np.isnan(y)
    return np.linalg.lstsq(X[ok], y[ok], rcond=None)[0][: -len(sessions)]


def jackknife(sessions):
    """The fit leaving out each session in turn: returns loo[n_sessions, n_coefficients]."""
    return np.array([fit(sessions[:i] + sessions[i + 1:]) for i in range(len(sessions))])


def held_out_r(sessions, loo):
    """Per session: correlation between its pupil and the prediction from the fit that left it out."""
    rs = []
    for (X, y), coef in zip(sessions, loo):
        ok = ~np.isnan(y)
        with np.errstate(all="ignore"):  # numpy 2.0 + macOS Accelerate warns spuriously on matmul; results are correct
            rs.append(np.corrcoef(X[ok] @ coef, y[ok])[0, 1])
    return np.array(rs)


def jackknife_ci(loo):
    """Half-width of the 95% interval from leave-one-out estimates (jackknife standard error x t quantile)."""
    n = len(loo)
    se = np.sqrt((n - 1) / n * ((loo - loo.mean(axis=0)) ** 2).sum(axis=0))
    return se * t_dist.ppf(0.975, n - 1)
