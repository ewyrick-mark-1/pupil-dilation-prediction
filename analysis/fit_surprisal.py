import numpy as np
import pandas as pd

from data import load_all
from deconv import fit, jackknife, jackknife_ci, predictor

data = load_all()
mean_surprisal = pd.concat([w for _, _, w in data]).surprisal.mean()

for align in ("start", "end"):
    sessions = [(np.column_stack([predictor(t, w[align], np.ones(len(w))),  # a word happened
                                  predictor(t, w[align], w.surprisal - mean_surprisal)]), y)  # its surprisal, centred
                for t, y, w in data]
    coef, ci = fit(sessions), jackknife_ci(jackknife(sessions))
    print(f"aligned to word {align}:")
    for name, c, h in zip(["word (mm, average-surprisal word)", "surprisal (mm per bit)"], coef, ci):
        print(f"  {name:34s} {c:+.5f}  95% CI [{c - h:+.5f}, {c + h:+.5f}]")
