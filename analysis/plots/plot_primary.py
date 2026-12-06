"""The primary result as a picture: predicted pupil response to a predictable vs a surprising word (95% CI)."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from data import load_all
from deconv import jackknife_ci, pupil_kernel
from model import ALIGN, PRESS_MASK, TMAX, fit_model

data = load_all(press_mask=PRESS_MASK)
_, coef, loo, mean, _ = fit_model(data, ALIGN, [], TMAX)
low, high = pd.concat([w for _, _, w in data]).surprisal.quantile([0.125, 0.875])  # middle of each outer quartile
lags = np.linspace(-0.5, 3, 351)

fig, ax = plt.subplots(figsize=(3.4, 2.4))
for s, color, name in [(low, "tab:blue", "predictable"), (high, "tab:orange", "surprising")]:
    amplitude = lambda c: c[0] + c[1] * (s - mean.surprisal)  # word response + surprisal effect
    curve = amplitude(coef) * pupil_kernel(lags, TMAX)
    band = jackknife_ci(np.array([amplitude(c) * pupil_kernel(lags, TMAX) for c in loo]))
    ax.plot(lags, curve, color=color, label=f"{name} word ({s:.1f} bits)")
    ax.fill_between(lags, curve - band, curve + band, color=color, alpha=0.2, lw=0)
ax.axvline(0, color="k", lw=0.8)
ax.axhline(0, color="k", lw=0.5, ls=":")
ax.set_xlabel("s from word end", fontsize=8)
ax.set_ylabel("pupil dilation (mm)", fontsize=8)
ax.tick_params(labelsize=7)
ax.legend(fontsize=7, loc="upper right", frameon=False)
Path("figures").mkdir(exist_ok=True)
fig.savefig("figures/primary_result.png", dpi=300, bbox_inches="tight")
