"""Psychometric fit of Pythia surprisal to reading times, vs training tokens.

Reproduces the shape of the core claim in Oh & Schuler (2023): surprisal from
checkpoints trained on ~2B tokens fits human reading times best, with fit
DEGRADING as training data grows beyond that.

Fit is measured as the improvement a regression gains from adding surprisal
(current word + spillover) on top of a baseline of word length and frequency.
"""
import glob, os, re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

# Pythia: batch of 1024 sequences x 2048 tokens per optimizer step.
TOKENS_PER_STEP = 1024 * 2048

BASE = "meanItemRT ~ word_len + log_freq + prev_word_len + prev_log_freq"
FULL = BASE + " + surprisal + prev_surprisal"


def load_base():
    order = pd.read_csv("word_order.csv")
    rt = pd.read_csv("../surprisal-rt/dataset.csv")
    df = order.merge(rt[["item", "zone", "meanItemRT", "word_len", "log_freq"]],
                     on=["item", "zone"], how="inner")
    assert len(df) == len(order), "RT merge lost rows"
    return df


def fit_one(df, surp_path):
    s = pd.read_csv(surp_path, sep=" ", quoting=3)
    if len(s) != len(df):
        raise ValueError(f"{surp_path}: {len(s)} rows vs {len(df)} corpus words")
    d = df.copy()
    d["surprisal"] = s["llmsurp"].values
    d["prev_surprisal"] = d.groupby("item")["surprisal"].shift(1)
    d["prev_word_len"] = d.groupby("item")["word_len"].shift(1)
    d["prev_log_freq"] = d.groupby("item")["log_freq"].shift(1)
    d = d.dropna(subset=["meanItemRT", "surprisal", "prev_surprisal",
                         "word_len", "log_freq", "prev_word_len", "prev_log_freq"])

    base = smf.ols(BASE, data=d).fit()
    full = smf.ols(FULL, data=d).fit()
    return {
        "n": int(full.nobs),
        "delta_r2": full.rsquared - base.rsquared,
        # per-word log-likelihood gain, the paper's fit metric
        "delta_ll_per_word": (full.llf - base.llf) / full.nobs,
        "coef_surprisal": full.params["surprisal"],
        "p_surprisal": full.pvalues["surprisal"],
        "mean_surprisal": d["surprisal"].mean(),
    }


def main():
    df = load_base()
    rows = []
    for path in sorted(glob.glob("surp/ns.*-step*.surprisal")):
        m = re.search(r"ns\.(.+)-step(\d+)\.surprisal$", os.path.basename(path))
        model, step = m.group(1), int(m.group(2))
        if sum(1 for _ in open(path)) != 10257:
            print(f"skipping incomplete {path}")
            continue
        r = fit_one(df, path)
        r.update(model=model, step=step, tokens=step * TOKENS_PER_STEP)
        rows.append(r)

    res = pd.DataFrame(rows).sort_values(["model", "tokens"]).reset_index(drop=True)
    res.to_csv("checkpoint_fits.csv", index=False)

    print(f"{'model':<12}{'step':>8}{'tokens':>14}{'meanSurp':>10}"
          f"{'dR^2':>9}{'dLL/word':>11}{'coef':>9}")
    print("-" * 73)
    for _, r in res.iterrows():
        print(f"{r['model']:<12}{r['step']:>8}{r['tokens']/1e9:>12.3f}B"
              f"{r['mean_surprisal']:>10.3f}{r['delta_r2']:>9.4f}"
              f"{r['delta_ll_per_word']:>11.4f}{r['coef_surprisal']:>9.3f}")

    for model, g in res.groupby("model"):
        best = g.loc[g["delta_r2"].idxmax()]
        print(f"\n[{model}] BEST FIT at step {int(best['step'])} "
              f"= {best['tokens']/1e9:.2f}B training tokens "
              f"(delta R^2 = {best['delta_r2']:.4f})")
        fully = g.loc[g["step"].idxmax()]
        print(f"[{model}] fully trained ({fully['tokens']/1e9:.0f}B): "
              f"delta R^2 = {fully['delta_r2']:.4f}  "
              f"-> {'DEGRADED' if fully['delta_r2'] < best['delta_r2'] else 'no drop'}"
              f" vs peak")
    plot(res)


def plot(res):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for model, g in res.groupby("model"):
        axes[0].plot(g["tokens"], g["delta_r2"], "o-", lw=1.8, ms=5, label=model)
        axes[1].plot(g["tokens"], g["mean_surprisal"], "o-", lw=1.8, ms=5, label=model)
        peak = g.loc[g["delta_r2"].idxmax()]
        axes[0].plot(peak["tokens"], peak["delta_r2"], "*", ms=20,
                     color="#c0392b", zorder=5)

    axes[0].axvline(2e9, color="#666", ls="--", lw=1.2)
    axes[0].annotate("~2B tokens\n(Oh & Schuler)", xy=(2e9, axes[0].get_ylim()[0]),
                     xytext=(2.4e9, axes[0].get_ylim()[0] + 0.001),
                     fontsize=9, color="#666")
    axes[0].set_xscale("log")
    axes[0].set_xlabel("training tokens (log scale)")
    axes[0].set_ylabel(r"$\Delta R^2$ from surprisal")
    axes[0].set_title("Psychometric fit vs training data amount")
    axes[0].legend(frameon=False)

    axes[1].set_xscale("log")
    axes[1].set_xlabel("training tokens (log scale)")
    axes[1].set_ylabel("mean surprisal (bits)")
    axes[1].set_title("Language-model quality keeps improving")
    axes[1].legend(frameon=False)

    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig("training_curve.png", dpi=150)
    print("\nwrote training_curve.png")


if __name__ == "__main__":
    main()
