from pathlib import Path

from clean import clean_pupil
from deconv import audio_only, mask_presses
from load import load_session
from prepare import prepare
from words import session_words

SESSIONS = Path(__file__).parent / "../rig/sessions"
EXCLUDE = {"2026-11-25_231928"}  # session 01: older rig settings and closedness signal


def session_paths():
    """The analysed session folders, in the order load_all returns them."""
    return [path for path in sorted(SESSIONS.iterdir()) if path.name not in EXCLUDE]


def load_all(press_mask=None):
    """Every analysed session as (t, pupil, words): prepared 25 Hz pupil (NaN outside the audio) and its words.

    press_mask: optional (before, after) in s; that window around each mind-wandering press becomes NaN.
    """
    data = []
    for path in session_paths():
        eye, events, meta = load_session(path)
        t, y = prepare(*clean_pupil(eye))  # filter the whole session, so the filters' edge effects stay outside the audio
        y = audio_only(t, y, events)
        if press_mask:
            y = mask_presses(t, y, events, *press_mask)
        data.append((t, y, session_words(events, meta)))
    return data
