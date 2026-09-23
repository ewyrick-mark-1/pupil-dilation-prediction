# Running the paper authors' own surprisal code

Follow-up to [`../surprisal-rt`](../surprisal-rt). Goal: check whether
`github.com/byungdoh/slm_surprisal` (Oh & Schuler 2023) has a usable
surprisal-extraction script, and if so run it.

## What's actually in `slm_surprisal`

**It has no surprisal-extraction script.** Despite the name, it is *LM training*
code: a GPT-NeoX fork (`gpt-neox/{configs,megatron,tools}`, `train_slms.py`) for
training the small LMs in the paper's Experiment 2. Using it as intended would
require cloning EleutherAI/gpt-neox at commit `038b01`, preparing 10,000 batches
of the Pile, and GPU training — far outside a checkpoint's budget. Its
pre-trained weights are **not** in the repo either ("too large to upload... can
be shared upon request").

Its README delegates surprisal calculation to a **different** repo:
[`byungdoh/llm_surprisal`](https://github.com/byungdoh/llm_surprisal). That one
does have a usable script, `get_llm_surprisal.py`, supporting GPT-2, GPT-Neo,
OPT and **Pythia checkpoints indexed by training step** — which is what makes
the training-data-amount curve reproducible. Both repos are vendored here.

## The one patch we had to make

`get_llm_surprisal.py` targets `transformers` v4.24. Under v4.57 the GPT-2 path
crashes:

```
IndexError: too many indices for tensor of dimension 2
  logits = self.lm_head(hidden_states[:, slice_indices, :])
```

The script passes GPT-2 an unbatched 1-D tensor, while other model families
already get `.unsqueeze(0)`. Modern GPT-2 `forward` indexes `hidden_states[:, ...]`
and requires the batch dimension. Fix: add `.unsqueeze(0)` at the two GPT-2
batch-construction sites (marked `# PATCHED` in the source). Logits are
`.squeeze(0)`'d downstream, so **results are unchanged** — this is an API
compatibility fix, not a modelling change. The Pythia path needed no patch.

Verification that the patch is faithful: our run of their script on their own
example sentence reproduces the surprisal values published in their README to
~3 decimals (`If` 8.8057 vs their 8.8062; `you` 1.4945 vs 1.4950). Residual
differences are torch-version float noise.

## Cross-validation of `../surprisal-rt`

Their GPT-2 output vs our independent implementation, over all 10,256 words:

| metric | value |
|---|---|
| correlation | **r = 0.999990** |
| mean abs difference | 0.00033 bits |
| words differing > 0.01 bits | 7 / 10,256 |
| max abs difference | 1.75 bits |

The 7 disagreements all sit at zones ~800–880, i.e. the sliding-window boundary,
where their 50%-overlap scheme and ours give a token slightly different left
context. Our offset-mapping word aggregation and their string-matching
aggregation agree everywhere else. **This independently validates the
hand-written implementation in `../surprisal-rt`.**

## Result: fit vs training data amount

This is the paper's actual claim, which `../surprisal-rt` explicitly could not
address with a single GPT-2. Pythia checkpoints across training steps
(2,097,152 tokens/step = 1024 seqs x 2048 tokens), scored on Natural Stories,
then `meanItemRT ~ word_len + log_freq + prev_word_len + prev_log_freq`
with and without `surprisal + prev_surprisal`. Fit = ΔR².

| model | peak fit at | ΔR² peak | ΔR² at 2.1B | ΔR² fully trained (300B) |
|---|---|---|---|---|
| pythia-70m | 8.39B tokens | 0.0358 | 0.0342 | 0.0336 |
| pythia-160m | 8.39B tokens | 0.0366 | 0.0353 | 0.0314 |

![training curve](training_curve.png)

**Qualitatively reproduced.** Fit rises steeply to a peak in the low billions of
training tokens and then *declines* with further training, while the models keep
getting better as language models (mean surprisal falls monotonically, 19.5 →
5.5 bits). That dissociation — LM quality improving while psychometric fit
degrades — is the paper's point.

**Quantitatively off.** Our peak is at ~8.4B tokens, not ~2B. And for pythia-70m
the post-peak decline (0.0358 → 0.0336) is small and non-monotonic, well within
the run-to-run wobble visible between adjacent checkpoints. Only pythia-160m
shows a clean monotonic decline after the peak (0.0366 → 0.0360 → 0.0352 →
0.0323 → 0.0314). This is consistent with the paper's own claim that the inverse
effect strengthens with model size, but with only two small models we are seeing
the weakest corner of the effect.

## Honest limitations

1. **Still aggregated OLS, not mixed-effects.** Same limitation as
   `../surprisal-rt`: mean RT per word, so p-values are optimistic. The paper
   uses by-subject linear mixed-effects models and compares ΔLogLik.
2. **Two smallest Pythia sizes only.** The paper's effect is reported most
   clearly for larger models. pythia-410m upward was skipped for download budget.
3. **The left-hand plateau is an artifact, not a finding.** At step 1 the model
   is essentially untrained and emits a near-uniform distribution, so a word's
   summed surprisal is ~constant x its number of sub-word tokens. Measured:
   at step1, r(surprisal, n_subword_tokens) = **+0.94**, falling to +0.39 at
   step143000. The ΔR² ~ 0.022 at the far left is that token-count proxy
   sneaking past the covariates — do not read it as an untrained model
   "predicting" reading times.
4. **Single seed.** Pythia ships one seed per size; no variance estimate across
   training runs, so small ΔR² differences between adjacent checkpoints are not
   meaningfully distinguishable.
5. **We did not train anything.** Experiment 2 of the paper (their own LMs at
   controlled data sizes) was not attempted; we substituted public Pythia
   checkpoints, which is what the paper's Experiment 1 does.

## Files

| file | purpose |
|---|---|
| `make_sentitems.py` | Natural Stories -> their `.sentitems` input format |
| `run_sweep.sh` | drives `get_llm_surprisal.py` over checkpoints |
| `analyze_curve.py` | per-checkpoint regressions, ΔR², curve plot |
| `surp/` | 31 surprisal files (one per model x checkpoint) |
| `checkpoint_fits.csv` | fit statistics per checkpoint |
| `training_curve.png` | the figure |
| `llm_surprisal/`, `slm_surprisal/` | vendored upstream repos |

```bash
PY=../surprisal-rt/.venv/bin/python
$PY make_sentitems.py
MODEL=EleutherAI/pythia-70m ./run_sweep.sh
$PY analyze_curve.py
```

Reuses the venv from `../surprisal-rt`.

## Vendored upstream provenance

Cloned and committed here with their `.git` directories removed (a nested repo
would register as a broken submodule in the parent). Upstream state:

| repo | branch | commit |
|---|---|---|
| `byungdoh/llm_surprisal` | `eacl24` | `f037f8a3785ab6b68356c179475cfab7b3775223` |
| `byungdoh/slm_surprisal` | `main` | `ceee66c1cefaf9311afd7c2461f6dfe0ff1894f1` |

`llm_surprisal/get_llm_surprisal.py` is modified from upstream (the `# PATCHED`
batch-dimension fix above); everything else is unmodified.
