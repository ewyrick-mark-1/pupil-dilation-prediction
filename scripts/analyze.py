"""Does GPT-2 surprisal predict Natural Stories self-paced reading time?"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

PREDS = ["surprisal", "word_len", "log_freq"]


def fit(df, formula, label):
    m = smf.ols(formula, data=df).fit()
    print(f"\n=== {label} ===")
    print(f"formula: {formula}")
    print(f"n = {int(m.nobs)}   R^2 = {m.rsquared:.5f}   "
          f"adj R^2 = {m.rsquared_adj:.5f}")
    print(f"{'term':<18}{'coef':>10}{'SE':>9}{'t':>9}{'p':>12}")
    for name in m.params.index:
        print(f"{name:<18}{m.params[name]:10.4f}{m.bse[name]:9.4f}"
              f"{m.tvalues[name]:9.3f}{m.pvalues[name]:12.3e}")
    return m


def main():
    df = pd.read_csv("dataset.csv")
    d = df.dropna(subset=["meanItemRT", "surprisal", "word_len", "log_freq"]).copy()
    print(f"loaded {len(df)} rows; {len(d)} usable after dropping NaN")
    print("\ncorrelations with meanItemRT:")
    for c in PREDS:
        r = d["meanItemRT"].corr(d[c])
        print(f"  {c:<14} r = {r:+.4f}")

    base = fit(d, "meanItemRT ~ word_len + log_freq", "BASELINE (no surprisal)")
    full = fit(d, "meanItemRT ~ surprisal + word_len + log_freq",
               "FULL (surprisal + covariates)")

    # Nested F-test: does adding surprisal improve fit over the baseline?
    ftest = full.compare_f_test(base)
    print(f"\nnested F-test (full vs baseline): F = {ftest[0]:.2f}, "
          f"p = {ftest[1]:.3e}, df = {ftest[2]:.0f}")
    print(f"delta R^2 from surprisal = {full.rsquared - base.rsquared:.5f}")

    # Robustness: add spillover (previous word's surprisal), as in the
    # reading-time literature where surprisal effects lag by a word.
    d2 = d.dropna(subset=["prev_surprisal", "prev_word_len"])
    fit(d2, "meanItemRT ~ surprisal + prev_surprisal + word_len "
            "+ prev_word_len + log_freq", "WITH SPILLOVER")

    coef = full.params["surprisal"]
    print("\n" + "=" * 60)
    print(f"SURPRISAL COEFFICIENT: {coef:+.4f} ms per bit")
    print(f"sign: {'POSITIVE' if coef > 0 else 'NEGATIVE'} "
          f"(positive = more surprising -> slower reading)")
    print(f"p-value: {full.pvalues['surprisal']:.3e} -> "
          f"{'SIGNIFICANT' if full.pvalues['surprisal'] < 0.05 else 'NOT significant'} "
          "at alpha = 0.05")
    ci = full.conf_int().loc["surprisal"]
    print(f"95% CI: [{ci[0]:+.4f}, {ci[1]:+.4f}] ms/bit")
    print("=" * 60)

    make_plot(d, full)


def make_plot(d, full):
    """Partial-effect (added-variable) plot for surprisal, plus binned means."""
    # Residualize RT and surprisal on the covariates -> partial relationship.
    cov = sm.add_constant(d[["word_len", "log_freq"]])
    y_res = sm.OLS(d["meanItemRT"], cov).fit().resid
    x_res = sm.OLS(d["surprisal"], cov).fit().resid

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    ax = axes[0]
    ax.scatter(x_res, y_res, s=4, alpha=0.15, color="#3b6ea5", edgecolors="none")
    b = np.polyfit(x_res, y_res, 1)
    xs = np.linspace(x_res.min(), x_res.max(), 100)
    ax.plot(xs, np.polyval(b, xs), color="#c0392b", lw=2,
            label=f"slope = {b[0]:.2f} ms/bit")
    ax.set_xlabel("GPT-2 surprisal (bits), residualized on covariates")
    ax.set_ylabel("mean reading time (ms), residualized")
    ax.set_title("Partial effect of surprisal on reading time")
    ax.legend(frameon=False)
    ax.axhline(0, color="#999", lw=0.6)
    ax.axvline(0, color="#999", lw=0.6)

    ax = axes[1]
    bins = np.arange(0, 22, 1.0)
    d = d.assign(_b=pd.cut(d["surprisal"], bins))
    g = d.groupby("_b", observed=True)["meanItemRT"]
    ctr = np.array([iv.mid for iv in g.mean().index])
    mu, se = g.mean().values, (g.std() / np.sqrt(g.count())).values
    ax.errorbar(ctr, mu, yerr=1.96 * se, fmt="o-", color="#3b6ea5",
                capsize=3, lw=1.5, ms=5)
    ax.set_xlabel("GPT-2 surprisal (bits), 1-bit bins")
    ax.set_ylabel("mean reading time (ms)")
    ax.set_title("Reading time by surprisal (raw, 95% CI)")

    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig("surprisal_vs_rt.png", dpi=150)
    print("\nwrote surprisal_vs_rt.png")


if __name__ == "__main__":
    main()
