import sys
from pathlib import Path

import matplotlib.pyplot as plt

from clean import closed_mask, pad_blinks, spike_mask
from load import load_session

path = Path(sys.argv[1])
t0, t1 = (float(a) for a in sys.argv[2:4]) if len(sys.argv) > 2 else (0, float("inf"))
eye, events, meta = load_session(path)
eye = eye.drop_duplicates("tracker_ts_ms")

fig, axes = plt.subplots(2, 1, figsize=(16, 6), sharex=True)
for ax, side in zip(axes, ("left", "right")):
    t, pupil = eye.t_s.to_numpy(), eye[f"{side}_pupil_mm"].to_numpy()
    closed = closed_mask(eye[f"{side}_closed"])
    spike = spike_mask(pupil) & ~closed
    pad = pad_blinks(t, closed | spike) & ~closed & ~spike
    kept = ~(closed | spike | pad)
    w = (t >= t0) & (t <= t1)
    for mask, color, name in [(kept, "tab:blue", "kept"), (closed, "red", "closed"),
                              (spike, "orange", "spike"), (pad, "purple", "blink pad")]:
        ax.plot(t[w & mask], pupil[w & mask], ".", ms=2 if name == "kept" else 3, color=color,
                label=f"{name} {mask.mean():.1%}")
    ax.set(ylabel=f"{side} pupil (mm)")
    ax.legend(loc="upper right", ncol=4)
axes[0].set(title=f"{path.name}  (percentages: whole session)")
axes[1].set(xlabel="time (s)")
Path("figures").mkdir(exist_ok=True)
fig.savefig(f"figures/{path.name}_mask_{t0:g}-{t1:g}.png", dpi=110, bbox_inches="tight")
