"""Primary analysis, fixed 2026-12-05, plus robustness checks that change one choice at a time.

Spec (chosen by held-out-session prediction or a priori, not by the surprisal result):
  sessions 02-10 (data.EXCLUDE); words time-locked to their END; Hoeks & Levelt response with peak 1.2 s;
  predictors: word + centred GPT-2 surprisal; 15 s before to 5 s after each mind-wandering press removed.
Effect of interest: surprisal coefficient (mm per bit) with its leave-one-session-out 95% interval.
"""
from data import load_all
from deconv import jackknife_ci
from model import ALL_CONTROLS, fit_model

ALIGN, TMAX, CONTROLS, PRESS_MASK = "end", 1.2, [], (15, 5)


def report(label, data, align=ALIGN, controls=CONTROLS, tmax=TMAX):
    names, coef, loo, _, r = fit_model(data, align, controls, tmax)
    c, h = coef[1], jackknife_ci(loo)[1]
    print(f"  {label:32s} surprisal {c:+.5f} mm/bit  95% CI [{c - h:+.5f}, {c + h:+.5f}]{'  *' if abs(c) > h else '   '}"
          f"  word {coef[0]:+.4f} mm  held-out r {r:.4f}")


data = load_all(press_mask=PRESS_MASK)
print("PRIMARY")
report("word + surprisal", data)

print("ROBUSTNESS: add controls")
for control in ALL_CONTROLS:
    report(f"+ {control}", data, controls=[control])
report("+ all controls", data, controls=ALL_CONTROLS)

print("ROBUSTNESS: response timing and alignment")
report("peak 0.93 s (textbook)", data, tmax=0.93)
report("peak 1.5 s", data, tmax=1.5)
report("aligned to word start", data, align="start")

print("ROBUSTNESS: mind-wandering mask")
for mask in [None, (10, 5), (30, 5)]:
    report(f"press mask {mask or 'none'}", load_all(press_mask=mask))
