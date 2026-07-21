"""Measured findings plots from one or more SchemaStress runs.

Reads results/runs/<run_id>/records.jsonl (or parquet) for each run
and concatenates them so the figures show the full cross-provider
picture. PNGs are written under results/figures/<primary_run>/.
Tolerates partial runs — plots whatever records exist so far.

Usage:
    python scripts/plot_findings.py [run_id ...]

Default is `headline haiku_headroom`, the two runs that together
populate the poster's headline table. The first run_id supplied
controls the output directory (figures land under
`results/figures/<first_run>/`).

Transport-error records (HTTP 429 with empty raw_response) are
filtered out per PREREGISTRATION.md §4.1.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
RUN_IDS = sys.argv[1:] if len(sys.argv) > 1 else ["headline", "haiku_headroom"]
OUT = REPO / "results" / "figures" / RUN_IDS[0]
OUT.mkdir(parents=True, exist_ok=True)


def _load_one(run_id: str) -> list[dict]:
    """Load records from a run directory.

    Prefers JSONL over parquet so the figures always reflect the most
    recent state — parquet snapshots can lag behind JSONL after cleanup
    or partial reruns.
    """
    run_dir = REPO / "results" / "runs" / run_id
    jl = run_dir / "records.jsonl"
    pq = run_dir / "records.parquet"
    if jl.exists():
        rows = []
        for line in jl.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                rec = json.loads(line)
                rec.setdefault("stress_level", "none")
                rows.append(rec)
        return rows
    if pq.exists() and pq.stat().st_size > 0:
        return pd.read_parquet(pq).to_dict("records")
    print(f"WARNING: no records at {run_dir}; skipping", file=sys.stderr)
    return []


def load_records() -> pd.DataFrame:
    all_rows: list[dict] = []
    for rid in RUN_IDS:
        all_rows.extend(_load_one(rid))
    if not all_rows:
        raise SystemExit("No records loaded from any run_id")
    return pd.DataFrame(all_rows)


METHOD_ORDER = ["prompt_only", "constrained_json_schema", "constrained_plus_verifier"]
METHOD_LABEL = {
    "prompt_only":               "prompt-only",
    "constrained_json_schema":   "JSON / tool-use",
    "constrained_plus_verifier": "+ verifier",
}
STRESS_ORDER = ["none", "mid"]  # 32k `high` dropped (Groq TPM ceiling); no data
MODEL_LABEL = {
    "llama-3.1-8b":     "Llama-3.1-8B (Groq, SLM)",
    "claude-haiku-4-5": "Claude Haiku 4.5 (LLM)",
}
MODEL_COLORS = {
    "llama-3.1-8b":     "#4C78A8",
    "claude-haiku-4-5": "#E45756",
}


df = load_records()
print(f"Loaded {len(df)} records from runs: {', '.join(RUN_IDS)}")
print("By (model, method, stress):")
print(df.groupby(["model_id", "decoding_method", "stress_level"]).size().to_string())
print()

# Per PREREGISTRATION.md §4.1: exclude transport-error records (HTTP 429
# with empty raw_response). Model-error records with a non-empty
# raw_response are kept — the model did emit something.
def _is_kept(row: pd.Series) -> bool:
    err = row.get("error")
    raw = row.get("raw_response") or ""
    if err and not raw:
        return False
    return True


clean = df[df.apply(_is_kept, axis=1)].copy()


# ---------- Figure 1: Headline SER bars — model × method × stress ----------
def _rate(series: pd.Series) -> float:
    return float(series.mean()) if len(series) else 0.0


fig, axes = plt.subplots(1, len(STRESS_ORDER), figsize=(5.0 * len(STRESS_ORDER), 5.5), sharey=True)
if len(STRESS_ORDER) == 1:
    axes = [axes]
for ax, stress in zip(axes, STRESS_ORDER):
    sub = clean[clean["stress_level"] == stress]
    width = 0.38
    x = list(range(len(METHOD_ORDER)))
    for i, model in enumerate(MODEL_LABEL):
        cells = [sub[(sub["decoding_method"] == m) & (sub["model_id"] == model)]["schema_exact"]
                 for m in METHOD_ORDER]
        # Distinguish a measured 0% (n>0) from a cell that was never run
        # (n==0, e.g. Haiku headroom has no mid-stress data): NaN draws no bar.
        ser = [_rate(c) if len(c) else np.nan for c in cells]
        offset = (i - 0.5) * width
        ax.bar([xi + offset for xi in x], ser, width=width,
               label=MODEL_LABEL[model], color=MODEL_COLORS[model],
               edgecolor="white")
        for xi, v, c in zip(x, ser, cells):
            if len(c):
                ax.text(xi + offset, v + 0.015, f"{v:.2f}", ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels([METHOD_LABEL[m] for m in METHOD_ORDER], rotation=18, ha="right", fontsize=9)
    ax.set_ylim(0, 1.08)
    ax.set_title(f"stress = {stress}")
    ax.grid(axis="y", linestyle=":", alpha=0.4)
axes[0].set_ylabel("Schema-Exact Rate (SER)")
axes[-1].legend(loc="lower right", fontsize=9)
fig.suptitle(f"SER by decoding method and stress — SchemaStress runs `{' + '.join(RUN_IDS)}`", y=1.00)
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


# ---------- Figure 6: SER by oneOf-bearing-ness (the cleanest finding) ----------
# Load schema fragments to know which IDs carry oneOf at any depth.
from json import load as _json_load


def _has_oneof(node):
    if isinstance(node, dict):
        if "oneOf" in node:
            return True
        return any(_has_oneof(v) for v in node.values())
    if isinstance(node, list):
        return any(_has_oneof(v) for v in node)
    return False


_corpus_dir = REPO / "src" / "schemastress" / "schemas" / "corpus"
_schema_features: dict[str, bool] = {}
for _p in _corpus_dir.glob("**/*.json"):
    with _p.open(encoding="utf-8") as _f:
        _s = _json_load(_f)
    _sid = _s.get("$id") or _p.stem
    _schema_features[_sid] = _has_oneof(_s)


def _rate_filtered(sub: pd.DataFrame, only_oneof: bool) -> tuple[float, int]:
    mask = sub["schema_id"].map(lambda s: _schema_features.get(s, False) == only_oneof)
    filtered = sub[mask]
    return (_rate(filtered["schema_exact"]) if len(filtered) else 0.0, len(filtered))


fig, ax = plt.subplots(figsize=(11, 5.5))
labels = []
oneof_rates = []
flat_rates = []
oneof_ns: list[int] = []
flat_ns: list[int] = []
for model in MODEL_LABEL:
    for method in ("prompt_only", "constrained_json_schema"):
        sub = clean[(clean["model_id"] == model) & (clean["decoding_method"] == method)
                    & (clean["stress_level"] == "none")]
        if len(sub) == 0:
            continue
        rate_oneof, n_oneof = _rate_filtered(sub, only_oneof=True)
        rate_flat, n_flat = _rate_filtered(sub, only_oneof=False)
        labels.append(f"{MODEL_LABEL[model].split(' ')[0]}\n{METHOD_LABEL[method]}")
        oneof_rates.append(rate_oneof)
        flat_rates.append(rate_flat)
        oneof_ns.append(n_oneof)
        flat_ns.append(n_flat)

x = np.arange(len(labels))
width = 0.38
ax.bar(x - width / 2, flat_rates, width, label="Flat schemas (32 of 40)",
       color="#4C78A8", edgecolor="white")
ax.bar(x + width / 2, oneof_rates, width, label="Discriminated-union schemas (8 of 40)",
       color="#E45756", edgecolor="white")
for xi, (rf, ro, nf, no) in enumerate(zip(flat_rates, oneof_rates, flat_ns, oneof_ns)):
    ax.text(xi - width / 2, rf + 0.015, f"{rf:.2f}\nn={nf}", ha="center", fontsize=8)
    ax.text(xi + width / 2, ro + 0.015, f"{ro:.2f}\nn={no}", ha="center", fontsize=8)
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=9)
ax.set_ylim(0, 1.15)
ax.set_ylabel("Schema-Exact Rate (SER)")
ax.set_title("The whole SER gap is `oneOf` — flat vs discriminated-union schemas (no stress)")
ax.legend(loc="upper left", fontsize=9)
ax.grid(axis="y", linestyle=":", alpha=0.4)
fig.tight_layout()
fig.savefig(OUT / "06_oneof_dichotomy.png", dpi=150)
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
