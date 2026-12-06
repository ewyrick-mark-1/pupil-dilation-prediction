import numpy as np
import pandas as pd

CLOSED_MAX = 0.1  # closedness above this marks a sample bad
SPIKE_MM = 0.3  # a sample this far from its local median is a spike
SPIKE_WINDOW = 7  # samples in the local median (~100 ms)
BLINK_CLOSED = 0.05  # closedness above this for at least BLINK_S is a blink (normal is ~0.02-0.04)
BLINK_S = 0.08
PAD_BEFORE = 0.05  # s marked bad before a blink
PAD_AFTER = 0.15  # s marked bad after a blink
MAX_GAP_S = 0.5  # longer gaps are left missing instead of interpolated
RATE_HZ = 50  # output sample rate


def closed_mask(closed):
    return np.asarray(closed) > CLOSED_MAX


def spike_mask(pupil):
    pupil = pd.Series(np.asarray(pupil))
    median = pupil.rolling(SPIKE_WINDOW, center=True, min_periods=1).median()
    return ((pupil - median).abs() > SPIKE_MM).to_numpy()


def blinks(t, closed):
    """(start, end) times of blinks: closedness > BLINK_CLOSED for at least BLINK_S."""
    t = np.asarray(t)
    edges = np.diff(np.r_[0, (np.asarray(closed) > BLINK_CLOSED).astype(int), 0])
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1) - 1
    return [(t[s], t[e]) for s, e in zip(starts, ends) if t[e] - t[s] >= BLINK_S]


def blink_mask(t, closed):
    """Blinks widened by PAD_BEFORE and PAD_AFTER."""
    t = np.asarray(t)
    blink = np.zeros(len(t), bool)
    for start, end in blinks(t, closed):
        blink |= (t >= start - PAD_BEFORE) & (t <= end + PAD_AFTER)
    return blink


def combine_eyes(left, right, left_bad, right_bad):
    """Mean of the eyes after removing each eye's median offset; one eye where the other is bad; NaN where both are."""
    left_med, right_med = np.median(left[~left_bad]), np.median(right[~right_bad])
    eyes = pd.DataFrame({"l": np.where(left_bad, np.nan, left - left_med),
                         "r": np.where(right_bad, np.nan, right - right_med)})
    return eyes.mean(axis=1).to_numpy() + (left_med + right_med) / 2  # back in mm


def resample(t, x):
    """Linearly interpolate the non-NaN samples onto an even RATE_HZ grid; NaN inside gaps longer than MAX_GAP_S."""
    good = ~np.isnan(x)
    t, x = np.asarray(t)[good], x[good]
    grid = np.arange(t[0], t[-1], 1 / RATE_HZ)
    i = np.searchsorted(t, grid, side="right")  # t[i - 1] <= grid < t[i]
    y = np.interp(grid, t, x)
    y[t[i] - t[i - 1] > MAX_GAP_S] = np.nan
    return grid, y


def clean_pupil(eye):
    """Cleaned pupil trace (mm), both eyes combined, on an even RATE_HZ grid: returns (t, pupil)."""
    eye = eye.drop_duplicates("tracker_ts_ms")
    blink = blink_mask(eye.t_s, eye.left_closed) | blink_mask(eye.t_s, eye.right_closed)  # blinks are bilateral
    bad = {s: closed_mask(eye[f"{s}_closed"]) | spike_mask(eye[f"{s}_pupil_mm"]) | blink for s in ("left", "right")}
    x = combine_eyes(eye.left_pupil_mm.to_numpy(), eye.right_pupil_mm.to_numpy(), bad["left"], bad["right"])
    return resample(eye.t_s, x)
