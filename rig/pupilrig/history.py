"""Which stimuli have already been recorded, from the sessions on disk."""
import csv
import json

COMPLETE_ENDS = {"audio_end", "time_limit"}


def _session_status(folder):
    """None (never reached audio), "complete" or "partial". Raises on unreadable files."""
    info = json.loads((folder / "session.json").read_text())
    sha = info["audio_sha256"]
    with open(folder / "events.csv", newline="") as f:
        events = [(r["event"], r["detail"]) for r in csv.DictReader(f)]
    if not any(e == "audio_onset" for e, _ in events):
        return sha, None
    ended = any(e == "session_end" and d in COMPLETE_ENDS for e, d in events)
    return sha, "complete" if ended else "partial"


def recorded_status(sessions_dir):
    """{audio sha256: "complete" | "partial"} over sessions/*. A session counts only if it logged
    audio_onset; unreadable sessions are skipped with a printed warning."""
    out = {}
    if not sessions_dir.is_dir():
        return out
    for folder in sorted(p for p in sessions_dir.iterdir() if p.is_dir()):
        try:
            sha, status = _session_status(folder)
        except Exception as e:
            print(f"warning: skipping session {folder.name} in recorded markers: {type(e).__name__}: {e}")
            continue
        if status is None:
            continue
        if out.get(sha) != "complete":
            out[sha] = status
    return out
