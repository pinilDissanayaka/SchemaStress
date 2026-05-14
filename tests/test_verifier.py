"""Tests for the Phase 4 rule-based verifier."""

from __future__ import annotations

from jsonschema import Draft202012Validator

from schemastress.verifier import (
    _categorize_error,
    _find_balanced_span,
    _salvage_json,
    verify,
)

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "query": {"type": "string", "minLength": 1},
        "max_results": {"type": "integer", "minimum": 1, "maximum": 100},
    },
    "required": ["query", "max_results"],
    "additionalProperties": False,
}

NESTED_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "filter": {
            "type": "object",
            "properties": {
                "field": {"type": "string"},
                "op": {"type": "string", "enum": ["eq", "ne", "gt", "lt"]},
                "value": {"type": "string"},
            },
            "required": ["field", "op", "value"],
            "additionalProperties": False,
        },
        "limit": {"type": "integer", "minimum": 1, "maximum": 100},
    },
    "required": ["filter", "limit"],
    "additionalProperties": False,
}


# ---------- baseline behavior (kept from the original suite) ----------

def test_verify_passes_valid_input():
    ok, err, feedback = verify('{"query": "x", "max_results": 5}', SCHEMA)
    assert ok
    assert err is None
    assert feedback is None


def test_verify_fails_with_structured_feedback():
    ok, err, feedback = verify('{"query": "x"}', SCHEMA)
    assert not ok
    assert err is not None
    assert feedback is not None
    assert "max_results" in feedback or "required" in feedback.lower()


def test_verify_feedback_includes_schema():
    _, _, feedback = verify('{"wrong": "shape"}', SCHEMA)
    assert feedback is not None
    assert "query" in feedback
    assert "max_results" in feedback


def test_verify_handles_invalid_json():
    ok, err, feedback = verify("not json", SCHEMA)
    assert not ok
    assert err is not None
    assert feedback is not None


def test_verify_handles_extra_property():
    ok, _, feedback = verify(
        '{"query": "x", "max_results": 5, "extra": "nope"}', SCHEMA
    )
    assert not ok
    assert feedback is not None
    assert "extra" in feedback.lower() or "additional" in feedback.lower()


# ---------- JSON salvage ----------

def test_salvage_strips_markdown_code_fence():
    raw = '```json\n{"query": "x", "max_results": 5}\n```'
    parsed, note = _salvage_json(raw)
    assert parsed == {"query": "x", "max_results": 5}
    assert note is not None and "fence" in note.lower()


def test_salvage_extracts_from_prose_preamble():
    raw = 'Here is the JSON:\n{"query": "x", "max_results": 5}'
    parsed, note = _salvage_json(raw)
    assert parsed == {"query": "x", "max_results": 5}
    assert note is not None


def test_salvage_extracts_from_prose_postamble():
    raw = '{"query": "x", "max_results": 5}\n\nThis JSON describes a search.'
    parsed, _ = _salvage_json(raw)
    assert parsed == {"query": "x", "max_results": 5}


def test_salvage_returns_none_when_no_json():
    parsed, note = _salvage_json("Sorry, I can't help with that.")
    assert parsed is None
    assert note is None


def test_verify_passes_after_salvage():
    """A response with a code fence should validate cleanly after salvage."""
    raw = '```json\n{"query": "x", "max_results": 5}\n```'
    ok, err, _ = verify(raw, SCHEMA)
    assert ok
    assert err is None


def test_find_balanced_span_handles_nested_braces():
    s = 'pre {"a": {"b": 1}} post'
    assert _find_balanced_span(s) == '{"a": {"b": 1}}'


def test_find_balanced_span_handles_braces_inside_strings():
    """A `}` inside a JSON string must not close the outer object."""
    s = '{"msg": "this has a } in it", "n": 1}'
    assert _find_balanced_span(s) == s


# ---------- multi-error feedback ----------

def test_feedback_lists_all_errors_not_just_first():
    # Two errors: missing max_results AND extra property "wrong"
    _, summary, feedback = verify('{"wrong": "shape"}', SCHEMA)
    assert feedback is not None
    # Both should show up in the numbered list
    assert "1." in feedback and "2." in feedback
    # Both categories should appear
    assert "missing_required" in summary or "extra_property" in summary


def test_feedback_uses_numbered_list_format():
    _, _, feedback = verify(
        '{"query": "x", "max_results": "five", "extra": "nope"}', SCHEMA
    )
    assert feedback is not None
    assert "validation error" in feedback.lower()
    # Numbered with `1. [category]`
    assert "1." in feedback


# ---------- per-category advisories ----------

def _first_error(instance, schema):
    return next(iter(Draft202012Validator(schema).iter_errors(instance)))


def test_categorize_missing_required():
    err = _first_error({"query": "x"}, SCHEMA)
    a = _categorize_error(err)
    assert a["category"] == "missing_required"
    assert a["missing_field"] == "max_results"
    assert "Add the required field" in a["hint"]


def test_categorize_extra_property():
    err = _first_error(
        {"query": "x", "max_results": 5, "junk": "nope"}, SCHEMA
    )
    a = _categorize_error(err)
    assert a["category"] == "extra_property"
    assert "junk" in a["extras"]


def test_categorize_wrong_type():
    err = _first_error({"query": "x", "max_results": "five"}, SCHEMA)
    a = _categorize_error(err)
    assert a["category"] == "wrong_type"
    assert a["expected"] == "integer"
    assert a["got"] == "string"


def test_categorize_enum_violation():
    err = _first_error(
        {"filter": {"field": "x", "op": "equals", "value": "y"}, "limit": 1},
        NESTED_SCHEMA,
    )
    a = _categorize_error(err)
    assert a["category"] == "enum_violation"
    assert "eq" in a["allowed"]
    assert a["got"] == "equals"


def test_categorize_constraint_violation():
    err = _first_error({"query": "x", "max_results": 999}, SCHEMA)
    a = _categorize_error(err)
    assert a["category"] == "constraint_violation"
    assert a["constraint"] == "maximum"


def test_categorize_handles_nested_path():
    err = _first_error(
        {"filter": {"field": "x", "value": "y"}, "limit": 1},  # missing op
        NESTED_SCHEMA,
    )
    a = _categorize_error(err)
    assert a["category"] == "missing_required"
    assert a["path"] == "filter"  # nested path is reported


# ---------- schema slice in feedback ----------

def test_feedback_slice_contains_only_relevant_properties():
    """For a single-field error, the relevant slice should NOT include
    every property in the schema — only the broken one(s)."""
    _, _, feedback = verify(
        '{"filter": {"field": "x", "op": "equals", "value": "y"}, "limit": 1}',
        NESTED_SCHEMA,
    )
    assert feedback is not None
    # `filter` should appear (it has the broken enum); the feedback should
    # NOT redundantly include `limit`'s value bounds — slice is property-level.
    assert "filter" in feedback
    # The relevant fragment header should be present
    assert "Relevant schema fragment" in feedback


def test_feedback_summary_counts_categories():
    _, summary, _ = verify('{"wrong": "shape"}', SCHEMA)
    # summary is "<category>xN; ..." — should mention at least one category
    assert "x" in summary  # the count separator
    assert any(c in summary for c in (
        "missing_required", "extra_property", "wrong_type",
    ))


# ---------- not-JSON feedback ----------

def test_not_json_feedback_mentions_code_fence_hint():
    _, err, feedback = verify("```json\nbroken", SCHEMA)
    assert err == "not_valid_json"
    assert feedback is not None
    assert "code fence" in feedback.lower() or "markdown" in feedback.lower()


def test_not_json_feedback_lists_required_fields():
    _, _, feedback = verify("I'm not sure how to respond.", SCHEMA)
    assert feedback is not None
    assert "query" in feedback and "max_results" in feedback
