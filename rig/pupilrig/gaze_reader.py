"""Read Bigscreen's VRCFTMemmapData shared memory (the block their VRCFT module copies from).

Layout from BigscreenVR/VRCFT-Beyond BeyondExtTrackingModule.cs (SharedGazeData).
The writer is undocumented and sometimes republishes an older Timestamp, so every
change is logged as read; sorting and dedup happen in post.
"""
import ctypes
import statistics
import struct
import threading
import time
from ctypes import wintypes

NAME = "VRCFTMemmapData"
FMT = "=10fqi4f"
SIZE = struct.calcsize(FMT)
EYE_COLUMNS = (
    "t_ns", "tracker_ts_ms", "is_valid", "left_pupil_mm", "right_pupil_mm",
    "left_closed", "right_closed", "left_x", "left_y", "left_z",
    "right_x", "right_y", "right_z", "combined_x", "combined_y", "combined_z", "confidence",
)

_FILE_MAP_READ = 0x0004
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenFileMappingW.restype = wintypes.HANDLE
_k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_k32.MapViewOfFile.restype = ctypes.c_void_p
_k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                               wintypes.DWORD, ctypes.c_size_t]
_k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


class GazeSourceMissing(Exception):
    pass


def parse(raw: bytes) -> tuple:
    (lx, ly, lz, rx, ry, rz, cx, cy, cz, conf,
     ts, valid, l_closed, r_closed, l_mm, r_mm) = struct.unpack(FMT, raw)
    return (ts, valid, l_mm, r_mm, l_closed, r_closed,
            lx, ly, lz, rx, ry, rz, cx, cy, cz, conf)


class SharedMemoryView:
    """Read-only view. Opens an existing block; never creates one."""

    def __init__(self, name: str = NAME):
        handle = None
        for candidate in (name, "Local\\" + name, "Global\\" + name):
            handle = _k32.OpenFileMappingW(_FILE_MAP_READ, False, candidate)
            if handle:
                break
        if not handle:
            raise GazeSourceMissing(
                f"shared memory '{name}' not found - is the Bigscreen Beyond software running?")
        view = _k32.MapViewOfFile(handle, _FILE_MAP_READ, 0, 0, SIZE)
        if not view:
            _k32.CloseHandle(handle)
            raise GazeSourceMissing(f"could not map '{name}' (error {ctypes.get_last_error()})")
        self._handle, self._view = handle, view

    def read(self) -> bytes:
        return ctypes.string_at(self._view, SIZE)

    def close(self):
        _k32.UnmapViewOfFile(self._view)
        _k32.CloseHandle(self._handle)


class GazeReader(threading.Thread):
    """Polls the view and hands every changed sample to the sink, stamped on arrival."""

    def __init__(self, view, clock, gap_s: float = 2.0, poll_s: float = 0.0005):
        super().__init__(name="gaze-reader", daemon=True)
        self._view, self._clock = view, clock
        self._gap_ns = int(gap_s * 1e9)
        self._poll_s = poll_s
        self._stop_evt = threading.Event()
        self._sink = None
        self.latest = None
        self.last_change_ns = clock.now_ns()
        self.in_gap = False
        self.error = None   # exception that killed the thread, if any

    def set_sink(self, eye, event):
        """eye(row) and event(t_ns, name, detail); pass None, None to detach."""
        self._sink = (eye, event) if eye else None

    def stop(self):
        self._stop_evt.set()
        self.join(timeout=1.0)

    def run(self):
        try:
            self._loop()
        except BaseException as e:   # the app loop reports it; never die silently
            self.error = e

    def _loop(self):
        last_raw = None
        while not self._stop_evt.is_set():
            raw = self._view.read()
            now = self._clock.now_ns()
            sink = self._sink
            if raw != last_raw:
                last_raw = raw
                row = (now, *parse(raw))
                self.latest = row
                self.last_change_ns = now
                if self.in_gap:
                    self.in_gap = False
                    if sink:
                        sink[1](now, "gaze_gap_end", "")
                if sink:
                    sink[0](row)
            elif not self.in_gap and now - self.last_change_ns > self._gap_ns:
                self.in_gap = True
                if sink:
                    sink[1](now, "gaze_gap_start", "")
            time.sleep(self._poll_s)


def collect(view, clock, seconds: float, poll_s: float = 0.0005) -> list:
    """Distinct rows seen over `seconds`, for the startup check."""
    rows, last = [], None
    end = clock.now_ns() + int(seconds * 1e9)
    while (now := clock.now_ns()) < end:
        raw = view.read()
        if raw != last:
            last = raw
            rows.append((now, *parse(raw)))
        time.sleep(poll_s)
    return rows


def check_samples(rows, wall_ms: int) -> list:
    """Problems that suggest the source is down or the layout has changed. Empty = OK."""
    problems = []
    distinct = len({r[1] for r in rows})
    if distinct < 10:
        problems.append(f"only {distinct} distinct tracker timestamps in the check window (expected ~120)")
    if not rows:
        return problems
    valid = [r for r in rows if r[2] == 1]
    if len(valid) < len(rows) / 2:
        problems.append(f"IsValid=1 on only {len(valid)} of {len(rows)} samples - is the headset on?")
    pupils = [p for r in valid for p in (r[3], r[4])]
    if pupils and not 1.0 <= statistics.median(pupils) <= 10.0:
        problems.append(f"median pupil {statistics.median(pupils):.3f} mm is outside 1-10 mm")
    skew_ms = abs(rows[-1][1] - wall_ms)
    if skew_ms > 5000:
        problems.append(f"tracker Timestamp is {skew_ms} ms from the wall clock (expected < 5000)")
    return problems
