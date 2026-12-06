"""Check 3: is the surprisal effect present across sessions, or carried by a few? Primary model fit to each session alone.

Run from analysis/: python -m checks.check_sessions
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import binomtest

from data import load_all
from deconv import fit, jackknife_ci
from model import ALIGN, PRESS_MASK, TMAX, columns, fit_model

data = load_all(press_mask=PRESS_MASK)
_, pooled, loo, mean, _ = fit_model(data, ALIGN, [], TMAX)
pooled_ci = jackknife_ci(loo)[1]

per_session = np.array([fit([(columns(t, w, ALIGN, mean, [], TMAX)[1], y)])[1] for t, y, w in data])  # same centring
stories = [w.item.iloc[0] for _, _, w in data]
positive = (per_session > 0).sum()
p = binomtest(positive, len(per_session), alternative="greater").pvalue

print("story  surprisal (mm/bit), fit to that session alone")
for story, c in zip(stories, per_session):
    print(f"  {story:2d}   {c:+.5f}")
print(f"pooled {pooled[1]:+.5f} ± {pooled_ci:.5f};  positive in {positive} of {len(per_session)} sessions"
      f" (sign test, one-sided p = {p:.3f});  median {np.median(per_session):+.5f}")

fig, ax = plt.subplots(figsize=(8, 4))
ax.axhspan(pooled[1] - pooled_ci, pooled[1] + pooled_ci, color="tab:orange", alpha=0.2, label="pooled, 95% CI")
ax.axhline(pooled[1], color="tab:orange")
ax.plot(range(len(stories)), per_session, "ko", label="each session alone")
ax.axhline(0, color="k", lw=0.8)
ax.set_xticks(range(len(stories)), [f"story {s}" for s in stories], rotation=45)
ax.set(ylabel="surprisal effect (mm per bit)", title=f"per-session surprisal effect: {positive} of {len(stories)} positive")
ax.legend()
Path("figures").mkdir(exist_ok=True)
fig.savefig("figures/check_sessions.png", dpi=120, bbox_inches="tight")
