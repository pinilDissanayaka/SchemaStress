"""Eval harness — runs (model, schema, instance, decoding_method, stress_level) cells.

Writes per-call records to a JSONL log (append-only, crash-safe) and
optionally converts to parquet at the end of a run. JSONL is the source
of truth; parquet is the analysis-friendly view.

Resume semantics: if a JSONL log already exists, cells already in it
(keyed on `(instance_id, model_id, decoding_method, stress_level)`)
are skipped, so a crashed run can be resumed without re-spending calls.

Decoding methods routed here:
  * `prompt_only`               — single call, no constraint.
  * `constrained_json_schema`   — single call with JSON mode + schema-in-prompt.
  * `constrained_plus_verifier` — call + verifier retry loop (Phase 4).

Stress levels (applied to the user prompt before the model call):
  * `none` / `mid` / `high` — see `schemastress.stressors`.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

from schemastress.analysis import headline_metrics, load_records
from schemastress.metrics import schema_exact, valid_json
from schemastress.models import call_model
from schemastress.schemas import Instance, SchemaEntry, load_corpus
from schemastress.stressors import apply_stress
from schemastress.verifier import verify

DEFAULT_MAX_RETRIES = 2


@dataclass
class EvalRecord:
    timestamp: str
    model_id: str
    runner: str
    decoding_method: str
    stress_level: str
    domain: str
    schema_id: str
    instance_id: str
    user_query: str
    raw_response: str
    valid_json: bool
    schema_exact: bool
    schema_exact_error: str | None
    latency_ms: float
    in_tokens: int | None
    out_tokens: int | None
    error: str | None
    verifier_retries: int = 0


def _load_dotenv(repo_root: Path) -> None:
    """Minimal .env loader — same shape as scripts/smoke_api.py."""
    env_path = repo_root / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def _record_from_result(
    *,
    model_config: dict[str, Any],
    schema_entry: SchemaEntry,
    instance: Instance,
    decoding_method: str,
    stress_level: str,
    raw_response: str,
    total_latency_ms: float,
    total_in_tokens: int | None,
    total_out_tokens: int | None,
    error: str | None,
    verifier_retries: int = 0,
) -> EvalRecord:
    vj = valid_json(raw_response)
    if vj:
        se, se_err = schema_exact(raw_response, schema_entry.schema)
    else:
        se, se_err = False, "not_valid_json"
    return EvalRecord(
        timestamp=_dt.datetime.now(_dt.UTC).isoformat(),
        model_id=model_config["id"],
        runner=model_config["runner"],
        decoding_method=decoding_method,
        stress_level=stress_level,
        domain=schema_entry.domain,
        schema_id=schema_entry.id,
        instance_id=instance.id,
        user_query=instance.user_query,
        raw_response=raw_response,
        valid_json=vj,
        schema_exact=se,
        schema_exact_error=se_err,
        latency_ms=total_latency_ms,
        in_tokens=total_in_tokens,
        out_tokens=total_out_tokens,
        error=error,
        verifier_retries=verifier_retries,
    )


def eval_instance(
    model_config: dict[str, Any],
    api_key: str,
    schema_entry: SchemaEntry,
    instance: Instance,
    decoding_method: str,
    stress_level: str = "none",
) -> EvalRecord:
    """Run one (model, instance, method, stress) cell without a verifier loop."""
    stressed_prompt = apply_stress(instance.user_query, stress_level)
    result = call_model(
        runner=model_config["runner"],
        model_id=model_config["api_model"],
        user_prompt=stressed_prompt,
        schema=schema_entry.schema,
        decoding_method=decoding_method,
        api_key=api_key,
    )
    return _record_from_result(
        model_config=model_config,
        schema_entry=schema_entry,
        instance=instance,
        decoding_method=decoding_method,
        stress_level=stress_level,
        raw_response=result.raw_response,
        total_latency_ms=result.latency_ms,
        total_in_tokens=result.in_tokens,
        total_out_tokens=result.out_tokens,
        error=result.error,
    )


def eval_instance_with_verifier(
    model_config: dict[str, Any],
    api_key: str,
    schema_entry: SchemaEntry,
    instance: Instance,
    decoding_method: str,
    stress_level: str = "none",
    max_retries: int = DEFAULT_MAX_RETRIES,
) -> EvalRecord:
    """Phase 4: call model, validate, retry-with-feedback up to `max_retries`.

    Records the cumulative latency / tokens across all attempts so the
    thesis can report the true cost of the verifier intervention.
    """
    stressed_query = apply_stress(instance.user_query, stress_level)
    user_prompt = stressed_query
    total_latency = 0.0
    total_in = 0
    total_out = 0
    saw_token_usage = False
    last_response = ""
    last_error: str | None = None
    retries = 0

    for attempt in range(max_retries + 1):
        result = call_model(
            runner=model_config["runner"],
            model_id=model_config["api_model"],
            user_prompt=user_prompt,
            schema=schema_entry.schema,
            decoding_method=decoding_method,
            api_key=api_key,
        )
        total_latency += result.latency_ms
        if result.in_tokens is not None:
            total_in += result.in_tokens
            saw_token_usage = True
        if result.out_tokens is not None:
            total_out += result.out_tokens
            saw_token_usage = True
        last_response = result.raw_response
        last_error = result.error

        if result.error:
            break

        passed, _err, feedback = verify(result.raw_response, schema_entry.schema)
        if passed:
            break
        if attempt < max_retries:
            retries += 1
            user_prompt = f"{stressed_query}\n\n{feedback}"

    return _record_from_result(
        model_config=model_config,
        schema_entry=schema_entry,
        instance=instance,
        decoding_method=decoding_method,
        stress_level=stress_level,
        raw_response=last_response,
        total_latency_ms=total_latency,
        total_in_tokens=total_in if saw_token_usage else None,
        total_out_tokens=total_out if saw_token_usage else None,
        error=last_error,
        verifier_retries=retries,
    )


def append_record(record: EvalRecord, jsonl_path: Path) -> None:
    """Append one record to a JSONL log (creates the file/dir if needed)."""
    jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    with jsonl_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(record)) + "\n")


def _completed_keys(jsonl_path: Path) -> set[tuple[str, str, str, str]]:
    """Read the JSONL log and return the set of already-completed cells.

    A cell counts as "done" only if the model actually produced a
    response. Records with a transport-level error and an empty
    `raw_response` (e.g. HTTP 429 from Groq's TPM/TPD limits) are
    treated as not-yet-attempted so a resumed run actually retries
    them instead of inheriting the failure.

    Legacy records (pre-stress_level field) default to `stress_level="none"`.
    """
    if not jsonl_path.exists():
        return set()
    done: set[tuple[str, str, str, str]] = set()
    for line in jsonl_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        if rec.get("error") and not rec.get("raw_response"):
            continue
        done.add(
            (
                rec["instance_id"],
                rec["model_id"],
                rec["decoding_method"],
                rec.get("stress_level", "none"),
            )
        )
    return done


def jsonl_to_parquet(jsonl_path: Path, parquet_path: Path) -> None:
    """Convert a JSONL log to a parquet file. Idempotent — overwrites parquet."""
    import pandas as pd

    records: list[dict[str, Any]] = []
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rec = json.loads(line)
                rec.setdefault("stress_level", "none")
                records.append(rec)
    df = pd.DataFrame(records)
    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(parquet_path, index=False)


def run_pilot(
    models_config_path: Path,
    output_dir: Path,
    limit: int | None = None,
    decoding_methods: list[str] | None = None,
    stress_levels: list[str] | None = None,
    include_baseline: bool = False,
    max_retries: int = DEFAULT_MAX_RETRIES,
    progress_cb: Any | None = None,
) -> dict[str, Any]:
    """Run the pilot eval and return aggregate metrics per cell."""
    _load_dotenv(Path.cwd())
    methods = decoding_methods or [
        "prompt_only",
        "constrained_json_schema",
        "constrained_plus_verifier",
    ]
    levels = stress_levels or ["none", "mid", "high"]

    config = yaml.safe_load(models_config_path.read_text(encoding="utf-8"))
    models = config["models"]
    if not include_baseline:
        models = [m for m in models if m["role"] != "llm_baseline"]

    keys = {
        "groq": os.environ.get("GROQ_API_KEY"),
        "anthropic": os.environ.get("ANTHROPIC_API_KEY"),
        "openrouter": os.environ.get("OPENROUTER_API_KEY"),
    }

    entries = load_corpus()
    if not entries:
        raise RuntimeError("Corpus is empty — run `schemastress list-schemas` to verify.")

    jsonl_path = output_dir / "records.jsonl"
    parquet_path = output_dir / "records.parquet"
    done = _completed_keys(jsonl_path)

    work: list[tuple[dict, SchemaEntry, Instance, str, str]] = []
    for m in models:
        for method in methods:
            for stress in levels:
                cell_count = 0
                for entry in entries:
                    for inst in entry.instances:
                        if limit is not None and cell_count >= limit:
                            break
                        cell_count += 1
                        if (inst.id, m["id"], method, stress) in done:
                            continue
                        work.append((m, entry, inst, method, stress))
                    if limit is not None and cell_count >= limit:
                        break

    total = len(work) + len(done)
    done_count = len(done)
    for m, entry, inst, method, stress in work:
        key = keys.get(m["runner"])
        if not key:
            record = EvalRecord(
                timestamp=_dt.datetime.now(_dt.UTC).isoformat(),
                model_id=m["id"],
                runner=m["runner"],
                decoding_method=method,
                stress_level=stress,
                domain=entry.domain,
                schema_id=entry.id,
                instance_id=inst.id,
                user_query=inst.user_query,
                raw_response="",
                valid_json=False,
                schema_exact=False,
                schema_exact_error="no_api_key",
                latency_ms=0.0,
                in_tokens=None,
                out_tokens=None,
                error=f"missing API key for runner {m['runner']}",
            )
        elif method == "constrained_plus_verifier":
            record = eval_instance_with_verifier(
                m, key, entry, inst, method, stress_level=stress, max_retries=max_retries
            )
        else:
            record = eval_instance(m, key, entry, inst, method, stress_level=stress)
        append_record(record, jsonl_path)
        done_count += 1
        if progress_cb is not None:
            progress_cb(done_count, total)

    if jsonl_path.exists():
        jsonl_to_parquet(jsonl_path, parquet_path)

    return {"cells": headline_metrics(load_records(jsonl_path))}
