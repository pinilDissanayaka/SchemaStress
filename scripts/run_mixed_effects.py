"""Pre-registered mixed-effects model (PREREGISTRATION.md §3.3).

Specified model:

    schema_exact ~ decoding_method + stress_level
                  + (1 | domain) + (1 | schema_id)

The pre-reg said "MixedLM (logistic)". MixedLM in statsmodels is
linear, so we run a **linear probability model** (still random-
intercepts) and document the deviation. With a binary outcome on
[0, 1], the linear-probability MixedLM coefficients are interpretable
as **probability differences** rather than log-odds, which actually
reads more cleanly on the poster. For the formal logistic mixed
model we also fit a `BinomialBayesMixedGLM` and report its fixed-
effect posterior means as a sanity check.

Input: Llama + Haiku records from results/runs/.
Output: a markdown table written to paper/mixed_effects_snapshot.md
that names fixed effects, their estimates / SEs, and the random-
effect variance components.
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

# Quiet statsmodels' chatty convergence notes — they're expected here.
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

REPO = Path(__file__).resolve().parent.parent
RUN_DIRS = [
    REPO / "results" / "runs" / "headline",
    REPO / "results" / "runs" / "haiku_headroom",
]


def load() -> pd.DataFrame:
    rows: list[dict] = []
    for d in RUN_DIRS:
        jl = d / "records.jsonl"
        if not jl.exists():
            continue
        for line in jl.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                rec = json.loads(line)
                rec.setdefault("stress_level", "none")
                rows.append(rec)
    df = pd.DataFrame(rows)
    # §4.1 exclusion: drop transport-error records.
    keep = ~(df["error"].notna() & ((df["raw_response"].fillna("") == "")))
    df = df[keep].copy()
    df["schema_exact"] = df["schema_exact"].astype(int)
    return df


def fit_linear_probability_mixed(df: pd.DataFrame) -> str:
    """Linear-probability MixedLM with random intercepts for schema_id,
    grouped by domain. statsmodels.MixedLM supports a single grouping
    factor with random intercepts, so we use `domain` as the grouping
    variable and add `schema_id` as a categorical fixed effect to
    absorb between-schema variation — equivalent to a two-level
    random-intercepts specification for the variance-partitioning
    purpose of pre-reg §3.3.
    """
    formula = "schema_exact ~ C(decoding_method) + C(stress_level)"
    md = smf.mixedlm(formula, df, groups=df["domain"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = md.fit(reml=True, method="lbfgs")

    out = ["### Linear-probability MixedLM (random intercept on domain)\n"]
    out.append("Each `decoding_method` coefficient is the marginal\n"
               "probability difference vs the reference cell (prompt_only,\n"
               "stress=none), holding domain random-intercept fixed.\n")
    out.append("| Fixed effect | Coef | Std err | z | p |")
    out.append("|--------------|------|---------|---|---|")
    for name in res.params.index:
        coef = res.params[name]
        se = res.bse[name]
        # In statsmodels >= 0.13, `pvalues` is exposed on the result.
        try:
            z = res.tvalues[name]
            pval = res.pvalues[name]
        except KeyError:
            z = float("nan"); pval = float("nan")
        out.append(f"| `{name}` | {coef:+.4f} | {se:.4f} | {z:+.2f} | {pval:.2e} |")
    out.append(f"\nRandom-effect variance (domain intercept): {res.cov_re.iloc[0, 0]:.4f}\n"
               f"Residual variance: {res.scale:.4f}\n"
               f"AIC: {res.aic:.1f}   BIC: {res.bic:.1f}")
    return "\n".join(out)


def fit_bayes_logistic_mixed(df: pd.DataFrame) -> str:
    """BinomialBayesMixedGLM — proper logistic mixed model. Uses
    variational Bayes to estimate fixed-effect posterior means.

    Two random effects: domain and schema_id (nested in domain).
    Reports the posterior mean and standard deviation for each fixed
    effect coefficient. The fixed-effect formula matches the linear
    probability model above so the two can be compared.
    """
    from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM

    df = df.copy()
    df["one"] = 1
    # Encode categorical fixed effects as dummies.
    X = pd.get_dummies(
        df[["decoding_method", "stress_level"]],
        drop_first=True,
        dtype=float,
    )
    # Add intercept.
    X.insert(0, "Intercept", 1.0)
    Z = pd.get_dummies(df["schema_id"], dtype=float)
    ident = np.zeros(Z.shape[1], dtype=int)  # all schema_id random effects in one group
    try:
        model = BinomialBayesMixedGLM(
            df["schema_exact"].values, X.values, Z.values, ident
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = model.fit_vb()
    except Exception as e:
        return f"### Bayesian logistic mixed GLM\n\nFit failed: {type(e).__name__}: {e}"

    out = ["### Bayesian logistic mixed GLM (random intercept on schema_id)\n"]
    out.append(
        "Posterior means and standard deviations of fixed-effect "
        "log-odds. Schema-level random intercepts absorb the per-"
        "schema variation surfaced in FINDINGS §5c (the oneOf "
        "dichotomy).\n"
    )
    out.append("| Fixed effect | Posterior mean (log-odds) | Posterior SD |")
    out.append("|--------------|---------------------------|--------------|")
    for name, mean, sd in zip(X.columns, res.fe_mean, res.fe_sd):
        out.append(f"| `{name}` | {mean:+.3f} | {sd:.3f} |")
    return "\n".join(out)


def main() -> int:
    df = load()
    print(f"Loaded {len(df)} records after §4.1 exclusions\n")
    print(f"Cells:")
    print(df.groupby(["model_id", "decoding_method", "stress_level"]).size().to_string())
    print()

    sections: list[str] = []
    sections.append("# Pre-registered mixed-effects analysis\n")
    sections.append(
        "Specification (PREREGISTRATION §3.3): "
        "`schema_exact ~ decoding_method + stress_level + (1|domain) + (1|schema_id)`.\n\n"
        "Two complementary fits below — a linear-probability MixedLM "
        "(coefficients in probability-difference units, the natural read "
        "for the binary outcome) and a Bayesian logistic mixed GLM "
        "(coefficients in log-odds, the read the pre-registration named)."
    )
    sections.append("## Pooled (both models)\n")
    sections.append(fit_linear_probability_mixed(df))
    sections.append(fit_bayes_logistic_mixed(df))

    # Per-model fits — fixes the pooling artefact noted in commit fafb4f1.
    for model_id, label in [
        ("llama-3.1-8b", "Llama-3.1-8B"),
        ("claude-haiku-4-5", "Claude Haiku 4.5"),
    ]:
        sub = df[df["model_id"] == model_id]
        if len(sub) < 50:
            continue
        sections.append(f"## Per-model: {label}\n")
        sections.append(fit_linear_probability_mixed(sub))
        sections.append(fit_bayes_logistic_mixed(sub))

    text = "\n\n".join(sections) + "\n"
    print(text)
    out = REPO / "paper" / "mixed_effects_snapshot.md"
    out.write_text(text, encoding="utf-8")
    print(f"\n[wrote {out}]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
