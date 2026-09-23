"""Sanity checks for word_surprisal on a test sentence."""
import numpy as np
import torch
from surprisal import load_model, word_surprisal, whitespace_spans

SENT = "The scientist presented the unbelievably counterintuitive results to a skeptical audience."

def main():
    tok, model, dev = load_model("gpt2")
    rows = word_surprisal(SENT, tok, model, dev)

    print(f"{'word':<22}{'bits':>9}{'#tok':>6}")
    print("-" * 37)
    for w, s, n in rows:
        print(f"{w:<22}{s:9.3f}{n:6d}")

    total_word = sum(s for _, s, _ in rows)
    ntok = sum(n for _, _, n in rows)
    print("-" * 37)
    print(f"{'TOTAL':<22}{total_word:9.3f}{ntok:6d}")

    # Check 1: every word got at least one token.
    assert all(n > 0 for _, _, n in rows), "some word received no tokens"
    # Check 2: multi-token words exist (i.e. we are really doing sub-word work).
    assert max(n for _, _, n in rows) > 1, "no multi-token word in test sentence"

    # Check 3: summed word surprisal == total sentence surprisal computed
    # independently by a plain teacher-forcing pass.
    ids = tok(SENT, add_special_tokens=False)["input_ids"]
    full = torch.tensor([[tok.eos_token_id] + ids])
    with torch.no_grad():
        lp = torch.log_softmax(model(full).logits[0].float(), -1) / np.log(2)
    ref = -sum(lp[i, full[0, i + 1]].item() for i in range(full.shape[1] - 1))
    print(f"independent full-sentence surprisal: {ref:.3f} bits")
    assert abs(ref - total_word) < 1e-4, f"mismatch {ref} vs {total_word}"

    # Check 4: word spans reconstruct the original words.
    assert [w for w, _, _ in rows] == [SENT[a:b] for a, b in whitespace_spans(SENT)]

    print("\nALL CHECKS PASSED")

if __name__ == "__main__":
    main()
