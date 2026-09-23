# GPT-2 surprisal predicts self-paced reading time (Natural Stories)

A minimal reproduction of the core effect underlying Oh & Schuler (2023),
*"Transformer-Based Language Model Surprisal Predicts Human Reading Times Best
with About Two Billion Training Tokens"* (Findings of ACL: EMNLP 2023):
**more surprising words are read more slowly.**

## Result

Word-level OLS, `meanItemRT ~ surprisal + word_len + log_freq`, n = 10,256 words:

| term | coef | SE | t | p |
|---|---|---|---|---|
| Intercept | 350.458 | 4.200 | 83.45 | ~0 |
| **surprisal** | **+1.926** | 0.116 | **16.59** | **5.4e-61** |
| word_len | +2.421 | 0.251 | 9.65 | 6.3e-22 |
| log_freq | -4.303 | 0.407 | -10.59 | 4.8e-26 |

**Surprisal coefficient: +1.93 ms per bit** (95% CI [+1.70, +2.16]), positive
and highly significant. Each additional bit of GPT-2 surprisal predicts ~1.9 ms
of extra reading time, over and above word length and word frequency.

- Baseline (covariates only) R² = 0.1281; full model R² = 0.1509.
- Adding surprisal: ΔR² = 0.0228, nested F(1, 10252) = 275.1, p = 5.4e-61.
- With spillover (previous word's surprisal) the effect holds: current-word
  +1.81 ms/bit (p = 4.2e-57), previous-word +1.57 ms/bit (p = 8.5e-49),
  R² = 0.1958. Lagged surprisal effects are expected in self-paced reading.

![partial effect](surprisal_vs_rt.png)

## Pipeline

| file | purpose |
|---|---|
| `surprisal.py` | per-word surprisal in bits from a HuggingFace causal LM |
| `test_surprisal.py` | correctness checks for the surprisal function |
| `build_dataset.py` | joins Natural Stories RTs + frequencies + surprisal |
| `analyze.py` | regressions, significance tests, plot |

```bash
python3 -m venv .venv && .venv/bin/pip install torch transformers pandas numpy scipy statsmodels matplotlib
.venv/bin/python test_surprisal.py
.venv/bin/python build_dataset.py   # writes dataset.csv (~10s on CPU)
.venv/bin/python analyze.py         # writes surprisal_vs_rt.png
```

## Method notes

**Surprisal.** Surprisal is `-log2 P(word | preceding context)` under GPT-2
small. Sub-word BPE tokens are aggregated to whole words using the *fast
tokenizer's character offset mapping*, not whitespace splitting: each token is
assigned to the word span containing its first non-whitespace character, and
because surprisal is a log-probability, a word's surprisal is the **sum** of
its sub-word token surprisals. `test_surprisal.py` verifies that the summed
per-word surprisals equal an independently computed full-sentence surprisal to
within 1e-4, and that multi-token words (e.g. *counterintuitive*, *audience.*)
are handled.

**Long contexts.** Each story is 1,156–1,359 BPE tokens, exceeding GPT-2's
1,024-token window. Stories are scored with a sliding window (width 1024,
stride 512), scoring only the freshest 512 tokens of each window after the
first, so every token is predicted with at least 512 tokens of left context.
The first token of each story is conditioned on `<|endoftext|>` as BOS.
All 10,256 words were scored (0 unscored).

**Data.** `languageMIT/naturalstories` (Futrell et al., Natural Stories corpus).
- `all_stories.tok` — 10 stories, one word per row, keyed by `(item, zone)`.
- `processed_wordinfo.tsv` — per-word mean self-paced RT across subjects
  (`meanItemRT`), already filtered for bad subjects by the corpus authors'
  `process_RTs.R`. Note the corpus README documents a 2020 fix to a token/RT
  misalignment in Story 3; we use the corrected release.
- `freqs/freqs-1.tsv` — Google Books unigram counts (1990+) keyed
  `<item>.<zone>.whole`, joined on `(item, zone)`.

All 10,256 rows merged with zero wordform mismatches between the token file and
the word-info file.

## Honest limitations

These matter if you write this up:

1. **Aggregated, not mixed-effects.** The dependent variable is the mean RT per
   word across subjects, fit with ordinary OLS. Oh & Schuler use linear
   *mixed-effects* models on per-subject RTs with random effects for subject
   and item. Averaging discards within-subject variance and makes the standard
   errors here optimistic — the p-values should not be quoted as if they came
   from the full mixed model. The sign, rough magnitude, and ΔR² are the
   trustworthy parts. The per-subject data (`processed_RTs.tsv`, 96 MB) is
   available if you want to upgrade this.
2. **This is not the paper's actual claim.** Oh & Schuler's contribution is the
   *non-monotonic relationship between training data size and psychometric
   predictive power* (fit peaks around ~2B training tokens, then degrades as
   models get better at language modeling). Reproducing that needs a series of
   checkpoints across training scales (they use Pythia). What is reproduced
   here is only the **prerequisite baseline finding**: that transformer
   surprisal is a significant positive predictor of reading time at all.
   A single GPT-2 model cannot speak to the training-data-size curve.
3. **Frequency covariate is coarse.** Google Books unigram counts are matched on
   the raw wordform *including attached punctuation* (e.g. `audience.`), so
   13 wordforms had a count of 0 and were kept via add-one smoothing
   (`log10(count + 1)`) rather than dropped. A cleaner run would normalize
   wordforms before the frequency lookup.
4. **No word-position or sentence-position controls**, and no correction for the
   fact that word length, frequency and surprisal are mutually correlated
   beyond the linear terms included.
5. **GPT-2 was trained on WebText**, which postdates and may overlap the
   register of these stories; no contamination check was done.

## Reference

Byung-Doh Oh and William Schuler. 2023. Transformer-Based Language Model
Surprisal Predicts Human Reading Times Best with About Two Billion Training
Tokens. *Findings of the ACL: EMNLP 2023*.
