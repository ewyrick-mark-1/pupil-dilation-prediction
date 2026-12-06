import sys
from pathlib import Path

import matplotlib.pyplot as plt

from clean import clean_pupil
from load import load_session
from words import story_number
from prepare import HIGHPASS_HZ, LOWPASS_HZ, OUT_HZ, highpass, lowpass, prepare

path = Path(sys.argv[1])
t0, t1 = (float(a) for a in sys.argv[2:4]) if len(sys.argv) > 2 else (0, float("inf"))
eye, events, meta = load_session(path)
t, pupil = clean_pupil(eye)
low = lowpass(pupil)
band = highpass(low)
tp, prepared = prepare(t, pupil)

w, wp = (t >= t0) & (t <= t1), (tp >= t0) & (tp <= t1)
fig, axes = plt.subplots(3, 1, figsize=(16, 9), sharex=True)
axes[0].plot(t[w], pupil[w], color="0.6", lw=1, label="cleaned (50 Hz)")
axes[0].plot(t[w], low[w], "k", lw=1, label=f"low-passed {LOWPASS_HZ} Hz")
axes[1].plot(t[w], low[w], "k", lw=1, label="low-passed")
axes[1].plot(t[w], (low - band)[w], "r", lw=1.5, label=f"drift removed by the {HIGHPASS_HZ} Hz high-pass")
axes[2].plot(tp[wp], prepared[wp], "b", lw=1, label=f"prepared: low + high-passed, {OUT_HZ} Hz")
axes[2].axhline(0, color="k", lw=0.5, ls=":")
for ax in axes:
    ax.set(ylabel="pupil (mm)")
    ax.legend(loc="upper right")
axes[0].set(title=path.name)
axes[2].set(xlabel="time (s)")
Path("figures").mkdir(exist_ok=True)
span = "full" if t1 == float("inf") else f"{t0:g}-{t1:g}s"
fig.savefig(f"figures/story{story_number(meta):02d}_filtering_{span}.png", dpi=110, bbox_inches="tight")
