"""Inspect how the Phase 4 verifier loop is performing on Haiku.

Reads results/runs/haiku_headroom/records.jsonl and reports:
  * retry-attempt distribution
  * pass/fail rate per attempt count
  * what categorically fails after the maximum retries

Helps diagnose whether the Anthropic tool-use path actually responds
to the verifier's retry-with-feedback prompt or just emits the same
oneOf-unwrapped output again.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
JL = REPO / "results" / "runs" / "haiku_headroom" / "records.jsonl"


def main() -> int:
    records = []
    with JL.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))

    v = [r for r in records if r["decoding_method"] == "constrained_plus_verifier"]
    print(f"Haiku constrained_plus_verifier records so far: {len(v)}\n")

    retries = Counter(r.get("verifier_retries", 0) for r in v)
    print("Retry-attempt distribution:")
    for k in sorted(retries):
        print(f"  retries={k}: {retries[k]}")

    print("\nPass/fail by retry count:")
    grid: dict[tuple[str, int], int] = Counter()
    for r in v:
        grid[("pass" if r["schema_exact"] else "fail", r.get("verifier_retries", 0))] += 1
    for outcome in ("pass", "fail"):
        for k in sorted({k for o, k in grid if o == outcome}):
            print(f"  {outcome} after {k} retries: {grid[(outcome, k)]}")

    print("\nResidual failures (schema_exact=False, retries hit max):")
    max_retries = max(retries) if retries else 0
    residual = [
        r for r in v
        if not r["schema_exact"] and r.get("verifier_retries", 0) == max_retries
    ]
    print(f"  count: {len(residual)}")
    cats: Counter[str] = Counter()
    for r in residual:
        e = r.get("schema_exact_error") or ""
        if "is not valid under any" in e:
            cats["oneof_branch"] += 1
        elif "minimum" in e or "maximum" in e:
            cats["value_bounds"] += 1
        elif "required property" in e:
            cats["missing_required"] += 1
        elif "Additional properties" in e:
            cats["extra_property"] += 1
        elif "is not of type" in e:
            cats["wrong_type"] += 1
        else:
            cats["other"] += 1
    for k, n in cats.most_common():
        print(f"  {k:<22} {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
