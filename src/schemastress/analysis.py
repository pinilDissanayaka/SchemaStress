"""Post-hoc analysis of eval records.

Pure functions over a list-of-dicts record set. The loader handles
parquet (preferred, fast) and JSONL (source of truth, append-only).
All aggregators default `stress_level` to `"none"` for backward-compat
with records written before that field was added.

Public API:
  * `load_records(path)`        — load records from parquet or JSONL.
  * `headline_metrics(records)` — per (model, method, stress) summary.
  * `per_domain_metrics(records)` — per (domain, method, stress) SER.
  * `per_schema_metrics(records)` — per (schema, method, stress) SER.
  * `failure_modes(records, top_n)` — most common error-message patterns.

`headline_metrics` reports both **strict** and **salvage-aware** rates:

* Strict `valid_json_rate` is "did `json.loads(raw)` succeed as-is" —
  the on-the-wire model output without any cleanup.
* Salvage-aware `salvage_valid_json_rate` runs the same JSON-salvage
  step the verifier uses (strip markdown fences, extract the first
  balanced JSON span). This matters for cross-provider comparison:
  Anthropic Haiku frequently emits ```json … ``` decoration that
  strict valid-JSON penalises even though the JSON itself is good.

Latency is reported as `mean / median / p95 / p99` because API
latencies are heavy-tailed (Groq free-tier in particular) and the
mean alone is misleading.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from schemastress.verifier import _salvage_json

_STRESS_ORDER: dict[str, int] = {"none": 0, "mid": 1, "high": 2}
_METHOD_ORDER: dict[str, int] = {
    "prompt_only": 0,
    "constrained_json_schema": 1,
    "constrained_plus_verifier": 2,
}


def _salvageable_valid_json(raw: str) -> bool:
    """True if `raw` parses as JSON after the verifier's salvage step.

    Catches Anthropic-style markdown fence wrapping (```json ... ```)
    and short prose preambles. A record may have strict `valid_json`
    False but `salvageable_valid_json` True — the gap is what salvage
    contributes.
    """
    parsed, _note = _salvage_json(raw)
    return parsed is not None


def _percentile(sorted_values: list[float], p: float) -> float:
    """Linear-interpolation percentile on a pre-sorted list."""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    k = (len(sorted_values) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = k - lo
    return float(sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * frac)


def load_records(path: Path) -> list[dict[str, Any]]:
    """Load records from a parquet or JSONL file. Returns [] if missing."""
    if not path.exists():
        return []
    if path.suffix == ".parquet":
        import pandas as pd

        df = pd.read_parquet(path)
        if "stress_level" not in df.columns:
            df["stress_level"] = "none"
        else:
            df["stress_level"] = df["stress_level"].fillna("none")
        # Older records pre-date the verifier_retries field; pandas reads
        # missing values as NaN, which breaks downstream arithmetic.
        if "verifier_retries" not in df.columns:
            df["verifier_retries"] = 0
        else:
            df["verifier_retries"] = df["verifier_retries"].fillna(0)
        return df.to_dict("records")
    # JSONL fallback
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        rec.setdefault("stress_level", "none")
        records.append(rec)
    return records


def _cell_sort_key(cell: dict[str, Any]) -> tuple:
    return (
        cell.get("model_id", ""),
        _STRESS_ORDER.get(cell.get("stress_level", ""), 99),
        _METHOD_ORDER.get(cell.get("decoding_method", ""), 99),
    )


def headline_metrics(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per-(model_id, decoding_method, stress_level) summary.

    Each cell carries strict and salvage-aware validity rates, latency
    mean/median/p95/p99, and the mean verifier retry count.
    """
    by_cell: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        key = (r["model_id"], r["decoding_method"], r.get("stress_level", "none"))
        by_cell[key].append(r)
    cells: list[dict[str, Any]] = []
    for (model, method, stress), recs in by_cell.items():
        n = len(recs)
        vj = sum(1 for r in recs if r["valid_json"])
        se = sum(1 for r in recs if r["schema_exact"])
        salvage_vj = sum(
            1 for r in recs
            if r["valid_json"] or _salvageable_valid_json(r.get("raw_response", "") or "")
        )
        retries = [r.get("verifier_retries", 0) for r in recs]
        latencies = sorted(r["latency_ms"] for r in recs if r.get("latency_ms"))
        cells.append(
            {
                "model_id": model,
                "decoding_method": method,
                "stress_level": stress,
                "n": n,
                "valid_json_rate": vj / n if n else 0.0,
                "schema_exact_rate": se / n if n else 0.0,
                "salvage_valid_json_rate": salvage_vj / n if n else 0.0,
                "salvage_lift_pp": (salvage_vj - vj) / n * 100 if n else 0.0,
                "mean_latency_ms": sum(latencies) / len(latencies) if latencies else 0.0,
                "median_latency_ms": _percentile(latencies, 0.50),
                "p95_latency_ms": _percentile(latencies, 0.95),
                "p99_latency_ms": _percentile(latencies, 0.99),
                "mean_verifier_retries": sum(retries) / n if n else 0.0,
            }
        )
    return sorted(cells, key=_cell_sort_key)


def per_domain_metrics(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per-(domain, decoding_method, stress_level) SER."""
    by_cell: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        key = (r["domain"], r["decoding_method"], r.get("stress_level", "none"))
        by_cell[key].append(r)
    cells: list[dict[str, Any]] = []
    for (domain, method, stress), recs in by_cell.items():
        n = len(recs)
        se = sum(1 for r in recs if r["schema_exact"])
        cells.append(
            {
                "domain": domain,
                "decoding_method": method,
                "stress_level": stress,
                "n": n,
                "schema_exact_rate": se / n if n else 0.0,
            }
        )
    return sorted(
        cells,
        key=lambda c: (
            c["domain"],
            _STRESS_ORDER.get(c["stress_level"], 99),
            _METHOD_ORDER.get(c["decoding_method"], 99),
        ),
    )


def per_schema_metrics(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per-(schema_id, decoding_method, stress_level) SER."""
    by_cell: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        key = (r["schema_id"], r["decoding_method"], r.get("stress_level", "none"))
        by_cell[key].append(r)
    cells: list[dict[str, Any]] = []
    for (schema_id, method, stress), recs in by_cell.items():
        n = len(recs)
        se = sum(1 for r in recs if r["schema_exact"])
        cells.append(
            {
                "schema_id": schema_id,
                "decoding_method": method,
                "stress_level": stress,
                "n": n,
                "schema_exact_rate": se / n if n else 0.0,
            }
        )
    return sorted(
        cells,
        key=lambda c: (
            c["schema_id"],
            _STRESS_ORDER.get(c["stress_level"], 99),
            _METHOD_ORDER.get(c["decoding_method"], 99),
        ),
    )


def failure_modes(
    records: list[dict[str, Any]], top_n: int = 10, fingerprint_chars: int = 150
) -> list[tuple[str, int]]:
    """Most common `schema_exact_error` messages among failed records.

    Error messages are fingerprinted by their first `fingerprint_chars`
    characters so near-identical messages with differing tail content
    (e.g. tail tokens of a long oneOf failure) cluster together.
    """
    errs = [
        r["schema_exact_error"]
        for r in records
        if r.get("schema_exact_error") and not r["schema_exact"]
    ]
    fingerprinted = [e[:fingerprint_chars] for e in errs]
    return Counter(fingerprinted).most_common(top_n)
