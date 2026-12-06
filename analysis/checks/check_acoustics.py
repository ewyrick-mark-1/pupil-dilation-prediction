"""Check 12: is the surprisal effect explained by how the words were spoken (loudness, pitch, sound level)?

Run from analysis/: python -m checks.check_acoustics
"""
import pandas as pd

from data import load_all
from deconv import jackknife_ci
from model import ACOUSTIC_CONTROLS, ALIGN, PRESS_MASK, TMAX, fit_model

data = load_all(press_mask=PRESS_MASK)
words = pd.concat([w for _, _, w in data])
print("correlation of surprisal with each acoustic measure (all words):")
for m in ["loudness", "pitch", "loudness_prominence", "pitch_prominence"]:
    print(f"  {m:20s} r = {words.surprisal.corr(words[m]):+.3f}")

for label, controls in [("primary (no acoustics)", []),
                        *[(f"+ {c}", [c]) for c in ACOUSTIC_CONTROLS],
                        ("+ all three", ACOUSTIC_CONTROLS)]:
    names, coef, loo, _, r = fit_model(data, ALIGN, controls, TMAX)
    ci = jackknife_ci(loo)
    print(f"\n{label}: held-out r {r.mean():.4f}")
    for name, c, h in zip(names, coef, ci):
        print(f"  {name:20s} {c:+.5f}  95% CI [{c - h:+.5f}, {c + h:+.5f}]{'  *' if abs(c) > h else ''}")
