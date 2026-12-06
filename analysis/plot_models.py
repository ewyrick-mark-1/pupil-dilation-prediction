from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from data import load_all
from deconv import jackknife_ci, pupil_kernel
from model import ALL_CONTROLS, fit_model

data = load_all()
low, high = pd.concat([w for _, _, w in data]).surprisal.quantile([0.125, 0.875])  # middle of each outer quartile
lags = np.linspace(-1, 3, 401)
fits = {(align, controls): fit_model(data, align, ALL_CONTROLS if controls else []) for align in ("start", "end") for controls in (False, True)}

# Figure 1: word and surprisal coefficients, each model's estimate with its 95% interval
fig, axes = plt.subplots(1, 2, figsize=(12, 3.5))
for ax, (k, name, unit) in zip(axes, [(0, "word", "mm"), (1, "surprisal", "mm per bit")]):
    for row, ((align, controls), (_, coef, loo, _, _)) in enumerate(fits.items()):
        ax.errorbar(coef[k], row, xerr=jackknife_ci(loo)[k], fmt="o", capsize=4,
                    color="tab:orange" if controls else "tab:blue")
    ax.set_yticks(range(len(fits)), [f"{a}, {'with' if c else 'without'} controls" for a, c in fits])
    ax.axvline(0, color="k", lw=0.8)
    ax.set(title=f"{name} ({unit}), 95% CI", xlabel=unit)
axes[1].set_yticklabels([])
Path("figures").mkdir(exist_ok=True)
fig.savefig("figures/model_coefficients.png", dpi=120, bbox_inches="tight")

# Figure 2: implied pupil response to a low- and a high-surprisal word, each model
fig, axes = plt.subplots(2, 2, figsize=(12, 7), sharex=True, sharey=True)
for ax, ((align, controls), (_, coef, loo, mean, _)) in zip(axes.T.flat, fits.items()):
    for s, color in [(low, "tab:blue"), (high, "tab:orange")]:
        amplitude = lambda c: c[0] + c[1] * (s - mean.surprisal)  # word + surprisal effect, other measures at average
        curve = amplitude(coef) * pupil_kernel(lags)
        band = jackknife_ci(np.array([amplitude(c) * pupil_kernel(lags) for c in loo]))
        ax.plot(lags, curve, color=color, label=f"{s:.1f} bits")
        ax.fill_between(lags, curve - band, curve + band, color=color, alpha=0.2)
    ax.axvline(0, color="k", lw=0.8)
    ax.axhline(0, color="k", lw=0.5, ls=":")
    ax.set(title=f"aligned to word {align}, {'with' if controls else 'without'} controls")
    ax.legend()
for ax in axes[1]:
    ax.set(xlabel="s from word")
for ax in axes[:, 0]:
    ax.set(ylabel="pupil (mm)")
fig.savefig("figures/model_responses.png", dpi=120, bbox_inches="tight")
