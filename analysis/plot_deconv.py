import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from clean import clean_pupil
from deconv import LAGS, audio_only, fit, jackknife, jackknife_ci
from epochs import epochs
from load import load_session
from prepare import OUT_HZ, prepare
from words import session_words

ALIGN = sys.argv[1] if len(sys.argv) > 1 else "start"  # time-lock words to their "start" or "end"
EXCLUDE = {"2026-11-25_231928"}  # session 01: older rig settings and closedness signal
NAMES = ["low surprisal (bottom 25%)", "middle 50%", "high surprisal (top 25%)"]

data = []
for path in sorted(Path("../rig/sessions").iterdir()):
    if path.name not in EXCLUDE:
        eye, events, meta = load_session(path)
        t, y = prepare(*clean_pupil(eye))  # filter the whole session, so the filters' edge effects stay outside the audio
        data.append((t, audio_only(t, y, events), session_words(events, meta)))
low, high = pd.concat([w for _, _, w in data]).surprisal.quantile([0.25, 0.75])


def group(w):
    return [w[w.surprisal <= low], w[(w.surprisal > low) & (w.surprisal < high)], w[w.surprisal >= high]]


sessions = [(t, y, [g[ALIGN] for g in group(w)]) for t, y, w in data]
curves, loo = fit(sessions), jackknife(sessions)
ci = jackknife_ci(loo)
diff, diff_ci = curves[2] - curves[0], jackknife_ci(loo[:, 2] - loo[:, 0])
lags = LAGS / OUT_HZ

fig, (before, after, contrast) = plt.subplots(1, 3, figsize=(20, 4), sharex=True)
for k in (0, 2):
    snippets = np.vstack([epochs(t, y, group(w)[k][ALIGN], OUT_HZ)[1] for t, y, w in data])
    snippets = snippets[~np.isnan(snippets).any(axis=1)]
    before.plot(lags, snippets.mean(axis=0), label=f"{NAMES[k]}, n={len(snippets)}")
    after.plot(lags, curves[k], label=NAMES[k])
    after.fill_between(lags, curves[k] - ci[k], curves[k] + ci[k], alpha=0.25)
after.plot(lags, curves[1], color="0.6", lw=1, label=NAMES[1])
contrast.plot(lags, diff, "k")
contrast.fill_between(lags, diff - diff_ci, diff + diff_ci, color="k", alpha=0.2, label="95% CI, leave-one-session-out")
before.set(title="before: event-related average (baseline -0.2-0 s)", ylabel="pupil change (mm)")
after.set(title="after: deconvolved response per word (95% CI)", ylabel="pupil (mm)")
contrast.set(title="high minus low surprisal (deconvolved)", ylabel="difference (mm)")
for ax in (before, after, contrast):
    ax.axvline(0, color="k", lw=0.8)
    ax.axhline(0, color="k", lw=0.5, ls=":")
    ax.set(xlabel=f"s from word {ALIGN}")
    ax.legend(fontsize=8)
Path("figures").mkdir(exist_ok=True)
fig.savefig(f"figures/deconv_{ALIGN}.png", dpi=120, bbox_inches="tight")
