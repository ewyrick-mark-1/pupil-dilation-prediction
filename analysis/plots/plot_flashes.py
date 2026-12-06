import sys
from pathlib import Path

import matplotlib.pyplot as plt

from load import load_session
from words import story_number

path = Path(sys.argv[1])
eye, events, meta = load_session(path)
flashes = events.t_s[(events.event == "frame_shown") & (events.detail == "white")]

fig, axes = plt.subplots(1, len(flashes), figsize=(3 * len(flashes), 3), sharey=True, squeeze=False)
for ax, t0 in zip(axes[0], flashes):
    w = eye[(eye.t_s > t0 - 2) & (eye.t_s < t0 + 5)]
    ax.plot(w.t_s - t0, w.left_pupil_mm, lw=0.8, label="left")
    ax.plot(w.t_s - t0, w.right_pupil_mm, lw=0.8, label="right")
    ax.axvline(0, color="gold", lw=2)
    ax.set(xlabel="s from flash")
axes[0][0].set(ylabel="pupil (mm)")
axes[0][0].legend()
fig.suptitle(path.name)
Path("figures").mkdir(exist_ok=True)
fig.savefig(f"figures/story{story_number(meta):02d}_flash_responses.png", dpi=120, bbox_inches="tight")
