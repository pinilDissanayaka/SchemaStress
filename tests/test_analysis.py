"""Tests for the analysis module."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from schemastress.analysis import (
    failure_modes,
    headline_metrics,
    load_records,
    per_domain_metrics,
    per_schema_metrics,
)


def _rec(
    *,
    model_id: str = "m1",
    method: str = "prompt_only",
    stress: str = "none",
    domain: str = "search",
    schema_id: str = "search_basic",
    instance_id: str = "x",
    valid: bool = True,
    exact: bool = True,
    err: str | None = None,
    latency_ms: float = 100.0,
    retries: int = 0,
) -> dict[str, Any]:
    return {
        "timestamp": "2026-05-13T00:00:00+00:00",
        "model_id": model_id,
        "runner": "groq",
        "decoding_method": method,
        "stress_level": stress,
        "domain": domain,
        "schema_id": schema_id,
        "instance_id": instance_id,
        "user_query": "q",
        "raw_response": "{}",
        "valid_json": valid,
        "schema_exact": exact,
        "schema_exact_error": err,
        "latency_ms": latency_ms,
        "in_tokens": 10,
        "out_tokens": 2,
        "error": None,
        "verifier_retries": retries,
    }


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")


def test_load_records_missing_file_returns_empty(tmp_path: Path) -> None:
    assert load_records(tmp_path / "nope.jsonl") == []
    assert load_records(tmp_path / "nope.parquet") == []


def test_load_records_jsonl_roundtrip(tmp_path: Path) -> None:
    log = tmp_path / "r.jsonl"
    _write_jsonl(log, [_rec(instance_id="a"), _rec(instance_id="b")])
    loaded = load_records(log)
    assert len(loaded) == 2
    assert {r["instance_id"] for r in loaded} == {"a", "b"}


def test_load_records_jsonl_defaults_missing_stress_level(tmp_path: Path) -> None:
    log = tmp_path / "legacy.jsonl"
    log.write_text(
        json.dumps({
            "model_id": "m",
            "decoding_method": "prompt_only",
            "domain": "search",
            "schema_id": "search_basic",
            "instance_id": "x",
            "valid_json": True,
            "schema_exact": True,
            "schema_exact_error": None,
            "latency_ms": 100.0,
        })
        + "\n",
        encoding="utf-8",
    )
    loaded = load_records(log)
    assert loaded[0]["stress_level"] == "none"


def test_headline_metrics_groups_by_model_method_stress() -> None:
    records = [
        _rec(model_id="m1", method="prompt_only", stress="none", valid=True, exact=True),
        _rec(model_id="m1", method="prompt_only", stress="none", valid=True, exact=False),
        _rec(model_id="m1", method="constrained_json_schema", stress="none", valid=True, exact=True),
        _rec(model_id="m1", method="prompt_only", stress="mid", valid=False, exact=False),
    ]
    cells = headline_metrics(records)
    assert len(cells) == 3
    # Cells are sorted: m1/none/prompt, m1/none/constrained, m1/mid/prompt
    assert cells[0]["model_id"] == "m1"
    assert cells[0]["stress_level"] == "none"
    assert cells[0]["decoding_method"] == "prompt_only"
    assert cells[0]["n"] == 2
    assert cells[0]["schema_exact_rate"] == pytest.approx(0.5)


def test_headline_metrics_salvage_lifts_markdown_wrapped_responses() -> None:
    """Records that are valid JSON wrapped in markdown fences should fail
    strict valid_json (the harness records the wire format) but succeed
    salvage_valid_json — this is the gap that justifies the metric."""
    # First record: strict valid JSON, no salvage needed.
    r1 = _rec(model_id="m", instance_id="a", valid=True, exact=True)
    # Second record: markdown-wrapped — strict VJ fails, salvage VJ passes.
    r2 = _rec(model_id="m", instance_id="b", valid=False, exact=False)
    r2["raw_response"] = '```json\n{"query": "x", "max_results": 5}\n```'
    # Third record: unrecoverable prose — both rates should fail.
    r3 = _rec(model_id="m", instance_id="c", valid=False, exact=False)
    r3["raw_response"] = "I cannot help with that request."
    cells = headline_metrics([r1, r2, r3])
    assert len(cells) == 1
    cell = cells[0]
    assert cell["valid_json_rate"] == pytest.approx(1 / 3)
    assert cell["salvage_valid_json_rate"] == pytest.approx(2 / 3)
    assert cell["salvage_lift_pp"] == pytest.approx(100 / 3)


def test_headline_metrics_reports_latency_percentiles() -> None:
    """Mean is misleading on heavy-tailed API latencies; the cell should
    expose median and P95 alongside it."""
    # 10 latencies, mostly fast with a 60-second tail outlier.
    fast = [200.0] * 9
    tail = 60000.0
    records = [
        _rec(model_id="m", instance_id=f"i{i}", latency_ms=lat)
        for i, lat in enumerate([*fast, tail])
    ]
    cell = headline_metrics(records)[0]
    # Median ignores the outlier; mean is dragged up by it.
    assert cell["median_latency_ms"] == pytest.approx(200.0)
    assert cell["mean_latency_ms"] == pytest.approx((9 * 200 + 60000) / 10)
    # P95 lands between the last fast value and the tail.
    assert cell["p95_latency_ms"] > 200.0
    assert cell["p95_latency_ms"] <= 60000.0


def test_per_domain_metrics_aggregates_across_schemas() -> None:
    records = [
        _rec(domain="search", schema_id="search_basic", exact=True),
        _rec(domain="search", schema_id="search_filtered", exact=False),
        _rec(domain="calendar", schema_id="calendar_create_event", exact=True),
    ]
    cells = per_domain_metrics(records)
    by_domain = {c["domain"]: c for c in cells}
    assert by_domain["search"]["n"] == 2
    assert by_domain["search"]["schema_exact_rate"] == pytest.approx(0.5)
    assert by_domain["calendar"]["n"] == 1
    assert by_domain["calendar"]["schema_exact_rate"] == 1.0


def test_per_schema_metrics_separates_each_schema() -> None:
    records = [
        _rec(schema_id="search_basic", exact=True),
        _rec(schema_id="search_basic", exact=False),
        _rec(schema_id="search_typed", exact=False),
    ]
    cells = per_schema_metrics(records)
    by_schema = {c["schema_id"]: c for c in cells}
    assert by_schema["search_basic"]["schema_exact_rate"] == pytest.approx(0.5)
    assert by_schema["search_typed"]["schema_exact_rate"] == 0.0


def test_failure_modes_counts_unique_errors() -> None:
    records = [
        _rec(exact=False, err="missing required: query"),
        _rec(exact=False, err="missing required: query"),
        _rec(exact=False, err="extra property: foo"),
        _rec(exact=True, err=None),  # passing rec, shouldn't count
    ]
    fm = failure_modes(records)
    assert len(fm) == 2
    top = dict(fm)
    assert top["missing required: query"] == 2
    assert top["extra property: foo"] == 1


def test_failure_modes_fingerprints_long_errors() -> None:
    # Shared 27-char prefix "oneOf failure at branch 1: " — fingerprint=20
    # captures only the prefix, so both errors cluster as one fingerprint.
    long_a = "oneOf failure at branch 1: " + "x" * 500
    long_b = "oneOf failure at branch 1: " + "y" * 500
    records = [
        _rec(exact=False, err=long_a),
        _rec(exact=False, err=long_b),
    ]
    fm = failure_modes(records, fingerprint_chars=20)
    assert len(fm) == 1  # both cluster on the shared prefix
    assert fm[0][1] == 2


def test_failure_modes_respects_top_n() -> None:
    records = [_rec(exact=False, err=f"err_{i}") for i in range(20)]
    fm = failure_modes(records, top_n=5)
    assert len(fm) == 5
