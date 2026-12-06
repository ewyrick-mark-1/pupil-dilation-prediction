"""Check 4: does the primary result depend on filter or cleaning settings? Changes one setting at a time.

Run from analysis/: python -m checks.check_preprocessing
"""
import clean
import prepare
from data import load_all
from deconv import jackknife_ci
from model import ALIGN, PRESS_MASK, TMAX, fit_model

VARIANTS = [  # (module, setting, alternative values); the defaults are in clean.py and prepare.py
    (prepare, "HIGHPASS_HZ", [0.02, 0.1]),
    (prepare, "LOWPASS_HZ", [2, 8]),
    (clean, "CLOSED_MAX", [0.07, 0.2]),
    (clean, "SPIKE_MM", [0.2, 0.5]),
    (clean, "BLINK_CLOSED", [0.04, 0.07]),
    (clean, "PAD_AFTER", [0.05, 0.3]),
    (clean, "MAX_GAP_S", [0.25, 1.0]),
]


def report(label):
    data = load_all(press_mask=PRESS_MASK)
    _, coef, loo, _, r = fit_model(data, ALIGN, [], TMAX)
    c, h = coef[1], jackknife_ci(loo)[1]
    print(f"  {label:24s} surprisal {c:+.5f}  95% CI [{c - h:+.5f}, {c + h:+.5f}]{'  *' if abs(c) > h else '   '}"
          f"  held-out r {r.mean():.4f}")


report("defaults")
for module, name, values in VARIANTS:
    default = getattr(module, name)
    for value in values:
        setattr(module, name, value)  # the functions read these module constants when called
        report(f"{name} = {value} ({default})")
    setattr(module, name, default)
