"""Check 2: does adding surprisal improve prediction of unseen sessions? (primary spec, word-only vs word + surprisal)

Run from analysis/: python -m checks.check_prediction
"""
from data import load_all
from model import ALIGN, PRESS_MASK, TMAX, fit_model

data = load_all(press_mask=PRESS_MASK)
r_word = fit_model(data, ALIGN, [], TMAX, surprisal=False)[4]
r_both = fit_model(data, ALIGN, [], TMAX)[4]
gain = r_both - r_word

print("session  word only  word + surprisal  gain")
for (t, _, w), a, b, g in zip(data, r_word, r_both, gain):
    print(f"  story {w.item.iloc[0]:2d}  {a:+.4f}    {b:+.4f}          {g:+.4f}")
print(f"  mean      {r_word.mean():+.4f}    {r_both.mean():+.4f}          {gain.mean():+.4f}")
print(f"surprisal improved held-out prediction in {(gain > 0).sum()} of {len(gain)} sessions")
