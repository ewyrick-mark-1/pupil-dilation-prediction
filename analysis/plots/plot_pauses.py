import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from data import load_all
from deconv import LAGS, design, fit, jackknife, jackknife_ci
from model import PAUSE_S
from prepare import OUT_HZ

ALIGN = sys.argv[1] if len(sys.argv) > 1 else "end"  # time-lock words to their "start" or "end"
PAUSE_LAGS = np.arange(-1 * OUT_HZ, 4 * OUT_HZ + 1)  # -1 s to +4 s: room for a slow response

data = load_all()
low, high = pd.concat([w for _, _, w in data]).surprisal.quantile([0.25, 0.75])


def word_groups(w):
    return [w[w.surprisal <= low][ALIGN], w[(w.surprisal > low) & (w.surprisal < high)][ALIGN], w[w.surprisal >= high][ALIGN]]


def pause_starts(w):
    return w.end.shift(1)[w.start - w.end.shift(1) >= PAUSE_S]


n = len(LAGS)
results = {}
for with_pauses in (False, True):
    sessions = [(np.hstack([design(t, word_groups(w))] + ([design(t, [pause_starts(w)], PAUSE_LAGS)] if with_pauses else [])), y)
                for t, y, w in data]
    results[with_pauses] = fit(sessions), jackknife(sessions)

fig, axes = plt.subplots(1, 3, figsize=(20, 4))
for ax, with_pauses in zip(axes, (False, True)):
    coef, loo = results[with_pauses]
    for k, name, color in [(0, "low surprisal (bottom 25%)", "tab:blue"), (2, "high surprisal (top 25%)", "tab:orange")]:
        curve, ci = coef[k * n:(k + 1) * n], jackknife_ci(loo[:, k * n:(k + 1) * n])
        ax.plot(LAGS / OUT_HZ, curve, color=color, label=name)
        ax.fill_between(LAGS / OUT_HZ, curve - ci, curve + ci, color=color, alpha=0.2)
    ax.set(title=f"word responses, {'with' if with_pauses else 'without'} pauses in the model",
           xlabel=f"s from word {ALIGN}", ylabel="pupil (mm)")
coef, loo = results[True]
pause, pause_ci = coef[3 * n:], jackknife_ci(loo[:, 3 * n:])
axes[2].plot(PAUSE_LAGS / OUT_HZ, pause, "k")
axes[2].fill_between(PAUSE_LAGS / OUT_HZ, pause - pause_ci, pause + pause_ci, color="k", alpha=0.2)
n_pauses = sum(len(pause_starts(w)) for _, _, w in data)
axes[2].set(title=f"pause response ({n_pauses} silences >= {PAUSE_S} s)", xlabel="s from pause start", ylabel="pupil (mm)")
for ax in axes:
    ax.axvline(0, color="k", lw=0.8)
    ax.axhline(0, color="k", lw=0.5, ls=":")
axes[0].legend(fontsize=8)
axes[1].sharey(axes[0])
Path("figures").mkdir(exist_ok=True)
fig.savefig(f"figures/pauses_{ALIGN}.png", dpi=120, bbox_inches="tight")
