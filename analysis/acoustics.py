from functools import lru_cache
from pathlib import Path

import numpy as np
import parselmouth
from parselmouth.praat import call

AUDIO = Path(__file__).parent / "../../naturalstories/audio"  # sparse clone of languageMIT/naturalstories @ 4700daa:
# N_aligned.TextGrid and N.wav (each WAV's SHA-256 matches its session.json)
NEIGHBOURS = 5  # prominence = a word's value minus the mean over this many words either side (and itself)


@lru_cache(maxsize=None)
def analyse(story):
    """Praat intensity (dB) and pitch (Hz) of a story's audio, computed once per story."""
    sound = parselmouth.Sound(str(AUDIO / f"{story}.wav"))
    return sound.to_intensity(), sound.to_pitch()


def add_acoustics(words, story):
    """Add loudness (mean dB) and pitch (mean Hz over voiced frames) per word, and their prominence.

    words: read_words output (start/end in s into the audio file). Unvoiced words get pitch prominence 0.
    """
    intensity, pitch = analyse(story)
    words["loudness"] = [call(intensity, "Get mean", s, e, "energy") for s, e in zip(words.start, words.end)]
    words["pitch"] = [call(pitch, "Get mean", s, e, "Hertz") for s, e in zip(words.start, words.end)]
    for m in ("loudness", "pitch"):
        local = words[m].rolling(2 * NEIGHBOURS + 1, center=True, min_periods=1).mean()
        words[f"{m}_prominence"] = (words[m] - local).fillna(0)
    return words


def envelope(t, w):
    """The session audio's loudness contour (dB) on the rig grid t; outside the audio, the quietest level."""
    intensity, _ = analyse(w.item.iloc[0])
    onset = (w.start - w.file_start).iloc[0]  # audio onset on the rig clock
    db = intensity.values[0]
    return np.interp(t - onset, intensity.xs(), db, left=db.min(), right=db.min())
