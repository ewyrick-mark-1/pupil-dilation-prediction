"""eye.csv + events.csv, written by one background thread so producers never block on disk."""
import csv
import queue
import threading
import time
from pathlib import Path

_EMPTY = object()


class EventLog:
    def __init__(self, folder: Path, eye_columns, flush_every_s: float = 1.0):
        folder.mkdir(parents=True, exist_ok=True)
        self._flush_every_s = flush_every_s
        self._q = queue.SimpleQueue()
        self._closed = False
        self.error = None
        self._eye_f = open(folder / "eye.csv", "w", newline="")
        self._ev_f = open(folder / "events.csv", "w", newline="")
        self._eye = csv.writer(self._eye_f)
        self._ev = csv.writer(self._ev_f)
        self._eye.writerow(eye_columns)
        self._ev.writerow(["t_ns", "event", "detail"])
        self._thread = threading.Thread(target=self._run, name="event-log", daemon=True)
        self._thread.start()

    def eye(self, row):
        if not self._closed and self.error is None:
            self._q.put(("eye", row))

    def event(self, t_ns, name, detail=""):
        if not self._closed and self.error is None:
            self._q.put(("event", (t_ns, name, detail)))

    def close(self):
        if self._closed:
            return
        self._closed = True
        self._q.put(None)
        self._thread.join()
        if self.error is not None:
            raise RuntimeError(f"event log writer failed: {self.error!r}")

    def _run(self):
        last_flush = time.monotonic()
        try:
            while True:
                try:
                    item = self._q.get(timeout=0.1)
                except queue.Empty:
                    item = _EMPTY
                if item is None:
                    break
                if item is not _EMPTY:
                    kind, row = item
                    (self._eye if kind == "eye" else self._ev).writerow(row)
                if time.monotonic() - last_flush >= self._flush_every_s:
                    self._eye_f.flush()
                    self._ev_f.flush()
                    last_flush = time.monotonic()
        except Exception as e:
            self.error = e
        finally:
            for f in (self._eye_f, self._ev_f):
                try:
                    f.close()
                except Exception as e:
                    if self.error is None:
                        self.error = e
