"""Quick probe: read Bigscreen's VRCFTMemmapData shared memory directly.

Layout copied from BigscreenVR/VRCFT-Beyond BeyondExtTrackingModule.cs
(SharedGazeData). Polls fast, keeps a row each time the tracker Timestamp
changes, prints a summary every few seconds, dumps everything to CSV.

    rig/.venv/Scripts/python rig/probe_memmap.py [--seconds 30]
"""
import argparse
import csv
import ctypes
import statistics
import struct
import time
from ctypes import wintypes

NAME = "VRCFTMemmapData"
FMT = "=10fqi4f"   # 10 floats, int64 Timestamp, int32 IsValid, 4 floats
FIELDS = ["LeftEyeX", "LeftEyeY", "LeftEyeZ", "RightEyeX", "RightEyeY", "RightEyeZ",
          "CombinedX", "CombinedY", "CombinedZ", "Confidence", "Timestamp", "IsValid",
          "LeftEyeClosedAmount", "RightEyeClosedAmount",
          "LeftEyePupilDiameterMm", "RightEyePupilDiameterMm"]
SIZE = struct.calcsize(FMT)

ap = argparse.ArgumentParser()
ap.add_argument("--seconds", type=float, default=30)
ap.add_argument("--out", default="probe_memmap.csv")
args = ap.parse_args()

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.OpenFileMappingW.restype = wintypes.HANDLE
k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
k32.MapViewOfFile.restype = ctypes.c_void_p
k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                              wintypes.DWORD, ctypes.c_size_t]
FILE_MAP_READ = 0x0004

# Open only; never create (a created-empty block would look like "no data").
h = None
for name in (NAME, "Local\\" + NAME, "Global\\" + NAME):
    h = k32.OpenFileMappingW(FILE_MAP_READ, False, name)
    if h:
        print(f"opened shared memory '{name}'")
        break
if not h:
    raise SystemExit(f"could not open '{NAME}' (error {ctypes.get_last_error()}): "
                     "the Bigscreen software that writes it isn't running, or uses another name")
view = k32.MapViewOfFile(h, FILE_MAP_READ, 0, 0, SIZE)
if not view:
    raise SystemExit(f"MapViewOfFile failed (error {ctypes.get_last_error()})")


def read():
    return dict(zip(FIELDS, struct.unpack(FMT, ctypes.string_at(view, SIZE))))


rows = []          # (t_ns, fields...) each time Timestamp changes
reads = 0
last_ts = None
start = time.perf_counter_ns()
next_print = 5
print(f"polling for {args.seconds:.0f}s ...")
try:
    while (now := time.perf_counter_ns()) - start < args.seconds * 1e9:
        d = read()
        reads += 1
        if d["Timestamp"] != last_ts:
            last_ts = d["Timestamp"]
            rows.append((now, *d.values()))
        if (now - start) / 1e9 >= next_print:
            next_print += 5
            el = (now - start) / 1e9
            print(f"\n--- t={el:.0f}s  {len(rows)} new samples ({len(rows) / el:.1f} Hz), {reads / el:.0f} reads/s")
            for k in ("Timestamp", "IsValid", "Confidence", "LeftEyePupilDiameterMm",
                      "RightEyePupilDiameterMm", "LeftEyeClosedAmount", "CombinedX", "CombinedY"):
                print(f"  {k:26s} {d[k]}")
        time.sleep(0.0005)
except KeyboardInterrupt:
    pass

print(f"\n=== {len(rows)} distinct samples")
if len(rows) > 2:
    arr = [(r[1:][FIELDS.index('Timestamp')], r[0]) for r in rows]
    ts_d = [b[0] - a[0] for a, b in zip(arr, arr[1:])]
    pc_d = [(b[1] - a[1]) / 1e6 for a, b in zip(arr, arr[1:])]
    print(f"tracker Timestamp step: median {statistics.median(ts_d)}  min {min(ts_d)}  max {max(ts_d)}  (units unknown)")
    print(f"arrival gap ms:         median {statistics.median(pc_d):.2f}  min {min(pc_d):.2f}  max {max(pc_d):.2f}")
    for side in ("Left", "Right"):
        v = [r[1 + FIELDS.index(f"{side}EyePupilDiameterMm")] for r in rows]
        print(f"{side} pupil mm: min {min(v):.3f}  max {max(v):.3f}  distinct values {len(set(v))}")
with open(args.out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["t_ns", *FIELDS])
    w.writerows(rows)
print(f"wrote {args.out}")
