"""Tests for the long_context stressor."""

from __future__ import annotations

import pytest

from schemastress.stressors import (
    STRESS_LEVELS,
    apply_stress,
    long_context_prompt,
)


def test_long_context_none_is_identity():
    """target_tokens=0 returns the input unchanged."""
    assert long_context_prompt("hello", 0) == "hello"


def test_long_context_grows_with_target():
    """Higher target produces a longer prompt."""
    small = long_context_prompt("query", 500)
    big = long_context_prompt("query", 4000)
    assert len(big) > len(small) > len("query")


def test_long_context_contains_original_query():
    """The user's query must survive the padding."""
    padded = long_context_prompt("find the thing", 2000)
    assert "find the thing" in padded


def test_long_context_hits_target_token_budget_roughly():
    """At target=2000, output char count should be in the 6k-12k range."""
    out = long_context_prompt("q", 2000)
    # ~4 chars/token heuristic, so 2000 tokens ~ 8000 chars. Allow generous bounds.
    assert 6000 <= len(out) <= 12000


def test_apply_stress_dispatches_known_levels():
    assert apply_stress("hello", "none") == "hello"
    mid = apply_stress("hello", "mid")
    high = apply_stress("hello", "high")
    assert len(high) > len(mid) > len("hello")


def test_apply_stress_rejects_unknown_level():
    with pytest.raises(ValueError):
        apply_stress("hello", "extreme")


def test_stress_levels_contains_three_levels():
    assert set(STRESS_LEVELS) == {"none", "mid", "high"}
    assert STRESS_LEVELS["none"] == 0
    assert STRESS_LEVELS["mid"] < STRESS_LEVELS["high"]
