"""Join Natural Stories reading times with GPT-2 per-word surprisal."""
import numpy as np
import pandas as pd

from surprisal import load_model, word_surprisal

DATA = "../surprisal-rt/data"


def load_corpus():
    toks = pd.read_csv(f"{DATA}/all_stories.tok", sep="\t")
    info = pd.read_csv(f"{DATA}/processed_wordinfo.tsv", sep="\t")
    # Unigram Google Books frequencies, keyed "<item>.<zone>.whole".
    freq = pd.read_csv(f"{DATA}/freqs-1.tsv", sep="\t", header=None,
                       names=["code", "n", "token", "count", "context_count"],
                       quoting=3)
    freq = freq[freq["code"].astype(str).str.endswith(".whole")].copy()
    parts = freq["code"].str.split(".", expand=True)
    freq["item"] = parts[0].astype(int)
    freq["zone"] = parts[1].astype(int)
    freq = freq[["item", "zone", "count"]]
    return toks, info, freq


def compute_surprisal(toks, tok, model, dev):
    """Score each story as one continuous text; return per (item, zone) rows."""
    rows = []
    for item, grp in toks.groupby("item", sort=True):
        grp = grp.sort_values("zone")
        words = [str(w) for w in grp["word"]]
        zones = list(grp["zone"])

        # Reconstruct the story text and record each word's character span, so
        # token->word assignment uses real offsets rather than whitespace luck.
        text_parts, spans, pos = [], [], 0
        for w in words:
            spans.append((pos, pos + len(w)))
            text_parts.append(w)
            pos += len(w) + 1
        text = " ".join(text_parts)

        res = word_surprisal(text, tok, model, dev, word_spans=spans)
        assert len(res) == len(words)
        ntok_total = sum(n for _, _, n in res)
        nan_count = sum(1 for _, s, _ in res if not np.isfinite(s))
        print(f"  story {item}: {len(words)} words, {ntok_total} BPE tokens, "
              f"{nan_count} unscored")
        for zone, (w, s, n) in zip(zones, res):
            rows.append({"item": item, "zone": zone, "word": w,
                         "surprisal": s, "ntok": n})
    return pd.DataFrame(rows)


def main():
    toks, info, freq = load_corpus()
    print(f"corpus: {len(toks)} word tokens, {toks['item'].nunique()} stories")

    tok, model, dev = load_model("gpt2")
    print("computing surprisal with gpt2 (small)...")
    surp = compute_surprisal(toks, tok, model, dev)

    df = surp.merge(info[["item", "zone", "word", "nItem", "meanItemRT"]],
                    on=["item", "zone"], how="inner", suffixes=("", "_info"))
    print(f"merged with RTs: {len(df)} rows")

    # The .tok wordforms and wordinfo wordforms should agree (README notes a
    # few typo differences vs words.tsv, but these two files share a source).
    mism = (df["word"].astype(str).str.strip()
            != df["word_info"].astype(str).str.strip()).sum()
    print(f"wordform mismatches between .tok and wordinfo: {mism}")

    df = df.merge(freq, on=["item", "zone"], how="left")
    print(f"rows with a frequency value: {df['count'].notna().sum()}")

    df["word_len"] = df["word"].astype(str).str.len()
    # 13 wordforms have a Google Books count of 0 (rare hyphenated /
    # quote-attached forms); add-one smoothing keeps them instead of
    # dropping them and avoids log10(0) = -inf.
    df["log_freq"] = np.log10(df["count"].astype(float) + 1.0)
    # Previous word's surprisal (spillover); NaN at story starts.
    df["prev_surprisal"] = df.groupby("item")["surprisal"].shift(1)
    df["prev_word_len"] = df.groupby("item")["word_len"].shift(1)

    df.to_csv("dataset.csv", index=False)
    print(f"\nwrote dataset.csv: {df.shape}")
    print(df[["surprisal", "meanItemRT", "word_len", "log_freq"]].describe())


if __name__ == "__main__":
    main()
