import json
from pathlib import Path

import pandas as pd


def load_session(path):
    """Return (eye, events, meta) for a session folder, sorted by time, with t_s = seconds since start."""
    path = Path(path)
    meta = json.loads((path / "session.json").read_text())
    eye = pd.read_csv(path / "eye.csv").sort_values("t_ns", ignore_index=True)
    events = pd.read_csv(path / "events.csv").sort_values("t_ns", ignore_index=True)
    for df in (eye, events):
        df["t_s"] = (df.t_ns - meta["start_perf_ns"]) / 1e9
    return eye, events, meta
