import numpy as np
import pandas as pd

CLOSED_MAX = 0.1  # closedness above this marks a sample bad
SPIKE_MM = 0.3  # a sample this far from its local median is a spike
SPIKE_WINDOW = 7  # samples in the local median (~100 ms)
BLINK_S = 0.1  # bad runs at least this long are blinks and get padded
PAD_BEFORE = 0.05  # s marked bad before a blink
PAD_AFTER = 0.15  # s marked bad after a blink


def closed_mask(closed):
    return np.asarray(closed) > CLOSED_MAX


def spike_mask(pupil):
    pupil = pd.Series(np.asarray(pupil))
    median = pupil.rolling(SPIKE_WINDOW, center=True, min_periods=1).median()
    return ((pupil - median).abs() > SPIKE_MM).to_numpy()


def pad_blinks(t, bad):
    """Widen every bad run lasting at least BLINK_S by PAD_BEFORE and PAD_AFTER."""
    t = np.asarray(t)
    edges = np.diff(np.r_[0, bad.astype(int), 0])
    starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1) - 1
    padded = bad.copy()
    for s, e in zip(starts, ends):
        if t[e] - t[s] >= BLINK_S:
            padded |= (t >= t[s] - PAD_BEFORE) & (t <= t[e] + PAD_AFTER)
    return padded


def bad_mask(t, closed, pupil):
    return pad_blinks(t, closed_mask(closed) | spike_mask(pupil))
