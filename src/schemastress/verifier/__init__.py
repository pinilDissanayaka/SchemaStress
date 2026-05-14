"""Phase 4 rule-based verifier.

Validates a model's raw response against the requested JSON Schema and,
on failure, builds an *actionable* structured retry message the model
can act on. Per the SchemaStress methodology, this is the load-bearing
intervention: provider-side JSON mode produces *syntactically* valid
JSON; the verifier is what enforces *schema* compliance (correct field
names, types, enums, required args, additionalProperties discipline).

Path A (rule-based) — implemented here. Path B (a trained classifier)
is deferred to future work per PLAN.md.

`verify(raw, schema)` returns `(passed, error_summary, retry_feedback)`.
The harness wraps it in a retry loop.

Design choices worth noting:

* **JSON salvage before validation.** Even with JSON mode, SLMs commonly
  emit ```json … ``` code fences or a prose preamble. We strip those
  before validation so the verifier's signal-to-noise stays high. A
  salvaged-but-validated response is recorded as a pass at this layer;
  the harness still records the raw response so analysis can quantify
  how often salvage was needed.
* **Multi-error feedback.** jsonschema returns one error at a time by
  default. We use `iter_errors` so the retry prompt lists *all* current
  issues, not just the first — the model gets to fix everything in one
  retry instead of churning through them serially.
* **Per-error category advisories.** A "required property" violation
  gets a different hint than an "enum" violation. The retry prompt
  enumerates each error with its category, JSON path, and a one-line
  fix instruction. We avoid re-dumping the full schema (it's already
  in the system prompt); instead we splice in only the property
  definitions relevant to the broken fields.
"""

from __future__ import annotations

import json
import re
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError


# ---------- public API ----------

def verify(
    raw_response: str, schema: dict[str, Any]
) -> tuple[bool, str | None, str | None]:
    """Validate `raw_response` against `schema`.

    Returns:
      `(True, None, None)` on success.
      `(False, error_summary, retry_feedback)` on failure. `retry_feedback`
      is an LLM-readable message that names each validation error by
      category and JSON path, includes the relevant schema slice, and
      instructs the model to output only the corrected JSON object.
    """
    parsed, salvage_note = _salvage_json(raw_response)
    if parsed is None:
        return False, "not_valid_json", _feedback_not_json(raw_response, schema)

    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(parsed), key=lambda e: list(e.path))
    if not errors:
        # Salvage worked AND the schema validates. Pass.
        return True, None, None

    advisories = [_categorize_error(e) for e in errors]
    summary = _summarize_errors(advisories)
    feedback = _feedback_validation_failed(advisories, schema, salvage_note)
    return False, summary, feedback


# ---------- JSON salvage ----------

_CODE_FENCE_RE = re.compile(
    r"```(?:json)?\s*(?P<body>\{.*?\}|\[.*?\])\s*```",
    re.DOTALL | re.IGNORECASE,
)


def _salvage_json(raw: str) -> tuple[Any, str | None]:
    """Attempt to recover a JSON value from a raw LLM response.

    Strategy, in order:
      1. Parse the raw string as-is.
      2. Strip a leading/trailing markdown code fence.
      3. Find the first balanced `{…}` (object) or `[…]` (array) span
         and parse that — handles prose preamble/postamble.

    Returns `(parsed_value | None, salvage_note | None)`. The note is
    surfaced into retry feedback so the model knows we had to clean up.
    """
    if not isinstance(raw, str):
        return None, None
    s = raw.strip()
    if not s:
        return None, None

    # 1. Plain parse.
    try:
        return json.loads(s), None
    except (ValueError, TypeError):
        pass

    # 2. Markdown code fence.
    m = _CODE_FENCE_RE.search(s)
    if m:
        try:
            return json.loads(m.group("body")), "stripped markdown code fence"
        except (ValueError, TypeError):
            pass

    # 3. First balanced {…} or […] span.
    span = _find_balanced_span(s)
    if span is not None:
        try:
            return json.loads(span), "extracted JSON span from surrounding prose"
        except (ValueError, TypeError):
            pass

    return None, None


def _find_balanced_span(s: str) -> str | None:
    """Return the first balanced `{...}` or `[...]` substring, or None."""
    for opener, closer in (("{", "}"), ("[", "]")):
        start = s.find(opener)
        if start == -1:
            continue
        depth = 0
        in_string = False
        escape = False
        for i in range(start, len(s)):
            c = s[i]
            if escape:
                escape = False
                continue
            if c == "\\":
                escape = True
                continue
            if c == '"':
                in_string = not in_string
                continue
            if in_string:
                continue
            if c == opener:
                depth += 1
            elif c == closer:
                depth -= 1
                if depth == 0:
                    return s[start : i + 1]
    return None


# ---------- error categorization ----------

ErrorCategory = str  # one of the constants below

CAT_MISSING_REQUIRED   = "missing_required"
CAT_EXTRA_PROPERTY     = "extra_property"
CAT_WRONG_TYPE         = "wrong_type"
CAT_ENUM_VIOLATION     = "enum_violation"
CAT_CONST_VIOLATION    = "const_violation"
CAT_PATTERN_VIOLATION  = "pattern_violation"
CAT_FORMAT_VIOLATION   = "format_violation"
CAT_CONSTRAINT         = "constraint_violation"
CAT_ONEOF              = "oneof_branch_failed"
CAT_OTHER              = "other"


def _categorize_error(err: ValidationError) -> dict[str, Any]:
    """Map a jsonschema ValidationError into a structured advisory."""
    path = list(err.absolute_path)
    path_str = _format_path(path)
    v = err.validator

    if v == "required":
        # err.message: "'foo' is a required property"
        missing = _extract_quoted(err.message)
        return {
            "category": CAT_MISSING_REQUIRED,
            "path": path_str,
            "missing_field": missing,
            "hint": f"Add the required field `{missing}` at `{path_str or '<root>'}`.",
            "raw": err.message,
        }
    if v == "additionalProperties":
        extras = _extract_all_quoted(err.message)
        return {
            "category": CAT_EXTRA_PROPERTY,
            "path": path_str,
            "extras": extras,
            "hint": (
                f"Remove the extra field(s) {', '.join(f'`{e}`' for e in extras)} "
                f"at `{path_str or '<root>'}` — the schema does not allow them."
            ),
            "raw": err.message,
        }
    if v == "type":
        return {
            "category": CAT_WRONG_TYPE,
            "path": path_str,
            "expected": err.validator_value,
            "got": _typename(err.instance),
            "hint": (
                f"Field `{path_str}` must be of type `{err.validator_value}` — "
                f"got `{_typename(err.instance)}`."
            ),
            "raw": err.message,
        }
    if v == "enum":
        allowed = err.validator_value
        return {
            "category": CAT_ENUM_VIOLATION,
            "path": path_str,
            "allowed": allowed,
            "got": err.instance,
            "hint": (
                f"Field `{path_str}` must be one of "
                f"{', '.join(repr(a) for a in allowed)} — got `{err.instance!r}`."
            ),
            "raw": err.message,
        }
    if v == "const":
        return {
            "category": CAT_CONST_VIOLATION,
            "path": path_str,
            "expected": err.validator_value,
            "got": err.instance,
            "hint": (
                f"Field `{path_str}` must equal `{err.validator_value!r}` — "
                f"got `{err.instance!r}`."
            ),
            "raw": err.message,
        }
    if v == "pattern":
        return {
            "category": CAT_PATTERN_VIOLATION,
            "path": path_str,
            "pattern": err.validator_value,
            "got": err.instance,
            "hint": (
                f"Field `{path_str}` must match the regex "
                f"`{err.validator_value}` — got `{err.instance!r}`."
            ),
            "raw": err.message,
        }
    if v == "format":
        return {
            "category": CAT_FORMAT_VIOLATION,
            "path": path_str,
            "format": err.validator_value,
            "got": err.instance,
            "hint": (
                f"Field `{path_str}` must be a valid `{err.validator_value}` — "
                f"got `{err.instance!r}`."
            ),
            "raw": err.message,
        }
    if v in ("minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems",
             "uniqueItems", "exclusiveMinimum", "exclusiveMaximum"):
        return {
            "category": CAT_CONSTRAINT,
            "path": path_str,
            "constraint": v,
            "limit": err.validator_value,
            "got": err.instance,
            "hint": (
                f"Field `{path_str}` violates `{v}={err.validator_value}` — "
                f"got `{err.instance!r}`."
            ),
            "raw": err.message,
        }
    if v == "oneOf":
        return {
            "category": CAT_ONEOF,
            "path": path_str,
            "hint": (
                f"Field `{path_str}` did not match any of the allowed discriminated "
                f"branches. Pick one branch and provide exactly the fields it requires."
            ),
            "raw": err.message,
        }
    return {
        "category": CAT_OTHER,
        "path": path_str,
        "hint": err.message,
        "raw": err.message,
    }


def _format_path(path: list[Any]) -> str:
    """Render a jsonschema absolute_path as `field.nested[0]` style."""
    parts: list[str] = []
    for p in path:
        if isinstance(p, int):
            parts.append(f"[{p}]")
        else:
            parts.append(f".{p}" if parts else str(p))
    return "".join(parts)


def _typename(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


_QUOTED_RE = re.compile(r"'([^']+)'")


def _extract_quoted(msg: str) -> str:
    m = _QUOTED_RE.search(msg)
    return m.group(1) if m else ""


def _extract_all_quoted(msg: str) -> list[str]:
    return _QUOTED_RE.findall(msg) or [""]


def _summarize_errors(advisories: list[dict[str, Any]]) -> str:
    """Single-line summary for the EvalRecord.error_summary slot."""
    counts: dict[str, int] = {}
    for a in advisories:
        counts[a["category"]] = counts.get(a["category"], 0) + 1
    parts = [f"{c}x{n}" for c, n in counts.items()]
    return "; ".join(parts)


# ---------- retry feedback construction ----------

_HEADER_NOT_JSON = (
    "Your previous response could NOT be parsed as JSON.\n"
    "\n"
    "Common causes: markdown code fences (```json ... ```), prose preamble, "
    "or an explanation alongside the JSON. Output ONLY the JSON object — no "
    "prose, no markdown, no surrounding text.\n"
)


def _feedback_not_json(raw: str, schema: dict[str, Any]) -> str:
    """Retry feedback when even salvage failed to find a JSON value."""
    preview = raw.strip()
    if len(preview) > 200:
        preview = preview[:200] + "..."
    required = schema.get("required", [])
    req_line = ""
    if required:
        req_line = (
            f"The required top-level fields are: {', '.join(required)}.\n\n"
        )
    return (
        _HEADER_NOT_JSON
        + f"\nYour previous response (first 200 chars):\n{preview}\n\n"
        + req_line
        + "Output ONLY the corrected JSON object."
    )


def _feedback_validation_failed(
    advisories: list[dict[str, Any]],
    schema: dict[str, Any],
    salvage_note: str | None,
) -> str:
    """Numbered, per-error retry feedback with relevant schema slice."""
    lines: list[str] = [
        "Your previous response parsed as JSON but did NOT match the required schema.",
        "",
    ]
    if salvage_note:
        lines.append(f"(Note: {salvage_note} before validation.)")
        lines.append("")
    lines.append(f"Found {len(advisories)} validation error(s):")
    for i, a in enumerate(advisories, 1):
        lines.append(f"  {i}. [{a['category']}] {a['hint']}")
    lines.append("")

    # Schema slice: only the properties that show up in the error paths,
    # so the model gets context without seeing the whole schema again.
    relevant = _relevant_schema_slice(advisories, schema)
    if relevant:
        lines.append("Relevant schema fragment:")
        lines.append(json.dumps(relevant, indent=2))
        lines.append("")

    lines.append(
        "Output ONLY the corrected JSON object that matches the schema "
        "exactly. No prose, no markdown, no explanation."
    )
    return "\n".join(lines)


def _relevant_schema_slice(
    advisories: list[dict[str, Any]], schema: dict[str, Any]
) -> dict[str, Any]:
    """Return a sub-schema containing only the top-level properties named
    in error paths, plus the `required` and `additionalProperties` flags.

    For nested paths we still surface the *top-level* property so the
    model sees the structural context it needs to fix the leaf.
    """
    props = schema.get("properties", {})
    if not props:
        return {}
    interesting: set[str] = set()
    for a in advisories:
        # Top-level field names appear at the start of the dotted path,
        # or as `missing_field` for required errors. additionalProperties
        # errors give us the extras directly.
        path = a.get("path", "")
        if path:
            top = path.split(".")[0].split("[")[0]
            if top in props:
                interesting.add(top)
        for key in ("missing_field", "extras"):
            v = a.get(key)
            if isinstance(v, str) and v in props:
                interesting.add(v)
            elif isinstance(v, list):
                for x in v:
                    if x in props:
                        interesting.add(x)
    if not interesting:
        # Fall back: include `required` and `additionalProperties` so the
        # model at least knows the structural constraints.
        return {
            k: v for k, v in schema.items()
            if k in ("required", "additionalProperties", "type")
        }
    sliced = {p: props[p] for p in sorted(interesting)}
    out: dict[str, Any] = {"type": "object", "properties": sliced}
    if "required" in schema:
        out["required"] = [r for r in schema["required"] if r in props]
    if "additionalProperties" in schema:
        out["additionalProperties"] = schema["additionalProperties"]
    return out
