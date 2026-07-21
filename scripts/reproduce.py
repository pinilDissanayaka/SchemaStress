"""One-command reproduction of the SchemaStress headline analysis.

Regenerates every *machine-generated* artifact under `paper/` and
`results/figures/headline/` from the committed raw records, so a fresh clone
reproduces the thesis numbers without re-querying any model API. The raw
records (`results/runs/headline/records.jsonl` and
`results/runs/haiku_headroom/records.jsonl`) are committed to the repository
for exactly this purpose.

Pipeline (all reading the committed raw records):
  1. scripts/dedup_records.py --write   canonicalize the append-only log
                                        (idempotent; removes 0 rows if clean)
  2. scripts/run_inference.py           -> paper/inference_snapshot.md
  3. scripts/run_mixed_effects.py       -> paper/mixed_effects_snapshot.md
  4. scripts/run_robustness.py          -> paper/robustness_snapshot.md
  5. scripts/plot_findings.py           -> results/figures/headline/*.png

Note: paper/verifier_latency_snapshot.md is a hand-written analysis note,
not machine-generated, so it is not regenerated here.

Usage:
    python scripts/reproduce.py            # regenerate snapshots + figures
    python scripts/reproduce.py --check     # regenerate, then fail if any
                                            # git-tracked *text* snapshot changed

Requires `pip install -e .` first (installs the schemastress package + deps).
Forces UTF-8 I/O so the snapshots are written correctly on Windows too.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PY = sys.executable
RECORDS = REPO / "results" / "runs" / "headline" / "records.jsonl"
TEXT_SNAPSHOTS = [
    "paper/inference_snapshot.md",
    "paper/mixed_effects_snapshot.md",
    "paper/robustness_snapshot.md",
]


def run(cmd: list[str], stdout=None) -> None:
    print(f"\n$ {' '.join(cmd)}", flush=True)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    subprocess.run(cmd, check=True, cwd=REPO, env=env, stdout=stdout)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--check",
        action="store_true",
        help="After regenerating, exit non-zero if any tracked text snapshot changed.",
    )
    args = ap.parse_args()

    if not RECORDS.exists():
        sys.exit(
            f"raw records not found at {RECORDS}\n"
            "The committed benchmark data is missing — check out the full repo."
        )

    # 1. canonicalize the append-only log (idempotent on already-clean data)
    run([PY, "scripts/dedup_records.py", str(RECORDS), "--write"])

    # 2. inference snapshot — run_inference.py prints to stdout
    inf = REPO / "paper" / "inference_snapshot.md"
    with inf.open("w", encoding="utf-8") as f:
        run([PY, "scripts/run_inference.py"], stdout=f)

    # 3. mixed-effects + robustness (each writes its own snapshot file)
    run([PY, "scripts/run_mixed_effects.py"])
    run([PY, "scripts/run_robustness.py"])

    # 4. figures
    run([PY, "scripts/plot_findings.py"])

    print("\nReproduction complete.")
    print("  Regenerated snapshots: " + ", ".join(TEXT_SNAPSHOTS))
    print("  Regenerated figures:   results/figures/headline/*.png")

    if args.check:
        # Compare only the deterministic text snapshots; PNG bytes can vary
        # across matplotlib versions even when the underlying data is identical.
        diff = subprocess.run(
            ["git", "diff", "--stat", "--", *TEXT_SNAPSHOTS],
            cwd=REPO, capture_output=True, text=True,
        )
        if diff.stdout.strip():
            print("\n--check FAILED — regenerated snapshots differ from committed:")
            print(diff.stdout)
            return 1
        print("\n--check PASSED — snapshots match the committed versions exactly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
