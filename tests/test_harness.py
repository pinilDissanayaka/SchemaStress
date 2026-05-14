"""Tests for the eval harness — mocked at the model-adapter boundary."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from schemastress.analysis import headline_metrics, load_records
from schemastress.harness import (
    EvalRecord,
    _completed_keys,
    append_record,
    eval_instance,
    eval_instance_with_verifier,
    jsonl_to_parquet,
)
from schemastress.models import CallResult
from schemastress.schemas import Instance, SchemaEntry

FLAT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "query": {"type": "string", "minLength": 1},
        "max_results": {"type": "integer", "minimum": 1, "maximum": 100},
    },
    "required": ["query", "max_results"],
    "additionalProperties": False,
}

ENTRY = SchemaEntry(
    id="search_basic",
    domain="search",
    schema=FLAT_SCHEMA,
    instances=[],
)

INSTANCE = Instance(
    id="search_basic_001",
    schema_id="search_basic",
    user_query="Find 5 results on JSON schema",
    ground_truth={"query": "JSON schema", "max_results": 5},
)

MODEL_CONFIG = {
    "id": "llama-3.1-8b",
    "runner": "groq",
    "api_model": "llama-3.1-8b-instant",
    "role": "slm",
}


def _patch_call(monkeypatch: pytest.MonkeyPatch, result: CallResult) -> None:
    monkeypatch.setattr(
        "schemastress.harness.call_model",
        lambda **kwargs: result,
    )


def _patch_call_sequence(
    monkeypatch: pytest.MonkeyPatch, results: list[CallResult]
) -> None:
    """Patch call_model to return successive results on each invocation."""
    state = {"i": 0}

    def fake(**kwargs):
        i = state["i"]
        state["i"] = min(i + 1, len(results) - 1)
        return results[i]

    monkeypatch.setattr("schemastress.harness.call_model", fake)


def test_eval_instance_valid_response(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_call(
        monkeypatch,
        CallResult(
            raw_response='{"query": "JSON schema", "max_results": 5}',
            latency_ms=420.0,
            in_tokens=200,
            out_tokens=20,
        ),
    )
    rec = eval_instance(MODEL_CONFIG, "fake-key", ENTRY, INSTANCE, "constrained_json_schema")
    assert rec.valid_json is True
    assert rec.schema_exact is True
    assert rec.schema_exact_error is None
    assert rec.latency_ms == 420.0
    assert rec.error is None
    assert rec.verifier_retries == 0


def test_eval_instance_malformed_json(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_call(
        monkeypatch,
        CallResult(raw_response="not json", latency_ms=100.0, in_tokens=10, out_tokens=2),
    )
    rec = eval_instance(MODEL_CONFIG, "fake-key", ENTRY, INSTANCE, "prompt_only")
    assert rec.valid_json is False
    assert rec.schema_exact is False
    assert rec.schema_exact_error == "not_valid_json"


def test_eval_instance_valid_json_but_schema_violation(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_call(
        monkeypatch,
        CallResult(
            raw_response='{"query": "x"}',  # missing max_results
            latency_ms=80.0,
            in_tokens=10,
            out_tokens=5,
        ),
    )
    rec = eval_instance(MODEL_CONFIG, "fake-key", ENTRY, INSTANCE, "constrained_json_schema")
    assert rec.valid_json is True
    assert rec.schema_exact is False
    assert rec.schema_exact_error is not None


def test_eval_instance_propagates_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_call(
        monkeypatch,
        CallResult(
            raw_response="",
            latency_ms=30.0,
            in_tokens=None,
            out_tokens=None,
            error="RateLimitError: 429",
        ),
    )
    rec = eval_instance(MODEL_CONFIG, "fake-key", ENTRY, INSTANCE, "constrained_json_schema")
    assert rec.error == "RateLimitError: 429"
    assert rec.valid_json is False
    assert rec.schema_exact is False


def test_verifier_succeeds_on_first_try(monkeypatch: pytest.MonkeyPatch) -> None:
    """No retries needed — record retries=0 and use first attempt's latency."""
    _patch_call(
        monkeypatch,
        CallResult(
            raw_response='{"query": "x", "max_results": 5}',
            latency_ms=300.0,
            in_tokens=50,
            out_tokens=10,
        ),
    )
    rec = eval_instance_with_verifier(
        MODEL_CONFIG, "fake-key", ENTRY, INSTANCE, "constrained_plus_verifier"
    )
    assert rec.schema_exact is True
    assert rec.verifier_retries == 0
    assert rec.latency_ms == 300.0


def test_verifier_recovers_on_second_attempt(monkeypatch: pytest.MonkeyPatch) -> None:
    """First call fails, second call (with feedback) passes. Latency is cumulative."""
    _patch_call_sequence(
        monkeypatch,
        [
            CallResult(
                raw_response='{"results": []}',  # wrong shape
                latency_ms=200.0,
                in_tokens=50,
                out_tokens=10,
            ),
            CallResult(
                raw_response='{"query": "x", "max_results": 5}',
                latency_ms=300.0,
                in_tokens=120,  # bigger — feedback was prepended
                out_tokens=15,
            ),
        ],
    )
    rec = eval_instance_with_verifier(
        MODEL_CONFIG, "fake-key", ENTRY, INSTANCE, "constrained_plus_verifier"
    )
    assert rec.schema_exact is True
    assert rec.verifier_retries == 1
    assert rec.latency_ms == 500.0  # 200 + 300
    assert rec.in_tokens == 170  # 50 + 120
    assert rec.out_tokens == 25  # 10 + 15


def test_verifier_gives_up_after_max_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verifier exhausts max_retries=2 with all failing attempts."""
    _patch_call(
        monkeypatch,
        CallResult(
            raw_response='{"results": []}',
            latency_ms=100.0,
            in_tokens=50,
            out_tokens=10,
        ),
    )
    rec = eval_instance_with_verifier(
        MODEL_CONFIG, "fake-key", ENTRY, INSTANCE, "constrained_plus_verifier", max_retries=2
    )
    assert rec.schema_exact is False
    assert rec.verifier_retries == 2  # initial + 2 retries = 3 attempts; retry counter = 2
    assert rec.latency_ms == 300.0  # 3 attempts at 100ms each


def test_verifier_aborts_on_api_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """If the API errors out, verifier shouldn't keep retrying."""
    _patch_call(
        monkeypatch,
        CallResult(
            raw_response="",
            latency_ms=50.0,
            in_tokens=None,
            out_tokens=None,
            error="RateLimitError: 429",
        ),
    )
    rec = eval_instance_with_verifier(
        MODEL_CONFIG, "fake-key", ENTRY, INSTANCE, "constrained_plus_verifier", max_retries=2
    )
    assert rec.error == "RateLimitError: 429"
    assert rec.verifier_retries == 0  # never reached the validation step
    assert rec.latency_ms == 50.0  # only the one (failed) call


def _make_record(
    instance_id: str = "x", model_id: str = "m", method: str = "prompt_only",
    valid: bool = True, exact: bool = True, stress: str = "none",
) -> EvalRecord:
    return EvalRecord(
        timestamp="2026-05-13T00:00:00+00:00",
        model_id=model_id,
        runner="groq",
        decoding_method=method,
        stress_level=stress,
        domain="search",
        schema_id="search_basic",
        instance_id=instance_id,
        user_query="q",
        raw_response='{"query": "q", "max_results": 1}',
        valid_json=valid,
        schema_exact=exact,
        schema_exact_error=None,
        latency_ms=100.0,
        in_tokens=10,
        out_tokens=2,
        error=None,
    )


def test_append_and_completed_keys_roundtrip(tmp_path: Path) -> None:
    log = tmp_path / "records.jsonl"
    append_record(_make_record(instance_id="a"), log)
    append_record(_make_record(instance_id="b", method="constrained_json_schema"), log)
    done = _completed_keys(log)
    assert ("a", "m", "prompt_only", "none") in done
    assert ("b", "m", "constrained_json_schema", "none") in done
    assert len(done) == 2


def test_completed_keys_skips_transport_errors_with_empty_response(tmp_path: Path) -> None:
    """A record with `error` set and empty `raw_response` (e.g. Groq HTTP 429)
    should not count as completed, so a resumed run actually retries it."""
    log = tmp_path / "errored.jsonl"
    log.write_text(
        "\n".join(
            [
                json.dumps({
                    "instance_id": "a",
                    "model_id": "m",
                    "decoding_method": "prompt_only",
                    "stress_level": "none",
                    "raw_response": "",
                    "error": "RateLimitError: 429",
                }),
                json.dumps({
                    "instance_id": "b",
                    "model_id": "m",
                    "decoding_method": "prompt_only",
                    "stress_level": "none",
                    "raw_response": '{"x": 1}',
                    "error": None,
                }),
                json.dumps({
                    "instance_id": "c",
                    "model_id": "m",
                    "decoding_method": "prompt_only",
                    "stress_level": "none",
                    "raw_response": "bad json but model did respond",
                    "error": "some_post_call_warning",
                }),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    done = _completed_keys(log)
    # 'a' was a transport failure — must retry
    assert ("a", "m", "prompt_only", "none") not in done
    # 'b' was a clean success — must skip
    assert ("b", "m", "prompt_only", "none") in done
    # 'c' got a model response, even if odd — count it as done
    assert ("c", "m", "prompt_only", "none") in done


def test_completed_keys_handles_legacy_records_without_stress(tmp_path: Path) -> None:
    """Records written before the stress_level field default to 'none' on read."""
    log = tmp_path / "legacy.jsonl"
    log.write_text(
        json.dumps({
            "instance_id": "x",
            "model_id": "m",
            "decoding_method": "prompt_only",
            # no stress_level field
        }) + "\n",
        encoding="utf-8",
    )
    done = _completed_keys(log)
    assert ("x", "m", "prompt_only", "none") in done


def test_jsonl_to_parquet_writes_dataframe(tmp_path: Path) -> None:
    log = tmp_path / "r.jsonl"
    parquet = tmp_path / "r.parquet"
    append_record(_make_record(instance_id="a"), log)
    append_record(_make_record(instance_id="b"), log)
    jsonl_to_parquet(log, parquet)
    import pandas as pd

    df = pd.read_parquet(parquet)
    assert len(df) == 2
    assert set(df["instance_id"]) == {"a", "b"}


def test_aggregate_log_computes_rates(tmp_path: Path) -> None:
    log = tmp_path / "r.jsonl"
    append_record(_make_record(instance_id="a", valid=True, exact=True), log)
    append_record(_make_record(instance_id="b", valid=True, exact=False), log)
    append_record(_make_record(instance_id="c", valid=False, exact=False), log)
    cells = headline_metrics(load_records(log))
    assert len(cells) == 1
    cell = cells[0]
    assert cell["n"] == 3
    assert cell["valid_json_rate"] == pytest.approx(2 / 3)
    assert cell["schema_exact_rate"] == pytest.approx(1 / 3)


def test_aggregate_log_empty_returns_no_cells(tmp_path: Path) -> None:
    cells = headline_metrics(load_records(tmp_path / "missing.jsonl"))
    assert cells == []


def test_completed_keys_handles_missing_file(tmp_path: Path) -> None:
    done = _completed_keys(tmp_path / "missing.jsonl")
    assert done == set()


def test_jsonl_append_creates_parent_dir(tmp_path: Path) -> None:
    nested = tmp_path / "deeply" / "nested" / "out" / "records.jsonl"
    append_record(_make_record(), nested)
    assert nested.exists()
    lines = [json.loads(line) for line in nested.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 1
