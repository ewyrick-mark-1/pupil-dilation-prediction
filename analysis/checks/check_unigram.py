"""Check 14: is it contextual prediction (GPT-2 surprisal) or context-free rarity (unigram surprisal)?

Unigram surprisal = -log2 of the word's Google Books count: how unexpected the word is with no context.
Run from analysis/: python -m checks.check_unigram
"""
import pandas as pd

from data import load_all
from deconv import jackknife_ci
from model import ALIGN, PRESS_MASK, TMAX, fit_model

data = load_all(press_mask=PRESS_MASK)
words = pd.concat([w for _, _, w in data])
print(f"correlation of GPT-2 and unigram surprisal: r = {words.surprisal.corr(words.unigram):+.3f}")
print(f"mean (sd) in bits: GPT-2 {words.surprisal.mean():.1f} ({words.surprisal.std():.1f}),"
      f" unigram sd {words.unigram.std():.1f} (unigram mean is only defined up to a constant)")

for label, controls, surprisal in [("word + GPT-2 (primary)", [], True),
                                   ("word + unigram", ["unigram"], False),
                                   ("word + GPT-2 + unigram", ["unigram"], True)]:
    names, coef, loo, _, r = fit_model(data, ALIGN, controls, TMAX, surprisal)
    ci = jackknife_ci(loo)
    print(f"\n{label}: held-out r {r.mean():.4f}")
    for name, c, h in zip(names[1:], coef[1:], ci[1:]):  # skip the word response
        print(f"  {name:10s} {c:+.5f} mm/bit  95% CI [{c - h:+.5f}, {c + h:+.5f}]{'  *' if abs(c) > h else ''}")
