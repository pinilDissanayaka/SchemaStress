"""SchemaStress evaluation metrics.

Three layers are measured separately (PLAN.md §1.4):
  * L1 Valid-JSON: the model output parses as JSON.
  * L2 Schema-Exact: parses AND validates against the requested schema.
  * L3 Semantic adequacy: arg values match the ground-truth equivalence class.

L3 requires per-schema equivalence definitions and is deferred past the
Phase 1 pilot. L1/L2 here are sufficient to drive the harness end-to-end.
"""

from __future__ import annotations

import json
from typing import Any

from jsonschema import Draft202012Validator


def valid_json(raw: str) -> bool:
    """L1: does the output parse as JSON?"""
    try:
        json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return False
    return True


def schema_exact(raw: str, schema: dict[str, Any]) -> tuple[bool, str | None]:
    """L2: does the output parse AND validate against the schema?

    Returns `(passed, error_message)`. `error_message` is `None` on success.
    """
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as e:
        return False, f"json_parse: {e.msg}"
    except TypeError:
        return False, "json_parse: input is not a string"
    errors = list(Draft202012Validator(schema).iter_errors(obj))
    if errors:
        return False, "; ".join(e.message for e in errors)
    return True, None


def aggregate(records: list[dict[str, Any]]) -> dict[str, float]:
    """Aggregate per-instance pass/fail records into top-line metrics.

    Each record must have boolean fields `valid_json` and `schema_exact`.
    Empty input is allowed and yields zero rates with `n=0`.
    """
    n = len(records)
    if n == 0:
        return {"n": 0.0, "valid_json_rate": 0.0, "schema_exact_rate": 0.0}
    vj = sum(1 for r in records if r.get("valid_json"))
    se = sum(1 for r in records if r.get("schema_exact"))
    return {
        "n": float(n),
        "valid_json_rate": vj / n,
        "schema_exact_rate": se / n,
    }
