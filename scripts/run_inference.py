"""Pre-registered statistical inference on completed SchemaStress cells.

Implements §3.1-3.3 of paper/PREREGISTRATION.md against the records on
disk. Specifically:

  * H1: SER(constrained_json_schema) > SER(prompt_only) at no stress.
        Two-proportion z-test, one-sided, alpha = 0.05.
  * H2: SER(constrained_plus_verifier) > SER(constrained_json_schema)
        at no stress. Same test.
  * Per-cell BCa bootstrap 95% CIs, **clustered on schema_id** so the
    interval reflects between-schema variation, not just per-instance
    sampling. 10,000 resamples, seed 20APC4630.
  * A post-hoc cross-provider z-test (Llama constrained vs Haiku
    constrained) marked clearly as not pre-registered.

Reads results/runs/headline/records.jsonl (Llama) and
results/runs/haiku_headroom/records.jsonl (Haiku). Excludes records
where `error` is set and `raw_response` is empty per §4.1.

Output is a markdown summary printed to stdout — paste-ready for
paper/FINDINGS.md or the poster.
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SEED = 20_124_630  # PLAN.md / preregistration.md: seed 20APC4630
N_BOOTSTRAP = 10_000
ALPHA = 0.05

RUN_DIRS = [
    REPO / "results" / "runs" / "headline",
    REPO / "results" / "runs" / "haiku_headroom",
]


def load() -> list[dict]:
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
    # §4.1: drop transport-error records (empty raw_response + error).
    return [
        r for r in rows
        if not (r.get("error") and not r.get("raw_response"))
    ]


# ---------- two-proportion z-test ----------

def two_proportion_z_test(
    successes_a: int, n_a: int, successes_b: int, n_b: int
) -> tuple[float, float]:
    """One-sided two-proportion z-test for H: p_a > p_b.

    Returns (z, p). Uses the pooled-variance formulation. Edge cases
    where one or both proportions are 0 or 1 fall back to a 0.5/n
    continuity correction so the test doesn't divide by zero.
    """
    p_a = successes_a / n_a if n_a else 0.0
    p_b = successes_b / n_b if n_b else 0.0
    pool = (successes_a + successes_b) / (n_a + n_b) if (n_a + n_b) else 0.0
    # Edge case: pooled p is 0 or 1 -> z is undefined. Apply tiny continuity.
    if pool in (0.0, 1.0):
        pool = (successes_a + successes_b + 0.5) / (n_a + n_b + 1)
    se = math.sqrt(pool * (1 - pool) * (1 / n_a + 1 / n_b))
    z = (p_a - p_b) / se if se > 0 else 0.0
    # One-sided p-value: P(Z >= z) under H0
    p_value = 0.5 * math.erfc(z / math.sqrt(2))
    return z, p_value


# ---------- BCa bootstrap, schema-clustered ----------

def bca_bootstrap_schema_clustered(
    successes_by_schema: dict[str, list[int]],
    n_resamples: int = N_BOOTSTRAP,
    alpha: float = ALPHA,
    seed: int = SEED,
) -> tuple[float, float, float]:
    """BCa-corrected 95% CI for the overall SER, resampling schemas.

    `successes_by_schema[schema_id]` is a list of 0/1 per instance.
    Schemas are resampled with replacement (cluster bootstrap), then
    SER is computed over the concatenated instances.

    Returns (observed, ci_lo, ci_hi).
    """
    schema_ids = list(successes_by_schema.keys())
    K = len(schema_ids)
    if K == 0:
        return 0.0, 0.0, 0.0

    flat = [v for s in schema_ids for v in successes_by_schema[s]]
    observed = sum(flat) / len(flat) if flat else 0.0

    rng = np.random.default_rng(seed)
    # Bootstrap resamples: pick K schemas with replacement, recompute SER.
    schema_lists = [successes_by_schema[s] for s in schema_ids]
    boot = np.empty(n_resamples, dtype=np.float64)
    for i in range(n_resamples):
        idxs = rng.integers(0, K, size=K)
        resampled = []
        for j in idxs:
            resampled.extend(schema_lists[j])
        boot[i] = sum(resampled) / len(resampled) if resampled else 0.0

    # BCa bias correction: z0 = inv_normal_cdf(fraction of boot <= observed)
    frac_below = float(np.mean(boot < observed)) + 0.5 * float(np.mean(boot == observed))
    frac_below = max(min(frac_below, 1 - 1e-12), 1e-12)
    z0 = _inv_normal_cdf(frac_below)

    # Acceleration via leave-one-out (over schemas).
    loo: list[float] = []
    for k in range(K):
        loo_flat = [v for j, lst in enumerate(schema_lists) if j != k for v in lst]
        loo.append(sum(loo_flat) / len(loo_flat) if loo_flat else 0.0)
    loo_arr = np.array(loo)
    loo_mean = float(loo_arr.mean())
    num = float(((loo_mean - loo_arr) ** 3).sum())
    den = 6.0 * (float(((loo_mean - loo_arr) ** 2).sum()) ** 1.5)
    a = num / den if den != 0 else 0.0

    # Adjusted percentile bounds.
    z_lo = _inv_normal_cdf(alpha / 2)
    z_hi = _inv_normal_cdf(1 - alpha / 2)
    alpha_lo = _normal_cdf(z0 + (z0 + z_lo) / (1 - a * (z0 + z_lo)))
    alpha_hi = _normal_cdf(z0 + (z0 + z_hi) / (1 - a * (z0 + z_hi)))

    sorted_boot = np.sort(boot)
    lo = float(sorted_boot[int(alpha_lo * n_resamples)])
    hi = float(sorted_boot[min(int(alpha_hi * n_resamples), n_resamples - 1)])
    return observed, lo, hi


def _normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2)))


def _inv_normal_cdf(p: float) -> float:
    """Beasley-Springer-Moro inverse-normal approximation."""
    if p <= 0 or p >= 1:
        raise ValueError(f"p out of range: {p}")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / \
               ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1)
    if p <= 1 - pl:
        q = p - 0.5
        r = q * q
        return (((((a[0]*r + a[1])*r + a[2])*r + a[3])*r + a[4])*r + a[5]) * q / \
               (((((b[0]*r + b[1])*r + b[2])*r + b[3])*r + b[4])*r + 1)
    q = math.sqrt(-2 * math.log(1 - p))
    return -(((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / \
            ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1)


# ---------- main ----------

def cell_stats(
    records: list[dict],
    model_id: str,
    method: str,
    stress: str = "none",
) -> dict:
    cell = [
        r for r in records
        if r["model_id"] == model_id
        and r["decoding_method"] == method
        and r.get("stress_level", "none") == stress
    ]
    by_schema: dict[str, list[int]] = defaultdict(list)
    for r in cell:
        by_schema[r["schema_id"]].append(int(bool(r["schema_exact"])))
    n = len(cell)
    succ = sum(1 for r in cell if r["schema_exact"])
    if n == 0:
        return {"n": 0, "succ": 0, "ser": 0.0, "ci_lo": 0.0, "ci_hi": 0.0}
    ser, lo, hi = bca_bootstrap_schema_clustered(dict(by_schema))
    return {"n": n, "succ": succ, "ser": ser, "ci_lo": lo, "ci_hi": hi}


def fmt_pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def main() -> int:
    records = load()
    print(f"# SchemaStress — Pre-registered statistical inference\n")
    print(f"Source: {len(records)} records after §4.1 exclusions "
          f"(seed {SEED}, {N_BOOTSTRAP} bootstrap resamples).\n")

    cells = [
        ("Llama-3.1-8B", "llama-3.1-8b", "prompt_only", "none"),
        ("Llama-3.1-8B", "llama-3.1-8b", "constrained_json_schema", "none"),
        ("Llama-3.1-8B", "llama-3.1-8b", "constrained_plus_verifier", "none"),
        ("Claude Haiku 4.5", "claude-haiku-4-5", "prompt_only", "none"),
        ("Claude Haiku 4.5", "claude-haiku-4-5", "constrained_json_schema", "none"),
        ("Claude Haiku 4.5", "claude-haiku-4-5", "constrained_plus_verifier", "none"),
    ]

    print("## Per-cell SER with 95% BCa bootstrap CI (schema-clustered)\n")
    print("| Model | Method | n | SER | 95% CI |")
    print("|-------|--------|---|-----|--------|")
    stats: dict[tuple[str, str], dict] = {}
    for label, mid, method, stress in cells:
        s = cell_stats(records, mid, method, stress)
        stats[(mid, method)] = s
        if s["n"] == 0:
            print(f"| {label} | `{method}` | 0 | — | (no data) |")
            continue
        print(
            f"| {label} | `{method}` | {s['n']} | "
            f"{fmt_pct(s['ser'])} | [{fmt_pct(s['ci_lo'])}, {fmt_pct(s['ci_hi'])}] |"
        )

    print("\n## Pre-registered hypothesis tests\n")
    tests = [
        ("H1-Llama",
         "SER(Llama constrained_json_schema) > SER(Llama prompt_only)",
         ("llama-3.1-8b", "constrained_json_schema"),
         ("llama-3.1-8b", "prompt_only")),
        ("H1-Haiku",
         "SER(Haiku constrained_json_schema) > SER(Haiku prompt_only)",
         ("claude-haiku-4-5", "constrained_json_schema"),
         ("claude-haiku-4-5", "prompt_only")),
        ("H2-Llama",
         "SER(Llama constrained_plus_verifier) > SER(Llama constrained_json_schema)",
         ("llama-3.1-8b", "constrained_plus_verifier"),
         ("llama-3.1-8b", "constrained_json_schema")),
        ("H2-Haiku",
         "SER(Haiku constrained_plus_verifier) > SER(Haiku constrained_json_schema)",
         ("claude-haiku-4-5", "constrained_plus_verifier"),
         ("claude-haiku-4-5", "constrained_json_schema")),
    ]
    print("| Hypothesis | Description | z | p (one-sided) | Verdict |")
    print("|------------|-------------|---|---------------|---------|")
    for name, desc, a_key, b_key in tests:
        sa = stats.get(a_key, {"succ": 0, "n": 0})
        sb = stats.get(b_key, {"succ": 0, "n": 0})
        if sa["n"] == 0 or sb["n"] == 0:
            print(f"| **{name}** | {desc} | — | — | insufficient data |")
            continue
        z, p = two_proportion_z_test(sa["succ"], sa["n"], sb["succ"], sb["n"])
        verdict = "**reject H0**" if p < ALPHA else "fail to reject"
        print(f"| **{name}** | {desc} | {z:.2f} | {p:.2e} | {verdict} |")

    print("\n## Post-hoc (NOT pre-registered) -- cross-provider comparison\n")
    sa = stats.get(("llama-3.1-8b", "constrained_json_schema"), {})
    sb = stats.get(("claude-haiku-4-5", "constrained_json_schema"), {})
    if sa.get("n") and sb.get("n"):
        z, p = two_proportion_z_test(sa["succ"], sa["n"], sb["succ"], sb["n"])
        delta_pp = (sa["ser"] - sb["ser"]) * 100
        print(
            f"H_post: SER(Llama constrained_json_schema) > "
            f"SER(Haiku constrained_json_schema)\n\n"
            f"- Llama: {sa['succ']}/{sa['n']} = {fmt_pct(sa['ser'])}\n"
            f"- Haiku: {sb['succ']}/{sb['n']} = {fmt_pct(sb['ser'])}\n"
            f"- Delta = {delta_pp:+.1f} pp (SLM > LLM)\n"
            f"- z = {z:.2f}, one-sided p = {p:.2e}\n"
            f"- {'Reject H0' if p < ALPHA else 'Fail to reject'} at alpha = {ALPHA}\n"
            f"\n(Flagged: not pre-registered; report descriptively in the thesis.)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
