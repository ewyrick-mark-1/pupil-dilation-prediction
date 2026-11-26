# Natural Stories

Futrell et al. (2021), *The Natural Stories corpus: a reading-time corpus of English texts
containing rare syntactic constructions*. Language Resources and Evaluation. CC BY-NC-SA 4.0.

Source: https://github.com/languageMIT/naturalstories at commit `4700daad696e942f5aba23c957a7423d0de66612`.

- `naturalstories_NN.wav` = `audio/N.wav` (mono, 16-bit, 44.1 kHz)
- `naturalstories_NN.TextGrid` = `audio/N_aligned.TextGrid` (`words` + `phones` tiers;
  word labels `WORD / story.position`, sometimes with a `.word` suffix)

Rebuild with `rig/.venv/Scripts/python rig/tools/import_naturalstories.py`.
Audio files are not committed; this file is.
