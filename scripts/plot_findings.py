"""Measured findings plots from a SchemaStress run.

Reads results/runs/<run_id>/records.jsonl (or parquet if present) and
generates PNGs under results/figures/<run_id>/. Tolerates partial runs —
plots whatever records exist so far.

Usage:
    python scripts/plot_findings.py [run_id]

Default run_id is `headline`.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
RUN_ID = sys.argv[1] if len(sys.argv) > 1 else "headline"
RUN_DIR = REPO / "results" / "runs" / RUN_ID
OUT = REPO / "results" / "figures" / RUN_ID
OUT.mkdir(parents=True, exist_ok=True)


def load_records() -> pd.DataFrame:
    pq = RUN_DIR / "records.parquet"
    jl = RUN_DIR / "records.jsonl"
    if pq.exists() and pq.stat().st_size > 0:
        return pd.read_parquet(pq)
    if jl.exists():
        rows = []
        for line in jl.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                rec = json.loads(line)
                rec.setdefault("stress_level", "none")
                rows.append(rec)
        return pd.DataFrame(rows)
    raise SystemExit(f"No records at {RUN_DIR}")


METHOD_ORDER = ["prompt_only", "constrained_json_schema", "constrained_plus_verifier"]
METHOD_LABEL = {
    "prompt_only":               "prompt-only",
    "constrained_json_schema":   "JSON mode + schema-in-prompt",
    "constrained_plus_verifier": "JSON mode + verifier",
}
STRESS_ORDER = ["none", "mid", "high"]
MODEL_LABEL = {"llama-3.1-8b": "Groq Llama-3.1-8B (SLM)", "llm-baseline": "Anthropic Haiku (anchor)"}
MODEL_COLORS = {"llama-3.1-8b": "#4C78A8", "llm-baseline": "#E45756"}


df = load_records()
print(f"Loaded {len(df)} records from {RUN_DIR}")
print("By (model, method, stress):")
print(df.groupby(["model_id", "decoding_method", "stress_level"]).size().to_string())
print()

# Filter out cells where the API outright errored (no_api_key, network).
clean = df[df["error"].isna() | (df["error"] == "")].copy()


# ---------- Figure 1: Headline SER bars — model × method × stress ----------
def _rate(series: pd.Series) -> float:
    return float(series.mean()) if len(series) else 0.0


fig, axes = plt.subplots(1, len(STRESS_ORDER), figsize=(15, 5.5), sharey=True)
if len(STRESS_ORDER) == 1:
    axes = [axes]
for ax, stress in zip(axes, STRESS_ORDER):
    sub = clean[clean["stress_level"] == stress]
    width = 0.38
    x = list(range(len(METHOD_ORDER)))
    for i, model in enumerate(MODEL_LABEL):
        ser = [_rate(sub[(sub["decoding_method"] == m) & (sub["model_id"] == model)]["schema_exact"])
               for m in METHOD_ORDER]
        offset = (i - 0.5) * width
        bars = ax.bar([xi + offset for xi in x], ser, width=width,
                      label=MODEL_LABEL[model], color=MODEL_COLORS[model],
                      edgecolor="white")
        for xi, v in zip(x, ser):
            ax.text(xi + offset, v + 0.015, f"{v:.2f}", ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels([METHOD_LABEL[m] for m in METHOD_ORDER], rotation=18, ha="right", fontsize=9)
    ax.set_ylim(0, 1.08)
    ax.set_title(f"stress = {stress}")
    ax.grid(axis="y", linestyle=":", alpha=0.4)
axes[0].set_ylabel("Schema-Exact Rate (SER)")
axes[-1].legend(loc="lower right", fontsize=9)
fig.suptitle(f"SER by decoding method and stress — SchemaStress run `{RUN_ID}`", y=1.00)
fig.tight_layout()
fig.savefig(OUT / "01_ser_headline.png", dpi=150)
plt.close(fig)


# ---------- Figure 2: Valid-JSON vs Schema-Exact gap (the thesis wedge) ----------
fig, ax = plt.subplots(figsize=(11, 5.5))
groups = []
vj_vals = []
se_vals = []
for model in MODEL_LABEL:
    for method in METHOD_ORDER:
        sub = clean[(clean["model_id"] == model) & (clean["decoding_method"] == method)
                    & (clean["stress_level"] == "none")]
        if len(sub) == 0:
            continue
        groups.append(f"{MODEL_LABEL[model].split(' ')[0]}\n{METHOD_LABEL[method]}")
        vj_vals.append(_rate(sub["valid_json"]))
        se_vals.append(_rate(sub["schema_exact"]))
x = list(range(len(groups)))
ax.bar(x, vj_vals, color="#A0CBE8", label="Valid-JSON (L1)", edgecolor="white")
ax.bar(x, se_vals, color="#4C78A8", label="Schema-Exact (L2)", edgecolor="white")
for xi, (v, s) in enumerate(zip(vj_vals, se_vals)):
    ax.text(xi, v + 0.015, f"VJ {v:.2f}", ha="center", fontsize=8, color="#1F77B4")
    ax.text(xi, s - 0.04, f"SER {s:.2f}", ha="center", fontsize=8, color="white", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(groups, fontsize=8.5)
ax.set_ylim(0, 1.08)
ax.set_ylabel("Rate (no-stress cell)")
ax.set_title("Valid-JSON → Schema-Exact gap — the wedge the verifier closes")
ax.legend(loc="lower right")
ax.grid(axis="y", linestyle=":", alpha=0.4)
fig.tight_layout()
fig.savefig(OUT / "02_valid_json_vs_schema_exact_wedge.png", dpi=150)
plt.close(fig)


# ---------- Figure 3: Per-domain SER heatmap (SLM, constrained_json) ----------
slm_constrained = clean[(clean["model_id"] == "llama-3.1-8b")
                        & (clean["decoding_method"] == "constrained_json_schema")]
if len(slm_constrained):
    domains = sorted(slm_constrained["domain"].unique())
    matrix = []
    for d in domains:
        row = []
        for s in STRESS_ORDER:
            sub = slm_constrained[(slm_constrained["domain"] == d) & (slm_constrained["stress_level"] == s)]
            row.append(_rate(sub["schema_exact"]) if len(sub) else float("nan"))
        matrix.append(row)
    fig, ax = plt.subplots(figsize=(8, 5.5))
    im = ax.imshow(matrix, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(STRESS_ORDER)))
    ax.set_xticklabels(STRESS_ORDER)
    ax.set_yticks(range(len(domains)))
    ax.set_yticklabels(domains)
    ax.set_xlabel("Stress level")
    ax.set_title("Per-domain SER under stress — SLM with JSON mode + schema-in-prompt")
    for i in range(len(domains)):
        for j in range(len(STRESS_ORDER)):
            val = matrix[i][j]
            if val == val:  # not NaN
                ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                        color="black" if 0.3 < val < 0.85 else "white", fontsize=9)
    fig.colorbar(im, ax=ax, label="SER")
    fig.tight_layout()
    fig.savefig(OUT / "03_per_domain_ser_heatmap.png", dpi=150)
    plt.close(fig)

# ---------- Figure 4: Latency CDF ----------
fig, ax = plt.subplots(figsize=(11, 5.5))
for model in MODEL_LABEL:
    for method in METHOD_ORDER:
        sub = clean[(clean["model_id"] == model) & (clean["decoding_method"] == method)
                    & (clean["stress_level"] == "none")]
        if len(sub) == 0:
            continue
        lat = sub["latency_ms"].sort_values().values
        if len(lat) < 2:
            continue
        ys = [i / len(lat) for i in range(1, len(lat) + 1)]
        ls = {"prompt_only": "-", "constrained_json_schema": "--", "constrained_plus_verifier": ":"}
        ax.plot(lat, ys, label=f"{MODEL_LABEL[model].split(' ')[0]} — {METHOD_LABEL[method]}",
                color=MODEL_COLORS[model], linestyle=ls[method], linewidth=2)
ax.set_xscale("log")
ax.set_xlabel("Latency (ms, log scale)")
ax.set_ylabel("Cumulative fraction of calls")
ax.set_title("Latency CDF — cost of each intervention (no-stress cell)")
ax.legend(loc="lower right", fontsize=8.5)
ax.grid(linestyle=":", alpha=0.4)
fig.tight_layout()
fig.savefig(OUT / "04_latency_cdf.png", dpi=150)
plt.close(fig)


# ---------- Figure 5: Failure-mode breakdown ----------
failures = clean[~clean["schema_exact"].astype(bool)].copy()
if len(failures):
    err_counts = Counter()
    for _, row in failures.iterrows():
        e = row.get("schema_exact_error") or "schema_exact_false_no_error_msg"
        # Compact long jsonschema messages to the first sentence/line
        e = str(e).splitlines()[0][:80]
        err_counts[e] += 1
    top = err_counts.most_common(12)
    labels = [t[0] for t in top]
    vals = [t[1] for t in top]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.barh(labels[::-1], vals[::-1], color="#E45756", edgecolor="white")
    for i, v in enumerate(vals[::-1]):
        ax.text(v + max(vals) * 0.01, i, str(v), va="center", fontsize=8)
    ax.set_xlabel("Failures")
    ax.set_title(f"Top failure modes ({len(failures)} total schema-exact failures)")
    ax.grid(axis="x", linestyle=":", alpha=0.4)
    fig.tight_layout()
    fig.savefig(OUT / "05_failure_modes.png", dpi=150)
    plt.close(fig)

print(f"Wrote PNGs to {OUT}")
for p in sorted(OUT.glob("*.png")):
    print(" -", p.name)
