"""Which stimuli have already been recorded, from the sessions on disk."""
import csv
import json

def _session_status(folder):
    """None (never reached audio), "complete" (the audio played to its natural end: an audio_end
    event, whatever ended the session afterwards) or "partial". Raises on unreadable files."""
    info = json.loads((folder / "session.json").read_text())
    sha = info["audio_sha256"]
    with open(folder / "events.csv", newline="") as f:
        events = [(r["event"], r["detail"]) for r in csv.DictReader(f)]
    if not any(e == "audio_onset" for e, _ in events):
        return sha, None
    return sha, "complete" if any(e == "audio_end" for e, _ in events) else "partial"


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
