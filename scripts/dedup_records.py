"""Canonicalize an append-only SchemaStress records.jsonl after reruns.

Reruns append new rows for retried cells (an old HTTP-429 error row plus a
fresh success row share the same cell key), so raw per-cell `n` counts
inflate. This collapses each cell key
`(instance_id, model_id, decoding_method, stress_level)` to a single row,
preferring a non-error row and, among those, the last one written (latest
successful attempt wins).

Usage:
    python scripts/dedup_records.py results/runs/headline/records.jsonl
    python scripts/dedup_records.py results/runs/headline/records.jsonl --write

Without --write it only prints the before/after cell table (dry run). With
--write it backs up the original to <file>.predepup.bak and rewrites the
JSONL in canonical order, then refreshes the parquet snapshot if one exists.
"""

from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path


def _key(rec: dict) -> tuple[str, str, str, str]:
    return (
        rec["instance_id"],
        rec["model_id"],
        rec["decoding_method"],
        rec.get("stress_level", "none"),
    )


def dedup(records: list[dict]) -> list[dict]:
    """Keep one row per cell key: prefer non-error, else latest seen."""
    best: dict[tuple[str, str, str, str], dict] = {}
    for rec in records:
        k = _key(rec)
        prev = best.get(k)
        if prev is None:
            best[k] = rec
        elif prev.get("error") and not rec.get("error"):
            best[k] = rec  # upgrade error -> success
        elif not rec.get("error"):
            best[k] = rec  # newer success replaces older success
    return list(best.values())


def _cell_table(records: list[dict]) -> str:
    cells = collections.Counter()
    ok = collections.Counter()
    err = collections.Counter()
    for r in records:
        c = (r["decoding_method"], r.get("stress_level", "none"))
        if r.get("error"):
            err[c] += 1
            continue
        cells[c] += 1
        if r.get("schema_exact"):
            ok[c] += 1
    lines = []
    for c in sorted(cells | err):
        u = cells[c]
        ser = ok[c] / u * 100 if u else 0.0
        lines.append(
            f"  {c[0]:26s} {c[1]:5s}: usable={u:4d} err={err.get(c, 0):4d} SER={ser:5.1f}%"
        )
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", type=Path)
    ap.add_argument("--write", action="store_true", help="Rewrite the file in place (with backup).")
    args = ap.parse_args()

    records = [
        json.loads(line)
        for line in args.path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    deduped = dedup(records)

    print(f"raw rows:     {len(records)}")
    print(f"deduped rows: {len(deduped)}  (removed {len(records) - len(deduped)})")
    print("\nBEFORE (raw, duplicates counted):")
    print(_cell_table(records))
    print("\nAFTER (deduped):")
    print(_cell_table(deduped))

    if not args.write:
        print("\n(dry run — pass --write to rewrite the file)")
        return

    backup = args.path.with_suffix(args.path.suffix + ".predepup.bak")
    backup.write_text(args.path.read_text(encoding="utf-8"), encoding="utf-8")
    with args.path.open("w", encoding="utf-8") as f:
        for rec in deduped:
            f.write(json.dumps(rec) + "\n")
    print(f"\nwrote {len(deduped)} rows to {args.path} (backup: {backup.name})")

    parquet = args.path.with_suffix(".parquet")
    if parquet.exists():
        try:
            from schemastress.harness import jsonl_to_parquet

            jsonl_to_parquet(args.path, parquet)
            print(f"refreshed {parquet.name}")
        except Exception as e:  # pragma: no cover - convenience only
            print(f"parquet refresh skipped: {e}")


if __name__ == "__main__":
    main()
