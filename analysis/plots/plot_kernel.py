from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from deconv import KERNEL_N, KERNEL_TMAX, pupil_kernel

t = np.linspace(-0.5, 4, 1000)
h = pupil_kernel(t)
half = t[h >= 0.5]

fig, ax = plt.subplots(figsize=(8, 4))
ax.plot(t, h, "k")
ax.axvline(KERNEL_TMAX, color="r", ls="--", lw=1, label=f"peak {KERNEL_TMAX} s")
ax.axvspan(half[0], half[-1], color="r", alpha=0.1, label=f"above half height {half[0]:.2f}-{half[-1]:.2f} s")
ax.axvline(0, color="k", lw=0.8)
ax.set(xlabel="s after the event", ylabel="response (peak = 1)",
       title=f"assumed pupil response (Hoeks & Levelt 1993, n={KERNEL_N}, tmax={KERNEL_TMAX} s)")
ax.legend()
Path("figures").mkdir(exist_ok=True)
fig.savefig("figures/kernel.png", dpi=120, bbox_inches="tight")
