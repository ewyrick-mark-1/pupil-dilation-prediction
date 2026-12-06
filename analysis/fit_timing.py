from pathlib import Path

import matplotlib.pyplot as plt

from data import load_all
from deconv import jackknife_ci
from model import ALL_CONTROLS, fit_model

TMAX = [0.5, 0.7, 0.93, 1.2, 1.5, 2.0, 2.5]  # assumed response peak times (s); 0.93 is Hoeks & Levelt

data = load_all()
fig, ax = plt.subplots(figsize=(8, 4))
for controls in (False, True):
    for align in ("start", "end"):
        rs = []
        print(f"aligned to word {align}, {'with' if controls else 'without'} controls:")
        for tmax in TMAX:
            _, coef, loo, _, r = fit_model(data, align, ALL_CONTROLS if controls else [], tmax)
            ci = jackknife_ci(loo)
            rs.append(r.mean())
            print(f"  peak {tmax:.2f} s  held-out r {r.mean():+.4f}  word {coef[0]:+.4f} ± {ci[0]:.4f}"
                  f"  surprisal {coef[1]:+.5f} ± {ci[1]:.5f}{'  *' if abs(coef[1]) > ci[1] else ''}")
        ax.plot(TMAX, rs, "o-" if controls else "o--", label=f"{align}, {'with' if controls else 'without'} controls")
ax.axhline(0, color="k", lw=0.5, ls=":")
ax.set(xlabel="assumed response peak (s)", ylabel="held-out r (mean over sessions)",
       title="which response timing predicts unseen sessions best")
ax.legend()
Path("figures").mkdir(exist_ok=True)
fig.savefig("figures/timing.png", dpi=120, bbox_inches="tight")
