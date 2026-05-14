"""Tests for schemastress.metrics and the pilot corpus loader."""

from __future__ import annotations

import pytest

from schemastress.metrics import aggregate, schema_exact, valid_json
from schemastress.schemas import load_corpus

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

ONEOF_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "mode": {"const": "regex"},
        "flags": {"type": "string", "pattern": "^[gimsy]*$"},
    },
    "required": ["mode", "flags"],
    "additionalProperties": False,
}


def test_valid_json_accepts_valid_object():
    assert valid_json('{"query": "x", "max_results": 5}')


def test_valid_json_rejects_garbage():
    assert not valid_json("not json at all")


def test_valid_json_rejects_truncated():
    assert not valid_json('{"query": "x", "max_results":')


def test_schema_exact_passes_clean_input():
    ok, err = schema_exact('{"query": "Llama-3", "max_results": 5}', FLAT_SCHEMA)
    assert ok
    assert err is None


def test_schema_exact_fails_missing_required_field():
    ok, err = schema_exact('{"query": "Llama-3"}', FLAT_SCHEMA)
    assert not ok
    assert err is not None


def test_schema_exact_fails_wrong_type():
    ok, _ = schema_exact('{"query": "x", "max_results": "five"}', FLAT_SCHEMA)
    assert not ok


def test_schema_exact_fails_extra_field_when_additional_properties_false():
    ok, _ = schema_exact('{"query": "x", "max_results": 5, "extra": "nope"}', FLAT_SCHEMA)
    assert not ok


def test_schema_exact_validates_pattern_constraint():
    # Valid flag string
    ok, _ = schema_exact('{"mode": "regex", "flags": "gi"}', ONEOF_SCHEMA)
    assert ok
    # Invalid flag character
    ok, _ = schema_exact('{"mode": "regex", "flags": "xyz"}', ONEOF_SCHEMA)
    assert not ok


def test_aggregate_empty_input():
    out = aggregate([])
    assert out["n"] == 0
    assert out["valid_json_rate"] == 0.0
    assert out["schema_exact_rate"] == 0.0


def test_aggregate_mixed_records():
    records = [
        {"valid_json": True, "schema_exact": True},
        {"valid_json": True, "schema_exact": False},
        {"valid_json": False, "schema_exact": False},
    ]
    out = aggregate(records)
    assert out["n"] == 3
    assert out["valid_json_rate"] == pytest.approx(2 / 3)
    assert out["schema_exact_rate"] == pytest.approx(1 / 3)


def test_pilot_corpus_loads_expected_schemas():
    entries = load_corpus()
    ids = {e.id for e in entries}
    expected = {
        "search_basic",
        "search_filtered",
        "search_typed",
        "calendar_create_event",
        "calendar_find_event",
        "calendar_update_event",
    }
    assert expected.issubset(ids), f"missing: {expected - ids}"
    # Every pilot schema should have at least one instance.
    for e in entries:
        if e.id in expected:
            assert e.instances, f"{e.id} has no instances"


def test_pilot_ground_truths_validate_against_their_schemas():
    """Every hand-written ground_truth must validate against its schema —
    otherwise the corpus is internally inconsistent and Phase 2 results
    will be meaningless."""
    import json as _json

    entries = load_corpus()
    failures: list[str] = []
    for e in entries:
        for inst in e.instances:
            ok, err = schema_exact(_json.dumps(inst.ground_truth), e.schema)
            if not ok:
                failures.append(f"{inst.id}: {err}")
    assert not failures, "ground_truth/schema mismatches:\n" + "\n".join(failures)
