# SchemaStress — Pre-Registered Analysis Plan

**Author:** Pinil Dissanayaka (Sabaragamuwa University of Sri Lanka, BSc Hons)
**Supervisor:** Dr. UAP Ishanka
**Pre-registration date:** 2026-05-14
**Status at pre-registration:** Phase 3 no-stress data collected (n = 400 per cell). Phase 3 mid-stress and Phase 4 (verifier) data are pending and have **not** influenced the plan below.

This document fixes the analysis plan **before** the bulk of Phase 4
data is observed. The proposal (Phase 7 of `PLAN.md`) explicitly
committed to pre-registration as a credibility safeguard against
post-hoc analysis choices. The current research compute is one SLM
(Llama-3.1-8B on Groq) plus an Anthropic Haiku headroom cell; design
constraints are documented in `[[feedback-no-local-gpu]]` and
`[[groq-tpm-ceiling-blocks-32k-stress]]`.

---

## 1. Research questions and primary outcome

**Primary outcome:** Schema-Exact Rate (SER) — the fraction of model
responses that (a) parse as JSON, (b) name the correct tool, and
(c) satisfy the JSON Schema for that tool (required fields present,
types correct, enum/format constraints met, `additionalProperties`
discipline respected).

**Pre-registered primary hypotheses:**

| ID  | Hypothesis                                                                             | Pre-specified test                                  |
| --- | -------------------------------------------------------------------------------------- | --------------------------------------------------- |
| H1  | Constrained JSON mode + in-prompt schema raises SER over prompt-only at no stress.    | Two-proportion z-test, one-sided, α = 0.05         |
| H2  | Adding the rule-based verifier raises SER over constrained-only at no stress.          | Two-proportion z-test, one-sided, α = 0.05         |
| H3  | The SER gain from intervention persists under mid (8k) long-context stress.            | Two-proportion z-test on (constrained+verifier @ mid) vs (prompt-only @ mid), one-sided, α = 0.05 |

**Secondary outcomes (not gated; reported for context):**

- Valid-JSON rate (JSON parses; weaker than SER)
- Mean / P50 / P95 / P99 latency in ms
- Mean verifier retries per instance (Phase 4 only)
- Cost per 1k successful calls (USD)

## 2. Sample size and units of analysis

- **Population:** 40 JSON schemas across 8 domains (search, calendar, payments, CRUD-records, messaging, files, geo, devices), each with 1–2 confound variants. 20 instances per schema → 800 instances total. Source files: `src/schemastress/schemas/corpus/`.
- **Unit of analysis:** one (instance, model, decoding_method, stress_level) cell.
- **Pre-registered cells (after dropping 32k per `[[groq-tpm-ceiling-blocks-32k-stress]]`):**
  - 3 methods × 2 stress levels × 800 instances = **4,800 cells per model**
  - 1 SLM in scope = **4,800 cells total** under Llama-3.1-8B
  - Anthropic Haiku headroom: **800 cells**, headline (no-stress) only
- **Stopping rule:** the full corpus is run end-to-end before any inferential test is computed. No interim analysis, no early stopping, no peeking. Resume after API-quota interruptions is mechanical and does not constitute peeking.

## 3. Statistical tests

### 3.1 Headline inference (H1, H2, H3)

Two-proportion z-test on SER between cells, one-sided in the direction
of the hypothesis. α = 0.05 for each test; **no multiple-comparison
correction** is pre-registered because the three hypotheses are
hierarchically nested (each tests a single layer of the intervention
stack), and the poster reports them as a single story. If a referee
demands FWER control, Holm-Bonferroni will be reported as a
sensitivity check.

### 3.2 Bootstrap confidence intervals

For every reported SER, Valid-JSON, and latency number in the thesis
table: **bias-corrected and accelerated (BCa) bootstrap, 10,000
resamples**, seed 20APC4630 (matches `experiment.seed` in
`configs/headline.yaml`). 95% CI is the headline interval.

### 3.3 Mixed-effects model (RQ2, RQ5)

To partition variance across nested factors (schema family, domain,
model), fit:

```
schema_exact ~ decoding_method + stress_level
              + (1 | domain) + (1 | schema_id)
```

via `statsmodels.MixedLM` (logistic). The fixed-effect coefficients
on `decoding_method` are the pre-registered Phase 3 / Phase 4 deltas;
random intercepts on `(domain, schema_id)` absorb between-schema
variation and protect against domain-driven artifacts.

### 3.4 Subgroup analyses (pre-specified)

The following slices are pre-registered as descriptive (no inferential
threshold). They appear in the appendix:

- Per-domain SER × method × stress
- Per-schema SER × method × stress
- Confound-variant pairs: clean vs. `_synonyms` vs. `_distractors`
- Failure-mode taxonomy (Counter over the verifier's `category` field)

### 3.5 Robustness checks (pre-specified)

- **Leave-one-domain-out:** repeat H1/H2/H3 with each domain dropped in turn. The pre-registered claim survives only if all 8 leave-one-out p-values stay below α = 0.05.
- **Per-schema bootstrap:** the BCa bootstrap above is **clustered on `schema_id`** (resample whole schemas, not individual instances) as the primary CI. Unclustered bootstrap is reported as a sanity check.
- **Salvage-attribution analysis:** record how many constrained-and-verifier passes required JSON salvage (markdown-fence stripping, balanced-span extraction). If salvage is doing significant work, the verifier-only SER is reported separately with salvage disabled.

## 4. Pre-specified exclusions and data-cleaning rules

These rules are fixed in advance of seeing the full data:

1. **Transport errors (HTTP 429/413/5xx) with empty `raw_response`** are excluded from all rates. They are not model failures; they are infrastructure failures. The cleanup script in `scripts/` (or the harness's resume defense, as of commit `<post-cleanup>`) will not double-count them. Cell n values reported in the paper are **post-exclusion** counts.
2. **Model errors with non-empty `raw_response`** (e.g. provider returned a warning but still produced a response) are **included** — the model said something, and that response is the unit of measurement.
3. **JSON salvage** (stripping markdown fences or extracting balanced JSON spans from prose) is considered part of the constrained-decoding intervention, not a separate intervention. Salvaged-but-validated responses count as passes. Salvage activity is reported as a descriptive statistic in §3.5.
4. **Verifier retries** that hit `max_retries = 2` and still fail are reported as final-attempt outcomes; intermediate failures do not double-count.
5. **Cells with n < 20 instances after exclusions** are reported with their n explicitly and are not used in inferential tests. (Pre-empts the n = 1 / n = 3 cells we currently see in mid-stress under rate-limit pressure.)

## 5. Reporting commitments

- **Effect sizes accompany every p-value.** Risk-difference and SER lift in pp.
- **All raw data and code released** at thesis submission. Git tag `v1.0`, Zenodo DOI.
- **Pre-registration deviations**, if any, are listed in a single "Deviations from pre-registration" section in the thesis with reasons given. This document is not edited retroactively.

## 6. Open questions deferred to the discussion chapter (not pre-registered as hypotheses)

These are pre-flagged so the thesis can address them honestly without
being accused of post-hoc framing:

- **Latency story.** Phase 3 measured latency overhead at ~13× (3.78 s), much larger than the original poster's "+14.6%" estimate. The thesis will report measured numbers and discuss the trade-off; no statistical test is pre-registered on latency.
- **Tool-selection rate.** The corpus design (one ground-truth tool per instance) makes this metric trivially 100%. The thesis will either drop the metric or redefine it against the `_distractors` schema variants where the model is given multiple plausible tools and must pick.
- **The 32k stress cell.** Dropped from the Llama-3.1-8B sweep due to Groq free-tier TPM. If the Anthropic Haiku headroom cell is extended to 32k context (it has the TPM headroom), that is descriptive only.

---

*This pre-registration is committed to the repository at the date
above. Any subsequent change to it is recorded as a new commit with
a "Deviation from pre-registration" entry in the thesis.*
