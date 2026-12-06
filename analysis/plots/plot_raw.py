import sys
from pathlib import Path

import matplotlib.pyplot as plt

from load import load_session
from words import story_number

path = Path(sys.argv[1])
eye, events, meta = load_session(path)

fig, ax = plt.subplots(figsize=(16, 4))
ax.plot(eye.t_s, eye.left_pupil_mm, lw=0.5, label="left")
ax.plot(eye.t_s, eye.right_pupil_mm, lw=0.5, label="right")

frames = events[events.event == "frame_shown"]
for on, off, mode in zip(frames.t_s, frames.t_s.shift(-1), frames.detail):
    if mode == "white":
        ax.axvspan(on, off, color="gold", alpha=0.5)

for name in ("audio_onset", "audio_end"):
    for t in events.t_s[events.event == name]:
        ax.axvline(t, color="k", ls="--", lw=1)

ax.set(xlabel="time (s)", ylabel="pupil (mm)", title=f"{path.name}  {meta.get('audio_path', meta.get('audio_file'))}")
ax.legend(loc="upper right")
Path("figures").mkdir(exist_ok=True)
fig.savefig(f"figures/story{story_number(meta):02d}_raw_pupil.png", dpi=120, bbox_inches="tight")
