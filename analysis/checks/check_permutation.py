"""Check 1: how big a surprisal effect does the pipeline produce by chance? Primary model refit with surprisal
rotated within each story (each word gets the value of a word far away; the run-to-run structure of surprisal is kept).

Run from analysis/: python -m checks.check_permutation
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from data import load_all
from deconv import fit, predictor
from model import ALIGN, PRESS_MASK, TMAX, fit_model

N = 1000  # rotations
MIN_SHIFT = 50  # words; rotations smaller than this would leave surprisal nearly in place

rng = np.random.default_rng(0)
data = load_all(press_mask=PRESS_MASK)
_, coef, _, mean, _ = fit_model(data, ALIGN, [], TMAX)
real = coef[1]
word_cols = [predictor(t, w[ALIGN], np.ones(len(w)), TMAX) for t, _, w in data]
surprisal = [(w.surprisal - mean.surprisal).to_numpy() for _, _, w in data]

null = []
for _ in range(N):
    sessions = []
    for (t, y, w), word_col, s in zip(data, word_cols, surprisal):
        shifted = np.roll(s, rng.integers(MIN_SHIFT, len(s) - MIN_SHIFT))
        sessions.append((np.column_stack([word_col, predictor(t, w[ALIGN], shifted, TMAX)]), y))
    null.append(fit(sessions)[1])
null = np.array(null)

p_one = (np.sum(null >= real) + 1) / (N + 1)
p_two = (np.sum(np.abs(null) >= abs(real)) + 1) / (N + 1)
print(f"real surprisal effect {real:+.5f} mm/bit")
print(f"rotated: mean {null.mean():+.5f}, sd {null.std():.5f}, 95% of values within "
      f"[{np.percentile(null, 2.5):+.5f}, {np.percentile(null, 97.5):+.5f}]")
print(f"rotations at least as large: one-sided p = {p_one:.3f}, two-sided p = {p_two:.3f} ({N} rotations)")

fig, ax = plt.subplots(figsize=(8, 4))
ax.hist(null, bins=40, color="0.7", label=f"surprisal rotated within story ({N}x)")
ax.axvline(real, color="tab:orange", lw=2, label=f"real {real:+.4f} (one-sided p = {p_one:.3f})")
ax.set(xlabel="surprisal effect (mm per bit)", ylabel="count", title="permutation test: chance-level surprisal effects")
ax.legend()
Path("figures").mkdir(exist_ok=True)
fig.savefig("figures/check_permutation.png", dpi=120, bbox_inches="tight")
