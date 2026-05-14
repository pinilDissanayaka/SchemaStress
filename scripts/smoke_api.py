"""Smoke-test the SchemaStress API stack.

One-shot validation that:
  1. GROQ_API_KEY and ANTHROPIC_API_KEY are set.
  2. Each model in configs/models.yaml answers a trivial tool-call
     request with structured-output mode enabled.
  3. The returned JSON validates against the requested schema.
  4. Latency and token counts are recorded so Phase 2 budget assumptions
     can be sanity-checked before the corpus is built.

Note: Groq exposes JSON mode without server-side schema enforcement, so
the schema is embedded in the system prompt. The Phase 4 verifier is
what actually enforces field types / enums / required args.

The `smoke_openrouter` function is retained as latent code in case a
second SLM is reintroduced later; it is not invoked while configs only
list `groq` and `anthropic` runners.

Run:
    pip install -e .[models]
    # add to .env (repo root):
    #   GROQ_API_KEY=...
    #   ANTHROPIC_API_KEY=sk-ant-...
    python scripts/smoke_api.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

# Trivial "search" tool schema. Intentionally small: this script tests the
# wiring (auth, response_format, tool-use), not constraint difficulty.
SEARCH_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "minLength": 1},
        "max_results": {"type": "integer", "minimum": 1, "maximum": 50},
    },
    "required": ["query", "max_results"],
    "additionalProperties": False,
}

USER_PROMPT = (
    "Call the `search` tool to find recent papers on JSON Schema validation. "
    "Return exactly 5 results."
)

# Groq and OpenRouter expose JSON mode without server-side schema enforcement,
# so we hand the schema to the model in the prompt and rely on it (plus
# json-object mode) to produce a valid object. Phase 4 verifier is the real
# safety net.
JSON_MODE_SYSTEM_PROMPT = (
    "You MUST respond with a single JSON object matching this JSON Schema "
    "exactly. Output ONLY the JSON object, no prose, no markdown.\n\n"
    f"Schema:\n{json.dumps(SEARCH_SCHEMA, indent=2)}"
)

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "configs" / "models.yaml"
DOTENV_PATH = REPO_ROOT / ".env"


def _load_dotenv() -> None:
    """Minimal .env loader. No deps; sufficient for the smoke test.

    Reads KEY=VALUE lines from repo-root .env. Ignores comments and blanks.
    Strips surrounding quotes from values. Does NOT overwrite vars already
    set in the real environment, so PowerShell-set keys still win.
    """
    if not DOTENV_PATH.exists():
        return
    for raw_line in DOTENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def smoke_groq(model_id: str, api_key: str) -> dict[str, Any]:
    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")
    t0 = time.perf_counter()
    resp = client.chat.completions.create(
        model=model_id,
        messages=[
            {"role": "system", "content": JSON_MODE_SYSTEM_PROMPT},
            {"role": "user", "content": USER_PROMPT},
        ],
        response_format={"type": "json_object"},
        max_tokens=256,
        temperature=0.0,
    )
    latency_ms = (time.perf_counter() - t0) * 1000
    return {
        "raw": resp.choices[0].message.content or "",
        "latency_ms": latency_ms,
        "in_tokens": resp.usage.prompt_tokens if resp.usage else None,
        "out_tokens": resp.usage.completion_tokens if resp.usage else None,
    }


def smoke_openrouter(model_id: str, api_key: str) -> dict[str, Any]:
    from openai import OpenAI

    # OpenRouter routes to underlying providers; HTTP-Referer + X-Title get
    # us better rate-limit treatment and proper analytics attribution.
    client = OpenAI(
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
        default_headers={
            "HTTP-Referer": "https://github.com/pinild/schemastress",
            "X-Title": "SchemaStress",
        },
    )
    t0 = time.perf_counter()
    resp = client.chat.completions.create(
        model=model_id,
        messages=[
            {"role": "system", "content": JSON_MODE_SYSTEM_PROMPT},
            {"role": "user", "content": USER_PROMPT},
        ],
        response_format={"type": "json_object"},
        max_tokens=256,
        temperature=0.0,
    )
    latency_ms = (time.perf_counter() - t0) * 1000
    return {
        "raw": resp.choices[0].message.content or "",
        "latency_ms": latency_ms,
        "in_tokens": resp.usage.prompt_tokens if resp.usage else None,
        "out_tokens": resp.usage.completion_tokens if resp.usage else None,
    }


def smoke_anthropic(model_id: str, api_key: str) -> dict[str, Any]:
    from anthropic import Anthropic

    client = Anthropic(api_key=api_key)
    t0 = time.perf_counter()
    resp = client.messages.create(
        model=model_id,
        max_tokens=256,
        tools=[
            {
                "name": "search",
                "description": "Search for documents.",
                "input_schema": SEARCH_SCHEMA,
            }
        ],
        tool_choice={"type": "tool", "name": "search"},
        messages=[{"role": "user", "content": USER_PROMPT}],
    )
    latency_ms = (time.perf_counter() - t0) * 1000
    tool_uses = [b for b in resp.content if getattr(b, "type", None) == "tool_use"]
    if not tool_uses:
        raise RuntimeError("Anthropic returned no tool_use block")
    return {
        "raw": json.dumps(tool_uses[0].input),
        "latency_ms": latency_ms,
        "in_tokens": resp.usage.input_tokens,
        "out_tokens": resp.usage.output_tokens,
    }


def validate(raw: str) -> tuple[bool, str | None]:
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as e:
        return False, f"json parse: {e.msg}"
    errors = list(Draft202012Validator(SEARCH_SCHEMA).iter_errors(obj))
    if errors:
        return False, "; ".join(e.message for e in errors)
    return True, None


def main() -> int:
    _load_dotenv()
    if not CONFIG_PATH.exists():
        print(f"ERROR: {CONFIG_PATH} not found", file=sys.stderr)
        return 1
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))

    gq_key = os.environ.get("GROQ_API_KEY")
    or_key = os.environ.get("OPENROUTER_API_KEY")  # optional; only needed if a model uses runner: openrouter
    an_key = os.environ.get("ANTHROPIC_API_KEY")
    missing = [
        name
        for name, val in (
            ("GROQ_API_KEY", gq_key),
            ("ANTHROPIC_API_KEY", an_key),
        )
        if not val
    ]
    if missing:
        print(f"ERROR: missing env vars: {', '.join(missing)}", file=sys.stderr)
        return 1

    rows: list[dict[str, Any]] = []
    for m in config["models"]:
        runner = m["runner"]
        model_id = m["api_model"]
        print(f"-> {m['id']:<16} via {runner:<10} {model_id}")
        row: dict[str, Any] = {
            "model": m["id"],
            "valid": False,
            "latency_ms": None,
            "in_tokens": None,
            "out_tokens": None,
            "detail": "",
        }
        try:
            if runner == "groq":
                r = smoke_groq(model_id, gq_key)  # type: ignore[arg-type]
            elif runner == "openrouter":
                if not or_key:
                    raise RuntimeError("OPENROUTER_API_KEY not set but a model requests runner: openrouter")
                r = smoke_openrouter(model_id, or_key)
            elif runner == "anthropic":
                r = smoke_anthropic(model_id, an_key)  # type: ignore[arg-type]
            else:
                row["detail"] = f"unknown runner: {runner}"
                rows.append(row)
                continue
            valid, err = validate(r["raw"])
            row.update(
                valid=valid,
                latency_ms=round(r["latency_ms"]),
                in_tokens=r["in_tokens"],
                out_tokens=r["out_tokens"],
                detail=err if err else r["raw"][:60],
            )
        except Exception as e:
            row["detail"] = f"{type(e).__name__}: {e}"
        rows.append(row)

    print()
    header = f"{'model':<16} {'valid':<6} {'lat_ms':<8} {'in':<6} {'out':<6} detail"
    print(header)
    print("-" * max(len(header), 90))
    for r in rows:
        valid_s = "OK" if r["valid"] else "FAIL"
        lat = str(r["latency_ms"]) if r["latency_ms"] is not None else "-"
        in_t = str(r["in_tokens"]) if r["in_tokens"] is not None else "-"
        out_t = str(r["out_tokens"]) if r["out_tokens"] is not None else "-"
        print(f"{r['model']:<16} {valid_s:<6} {lat:<8} {in_t:<6} {out_t:<6} {r['detail']}")

    all_ok = all(r["valid"] for r in rows)
    print()
    print("RESULT:", "all models OK" if all_ok else "one or more models FAILED — see detail column")
    return 0 if all_ok else 2


if __name__ == "__main__":
    sys.exit(main())
