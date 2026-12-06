import re
from pathlib import Path

import numpy as np
import pandas as pd

from acoustics import AUDIO, add_acoustics
from textgrid import read_words

HERE = Path(__file__).parent
SURPRISAL = HERE / "../surprisal-rt/dataset.csv"  # GPT-2 surprisal per (item, zone)


def story_number(meta):
    """The Natural Stories story a session played (naturalstories_02.wav -> 2)."""
    audio = meta.get("audio_path", meta.get("audio_file"))  # session 01 predates audio_path
    return int(re.search(r"(\d+)\.wav$", audio)[1])


def session_words(events, meta):
    """Words of the session's story with start/end on the rig clock (s, same axis as eye.t_s) and GPT-2 surprisal."""
    story = story_number(meta)
    audio_onset = events.t_s[events.event == "audio_onset"].item()
    words = add_acoustics(read_words(AUDIO / f"{story}_aligned.TextGrid"), story)
    words["file_start"], words["file_end"] = words.start, words.end  # s into the audio file
    words[["start", "end"]] += audio_onset  # rig clock
    corpus = pd.read_csv(SURPRISAL, usecols=["item", "zone", "word", "surprisal", "word_len", "log_freq"])
    corpus = corpus.rename(columns={"word": "text"})  # the corpus spelling, with punctuation ("earth.")
    corpus["unigram"] = -corpus.log_freq * np.log2(10)  # context-free surprisal: -log2 count, in bits up to a constant
    return words.merge(corpus, on=["item", "zone"], how="left", validate="one_to_one")
