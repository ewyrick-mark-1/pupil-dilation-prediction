import sys
from pathlib import Path

import matplotlib.pyplot as plt

from clean import clean_pupil
from load import load_session
from words import session_words, story_number

path = Path(sys.argv[1])
t0, t1 = float(sys.argv[2]), float(sys.argv[3])
eye, events, meta = load_session(path)
t, pupil = clean_pupil(eye)
words = session_words(events, meta)
words = words[(words.start >= t0) & (words.start <= t1)]

fig, ax = plt.subplots(figsize=(16, 4))
w = (t >= t0) & (t <= t1)
ax.plot(t[w], pupil[w], "k", lw=1)
cmap, top = plt.cm.viridis, words.surprisal.max()
for _, row in words.iterrows():
    ax.axvline(row.start, color=cmap(row.surprisal / top), lw=1.5)
    ax.text(row.start, 1.01, row.word.lower(), transform=ax.get_xaxis_transform(), rotation=60, fontsize=7)
fig.colorbar(plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(0, top)), ax=ax, label="surprisal (bits)", pad=0.01)
ax.set(xlabel="time (s)", ylabel="pupil (mm)", xlim=(t0, t1))
Path("figures").mkdir(exist_ok=True)
fig.savefig(f"figures/story{story_number(meta):02d}_word_alignment_{t0:g}-{t1:g}s.png", dpi=110, bbox_inches="tight")
