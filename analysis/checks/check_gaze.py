"""Check 19: how steady was fixation, and could gaze shifts (which change the pupil's apparent size) explain the effect?

Gaze = Bigscreen's combined gaze direction, as horizontal / vertical angle (degrees) from straight ahead.
Run from analysis/: python -m checks.check_gaze
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from clean import CLOSED_MAX, clean_pupil
from data import load_all, session_paths
from deconv import fit, held_out_r, jackknife, jackknife_ci
from load import load_session
from model import ALIGN, PRESS_MASK, TMAX, columns, fit_model
from prepare import prepare


def gaze_angles(eye):
    """Horizontal and vertical gaze angle (deg) per sample; NaN where either eye is closing."""
    open_ = (eye.left_closed <= CLOSED_MAX) & (eye.right_closed <= CLOSED_MAX)
    x, y, z = eye.combined_x.where(open_), eye.combined_y.where(open_), eye.combined_z.where(open_)
    return np.degrees(np.arctan2(x, -z)).to_numpy(), np.degrees(np.arctan2(y, -z)).to_numpy()


data = load_all(press_mask=PRESS_MASK)
gaze_cols, spread, offsets = [], [], []
for path, (t, y, w) in zip(session_paths(), data):
    eye = load_session(path)[0].drop_duplicates("tracker_ts_ms")
    grid, _ = clean_pupil(eye)  # the 50 Hz grid the pupil was resampled onto
    cols = []
    for angle in gaze_angles(eye):
        ok = ~np.isnan(angle)
        t_out, filtered = prepare(grid, np.interp(grid, eye.t_s[ok], angle[ok]))  # same filters as the pupil
        assert np.allclose(t_out, t)
        cols.append(filtered - np.nanmean(filtered))
        speech = (eye.t_s >= w.start.iloc[0]) & (eye.t_s <= w.end.iloc[-1]) & ok
        spread.append(np.std(angle[speech]))
        offsets.append(angle[speech] - np.median(angle[speech]))
    gaze_cols.append(np.column_stack(cols))
sd = np.array(spread).reshape(-1, 2)
print(f"gaze spread during speech (SD, deg): horizontal {sd[:, 0].mean():.2f} (range {sd[:, 0].min():.2f}-{sd[:, 0].max():.2f}),"
      f" vertical {sd[:, 1].mean():.2f} (range {sd[:, 1].min():.2f}-{sd[:, 1].max():.2f})")

mean = fit_model(data, ALIGN, [], TMAX)[3]
base = [columns(t, w, ALIGN, mean, [], TMAX)[1] for t, _, w in data]
surprisal_col = np.concatenate([X[:, 1] for X in base])
for k, name in enumerate(["horizontal", "vertical"]):
    g = np.concatenate([G[:, k] for G in gaze_cols])
    ok = np.isfinite(g)
    print(f"correlation of the surprisal predictor with {name} gaze: r = {np.corrcoef(surprisal_col[ok], g[ok])[0, 1]:+.3f}")


def report(label, sessions):
    coef, loo = fit(sessions), jackknife(sessions)
    ci = jackknife_ci(loo)
    print(f"  {label:26s} surprisal {coef[1]:+.5f}  95% CI [{coef[1] - ci[1]:+.5f}, {coef[1] + ci[1]:+.5f}]"
          f"{'  *' if abs(coef[1]) > ci[1] else '   '}  held-out r {held_out_r(sessions, loo).mean():.4f}")
    return coef, ci


print("\nprimary model:")
report("as is", [(X, y) for X, (_, y, _) in zip(base, data)])
coef, ci = report("+ gaze angle (both)", [(np.column_stack([X, G]), y) for X, G, (_, y, _) in zip(base, gaze_cols, data)])
print(f"  gaze effects (mm per deg): horizontal {coef[2]:+.4f} ± {ci[2]:.4f}, vertical {coef[3]:+.4f} ± {ci[3]:.4f}")

fig, (left, right) = plt.subplots(1, 2, figsize=(12, 4.5))
h = np.concatenate(offsets[0::2])
v = np.concatenate(offsets[1::2])
left.hist2d(h, v, bins=120, range=[[-4, 4], [-4, 4]], cmap="Greys", norm="log")
left.set(xlabel="horizontal gaze (deg from session median)", ylabel="vertical gaze (deg)", aspect="equal",
         title="gaze during speech, sessions 02-10")
stories = [w.item.iloc[0] for _, _, w in data]
x = np.arange(len(stories))
right.bar(x - 0.2, sd[:, 0], 0.4, label="horizontal")
right.bar(x + 0.2, sd[:, 1], 0.4, label="vertical")
right.set_xticks(x, [f"story {s}" for s in stories], rotation=45)
right.set(ylabel="gaze SD (deg)", title="fixation stability per session")
right.legend()
Path("figures").mkdir(exist_ok=True)
fig.savefig("figures/check_gaze.png", dpi=120, bbox_inches="tight")
