import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from clean import RATE_HZ, blink_mask, clean_pupil, closed_mask, spike_mask
from load import load_session
from words import story_number

path = Path(sys.argv[1])
t0, t1 = (float(a) for a in sys.argv[2:4]) if len(sys.argv) > 2 else (0, float("inf"))
eye, events, meta = load_session(path)
eye = eye.drop_duplicates("tracker_ts_ms")

fig, axes = plt.subplots(3, 1, figsize=(16, 9), sharex=True)
both_bad = True
any_blink = blink_mask(eye.t_s, eye.left_closed) | blink_mask(eye.t_s, eye.right_closed)
for ax, side in zip(axes, ("left", "right")):
    t, pupil = eye.t_s.to_numpy(), eye[f"{side}_pupil_mm"].to_numpy()
    closed = closed_mask(eye[f"{side}_closed"])
    spike = spike_mask(pupil) & ~closed
    blink = any_blink & ~closed & ~spike
    kept = ~(closed | spike | blink)
    both_bad = both_bad & ~kept
    w = (t >= t0) & (t <= t1)
    for mask, color, name in [(kept, "tab:blue", "kept"), (closed, "red", "closed"),
                              (spike, "orange", "spike"), (blink, "purple", "blink")]:
        ax.plot(t[w & mask], pupil[w & mask], ".", ms=2 if name == "kept" else 3, color=color,
                label=f"{name} {mask.mean():.1%}")
    ax.set(ylabel=f"{side} pupil (mm)")
    ax.legend(loc="upper right", ncol=4)
    axes[2].plot(t[w & kept], pupil[w & kept], ".", ms=1, alpha=0.4, label=f"{side} kept")

t, pupil = clean_pupil(eye)
w = (t >= t0) & (t <= t1)
axes[2].plot(t[w], pupil[w], "k", lw=1, label=f"combined {RATE_HZ} Hz (both eyes bad {both_bad.mean():.1%}, missing {np.isnan(pupil).mean():.1%})")
axes[2].set(ylabel="pupil (mm)", xlabel="time (s)")
axes[2].legend(loc="upper right", ncol=3)
axes[0].set(title=f"{path.name}  (percentages: whole session)")
Path("figures").mkdir(exist_ok=True)
span = "full" if t1 == float("inf") else f"{t0:g}-{t1:g}s"
fig.savefig(f"figures/story{story_number(meta):02d}_cleaning_{span}.png", dpi=110, bbox_inches="tight")
