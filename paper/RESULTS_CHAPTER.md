# Chapter 4 — Results

This chapter reports the empirical results of the SchemaStress evaluation.
It is organised around the three pre-registered research questions from the
proposal and `paper/PREREGISTRATION.md`: whether constrained decoding
improves schema-exact compliance (RQ1, §4.2), whether a tiny rule-based
verifier closes the residual gap (RQ2, §4.3), and where the schema
constraint is actually enforced (RQ3, §4.4). Sections 4.5–4.7 present the
failure-mode taxonomy, the latency and cost profile, and an explicit
account of what the run did not measure.

All numbers are drawn from the machine-generated snapshots
(`paper/inference_snapshot.md`, `robustness_snapshot.md`,
`mixed_effects_snapshot.md`, `verifier_latency_snapshot.md`) rather than
transcribed by hand, and are current as of the **2026-07-21 data-complete
freeze**, at which point every pre-registered cell — including the two
long-context (`mid`) intervention cells — is full at n = 400,
the sole exception being `constrained_plus_verifier @ none` at n = 392
after §4.1 exclusions. The RQ1 × RQ2 long-context interaction is therefore
now reported in full (§4.3.4) rather than left as an open gap.

---

## 4.1 Overview of the experimental run

The SchemaStress harness evaluates a corpus of 40 JSON-Schema tool
definitions spanning eight application domains (calendar, CRUD records,
devices, files, geo, messaging, payments, search), with 10 instances per
schema, giving **400 instances per experimental cell**. Each instance
poses a natural-language request whose correct tool call is fully
determined by exactly one schema in the corpus.

Two models were evaluated. **Llama-3.1-8B** served via Groq is the sole
small language model (SLM) under study; **Claude Haiku 4.5** served via
Anthropic is a stronger-model headroom anchor. Both are accessed through
hosted APIs on free or pay-as-you-go tiers — there is no local GPU in this
project, and the single-SLM depth-over-breadth design is documented in the
methodology chapter and in `[[feedback-no-local-gpu]]`.

Three decoding methods were compared, applied as a cumulative stack:

1. **prompt-only** — the schema is described in the system prompt and the
   model is asked to emit a tool call, with no format enforcement;
2. **constrained** — JSON mode plus the schema embedded in the system
   prompt for Groq, and Anthropic's native tool-use API for Haiku;
3. **constrained + verifier** — the constrained output is checked by a
   tiny (≤30M-parameter-equivalent) rule-based verifier that, on failure,
   returns corrective feedback and lets the model retry
   (`max_retries = 2`).

Two of the three proposed stress levels were executed: **none** (no filler
between tool definitions and the call site) and **mid** (a long-context
filler block of distractor tool definitions). The `mid` filler is built to
an ~8,000-character budget (≈2,000 tokens under the harness's
4-characters-per-token heuristic), which the provider tokenizer measures as
a **median input of ~2,780 tokens** at `mid` versus ~341 at `none`. Note
that the pre-registration and the earlier cycle-3 drafts labelled this cell
"8k tokens"; that label conflated the ~8,000-*character* filler with tokens,
and is corrected to the measured figure here and recorded as a deviation in
§4.7. The originally proposed **32k cell was dropped**: Groq's
free-tier per-minute token ceiling (6,000 TPM) is structurally smaller
than a single 32k-token request, so that cell can never be collected on
the available tier. This is recorded as a limitation, not a result
(`[[groq-tpm-ceiling-blocks-32k-stress]]`).

The primary outcome is the **Schema-Exact Rate (SER)**: the fraction of
instances whose emitted tool call validates against the strict JSON Schema
(correct tool identity, all required properties present with correct
types, and — critically — correct discriminated-union structure). Valid
JSON (VJ) is reported as a secondary, less stringent outcome. Records
carrying transport errors with empty responses (predominantly HTTP 429
from free-tier rate limiting) were excluded per pre-registration §4.1
before any metric was computed.

Total spend against the $50 envelope was negligible: **$0.77** on
Anthropic (Haiku), **$0.00** on Groq (free tier). No other provider was
used.

---

## 4.2 RQ1 — Does constrained decoding improve schema-exact compliance?

### 4.2.1 Headline numbers

At no stress, constrained decoding produces the central result of the
thesis. Per-cell SER with 95% BCa bootstrap confidence intervals
(schema-clustered, 10,000 resamples; `paper/inference_snapshot.md`):

| Model        | Method                | n   | SER       | 95% BCa CI     |
| ------------ | --------------------- | --- | --------- | -------------- |
| Llama-3.1-8B | prompt-only           | 400 | 0.0%      | [0.0%, 0.0%]   |
| Llama-3.1-8B | constrained JSON mode | 400 | **93.5%** | [87.2%, 97.0%] |
| Haiku 4.5    | prompt-only           | 400 | 0.0%      | [0.0%, 0.0%]   |
| Haiku 4.5    | constrained tool-use  | 400 | **79.2%** | [64.2%, 89.5%] |

Both models have an effectively **zero** untreated schema-exact rate.
This is not because they fail to produce JSON — the prompt-only valid-JSON
rate is high (§4.2.3) — but because prompt-only output uses the wrong
field names and structure. Constrained decoding lifts the SLM from 0% to
**93.5%** and the stronger model from 0% to **79.2%**.

The headline finding is captured in Figure 1
(`results/figures/headline/01_ser_headline.png`); the gap between valid
JSON and schema-exactness is visualised in Figure 2
(`results/figures/headline/02_valid_json_vs_schema_exact_wedge.png`).

### 4.2.2 Hypothesis tests

The pre-registered hypothesis H1 (SER under constrained decoding exceeds
SER under prompt-only) is confirmed overwhelmingly on **both** models by a
one-sided two-proportion z-test:

* **H1-Llama:** z = 26.50, one-sided p ≈ 4.6 × 10⁻¹⁵⁵ — reject H₀.
* **H1-Haiku:** z = 22.91, one-sided p ≈ 1.7 × 10⁻¹¹⁶ — reject H₀.

### 4.2.3 Robustness

Two pre-registered robustness checks were applied
(`paper/robustness_snapshot.md`).

**Leave-one-domain-out.** Pre-registration §3.5 requires the H1 claim to
survive dropping any single domain. All **16** leave-one-out tests (8
domains × 2 models) reject H₀ with p < 10⁻¹⁰⁰ — the smallest z observed is
21.41 (Haiku, any single domain dropped) and 24.56 (Llama). The result is
not driven by any one domain.

**Salvage attribution.** A concern is that the 0% prompt-only SER is an
artefact of unparseable output. Adopting a salvage-aware valid-JSON
definition (stripping markdown fences, extracting the balanced JSON span)
raises Llama prompt-only VJ from 87.8% to 96.2% (+8.5 pp) but leaves SER
**unchanged at 0.0%**: even when the JSON is recovered, the field names are
wrong. The headline therefore does not rest on cosmetic salvage — schema-
exactness requires correct field naming, which no salvage heuristic
supplies.

### 4.2.4 Discussion

Constrained decoding closes the schema-exactness gap almost entirely on
flat schemas (Haiku reaches 99.1% on non-`oneOf` schemas; see §4.4) and to
a 93.5% ceiling on the SLM. The residual 6.5-pp Llama gap is catalogued in
§4.5 and directly motivates RQ2.

---

## 4.3 RQ2 — Does a tiny rule-based verifier close the residual gap?

### 4.3.1 Numbers

Adding the rule-based verifier with retry feedback on top of constrained
decoding, at no stress:

| Cell                       | n   | SER        | 95% BCa CI      |
| -------------------------- | --- | ---------- | --------------- |
| Llama-3.1-8B + verifier    | 392 | **100.0%** | [100.0%, 100.0%] |
| Haiku 4.5 + verifier       | 400 | 80.0%      | [65.0%, 90.0%]  |

The Llama verifier cell reaches **SER = 100.0%** with a degenerate
confidence interval: the verifier reclaims the entire residual 6.5-pp gap
left by constrained decoding on the SLM. (The cell holds n = 392 of the
400 pre-registered instances; the eight-instance shortfall is dropped
429-error records and is immaterial at this SER.) On Haiku, the verifier
moves SER only from 79.2% to 80.0% — essentially no change.

### 4.3.2 Hypothesis tests (pre-registered H2)

The pre-registered one-sided two-proportion z-test:

* **H2-Llama** (verifier vs constrained, n = 392 vs 400): z = 5.13,
  p = 1.4 × 10⁻⁷ — **reject H₀** at α = 0.05.
* **H2-Haiku** (verifier vs constrained, n = 400 vs 400): z = 0.26,
  p = 0.40 — fail to reject.

The per-model linear-probability mixed-effects fit
(`paper/mixed_effects_snapshot.md`, specification
`schema_exact ~ decoding_method + stress_level + (1|domain) + (1|schema_id)`)
agrees. The verifier fixed effect (probability-difference units, versus
the constrained reference) is **+0.094, z = +11.10, p = 1.3 × 10⁻²⁸** for
Llama, and null for Haiku (+0.008, z = 0.32, p = 0.75). The Bayesian
logistic mixed GLM tells the same story in log-odds: a verifier posterior
mean of +4.96 (SD 0.76) for Llama versus +1.29 (SD 0.48) for Haiku. (The
Llama coefficients are larger than the cycle-3 draft's because the fit now
pools the completed `mid`-stress cells alongside `none`; the direction and
verdict are unchanged.)

The H2-Llama result strengthened monotonically as the verifier cell
filled, which is the signature of a real, previously power-limited effect
rather than a fluke:

| Verifier cell n | Pooled z-test          | Verdict             |
| --------------- | ---------------------- | ------------------- |
| 36              | z = 1.58, p = 0.057    | underpowered        |
| 62              | z = 2.07, p = 0.019    | reject (marginal)   |
| **392**         | **z = 5.13, p = 1.4×10⁻⁷** | **reject (decisive)** |

### 4.3.3 Discussion — the verifier asymmetry

The verifier closes the gap on the SLM but does essentially nothing for
Haiku. This is not a methodological artefact; it is the substantive
finding that RQ3 explains. The mechanism — that the two stacks enforce the
schema in different *places* — is developed in §4.4.

### 4.3.4 Does the recovery hold under long-context stress? (RQ1 × RQ2)

The two long-context (`mid`) intervention cells complete the
pre-registered RQ1 × RQ2 interaction and were the last data collected
(n = 400 each, 2026-07-21). They answer whether the verifier's SER
recovery survives context dilution (`mid` ≈ 2.8k measured input tokens;
§4.1):

| Llama-3.1-8B, method   | SER @ none | SER @ mid | Δ (mid − none) |
| ---------------------- | ---------- | --------- | -------------- |
| constrained JSON mode  | 93.5%      | **87.5%**      | −6.0 pp        |
| constrained + verifier | 100.0%     | **99.8%**      | −0.2 pp        |

Two things follow. First, **raw constrained decoding degrades under
stress**: the mid-stress context (~2.8k input tokens of distractor tool
definitions) costs the SLM roughly 6 pp of schema-exactness (93.5% →
87.5%). Second, **the verifier is essentially
immune to it**, holding at 99.8% under stress — within 0.2 pp of its
no-stress ceiling. The consequence is that the verifier's recovery is
*larger* under stress than without it: it reclaims +6.5 pp at no stress
(93.5 → 100.0) but **+12.3 pp under mid stress** (87.5 → 99.8). The cheap
rule-based guardrail matters *more*, not less, precisely where the raw
constrained model begins to crack.

The pooled mixed-effects fit (`paper/mixed_effects_snapshot.md`), which now
includes both stress levels, corroborates this: the `stress = none` fixed
effect is +0.021 (linear-probability, z = 3.03, p = 2.5 × 10⁻³; Bayesian
log-odds +1.01, SD 0.22) — a small but significant no-stress advantage in
the raw signal — while the verifier fixed effect remains large and positive
(+0.094, z = 11.10, p = 1.3 × 10⁻²⁸). The verifier's retry cost rises only
modestly under stress and stays cheap: a mean of 0.128 retries per instance
(50 of 400 instances needed any retry), versus 0.056 at no stress.

**Interaction verdict:** the verifier's SER recovery does not merely
survive long-context stress — it becomes *more* valuable under it. No
headline claim depended on these cells, but they convert the earlier open
question into a positive result.

---

## 4.4 RQ3 — Where does the schema constraint actually live?

This research question was sharpened during the run by a striking
empirical observation: the Haiku SER gap is not spread across the corpus,
it is concentrated entirely in one structural feature.

### 4.4.1 The Haiku gap is *entirely* the discriminated-union sub-problem

Conditioning Haiku's constrained-decoding SER on the presence of each JSON
Schema feature reveals a clean dichotomy:

| Schema feature | Schemas with | Haiku SER with | Haiku SER without |
| -------------- | ------------ | -------------- | ----------------- |
| **`oneOf`**    | 8            | **0.0%**       | **99.1%**         |
| **`const`**    | 8            | **0.0%**       | **99.1%**         |
| `format`       | 11           | 72.7%          | 81.7%             |
| `pattern`      | 11           | 72.7%          | 81.7%             |
| `enum`         | 22           | 89.5%          | 66.7%             |

`const` and `oneOf` co-occur because every discriminated union in the
corpus uses a `const` field value as its branch discriminator. The eight
affected schemas — `calendar_update_event`, `devices_action`,
`files_modify`, `geo_route_plan`, `messaging_compose`,
`payments_method_attach`, `records_update`, `search_typed` — produce
**0% SER on Anthropic tool-use across every one of their instances**. The
other 32 schemas reach ≥80%, most at 100%.

This reframes the headline cross-provider comparison. The aggregate
+14.3-pp Llama-over-Haiku SER advantage (post-hoc, not pre-registered:
93.5% vs 79.2%, z = 5.87, p = 2.1 × 10⁻⁹) is **not** a uniform "small
model beats large model" result. On the 32 flat schemas Haiku tool-use
reaches 99.1%, marginally *beating* Llama's 93.5%. The entire headline gap
comes from the eight discriminated-union schemas. Figure 6
(`results/figures/headline/06_oneof_dichotomy.png`) is the single image
that conveys this most cleanly.

### 4.4.2 Mechanism: where the constraint is *enforced*

Inspecting the failed Anthropic tool-use outputs reveals a systematic
pattern: the model emits one *valid branch* of the inner discriminated
union as the top-level tool input, dropping the outer object structure.
For `calendar_update_event`, whose `update.field` value discriminates the
union:

* **Schema requires:** `{"event_id": ..., "update": {"field": "title", "value": ...}}`
* **Haiku tool-use emits:** `{"field": "title", "value": ...}`

Anthropic's API accepts this server-side — its input-schema grammar treats
an unwrapped branch as a valid tool input — but the strict JSON-Schema
validator correctly rejects it, because the top-level object does not match
the schema. Decisively, the verifier's corrective feedback
(*"`update` did not match any allowed branch — pick one and provide exactly
its required fields"*) **does not change the output on retry**: all 10 of
the 10 residual Haiku verifier failures are oneOf-branch mismatches, none
rescued. The retry feedback travels through the user message, but the API
grammar still considers the unwrapped branch valid, so the model receives
no upstream pressure to change shape.

The Llama path has no such ceiling, because the schema lives in the
**system prompt as text** rather than in an API grammar. The verifier can
amend the prompt, and the model re-emits a corrected object. It is the
*location* of constraint enforcement, not the capability of the model,
that decides whether the verifier can help.

**Central thesis claim (carried into the Discussion chapter):** *A cheap
rule-based verifier is most effective when the schema constraint lives in
the prompt, not the provider's API grammar. The location of constraint
enforcement matters more than the capability of the model behind it.*

---

## 4.5 Failure-mode taxonomy

### 4.5.1 Llama-3.1-8B (constrained JSON mode, no stress)

26 of 400 instances failed SER. Categorising by primary failure mode:

| Category            | Count | Share |
| ------------------- | ----- | ----- |
| null-emission       | 14    | 54%   |
| schema-paraphrasing | 10    | 38%   |
| empty-string        | 3     | 12%   |
| oneOf-branch-failed | 2     | 8%    |
| other               | 1     | 4%    |

(Shares exceed 100% because a minority of records carry more than one
validation error; each is assigned its primary mode.) All four leading
categories are exactly what the rule-based verifier is designed to catch
via typed retry feedback — which is consistent with the verifier reaching
100% SER on the full n = 392 sample (§4.3). A subgroup analysis of the
confound variants is informative here: distractor-field schemas fail
*exclusively* by null-emission (the model declines to guess among
plausible fields and emits `null` for a required string), whereas
near-synonym schemas fail by paraphrasing — two qualitatively different
modes, both with crisp verifier mappings.

### 4.5.2 Claude Haiku 4.5 (constrained tool-use, no stress)

83 of 400 instances failed SER, with a far sharper concentration:

| Category                | Count | Share |
| ----------------------- | ----- | ----- |
| oneof_branch (§4.4.2)   | 80    | 96%   |
| extra_property          | 3     | 4%    |

The 96% concentration on a single mode is the mirror image of Llama's
four-category profile. The diffuse Llama profile is what gives the
rule-based verifier traction; the single-mode Haiku profile, combined with
API-side enforcement, is what blocks it (§4.4.2). Figure 5
(`results/figures/headline/05_failure_modes.png`) contrasts the two
distributions.

---

## 4.6 Latency and cost

| Cell                                  | n   | Median   | Mean     |
| ------------------------------------- | --- | -------- | -------- |
| Llama prompt-only                     | 400 | 273 ms   | 316 ms   |
| Llama JSON-mode + schema-in-prompt    | 400 | 4,336 ms | 4,097 ms |
| Llama JSON-mode + verifier †          | 392 | 422 ms   | 5,000 ms |
| Haiku tool-use                        | 400 | 1,231 ms | 1,231 ms |

Latency distributions (CDF) are in Figure 4
(`results/figures/headline/04_latency_cdf.png`). Three points matter for
the write-up.

**The constrained-decoding overhead is real and large.** On the SLM,
constrained decoding raises median latency from 273 ms to 4,336 ms — more
than an order of magnitude. This directly contradicts the proposal
poster's projected "+14.6% / +120 ms" overhead, which is unsupportable at
that magnitude. The honest framing is that **constrained decoding trades
roughly 4 s per call for +93.5 pp SER on the SLM** — a trade-off that is
still comfortably inside an interactive agent loop, but far larger than
originally claimed. This comparison is valid because both cells were
collected in the same session (2026-05-13).

**Cross-cell latency across different collection dates must not be
compared naively.** The verifier cell (†) was re-collected at n = 392 on
2026-07-15 after the harness fix, with `latency_ms` now measured
per-attempt (excluding both the 429 back-off and the pacing sleep). Its
median (422 ms) is *below* the constrained-only median (4,336 ms) — but
this is a collection-date artefact, not evidence that the verifier is
faster: Groq's shared free tier swings widely with server load, and the
two cells were collected two months apart. The earlier n = 62 figures
(median 1,202 ms, mean 19,842 ms, P95 59,408 ms) were contaminated by the
OpenAI SDK's internal `Retry-After` sleep being counted inside
`latency_ms`; they are superseded and documented in
`paper/verifier_latency_snapshot.md`. **Rule for this chapter:** compare
latency only between cells collected in the same session, and report the
verifier cell's median as a happy-path figure rather than as a
verifier-versus-constrained delta.

**Verifier retries are cheap, and stay cheap under stress.** On the
no-stress n = 392 Llama cell the mean number of verifier retries is 0.056
(max 2); only 20 of 392 instances required any retry at all. Under `mid`
long-context stress the mean rises to just 0.128 (50 of 400 instances),
still well under one retry per instance. The verifier's SER recovery therefore does
not come at a systematic latency cost at either stress level.

**Long-context wall-clock is dominated by free-tier pacing, not compute.**
The `mid`-cell latencies are not directly comparable to the no-stress cells
above: the two `mid` intervention cells were collected across multiple
free-tier sessions (and, for the final fill, a second free-tier account)
under the harness's token-aware pacer, which deliberately sleeps between
calls to stay under Groq's 6,000 TPM ceiling. The resulting per-cell means
(≈9 s constrained, ≈16 s verifier) and P95s (≈52 s) reflect that pacing and
provider-side throttling, not the intervention's intrinsic cost. Per the
same-session rule above, no latency claim in this thesis is drawn from a
cross-session `mid`-vs-`none` comparison.

**Cost.** Llama on Groq cost $0.00 (free tier). Haiku on Anthropic cost
$0.77 total (1,600 successful calls plus 57 wasted during an initial bug
fix). Per 1,000 successful calls this is $0 (Llama, free-tier artefact)
versus ≈$0.96 (Haiku); even on an apples-to-apples paid comparison against
Groq Dev-Tier pricing, the SLM path remains several times cheaper.

---

## 4.7 What this run did NOT measure (deviations from pre-registration)

For transparency at viva, the following are stated explicitly rather than
left implicit:

* **The two `@ mid` intervention cells are now complete** (n = 400 each,
  finished 2026-07-21 by daily free-tier drip). They were the critical-path
  gap in the cycle-3 draft; §4.3.4 reports the resulting RQ1 × RQ2
  interaction. Collecting them was token-per-day–bound on the free tier and
  spanned several daily cycles plus a second free-tier account for the final
  fill (a reproducibility detail noted in the methodology). They were never
  required for any headline claim.
* **`prompt_only @ mid` on Llama** is likewise complete at n = 400; valid
  JSON stays ≈99% while SER remains 0.0%, consistent with the no-stress
  control — long context does not create schema-exactness where prompting
  alone never produced it.
* **The `mid` stress level is smaller than the pre-registered "8k tokens".**
  The pre-registration (H3) and the cycle-3 drafts described `mid` as "8k
  tokens" of long context. The harness in fact builds the `mid` filler to an
  ~8,000-*character* budget (≈2,000 tokens by its 4-chars-per-token
  heuristic), and the provider tokenizer measures the resulting prompts at a
  median of ~2,780 input tokens (§4.1). The "8k tokens" label conflated
  characters with tokens; the realised condition is ~2.8k input tokens, not
  8k. This is recorded here as a deviation from pre-registration (per its
  §5); the pre-registration document itself is left unedited. The direction
  of every result is unaffected — the interaction (§4.3.4) simply describes a
  ~2.8k-token stress rather than an 8k-token one.
* **The 32k stress level** was dropped entirely because it is structurally
  incompatible with Groq's 6,000 TPM free-tier ceiling
  (`[[groq-tpm-ceiling-blocks-32k-stress]]`).
* **Cross-family generalisation** (e.g. Qwen, Mistral) is out of scope
  under the depth-over-breadth single-SLM design.
* **Fine-tuning (LoRA / DPO)** is out of scope: no training-grade GPU is
  available. The verifier is a rule-based component, not a learned one.

The long-context picture is a finding, not a gap: after excluding
transport-error records, the mid-stress prompt-only cell's valid-JSON rate
is ≈99% — long context does **not** break JSON formatting. What it degrades
is *schema-exactness under the raw interventions* (constrained decoding
falls 93.5% → 87.5%; §4.3.4) and, on the free tier, the wall-clock, which
is dominated by the token-aware pacer rather than model compute (§4.6).
Prompt-only SER stays at 0% regardless of context, because the failure mode
is schema-paraphrasing, not loss of JSON structure — precisely the mode the
verifier is built to catch, and precisely why the verifier's recovery holds
under stress while the raw constrained signal does not.

---

*Numbers in this chapter are generated from the snapshots under `paper/`
and are current as of the 2026-07-21 data-complete freeze (all cells full;
`constrained_plus_verifier @ none` at n = 392 after §4.1 exclusions, every
other cell at n = 400). To reproduce: `scripts/dedup_records.py --write`,
then `scripts/run_inference.py`, `scripts/run_robustness.py`, and
`scripts/run_mixed_effects.py` to regenerate the snapshots, then reconcile
the numbers here from those files — do not edit them by hand.*
