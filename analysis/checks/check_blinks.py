"""Check 20: do blinks follow surprising words, and does the surprisal effect survive taking blinks out?

Blinks are partly voluntary, so this also covers a listener who knows the hypothesis shifting their blinks.
Run from analysis/: python -m checks.check_blinks
"""
import numpy as np
import pandas as pd

from clean import blinks
from data import load_all, session_paths
from deconv import fit, held_out_r, jackknife, jackknife_ci, predictor
from load import load_session
from model import ALIGN, PRESS_MASK, TMAX, columns, fit_model

AFTER_S = 1.5  # a blink counts as following a word if it starts within this long after the word ends
MASK_BEFORE, MASK_AFTER = 0.2, 2.0  # s around each blink removed in the masking test (covers the blink's own response)

data = load_all(press_mask=PRESS_MASK)
session_blinks = []
for path in session_paths():
    eye = load_session(path)[0].drop_duplicates("tracker_ts_ms")
    session_blinks.append(blinks(eye.t_s, np.maximum(eye.left_closed, eye.right_closed)))  # either eye

# 1. Are blinks more likely after surprising words?
rows = []
for (_, _, w), bl in zip(data, session_blinks):
    starts = np.array([s for s, _ in bl])
    followed = [((starts > end) & (starts <= end + AFTER_S)).any() for end in w.end]
    rows.append(w.assign(blink_after=followed))
words = pd.concat(rows, ignore_index=True)
words["quartile"] = pd.qcut(words.surprisal, 4, labels=["low", "2", "3", "high"])
during = sum(sum(w.start.iloc[0] <= s <= w.end.iloc[-1] for s, _ in bl) for (_, _, w), bl in zip(data, session_blinks))
minutes = sum(w.end.iloc[-1] - w.start.iloc[0] for _, _, w in data) / 60
print(f"{during} blinks during {minutes:.0f} min of speech ({during / minutes:.1f} per minute)")
print(f"share of words followed by a blink within {AFTER_S} s, by surprisal quartile:")
print(words.groupby("quartile", observed=True).blink_after.mean().round(3).to_string())
by_session = words.groupby(["item", "quartile"], observed=True).blink_after.mean().unstack()
print(f"high minus low quartile, per session: {(by_session['high'] - by_session['low']).round(3).tolist()}")


# 2. Model the blinks' own pupil response, and 3. remove the pupil around every blink
def report(label, sessions):
    coef, loo = fit(sessions), jackknife(sessions)
    c, h = coef[1], jackknife_ci(loo)[1]
    print(f"  {label:34s} surprisal {c:+.5f}  95% CI [{c - h:+.5f}, {c + h:+.5f}]{'  *' if abs(c) > h else '   '}"
          f"  held-out r {held_out_r(sessions, loo).mean():.4f}")


mean = fit_model(data, ALIGN, [], TMAX)[3]
base = [columns(t, w, ALIGN, mean, [], TMAX)[1] for t, _, w in data]
print("\nprimary model:")
report("as is", [(X, y) for X, (_, y, _) in zip(base, data)])
with_blinks = []
for X, (t, y, _), bl in zip(base, data, session_blinks):
    starts = [s for s, _ in bl]
    with_blinks.append((np.column_stack([X, predictor(t, starts, np.ones(len(starts)), TMAX)]), y))
report("+ blink onsets as a predictor", with_blinks)
masked = []
for X, (t, y, _), bl in zip(base, data, session_blinks):
    y = y.copy()
    for start, end in bl:
        y[(t >= start - MASK_BEFORE) & (t <= end + MASK_AFTER)] = np.nan
    masked.append((X, y))
print(f"  (masking removes {1 - sum(np.isfinite(y).sum() for _, y in masked) / sum(np.isfinite(y).sum() for _, y, _ in data):.1%}"
      f" of the analysed samples)")
report(f"pupil removed {MASK_BEFORE}-{MASK_AFTER} s around blinks", masked)
