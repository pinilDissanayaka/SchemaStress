"""Stress injectors — pilot covers `long_context` only.

A stressor is a pure transformation of the user prompt that simulates
realistic deployment conditions. The harness applies the stressor before
calling the model so the schema and decoding-method paths stay clean.

`long_context` prepends a block of plausible-looking distractor tool
definitions to push the prompt up to a target token budget. This is the
classic SLM stressor: the relevant query is buried in unrelated context,
and the model has to attend across the haystack to find it.

Stress levels (used by the harness as keys):
  * `none` — identity (no stress applied).
  * `mid`  — ~2000 tokens of filler.
  * `high` — ~8000 tokens of filler.

Future stressors (deferred past the pilot): `noisy_return`,
`schema_conflict`, `multi_turn`.
"""

from __future__ import annotations

import json
from typing import Final

# ~4 characters per token is the standard rough heuristic for English.
_CHARS_PER_TOKEN: Final[int] = 4

# Pool of plausible-looking distractor tool definitions. The harness cycles
# through this list with index suffixes to produce the filler block, so the
# pool can be small and the run-to-run behavior is deterministic.
_DISTRACTOR_TOOLS: Final[list[dict]] = [
    {
        "name": "weather_lookup",
        "schema": {
            "type": "object",
            "properties": {
                "location": {"type": "string"},
                "units": {"type": "string", "enum": ["c", "f"]},
            },
            "required": ["location"],
        },
    },
    {
        "name": "currency_convert",
        "schema": {
            "type": "object",
            "properties": {
                "amount": {"type": "number"},
                "from": {"type": "string", "pattern": "^[A-Z]{3}$"},
                "to": {"type": "string", "pattern": "^[A-Z]{3}$"},
            },
            "required": ["amount", "from", "to"],
        },
    },
    {
        "name": "stock_price",
        "schema": {
            "type": "object",
            "properties": {
                "ticker": {"type": "string"},
                "as_of": {"type": "string", "format": "date"},
            },
            "required": ["ticker"],
        },
    },
    {
        "name": "restaurant_find",
        "schema": {
            "type": "object",
            "properties": {
                "cuisine": {"type": "string"},
                "near": {"type": "string"},
                "open_now": {"type": "boolean"},
            },
            "required": ["cuisine", "near"],
        },
    },
    {
        "name": "translate_text",
        "schema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "source_lang": {"type": "string"},
                "target_lang": {"type": "string"},
            },
            "required": ["text", "target_lang"],
        },
    },
    {
        "name": "send_email",
        "schema": {
            "type": "object",
            "properties": {
                "to": {"type": "string", "format": "email"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["to", "subject", "body"],
        },
    },
    {
        "name": "create_doc",
        "schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "content": {"type": "string"},
                "folder_id": {"type": "string"},
            },
            "required": ["title"],
        },
    },
    {
        "name": "file_upload",
        "schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "destination_bucket": {"type": "string"},
                "public": {"type": "boolean"},
            },
            "required": ["path", "destination_bucket"],
        },
    },
    {
        "name": "user_profile_lookup",
        "schema": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string"},
                "include_recent_activity": {"type": "boolean"},
            },
            "required": ["user_id"],
        },
    },
    {
        "name": "ride_request",
        "schema": {
            "type": "object",
            "properties": {
                "pickup": {"type": "string"},
                "dropoff": {"type": "string"},
                "vehicle_type": {"type": "string", "enum": ["standard", "xl", "premium"]},
            },
            "required": ["pickup", "dropoff", "vehicle_type"],
        },
    },
]

STRESS_LEVELS: Final[dict[str, int]] = {
    "none": 0,
    "mid": 2000,
    "high": 8000,
}


def long_context_prompt(user_prompt: str, target_tokens: int) -> str:
    """Prepend distractor tool definitions to reach ~target_tokens total."""
    if target_tokens <= 0:
        return user_prompt

    target_chars = target_tokens * _CHARS_PER_TOKEN
    parts: list[str] = ["[Reference: other tools previously discussed]\n"]
    current_chars = len(parts[0])
    i = 0
    while current_chars < target_chars:
        tool = _DISTRACTOR_TOOLS[i % len(_DISTRACTOR_TOOLS)]
        block = (
            f"\nTool {i + 1}: {tool['name']}\n"
            f"Schema: {json.dumps(tool['schema'])}\n"
        )
        parts.append(block)
        current_chars += len(block)
        i += 1
    parts.append("\n[End of reference block. The user's actual query follows:]\n\n")
    parts.append(user_prompt)
    return "".join(parts)


def apply_stress(user_prompt: str, stress_level: str) -> str:
    """Dispatch to the appropriate stressor based on `stress_level`."""
    if stress_level not in STRESS_LEVELS:
        raise ValueError(
            f"unknown stress_level {stress_level!r}; expected one of {list(STRESS_LEVELS)}"
        )
    return long_context_prompt(user_prompt, STRESS_LEVELS[stress_level])
