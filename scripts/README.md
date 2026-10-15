# Primary scripts

This was produced with the help of Claude Code Opus 5.5 and should not be taken as final implementation, rather as verification or proof of concept. 

The scripts that produced the paper's results. Run from this directory.
Reads the corpus from `../surprisal-rt/data/` and cached checkpoint surprisal
from `../paper-code/surp/`; uses the venv at `../surprisal-rt/.venv`.

| Script | Produces | Author |
|---|---|---|
| `surprisal.py` | per-word surprisal in bits; sub-word→word via fast-tokenizer character offsets | ours (Figure 1) |
| `test_surprisal.py` | correctness checks (summed word surprisal == independent sentence surprisal, 1e-4) | ours |
| `build_dataset.py` | `dataset.csv` — surprisal ⋈ reading times ⋈ frequency, 10,256 words | ours |
| `analyze.py` | **Table 1** (+1.926 ms/bit, p = 5.4e-61) and partial-effect plot | ours |
| `make_sentitems.py` | Natural Stories → the authors' `.sentitems` input format | ours |
| `get_llm_surprisal.py` | checkpoint surprisal | **third-party**, Oh et al. 2024 (`byungdoh/llm_surprisal`, `eacl24`, `f037f8a`), patched: `.unsqueeze(0)` at two GPT-2 sites for `transformers>=4.30`; Pythia path unmodified |
| `run_sweep.sh` | drives the above over Pythia checkpoints (skips completed) | ours |
| `analyze_curve.py` | per-checkpoint ΔR², the peak-then-decline curve | ours |

```bash
PY=../surprisal-rt/.venv/bin/python
$PY test_surprisal.py && $PY build_dataset.py && $PY analyze.py   # Table 1
$PY make_sentitems.py && MODEL=EleutherAI/pythia-160m ./run_sweep.sh && $PY analyze_curve.py
```

Caveats (OLS on by-word means, in-sample fit, no held-out split, no mixed-effects)
are in `../paper-code/README.md`.
