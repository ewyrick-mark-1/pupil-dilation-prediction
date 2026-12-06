import re
from pathlib import Path

import pandas as pd

from textgrid import read_words

HERE = Path(__file__).parent
TEXTGRIDS = HERE / "../../naturalstories/audio"  # sparse clone of languageMIT/naturalstories @ 4700daa
SURPRISAL = HERE / "../surprisal-rt/dataset.csv"  # GPT-2 surprisal per (item, zone)


def session_words(events, meta):
    """Words of the session's story with start/end on the rig clock (s, same axis as eye.t_s) and GPT-2 surprisal."""
    audio = meta.get("audio_path", meta.get("audio_file"))  # session 01 predates audio_path
    story = int(re.search(r"(\d+)\.wav$", audio)[1])
    audio_onset = events.t_s[events.event == "audio_onset"].item()
    words = read_words(TEXTGRIDS / f"{story}_aligned.TextGrid")
    words[["start", "end"]] += audio_onset  # TextGrid times are from the start of the audio file
    corpus = pd.read_csv(SURPRISAL, usecols=["item", "zone", "word", "surprisal", "word_len", "log_freq"])
    corpus = corpus.rename(columns={"word": "text"})  # the corpus spelling, with punctuation ("earth.")
    return words.merge(corpus, on=["item", "zone"], how="left", validate="one_to_one")
