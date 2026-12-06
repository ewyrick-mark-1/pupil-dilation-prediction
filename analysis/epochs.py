import numpy as np

from clean import RATE_HZ

PRE, POST = 1.0, 3.0  # s before and after each onset
BASELINE = 0.2  # s before the onset averaged and subtracted


def epochs(t, pupil, onsets):
    """Pupil snippets around each onset, baseline-corrected: returns (lags, snippets[n_onsets, n_lags]).

    t is the even grid from clean_pupil; a snippet touching missing data (or the ends of the trace) is all NaN.
    """
    steps = np.arange(-round(PRE * RATE_HZ), round(POST * RATE_HZ) + 1)
    i = np.round((np.asarray(onsets) - t[0]) * RATE_HZ).astype(int)[:, None] + steps
    snippets = pupil[np.clip(i, 0, len(pupil) - 1)]
    snippets[((i < 0) | (i >= len(pupil)) | np.isnan(snippets)).any(axis=1)] = np.nan
    lags = steps / RATE_HZ
    baseline = snippets[:, (lags >= -BASELINE) & (lags < 0)].mean(axis=1, keepdims=True)
    return lags, snippets - baseline
