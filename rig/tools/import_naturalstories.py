"""Copy the Natural Stories audio + word alignments into rig/stimuli/naturalstories/.

    rig/.venv/Scripts/python rig/tools/import_naturalstories.py [--src ../naturalstories]

Each story N becomes naturalstories_NN.wav with its alignment beside it as
naturalstories_NN.TextGrid (from audio/N_aligned.TextGrid). Writes SOURCE.md with the
corpus commit. Audio is not committed to git; SOURCE.md is.
"""
import argparse
import shutil
import subprocess
from pathlib import Path

RIG = Path(__file__).resolve().parent.parent
DEFAULT_SRC = RIG.parent.parent / "naturalstories"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=DEFAULT_SRC)
    args = ap.parse_args()
    audio = args.src / "audio"
    out = RIG / "stimuli" / "naturalstories"
    out.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=args.src, capture_output=True,
                            text=True, check=True).stdout.strip()
    stories = sorted(int(p.stem) for p in audio.glob("*.wav") if p.stem.isdigit())
    for n in stories:
        stem = f"naturalstories_{n:02d}"
        shutil.copy2(audio / f"{n}.wav", out / f"{stem}.wav")
        shutil.copy2(audio / f"{n}_aligned.TextGrid", out / f"{stem}.TextGrid")
    (out / "SOURCE.md").write_text(
        "# Natural Stories\n\n"
        "Futrell et al. (2021), *The Natural Stories corpus: a reading-time corpus of English texts\n"
        "containing rare syntactic constructions*. Language Resources and Evaluation. CC BY-NC-SA 4.0.\n\n"
        f"Source: https://github.com/languageMIT/naturalstories at commit `{commit}`.\n\n"
        "- `naturalstories_NN.wav` = `audio/N.wav` (mono, 16-bit, 44.1 kHz)\n"
        "- `naturalstories_NN.TextGrid` = `audio/N_aligned.TextGrid` (`words` + `phones` tiers;\n"
        "  word labels `WORD / story.position`, sometimes with a `.word` suffix)\n\n"
        "Rebuild with `rig/.venv/Scripts/python rig/tools/import_naturalstories.py`.\n"
        "Audio files are not committed; this file is.\n", encoding="utf-8")
    print(f"copied {len(stories)} stories from {args.src} @ {commit[:7]} to {out}")


if __name__ == "__main__":
    main()
