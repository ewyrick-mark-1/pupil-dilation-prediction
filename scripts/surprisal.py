"""Per-word surprisal (in bits) from a HuggingFace causal LM.

Sub-word tokens are aggregated into whole words using the fast tokenizer's
character offset mapping, NOT by assuming token boundaries match whitespace.
Because surprisal is a log-probability, the surprisal of a word is the SUM of
the surprisals of the sub-word tokens that compose it.

Texts longer than the model's context window are scored with a sliding window
so that every token is predicted with as much left context as possible.
"""

import math
import re
from typing import List, Optional, Sequence, Tuple

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

LOG2 = math.log(2.0)


def load_model(name: str = "gpt2", device: Optional[str] = None):
    tok = AutoTokenizer.from_pretrained(name, use_fast=True)
    if not tok.is_fast:
        raise RuntimeError(
            f"Tokenizer for {name} is not a fast tokenizer; offset mapping is "
            "required for correct sub-word -> word alignment."
        )
    model = AutoModelForCausalLM.from_pretrained(name)
    model.eval()
    if device is None:
        device = "cpu"
    model.to(device)
    return tok, model, device


def whitespace_spans(text: str) -> List[Tuple[int, int]]:
    """Character spans of whitespace-delimited words."""
    return [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]


@torch.no_grad()
def _token_surprisals(
    ids: Sequence[int], model, device: str, bos_id: int,
    window: int = 1024, stride: int = 512,
) -> np.ndarray:
    """Surprisal in bits for each token in `ids`, given a BOS-prefixed context.

    Returns an array of length len(ids). Uses a sliding window with `stride`
    fresh tokens per step so every scored token has >= (window - stride)
    tokens of left context (except at the very start of the text).
    """
    full = [bos_id] + list(ids)
    n = len(full)
    surp = np.full(n, np.nan, dtype=np.float64)

    start = 0
    while True:
        end = min(start + window, n)
        chunk = full[start:end]
        inp = torch.tensor([chunk], dtype=torch.long, device=device)
        logits = model(inp).logits[0]                      # (L, V)
        logprobs = torch.log_softmax(logits.float(), dim=-1) / LOG2

        # logprobs[i] is the distribution over the token at chunk position i+1.
        first_logit_idx = 0 if start == 0 else (window - stride) - 1
        targets = torch.tensor(chunk[first_logit_idx + 1:], dtype=torch.long,
                               device=device)
        sel = logprobs[first_logit_idx:len(chunk) - 1]
        vals = -sel.gather(1, targets.unsqueeze(1)).squeeze(1).cpu().numpy()
        lo = start + first_logit_idx + 1
        surp[lo:lo + vals.shape[0]] = vals

        if end == n:
            break
        start += stride

    return surp[1:]  # drop the BOS slot; aligns with `ids`


def word_surprisal(
    text: str,
    tok,
    model,
    device: str = "cpu",
    word_spans: Optional[Sequence[Tuple[int, int]]] = None,
    window: int = 1024,
    stride: int = 512,
) -> List[Tuple[str, float, int]]:
    """Return [(word, surprisal_bits, n_subword_tokens), ...] for `text`.

    `word_spans` lets the caller define words explicitly (character spans into
    `text`); otherwise words are whitespace-delimited runs. Every sub-word token
    is assigned to the word whose span contains the token's first non-whitespace
    character, so multi-token words are summed and multi-word tokens cannot
    occur for a byte-level BPE tokenizer like GPT-2's.
    """
    if word_spans is None:
        word_spans = whitespace_spans(text)
    word_spans = list(word_spans)

    enc = tok(text, return_offsets_mapping=True, add_special_tokens=False)
    ids = enc["input_ids"]
    offsets = enc["offset_mapping"]

    bos_id = tok.bos_token_id
    if bos_id is None:
        bos_id = tok.eos_token_id
    if bos_id is None:
        raise RuntimeError("Tokenizer has neither bos_token_id nor eos_token_id.")

    tok_surp = _token_surprisals(ids, model, device, bos_id, window, stride)

    starts = np.array([s for s, _ in word_spans])
    ends = np.array([e for _, e in word_spans])

    totals = np.zeros(len(word_spans), dtype=np.float64)
    counts = np.zeros(len(word_spans), dtype=np.int64)

    for (c0, c1), s in zip(offsets, tok_surp):
        if c1 <= c0:
            continue  # zero-width token (special tokens); nothing to attribute
        # GPT-2 tokens carry a leading space; attribute by first real character.
        while c0 < c1 and text[c0].isspace():
            c0 += 1
        if c0 >= c1:
            continue  # pure-whitespace token
        w = int(np.searchsorted(starts, c0, side="right") - 1)
        if w < 0 or c0 >= ends[w]:
            raise ValueError(
                f"Token at chars [{c0},{c1}) ({text[c0:c1]!r}) does not fall "
                "inside any word span; alignment is broken."
            )
        totals[w] += s
        counts[w] += 1

    out = []
    for i, (s0, s1) in enumerate(word_spans):
        val = totals[i] if counts[i] > 0 else float("nan")
        out.append((text[s0:s1], float(val), int(counts[i])))
    return out
