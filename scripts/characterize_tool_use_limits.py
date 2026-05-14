"""Characterize which JSON Schema features Anthropic tool-use cannot
reliably produce, by joining the Haiku constrained-decoding results
with the schema fragments in src/schemastress/schemas/corpus.

Output: a per-schema table of (schema_id, has_oneOf, has_format,
has_pattern, has_const, has_minLength, n_succ/n) and a roll-up of
which features predict failure.

Goal: empirically ground the FINDINGS §6 claim that discriminated
unions are *the* limiting feature for Anthropic tool-use, separate
from raw model capability.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
JL = REPO / "results" / "runs" / "haiku_headroom" / "records.jsonl"
CORPUS = REPO / "src" / "schemastress" / "schemas" / "corpus"


def has_keyword(node: Any, keyword: str) -> bool:
    if isinstance(node, dict):
        if keyword in node:
            return True
        return any(has_keyword(v, keyword) for v in node.values())
    if isinstance(node, list):
        return any(has_keyword(v, keyword) for v in node)
    return False


def schema_features(schema: dict) -> dict[str, bool]:
    return {
        "oneOf":     has_keyword(schema, "oneOf"),
        "anyOf":     has_keyword(schema, "anyOf"),
        "const":     has_keyword(schema, "const"),
        "format":    has_keyword(schema, "format"),
        "pattern":   has_keyword(schema, "pattern"),
        "minLength": has_keyword(schema, "minLength"),
        "minimum":   has_keyword(schema, "minimum"),
        "maximum":   has_keyword(schema, "maximum"),
        "enum":      has_keyword(schema, "enum"),
        "addProps_false": _has_additional_props_false(schema),
    }


def _has_additional_props_false(node: Any) -> bool:
    if isinstance(node, dict):
        if node.get("additionalProperties") is False:
            return True
        return any(_has_additional_props_false(v) for v in node.values())
    if isinstance(node, list):
        return any(_has_additional_props_false(v) for v in node)
    return False


def load_corpus_schemas() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for path in CORPUS.glob("**/*.json"):
        with path.open(encoding="utf-8") as f:
            schema = json.load(f)
        sid = schema.get("$id") or path.stem
        out[sid] = schema
    return out


def main() -> int:
    schemas = load_corpus_schemas()
    print(f"Loaded {len(schemas)} schemas\n")

    records = []
    with JL.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r["decoding_method"] == "constrained_json_schema" and not r.get("error"):
                records.append(r)
    print(f"Loaded {len(records)} Haiku constrained_json_schema records\n")

    # Per-schema pass count
    succ_by_schema: dict[str, list[int]] = defaultdict(list)
    for r in records:
        succ_by_schema[r["schema_id"]].append(int(bool(r["schema_exact"])))

    rows: list[tuple[str, int, int, dict[str, bool]]] = []
    for sid, schema in sorted(schemas.items()):
        succ = succ_by_schema.get(sid, [])
        if not succ:
            continue
        rows.append((sid, sum(succ), len(succ), schema_features(schema)))

    # Wide table
    feats = ["oneOf", "anyOf", "const", "format", "pattern",
             "minLength", "minimum", "maximum", "enum", "addProps_false"]
    print(f"{'schema':<35} {'pass':<6} {'n':<4} {'rate':<6} " +
          " ".join(f"{k[:9]:<10}" for k in feats))
    print("-" * 150)
    for sid, succ, n, ff in rows:
        rate = succ / n if n else 0.0
        feats_row = " ".join(f"{'Y' if ff[k] else '.':<10}" for k in feats)
        print(f"{sid:<35} {succ:<6} {n:<4} {rate:<6.2f} {feats_row}")

    # Roll-up: for each feature, partition pass rates of schemas with/without it
    print("\n=== Feature-conditional SER on Haiku tool-use ===")
    print(f"{'feature':<18} {'schemas_with':<14} {'rate_with':<10} {'rate_without':<13}")
    print("-" * 60)
    for f in feats:
        with_lst = [(succ, n) for _, succ, n, ff in rows if ff[f]]
        without_lst = [(succ, n) for _, succ, n, ff in rows if not ff[f]]
        if not with_lst or not without_lst:
            continue
        rate_with = sum(s for s, _ in with_lst) / sum(n for _, n in with_lst)
        rate_without = sum(s for s, _ in without_lst) / sum(n for _, n in without_lst)
        print(
            f"{f:<18} {len(with_lst):<14} "
            f"{rate_with:<10.3f} {rate_without:<13.3f}"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
