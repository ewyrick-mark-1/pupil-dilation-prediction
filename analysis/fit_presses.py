import numpy as np

from data import load_all
from deconv import jackknife_ci
from model import ALL_CONTROLS, fit_model

TMAX = 1.2  # response peak chosen by held-out prediction (fit_timing.py)
MASKS = [None, (10, 5), (15, 5), (30, 5)]  # s before / after each mind-wandering press

for mask in MASKS:
    data = load_all(press_mask=mask)
    kept = sum(np.isfinite(y).sum() for _, y, _ in data)
    print(f"press mask {mask or 'none'}: {kept} samples")
    for controls in (False, True):
        names, coef, loo, _, r = fit_model(data, "end", ALL_CONTROLS if controls else [], TMAX)
        ci = jackknife_ci(loo)
        print(f"  {'with' if controls else 'without'} controls: held-out r {r.mean():.4f}  word {coef[0]:+.4f} ± {ci[0]:.4f}"
              f"  surprisal {coef[1]:+.5f} ± {ci[1]:.5f}{'  *' if abs(coef[1]) > ci[1] else ''}")
