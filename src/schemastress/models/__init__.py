"""Model adapters — SLMs via Groq API, LLM baseline via Anthropic API.

Single entry point `call_model(...)` dispatches by `runner`. Returns a
uniform `CallResult` regardless of provider so the harness doesn't need
provider-specific branches.

Decoding methods recognized at this layer:
  * `prompt_only`              — no response_format / no tool-use.
  * `constrained_json_schema`  — Groq: JSON mode + schema in system prompt;
                                 Anthropic: tool-use with the schema.
  * `constrained_plus_verifier`— same as constrained_json_schema at the
                                 call level; the verifier wraps this in
                                 the harness loop (Phase 4).
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any

# Groq free tier for llama-3.1-8b-instant is capped on tokens-per-minute
# (TPM = 6000), which is the real bottleneck — not requests-per-minute.
# A 429 must self-heal (sleep + retry) rather than be recorded as a lost
# data point, or the TPM ceiling silently throws away ~half the run.
GROQ_MAX_429_RETRIES = 8
GROQ_429_BASE_SLEEP_S = 6.0
GROQ_TPM_LIMIT = 6000
GROQ_TPM_SAFETY = 1.5  # pace to ~1/1.5 of the raw TPM budget for headroom
_RETRY_HINT_RE = re.compile(r"try again in ([\d.]+)(ms|s)")


def _retry_after_seconds(message: str, attempt: int) -> float:
    """Seconds to wait before retrying a 429.

    Prefer Groq's own "try again in X" hint (it only accounts for the
    immediate overage, so pad it); otherwise back off exponentially.
    """
    m = _RETRY_HINT_RE.search(message or "")
    if m:
        val = float(m.group(1))
        secs = val / 1000.0 if m.group(2) == "ms" else val
        return max(secs, 1.0) + GROQ_429_BASE_SLEEP_S
    return GROQ_429_BASE_SLEEP_S * (attempt + 1)

JSON_MODE_INSTRUCTIONS = (
    "You MUST respond with a single JSON object matching this JSON Schema "
    "exactly. Output ONLY the JSON object, no prose, no markdown.\n\n"
    "Schema:\n"
)

PROMPT_ONLY_INSTRUCTIONS = (
    "Respond with a single JSON object representing the tool call's "
    "arguments. Output ONLY JSON, no prose."
)


@dataclass
class CallResult:
    raw_response: str
    latency_ms: float
    in_tokens: int | None
    out_tokens: int | None
    error: str | None = None


def call_model(
    runner: str,
    model_id: str,
    user_prompt: str,
    schema: dict[str, Any],
    decoding_method: str,
    api_key: str,
    max_tokens: int = 512,
) -> CallResult:
    """Dispatch to the right provider runner."""
    if runner == "groq":
        return _call_groq(model_id, user_prompt, schema, decoding_method, api_key, max_tokens)
    if runner == "anthropic":
        return _call_anthropic(model_id, user_prompt, schema, decoding_method, api_key, max_tokens)
    raise ValueError(f"unknown runner: {runner}")


def _call_groq(
    model_id: str,
    user_prompt: str,
    schema: dict[str, Any],
    decoding_method: str,
    api_key: str,
    max_tokens: int,
) -> CallResult:
    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")

    messages: list[dict[str, str]] = []
    request_kwargs: dict[str, Any] = {
        "model": model_id,
        "max_tokens": max_tokens,
        "temperature": 0.0,
    }

    if decoding_method == "prompt_only":
        messages.append({"role": "system", "content": PROMPT_ONLY_INSTRUCTIONS})
    elif decoding_method in ("constrained_json_schema", "constrained_plus_verifier"):
        messages.append(
            {"role": "system", "content": JSON_MODE_INSTRUCTIONS + json.dumps(schema, indent=2)}
        )
        request_kwargs["response_format"] = {"type": "json_object"}
    else:
        return CallResult(
            raw_response="",
            latency_ms=0.0,
            in_tokens=None,
            out_tokens=None,
            error=f"unknown decoding_method: {decoding_method}",
        )

    messages.append({"role": "user", "content": user_prompt})
    request_kwargs["messages"] = messages

    t0 = time.perf_counter()
    result: CallResult | None = None
    for attempt in range(GROQ_MAX_429_RETRIES + 1):
        call_t0 = time.perf_counter()
        try:
            resp = client.chat.completions.create(**request_kwargs)
            result = CallResult(
                raw_response=resp.choices[0].message.content or "",
                latency_ms=(time.perf_counter() - call_t0) * 1000,
                in_tokens=resp.usage.prompt_tokens if resp.usage else None,
                out_tokens=resp.usage.completion_tokens if resp.usage else None,
            )
            break
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
            is_429 = getattr(e, "status_code", None) == 429 or "429" in msg
            if is_429 and attempt < GROQ_MAX_429_RETRIES:
                time.sleep(_retry_after_seconds(msg, attempt))
                continue
            result = CallResult(
                raw_response="",
                latency_ms=(time.perf_counter() - call_t0) * 1000,
                in_tokens=None,
                out_tokens=None,
                error=msg,
            )
            break
    # Token-per-minute pacing (TPM=6000 is the binding free-tier cap).
    # Sleep so this call's token spend is amortized over its fair slice of
    # the minute, scaled by a safety factor. A ~440-tok none-stress call
    # paces to ~7s; a ~2800-tok mid-stress call paces to ~37s. This makes
    # the same run safe across stress levels; the 429 loop mops up the rest.
    used = (result.in_tokens or 0) + (result.out_tokens or 0)
    tpm_pace_s = (used / GROQ_TPM_LIMIT) * 60.0 * GROQ_TPM_SAFETY if used else 0.0
    pace_s = max(7.0, tpm_pace_s)
    elapsed_s = time.perf_counter() - t0
    if elapsed_s < pace_s:
        time.sleep(pace_s - elapsed_s)
    return result  # type: ignore[return-value]


def _call_anthropic(
    model_id: str,
    user_prompt: str,
    schema: dict[str, Any],
    decoding_method: str,
    api_key: str,
    max_tokens: int,
) -> CallResult:
    from anthropic import Anthropic

    client = Anthropic(api_key=api_key)
    request_kwargs: dict[str, Any] = {
        "model": model_id,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": user_prompt}],
    }

    if decoding_method == "prompt_only":
        # Mirror the Groq prompt_only path: a "respond with JSON" system
        # message. Without it, Anthropic models default to helpful prose
        # and the cross-provider baseline becomes an unfair comparison
        # of "model with a JSON instruction" vs "model with nothing".
        request_kwargs["system"] = PROMPT_ONLY_INSTRUCTIONS
    elif decoding_method in ("constrained_json_schema", "constrained_plus_verifier"):
        tool_name = schema.get("$id") or schema.get("title") or "tool_call"
        request_kwargs["tools"] = [
            {
                "name": tool_name,
                "description": f"Call the {tool_name} tool.",
                "input_schema": schema,
            }
        ]
        request_kwargs["tool_choice"] = {"type": "tool", "name": tool_name}
    else:
        return CallResult(
            raw_response="",
            latency_ms=0.0,
            in_tokens=None,
            out_tokens=None,
            error=f"unknown decoding_method: {decoding_method}",
        )

    t0 = time.perf_counter()
    try:
        resp = client.messages.create(**request_kwargs)
        latency_ms = (time.perf_counter() - t0) * 1000

        if decoding_method == "prompt_only":
            raw = "".join(
                b.text for b in resp.content if getattr(b, "type", None) == "text"
            )
        else:
            tool_uses = [b for b in resp.content if getattr(b, "type", None) == "tool_use"]
            if not tool_uses:
                return CallResult(
                    raw_response="",
                    latency_ms=latency_ms,
                    in_tokens=resp.usage.input_tokens,
                    out_tokens=resp.usage.output_tokens,
                    error="no tool_use block in response",
                )
            raw = json.dumps(tool_uses[0].input)

        return CallResult(
            raw_response=raw,
            latency_ms=latency_ms,
            in_tokens=resp.usage.input_tokens,
            out_tokens=resp.usage.output_tokens,
        )
    except Exception as e:
        return CallResult(
            raw_response="",
            latency_ms=(time.perf_counter() - t0) * 1000,
            in_tokens=None,
            out_tokens=None,
            error=f"{type(e).__name__}: {e}",
        )
