from data import load_all
from deconv import jackknife_ci
from model import ALL_CONTROLS, fit_model

data = load_all()
for controls in (False, True):
    for align in ("start", "end"):
        names, coef, loo, _, _ = fit_model(data, align, ALL_CONTROLS if controls else [])
        ci = jackknife_ci(loo)
        print(f"aligned to word {align}, {'with' if controls else 'without'} controls:")
        for name, c, h in zip(names, coef, ci):
            print(f"  {name:13s} {c:+.5f}  95% CI [{c - h:+.5f}, {c + h:+.5f}]{'  *' if abs(c) > h else ''}")
