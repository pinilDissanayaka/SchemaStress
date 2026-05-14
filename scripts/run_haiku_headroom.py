"""Run the Anthropic Haiku headroom cell.

Per PLAN.md and the SchemaStress project memory, this is the LLM-baseline
anchor for the headline poster table: Haiku on the full 800-instance
corpus at no stress, two decoding methods (prompt_only and
constrained_json_schema → Anthropic tool-use). ~1,600 calls, ~$1-1.50
of spend, well inside the $50 envelope.

Lives in its own output directory (`results/runs/haiku_headroom/`) so
the Llama and Haiku datasets remain cleanly separable. The analysis
layer can stitch them together via `load_records` on either path.

Resumable: reads `records.jsonl` and skips any (instance, method)
already completed (using the same `_completed_keys` rule as the main
harness, which now excludes transport errors with empty responses).
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

from schemastress.harness import (
    _completed_keys,
    _load_dotenv,
    append_record,
    eval_instance,
    eval_instance_with_verifier,
    jsonl_to_parquet,
)
from schemastress.schemas import load_corpus

OUTPUT_DIR = Path("results/runs/haiku_headroom")
MODEL_CONFIG = {
    "id": "claude-haiku-4-5",
    "runner": "anthropic",
    "api_model": "claude-haiku-4-5-20251001",
    "role": "llm_baseline",
    "family": "anthropic",
    "params_b": None,
}
METHODS = ["prompt_only", "constrained_json_schema", "constrained_plus_verifier"]
STRESS_LEVEL = "none"
MAX_RETRIES = 2
PROGRESS_EVERY = 25


def main() -> int:
    _load_dotenv(Path.cwd())
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        print("ERROR: ANTHROPIC_API_KEY not set", file=sys.stderr)
        return 1

    entries = load_corpus()
    if not entries:
        print("ERROR: corpus is empty", file=sys.stderr)
        return 1

    jsonl_path = OUTPUT_DIR / "records.jsonl"
    done = _completed_keys(jsonl_path)

    work: list[tuple[str, object, object]] = []
    for method in METHODS:
        for entry in entries:
            for inst in entry.instances:
                if (inst.id, MODEL_CONFIG["id"], method, STRESS_LEVEL) in done:
                    continue
                work.append((method, entry, inst))

    total = len(work) + len(done)
    print(
        f"[start] {len(done)} already done / {total} total ({len(work)} to do) "
        f"-> {jsonl_path}"
    )
    if not work:
        print("[start] nothing to do — all cells already complete")
        if jsonl_path.exists():
            jsonl_to_parquet(jsonl_path, OUTPUT_DIR / "records.parquet")
        return 0

    t_start = time.perf_counter()
    n_done = len(done)
    n_ok = 0
    n_fail = 0
    n_err = 0
    for i, (method, entry, inst) in enumerate(work, 1):
        if method == "constrained_plus_verifier":
            rec = eval_instance_with_verifier(
                MODEL_CONFIG, key, entry, inst, method,
                stress_level=STRESS_LEVEL, max_retries=MAX_RETRIES,
            )
        else:
            rec = eval_instance(
                MODEL_CONFIG, key, entry, inst, method, stress_level=STRESS_LEVEL
            )
        append_record(rec, jsonl_path)
        n_done += 1
        if rec.error:
            n_err += 1
        elif rec.schema_exact:
            n_ok += 1
        else:
            n_fail += 1
        if i % PROGRESS_EVERY == 0 or i == len(work):
            elapsed = time.perf_counter() - t_start
            rate = i / elapsed if elapsed > 0 else 0
            eta_s = (len(work) - i) / rate if rate > 0 else 0
            print(
                f"  [{n_done}/{total}] method={method:<24} "
                f"ser_ok={n_ok} schema_fail={n_fail} api_err={n_err} "
                f"rate={rate:.2f}/s eta={eta_s/60:.1f}min"
            )

    if jsonl_path.exists():
        jsonl_to_parquet(jsonl_path, OUTPUT_DIR / "records.parquet")

    print(f"\n[done] wrote {jsonl_path}")
    print(f"[done] wrote {OUTPUT_DIR / 'records.parquet'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
