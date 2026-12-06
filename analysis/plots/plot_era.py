from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from clean import clean_pupil
from epochs import epochs
from load import load_session
from words import session_words

EXCLUDE = {"2026-11-25_231928"}  # session 01: older rig settings and closedness signal

snippets, words = [], []
for path in sorted(Path("../rig/sessions").iterdir()):
    if path.name in EXCLUDE:
        continue
    eye, events, meta = load_session(path)
    t, pupil = clean_pupil(eye)
    w = session_words(events, meta)
    lags, s = epochs(t, pupil, w.start)
    snippets.append(s)
    words.append(w)
snippets, words = np.vstack(snippets), pd.concat(words, ignore_index=True)

ok = ~np.isnan(snippets).any(axis=1)
low, high = words.surprisal.quantile([0.25, 0.75])
print(f"{ok.sum()} of {len(ok)} words kept; low quartile <= {low:.2f} bits, high quartile >= {high:.2f} bits")

fig, ax = plt.subplots(figsize=(8, 4))
for mask, name in [(words.surprisal <= low, "low surprisal (bottom 25%)"), (words.surprisal >= high, "high surprisal (top 25%)")]:
    s = snippets[ok & mask]
    mean, se = s.mean(axis=0), s.std(axis=0) / np.sqrt(len(s))
    ax.plot(lags, mean, label=f"{name}, n={len(s)}")
    ax.fill_between(lags, mean - se, mean + se, alpha=0.3)
ax.axvline(0, color="k", lw=0.8)
ax.axhline(0, color="k", lw=0.5, ls=":")
ax.set(xlabel="s from word onset", ylabel="pupil change (mm)", title="sessions 02-10, baseline -0.2-0 s")
ax.legend()
Path("figures").mkdir(exist_ok=True)
fig.savefig("figures/era_surprisal.png", dpi=120, bbox_inches="tight")
