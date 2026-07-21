# Verifier-cell latency diagnosis — Groq TPM contamination, not verifier cost

> **2026-07-21 cycle-4 — complete per-cell latency (all cells full).**
> Llama-3.1-8B, deduped, per-attempt `latency_ms` (excludes 429-retry and
> pacing sleeps), in ms:
>
> | Method / stress                    | n   | Median | Mean   | P95    |
> | ---------------------------------- | --- | ------ | ------ | ------ |
> | prompt_only @ none                 | 400 | 273    | 316    | 684    |
> | prompt_only @ mid                  | 400 | 24,654 | 19,633 | 27,605 |
> | constrained_json_schema @ none     | 400 | 4,336  | 4,097  | 8,476  |
> | constrained_json_schema @ mid      | 400 | 495    | 9,087  | 52,477 |
> | constrained_plus_verifier @ none   | 392 | 422    | 5,000  | 37,594 |
> | constrained_plus_verifier @ mid    | 400 | 694    | 15,721 | 52,527 |
>
> **Read only the same-session comparison as intrinsic cost.** The one
> valid intrinsic-overhead comparison is the two `@ none` non-verifier cells
> collected together on 2026-05-13 (prompt-only 273 ms → constrained
> 4,336 ms median). Every `mid` cell, and any cross-day pair, is contaminated
> by the token-aware pacer and provider throttling: the `mid` means (≈9–16 s)
> and P95s (≈52 s) are pacing/throttle wall-clock, **not** model compute or
> verifier cost. Verifier retries remain cheap at both stress levels (mean
> 0.056 at none, 0.128 at mid; max 2). Cross-cell `mid`-vs-`none` latency
> deltas are therefore not reported as findings. The n = 62 root-cause
> diagnosis below is retained as the analysis that motivated the harness fix.
>
> ---
>
> **SUPERSEDED 2026-07-15.** This analysis is on the pre-fix n = 62 cell,
> where the 60 s tail came from the SDK's `Retry-After` sleep being
> counted *inside* `latency_ms`. The cycle-3 harness fix now measures
> `latency_ms` per-attempt (excluding retry/pacing sleeps), and the cell
> was re-collected at n = 392: **median 422 ms, mean 5 000 ms**. This
> document is retained as the root-cause diagnosis that motivated the
> fix; use the n = 392 numbers in the write-up. The core conclusion —
> *the tail was throttling artefact, not verifier cost* — still stands
> and is now designed out.

**Snapshot date:** 2026-07-14
**Cell under study:** `llama-3.1-8b-instant / constrained_plus_verifier / stress=none`, n = 62.
**Puzzle:** median latency 1 202 ms but mean 19 842 ms and P95 59 408 ms, with **zero verifier retries** on all 62 records.

If the verifier retry loop never fires, where does the 60-second tail come from?

## Observation

Latency distribution is sharply bimodal:

| Bucket (ms) | Records |
|-------------|---------|
| 0 – 1 000   | 31 |
| 1 000 – 2 000 | 1 |
| 2 000 – 5 000 | 2 |
| 5 000 – 10 000 | 3 |
| 10 000 – 30 000 | 3 |
| 30 000 – 60 000 | **21** |
| 60 000 – 120 000 | 1 |

The 22 slow records concentrate at 30–60 s. Input tokens per call are ~300-500 and output tokens 30-70 — nowhere near enough for the model itself to take 60 s. Slow records also cluster **continuously in wall-clock time** (2026-05-14 T04:01, T04:02, T04:03, T04:04...), never interleaved with fast ones — inconsistent with per-request compute variance, consistent with a throttling window.

## Mechanism

The `openai` Python SDK (v1.x, the client used to reach Groq's OpenAI-compatible endpoint) has a **built-in retry loop** independent of any caller-side retry code:

```
openai/_constants.py:10        DEFAULT_MAX_RETRIES = 2
openai/_base_client.py:780-782 retry_after = self._parse_retry_after_header(response_headers)
                                if retry_after is not None and 0 < retry_after <= 60:
                                    return retry_after
```

When Groq's per-minute TPM budget is exhausted, the API returns HTTP 429 with a `Retry-After` header (~30-60 s until the current minute-window rolls over). The SDK sleeps for that duration inside `client.chat.completions.create(...)` and re-issues the same request. The harness's `time.perf_counter()` around that call includes the sleep, so the recorded `latency_ms` reads as one 30-60 s call rather than "1 s of API + N × 30 s of client-side sleep."

`verifier_retries` counts only the harness's *outer* retry-with-feedback loop
(`schemastress.harness.eval_instance_with_verifier`), which fires only on
`(passed, feedback) = verify(...)` where `passed is False`. First-attempt
successes have `retries = 0` regardless of how many transparent SDK-internal
retries were needed to get the first response back.

## Consequence for the thesis

**Report median, not mean, for verifier-cell latency.** The mean is contaminated by Groq's free-tier TPM enforcement, not by the verifier itself. Median 1 202 ms is a defensible cost claim; mean 19 842 ms overstates the intervention overhead by ~16×.

Concretely, the RESULTS_CHAPTER_SCAFFOLD §4.6 latency table for `Llama JSON-mode + verifier` should read:

| Statistic | Value | Defensible? |
|-----------|-------|-------------|
| Median    | 1 202 ms | ✅ — reflects the verifier's actual add-on cost |
| P50 = Median | 1 202 ms | ✅ |
| P95       | 59 408 ms | ⚠ — dominated by SDK-internal TPM retries |
| Mean      | 19 842 ms | ❌ — 16× inflated by TPM throttling |
| max       | 60 361 ms | ❌ — hits the SDK's 60 s Retry-After ceiling |

**Reproducing this diagnosis:** `scratchpad/verifier_latency_probe.py` prints the distribution and identifies TPM-throttled records by their timestamp clustering.

## What would remove the contamination

- **Groq Dev Tier upgrade** (~$5 from the $50 envelope): TPM 30 k lifts the throttle above per-request needs. The verifier-cell would show its true happy-path latency.
- **Instrument the harness**: expose `openai.APIStatusError` retry counts (available via `client.with_options(max_retries=0)` + explicit `tenacity` in the harness) so the JSONL captures separate `sdk_retries` from `verifier_retries`. Reports would then be honest about where the wall-clock came from.
- **Report by-timestamp-window**: exclude records whose latency exceeds a threshold and whose timestamp is within 60 s of another slow record (a "TPM window" heuristic). Skirts the problem without changing the harness.

## Bottom line for the poster

The current Panel 5 says "Llama JSON-mode + verifier (no-retry happy path)
median 1 202 ms, P95 59 678 ms." Median stays. P95 should be footnoted:
"P95 is inflated by Groq free-tier TPM throttling internal to the API client;
see `paper/verifier_latency_snapshot.md`. On a paid tier this collapses to
the ~1 s median."

The verifier's actual overhead vs constrained-only (4 336 ms median) is
**negative** at the median — the verifier cell is *faster*, not slower,
because most of its records land during Groq TPM windows with headroom.
That is not a claim the poster should lean on (Simpson's-paradox risk from
which schemas ran when), but it does justify replacing the "verifier adds
5× latency" narrative with "verifier adds no median latency; tail is
provider-throttling not verifier cost."
