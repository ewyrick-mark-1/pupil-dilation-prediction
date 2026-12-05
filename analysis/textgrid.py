import re

import pandas as pd

INTERVAL = re.compile(r'xmin = ([\d.]+)\s+xmax = ([\d.]+)\s+text = "(.*)"')
LABEL = re.compile(r"(.+?) / (\d+)\.(\d+)(?:\.(?:\d+|word))?$")  # WORD / story.zone, optional .part or .word
MARKERS = ("", "<s>", "</s>", "<s")  # sentence markers and silence, not words


def read_words(path):
    """One row per word (item, zone) of a Natural Stories TextGrid, with start and end in s.

    Words split into parts (LONG / 1.55.1, BEARDED / 1.55.3) are merged: first part's start, last part's end.
    """
    words_tier = open(path).read().split('name = "phones"')[0]
    rows = []
    for start, end, text in INTERVAL.findall(words_tier):
        m = LABEL.match(text.strip(' "'))
        if m:
            rows.append((m[1], int(m[2]), int(m[3]), float(start), float(end)))
        elif text.strip() not in MARKERS:
            raise ValueError(f"unparsed label {text!r} in {path}")
    df = pd.DataFrame(rows, columns=["word", "item", "zone", "start", "end"])
    return df.groupby(["item", "zone"], as_index=False).agg(
        word=("word", " ".join), start=("start", "min"), end=("end", "max"))
