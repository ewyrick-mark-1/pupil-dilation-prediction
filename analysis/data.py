from pathlib import Path

from clean import clean_pupil
from deconv import audio_only
from load import load_session
from prepare import prepare
from words import session_words

SESSIONS = Path(__file__).parent / "../rig/sessions"
EXCLUDE = {"2026-11-25_231928"}  # session 01: older rig settings and closedness signal


def load_all():
    """Every analysed session as (t, pupil, words): prepared 25 Hz pupil (NaN outside the audio) and its words."""
    data = []
    for path in sorted(SESSIONS.iterdir()):
        if path.name not in EXCLUDE:
            eye, events, meta = load_session(path)
            t, y = prepare(*clean_pupil(eye))  # filter the whole session, so the filters' edge effects stay outside the audio
            data.append((t, audio_only(t, y, events), session_words(events, meta)))
    return data
