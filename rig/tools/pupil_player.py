"""Build a local HTML player for one session: rendered eyes driven by the logged pupil
diameters, played against the stimulus audio, with NO lag correction (timestamps as logged).

    rig/.venv/Scripts/python rig/tools/pupil_player.py rig/sessions/<id> [--textgrid PATH]

Writes <session>/player.html. Open it in a browser; it loads the audio from rig/stimuli/.
Word timings come from the same-stem .TextGrid beside the audio (old Natural Stories sessions fall
back to ../naturalstories next to this repo) and are placed at audio_onset + xmin.
"""
import argparse
import csv
import hashlib
import json
import os
import re
from pathlib import Path

RIG = Path(__file__).resolve().parent.parent
NS_AUDIO = RIG.parent.parent / "naturalstories" / "audio"


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_audio(info, stimuli=None):
    """Path of the session's audio under the stimuli folder: `audio_path` (relative, new sessions),
    else any file named `audio_file` anywhere below (old sessions, or the file was moved). A candidate
    is accepted only if its SHA-256 matches the session's, so a same-named different file is never
    paired with the pupil data. None (with a printed reason) if nothing matches."""
    stimuli = stimuli or RIG / "stimuli"
    want, name, rel = info.get("audio_sha256"), info["audio_file"], info.get("audio_path")
    first = [stimuli / rel] if rel and (stimuli / rel).is_file() else []
    if rel and not first:
        print(f"warning: recorded audio_path {rel} is missing; searching {stimuli} for {name}")
    others = sorted(p for p in stimuli.rglob("*") if p.is_file() and p.name == name) if stimuli.is_dir() else []
    for cand in first + [p for p in others if p not in first]:
        if want is None or _sha256(cand) == want:
            return cand
        print(f"warning: {cand} is not the file this session played (SHA-256 differs); skipped")
    return None


def find_textgrid(audio, audio_file):
    """Same-stem .TextGrid beside the audio, else the old ../naturalstories checkout layout."""
    if audio is not None:
        beside = audio.with_suffix(".TextGrid")
        if beside.exists():
            return beside
    m = re.match(r"naturalstories_(\d+)", audio_file)
    if m:
        return NS_AUDIO / f"{int(m.group(1))}_aligned.TextGrid"
    return None


def read_events(folder):
    with open(folder / "events.csv", newline="") as f:
        return [(int(r["t_ns"]), r["event"], r["detail"]) for r in csv.DictReader(f)]


def read_eye(folder, t0):
    cols = {k: [] for k in ("t", "lp", "rp", "lc", "rc", "v")}
    with open(folder / "eye.csv", newline="") as f:
        for r in csv.DictReader(f):
            cols["t"].append(round((int(r["t_ns"]) - t0) / 1e9, 4))
            cols["lp"].append(round(float(r["left_pupil_mm"]), 3))
            cols["rp"].append(round(float(r["right_pupil_mm"]), 3))
            cols["lc"].append(round(float(r["left_closed"]), 3))
            cols["rc"].append(round(float(r["right_closed"]), 3))
            cols["v"].append(int(r["is_valid"]))
    return cols


def read_words(textgrid):
    """(xmin, xmax, word) from the 'words' tier; labels look like 'IF / 1.1' or 'X / 9.344.word'."""
    text = Path(textgrid).read_text(encoding="utf-8", errors="replace")
    words_tier = text.split('name = "phones"')[0]
    out = []
    for xmin, xmax, label in re.findall(
            r'xmin = ([\d.]+)\s+xmax = ([\d.]+)\s+text = "([^"]*)"', words_tier):
        word = label.split(" / ")[0].strip()
        if word:
            out.append((round(float(xmin), 4), round(float(xmax), 4), word))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session", type=Path)
    ap.add_argument("--textgrid", type=Path)
    args = ap.parse_args()
    folder = args.session.resolve()
    info = json.loads((folder / "session.json").read_text())
    events = read_events(folder)
    t0 = next(t for t, e, d in events if e == "state")
    rel = lambda t: round((t - t0) / 1e9, 4)
    onset = next((t for t, e, d in events if e == "audio_onset"), None)
    if onset is None:
        raise SystemExit("no audio_onset in events.csv - this session never reached the audio phase")

    audio = resolve_audio(info)
    if audio is None:
        print(f"warning: audio {info.get('audio_path') or info['audio_file']} not found under {RIG / 'stimuli'}")
    tg = args.textgrid or find_textgrid(audio, info["audio_file"])
    words = read_words(tg) if tg and tg.exists() else []

    data = {
        "session": folder.name,
        "audio": os.path.relpath(audio or RIG / "stimuli" / info["audio_file"], folder).replace(os.sep, "/"),
        "audio_start": rel(onset),
        "end": rel(events[-1][0]),
        "eye": read_eye(folder, t0),
        "words": words,
        "flashes": [[rel(t), e == "flash_on"] for t, e, d in events if e in ("flash_on", "flash_off")],
        "shown": [[rel(t), d] for t, e, d in events if e == "frame_shown"],
        "mw": [rel(t) for t, e, d in events if e == "mind_wander"],
        "states": [[rel(t), d] for t, e, d in events if e == "state"],
    }
    html = TEMPLATE.replace("__DATA__", json.dumps(data, separators=(",", ":")))
    out = folder / "player.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out}  ({len(data['eye']['t'])} eye rows, {len(words)} words"
          f"{'' if words else ' - no TextGrid found'})")


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pupil Player</title>
<style>
:root { --bg:#14161a; --panel:#1d2026; --fg:#e8e8ea; --muted:#9aa0aa; --line:#2c3038;
        --left:#4fa3ff; --right:#ff8a4c; --flash:#fff3b0; --word:#b9f6ca; --mw:#ff5c8a; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font:14px/1.4 system-ui, sans-serif; }
main { max-width:1100px; margin:0 auto; padding:16px; }
h1 { font-size:18px; margin:0 0 4px; } .sub { color:var(--muted); margin:0 0 14px; }
.stage { display:grid; grid-template-columns:120px 1fr; gap:14px; align-items:stretch; }
.headset { border-radius:10px; border:1px solid var(--line); display:flex; flex-direction:column;
           align-items:center; justify-content:center; gap:6px; color:#333; font-size:12px; }
.headset .dot { width:8px; height:8px; border-radius:50%; background:#000; }
.eyes { background:var(--panel); border-radius:10px; padding:10px; }
canvas { display:block; width:100%; }
.row { display:flex; gap:16px; flex-wrap:wrap; align-items:center; margin:12px 0; }
.word { font-size:34px; font-weight:600; color:var(--word); min-height:46px; letter-spacing:.5px; }
.stat { color:var(--muted); } .stat b { color:var(--fg); font-variant-numeric:tabular-nums; }
button { background:#2d6cdf; color:#fff; border:0; border-radius:6px; padding:8px 16px; font-size:14px; cursor:pointer; }
input[type=range] { flex:1; min-width:200px; }
.chart { background:var(--panel); border-radius:10px; padding:8px; }
.legend span { margin-right:14px; } .sw { display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:4px; vertical-align:middle; }
.note { color:var(--muted); font-size:12px; margin-top:10px; }
</style></head><body><main>
<h1>Pupil Player</h1>
<p class="sub" id="sub"></p>
<div class="stage">
  <div class="headset" id="headset"><div class="dot"></div><div id="hslabel">headset</div></div>
  <div class="eyes"><canvas id="eyes" height="230"></canvas></div>
</div>
<div class="row">
  <button id="play">Play</button>
  <input type="range" id="seek" min="0" step="0.01" value="0">
  <span class="stat"><b id="clock">0.00</b> s</span>
</div>
<div class="row">
  <div class="word" id="word"></div>
</div>
<div class="row">
  <span class="stat">phase <b id="phase">-</b></span>
  <span class="stat">left <b id="lmm">-</b> mm</span>
  <span class="stat">right <b id="rmm">-</b> mm</span>
  <label class="stat">pupil exaggeration <input type="range" id="gain" min="1" max="6" step="0.5" value="3" style="width:120px;min-width:0"> <b id="gainv">3</b>x</label>
</div>
<div class="chart"><canvas id="chart" height="220"></canvas>
  <div class="legend stat"><span><i class="sw" style="background:var(--left)"></i>left pupil</span>
  <span><i class="sw" style="background:var(--right)"></i>right pupil</span>
  <span><i class="sw" style="background:var(--flash)"></i>white flash (logged)</span>
  <span><i class="sw" style="background:var(--word)"></i>word onsets</span>
  <span><i class="sw" style="background:var(--mw)"></i>mind-wander press</span></div>
</div>
<p class="note">Timestamps are exactly as logged: pupil samples at their arrival time, words at audio_onset + TextGrid time, flashes at their logged time.
No lag correction is applied, so any visible delay is the real end-to-end delay (pupillary response plus tracker/logging latency).
The exaggeration slider only scales how far the drawn pupil moves around the session's median size; the numbers and chart are unscaled.</p>
</main>
<audio id="audio" preload="auto"></audio>
<script>
const D = __DATA__;
const E = D.eye, N = E.t.length;
const $ = id => document.getElementById(id);
const audio = $("audio"); audio.src = D.audio;
$("sub").textContent = `session ${D.session} · audio starts at ${D.audio_start.toFixed(2)} s · ${N} pupil samples · ${D.words.length} words`;
$("seek").max = D.end;
const median = a => { const s = a.filter((x, i) => E.v[i] === 1 && x > 1).sort((p, q) => p - q); return s[s.length >> 1] || 5; };
const MED = { l: median(E.lp), r: median(E.rp) };

let t = 0, playing = false, lastPerf = 0;
function idxAt(arr, x) { let lo = 0, hi = arr.length - 1; if (x < arr[0]) return -1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (arr[m] <= x) lo = m; else hi = m - 1; } return lo; }
function stateAt(x, list) { let s = null; for (const [tt, v] of list) { if (tt <= x) s = v; else break; } return s; }
function wordAt(x) { const a = x - D.audio_start; if (a < 0) return "";
  let lo = 0, hi = D.words.length - 1;
  while (lo <= hi) { const m = (lo + hi) >> 1, w = D.words[m];
    if (a < w[0]) hi = m - 1; else if (a >= w[1]) lo = m + 1; else return w[2]; } return ""; }

function syncAudio() {
  const a = t - D.audio_start;
  if (playing && a >= 0 && a < (audio.duration || 1e9)) {
    if (audio.paused || Math.abs(audio.currentTime - a) > 0.15) { audio.currentTime = a; audio.play(); }
  } else if (!audio.paused) audio.pause();
}
function setT(x) { t = Math.max(0, Math.min(D.end, x)); syncAudio(); }
$("play").onclick = () => { playing = !playing; $("play").textContent = playing ? "Pause" : "Play";
  if (playing && t >= D.end) t = 0; lastPerf = performance.now(); syncAudio(); };
$("seek").oninput = e => setT(+e.target.value);
$("gain").oninput = e => $("gainv").textContent = e.target.value;

function fit(c) { const r = devicePixelRatio || 1, w = c.clientWidth, h = +c.getAttribute("height");
  if (c.width !== w * r) { c.width = w * r; c.height = h * r; } const g = c.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0); return [g, w, h]; }

function drawEye(g, cx, cy, R, mm, med, closed, valid, color, label) {
  const gain = +$("gain").value, irisR = R * 0.62;
  const pupR = Math.max(2, Math.min(irisR * 0.92, irisR * (med + (mm - med) * gain) / 12));
  g.save(); g.beginPath(); g.ellipse(cx, cy, R, R * 0.62, 0, 0, Math.PI * 2); g.clip();
  g.fillStyle = "#f3efe8"; g.fillRect(cx - R, cy - R, 2 * R, 2 * R);
  const grad = g.createRadialGradient(cx, cy, irisR * 0.2, cx, cy, irisR);
  grad.addColorStop(0, "#6b8fb3"); grad.addColorStop(1, "#2f4a66");
  g.fillStyle = grad; g.beginPath(); g.arc(cx, cy, irisR, 0, Math.PI * 2); g.fill();
  g.fillStyle = valid ? "#050505" : "#5a1d1d"; g.beginPath(); g.arc(cx, cy, pupR, 0, Math.PI * 2); g.fill();
  g.fillStyle = "rgba(255,255,255,.7)"; g.beginPath(); g.arc(cx - irisR * 0.35, cy - irisR * 0.35, irisR * 0.1, 0, Math.PI * 2); g.fill();
  const lid = Math.max(0, Math.min(1, closed)) * R * 0.62;
  g.fillStyle = "#c99a7b"; g.fillRect(cx - R, cy - R, 2 * R, R * 0.38 + lid); g.fillRect(cx - R, cy + R * 0.62 - lid, 2 * R, R);
  g.restore();
  g.strokeStyle = color; g.lineWidth = 3; g.beginPath(); g.ellipse(cx, cy, R, R * 0.62, 0, 0, Math.PI * 2); g.stroke();
  g.fillStyle = "#9aa0aa"; g.font = "13px system-ui"; g.textAlign = "center"; g.fillText(label, cx, cy + R * 0.62 + 18);
}

function draw() {
  const now = performance.now();
  if (playing) {
    const a = t - D.audio_start;
    if (!audio.paused && a >= 0) t = D.audio_start + audio.currentTime; else t += (now - lastPerf) / 1000;
    if (t >= D.end) { t = D.end; playing = false; $("play").textContent = "Play"; }
    syncAudio();
  }
  lastPerf = now;
  $("seek").value = t; $("clock").textContent = t.toFixed(2);
  const i = Math.max(0, idxAt(E.t, t));
  const shown = stateAt(t, D.shown) || "gray";
  $("headset").style.background = shown === "white" ? "#ffffff" : "#808080";
  $("hslabel").textContent = shown === "white" ? "FLASH" : "headset";
  $("phase").textContent = stateAt(t, D.states) || "-";
  $("lmm").textContent = E.lp[i].toFixed(2); $("rmm").textContent = E.rp[i].toFixed(2);
  $("word").textContent = wordAt(t);

  let [g, w, h] = fit($("eyes")); g.clearRect(0, 0, w, h);
  const R = Math.min(w / 4.6, 150);
  drawEye(g, w * 0.27, h / 2 - 8, R, E.lp[i], MED.l, E.lc[i], E.v[i] === 1, "#4fa3ff", "left");
  drawEye(g, w * 0.73, h / 2 - 8, R, E.rp[i], MED.r, E.rc[i], E.v[i] === 1, "#ff8a4c", "right");

  [g, w, h] = fit($("chart")); g.clearRect(0, 0, w, h);
  const span = 12, x0 = t - 8, x = s => (s - x0) / span * w;
  let lo = 1e9, hi = -1e9;
  const a0 = Math.max(0, idxAt(E.t, x0)), a1 = Math.max(0, idxAt(E.t, x0 + span));
  for (let k = a0; k <= a1; k++) if (E.v[k] === 1) { lo = Math.min(lo, E.lp[k], E.rp[k]); hi = Math.max(hi, E.lp[k], E.rp[k]); }
  if (lo > hi) { lo = 3; hi = 8; } const pad = Math.max(0.2, (hi - lo) * 0.15); lo -= pad; hi += pad;
  const y = v => h - 18 - (v - lo) / (hi - lo) * (h - 30);
  let on = null;
  for (const [ft, isOn] of D.flashes) { if (isOn) on = ft; else if (on !== null) {
      g.fillStyle = "rgba(255,243,176,.35)"; g.fillRect(x(on), 0, Math.max(2, x(ft) - x(on)), h - 14); on = null; } }
  g.strokeStyle = "rgba(185,246,202,.25)"; g.lineWidth = 1;
  for (const wd of D.words) { const s = D.audio_start + wd[0]; if (s < x0) continue; if (s > x0 + span) break;
    g.beginPath(); g.moveTo(x(s), h - 14); g.lineTo(x(s), h - 4); g.stroke(); }
  g.strokeStyle = "#ff5c8a"; for (const s of D.mw) if (s > x0 && s < x0 + span) { g.beginPath(); g.moveTo(x(s), 0); g.lineTo(x(s), h - 14); g.stroke(); }
  for (const [key, col] of [["lp", "#4fa3ff"], ["rp", "#ff8a4c"]]) {
    g.strokeStyle = col; g.lineWidth = 1.6; g.beginPath(); let pen = false;
    for (let k = a0; k <= a1; k++) { if (E.v[k] !== 1 || E[key][k] < 1) { pen = false; continue; }
      const px = x(E.t[k]), py = y(E[key][k]); if (pen) g.lineTo(px, py); else { g.moveTo(px, py); pen = true; } }
    g.stroke(); }
  g.strokeStyle = "#e8e8ea"; g.setLineDash([4, 4]); g.beginPath(); g.moveTo(x(t), 0); g.lineTo(x(t), h - 14); g.stroke(); g.setLineDash([]);
  g.fillStyle = "#9aa0aa"; g.font = "11px system-ui"; g.textAlign = "left";
  g.fillText(hi.toFixed(1) + " mm", 4, 12); g.fillText(lo.toFixed(1) + " mm", 4, h - 20);
  g.textAlign = "right"; g.fillText("now - 8 s ... now + 4 s", w - 4, 12);
  requestAnimationFrame(draw);
}
requestAnimationFrame(draw);
</script></body></html>
"""

if __name__ == "__main__":
    main()
