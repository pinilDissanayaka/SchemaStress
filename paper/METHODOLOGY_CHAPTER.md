# Chapter 3 — Methodology

This chapter describes how the SchemaStress study was designed, built, and
run. It states the research design and its rationale (§3.1), the evaluation
corpus (§3.2), the models and providers under test (§3.3), the decoding
methods and the rule-based verifier that are the study's interventions
(§3.4), the long-context stress condition (§3.5), the outcome measures
(§3.6), the evaluation harness and its data-integrity guarantees (§3.7), and
the pre-registered statistical analysis plan (§3.8). It closes with an
explicit list of deviations from the pre-registration (§3.9) and the
reproduction procedure (§3.10). The analysis plan was fixed in
`paper/PREREGISTRATION.md` before the bulk of the data was observed;
this chapter summarises it and records where the realised study departed
from it, so that the Results (Chapter 4) can be read against a design that
is stated in full and in advance.

---

## 3.1 Research design

The study is a **fully-crossed factorial evaluation** of schema-exact
tool-call generation. The primary factor of interest is the *decoding
method* (a three-level cumulative intervention stack: prompt-only →
constrained → constrained + verifier); the secondary factor is
*long-context stress* (two levels: none, mid). Each combination is
evaluated on a fixed corpus of tool-call instances, and the primary outcome
— the Schema-Exact Rate (SER, §3.6) — is a per-instance binary that
aggregates to a rate per cell.

A **cell** is one `(instance, model, decoding_method, stress_level)`
combination; it is the unit of analysis. Reporting is at the level of the
`(model, decoding_method, stress_level)` aggregate over all instances.

The design deliberately favours **depth over breadth**: a single small
language model is studied across the full method × stress matrix and an
eight-domain corpus, rather than many models each evaluated shallowly. This
choice follows directly from the compute envelope (§3.3) and is examined as
a limitation in Chapter 5. A stronger frontier model (Claude Haiku 4.5) is
included as a **headroom anchor** on the no-stress headline cells only, to
calibrate what "good" looks like and to expose the cross-provider mechanism
that motivates RQ3.

The three research questions the design answers are:

- **RQ1** — does constrained decoding raise SER over prompt-only?
- **RQ2** — does a tiny rule-based verifier close the residual gap?
- **RQ3** — where is the schema constraint actually enforced (model, prompt,
  or provider API grammar), and does that location determine whether the
  verifier can help?

with the RQ1 × RQ2 interaction under stress (does the recovery hold as
context grows?) completing the matrix.

---

## 3.2 Evaluation corpus

The corpus (`src/schemastress/schemas/corpus/`) is **40 JSON-Schema tool
definitions across 8 application domains** — calendar, CRUD records,
devices, files, geo, messaging, payments, and search — organised as one
subdirectory per domain with five schemas each. Every schema is a
self-contained Draft 2020-12 JSON Schema describing exactly one tool's input
object.

Each schema is paired with **10 natural-language instances**, giving
**40 × 10 = 400 instances per experimental cell**. Every instance poses a
request whose correct tool call is fully determined by exactly one schema in
the corpus, so the ground-truth target is unambiguous.

**Confound variants.** The 40 schemas are not all independent tools; they
include deliberate confound variants of a base set, in three families:

- **clean** (240 instances) — the base schemas with unambiguous field names;
- **`_synonyms`** (80 instances) — field names replaced with near-synonyms
  of the natural-language request's wording, to test whether the model
  copies surface wording instead of the schema's field names;
- **`_distractors`** (80 instances) — extra plausible-but-wrong properties
  added, to test whether the model invents or mis-assigns fields.

These variants are pre-registered (§3.4 of the pre-registration) as a
descriptive subgroup, and Chapter 4 (§4.5) reports the distinct failure
signatures each induces. A subset of the base schemas use **top-level
discriminated unions** (`oneOf` with a `const` discriminator); these eight
schemas turn out to be decisive for RQ3 and are analysed in depth in §4.4.

---

## 3.3 Models and providers

**Llama-3.1-8B (`llama-3.1-8b-instant`), served via Groq, is the sole small
language model under study.** It was selected after a four-provider hunt
(local inference → Fireworks → Together → Groq → OpenRouter); Groq's free
tier was the only option that combined an instruction-tuned ≤8B model, a
JSON-mode decoding constraint, and a cost of \$0 within the project's
**\$50 total budget**. There is no local GPU in the project, so no
model-weight access, fine-tuning, or logit-level constraint was possible;
all decoding constraints are prompt- or API-level (§3.4). These constraints
are documented in `[[feedback-no-local-gpu]]`.

**Claude Haiku 4.5 (`claude-haiku-4-5`), served via Anthropic, is a
headroom anchor**, evaluated on the no-stress headline cells only using
Anthropic's native tool-use API. It is not part of the stress matrix; its
role is to calibrate the SLM result against a stronger model and to surface
the constraint-location mechanism (RQ3). Total spend was **\$0.77 on
Anthropic and \$0.00 on Groq (free tier)**; no other provider was billed.

Both models are accessed through hosted APIs. A consequence, developed in
§3.5 and §3.7, is that Groq's free-tier rate limits — in particular a
6,000-tokens-per-minute (TPM) ceiling — shape which cells are collectable
and how the harness must pace itself.

---

## 3.4 Decoding methods and the verifier

The three decoding methods form a **cumulative intervention stack**: each
adds one layer to the previous one, so their pairwise differences isolate
the contribution of that layer.

1. **prompt-only.** The schema is described in the system prompt and the
   model is asked to emit the tool call as JSON. No format enforcement is
   applied. This is the untreated baseline.
2. **constrained.** For Llama, the provider's **JSON mode** is enabled *and*
   the full schema is embedded in the system prompt (JSON mode alone
   guarantees only syntactic validity, not schema conformance). For Haiku,
   the constraint is Anthropic's **native tool-use API**, with the schema
   supplied as the tool's `input_schema`. The distinction between these two
   enforcement locations — prompt-resident text versus a provider-side API
   grammar — is exactly what RQ3 probes.
3. **constrained + verifier.** The constrained output is passed to a
   rule-based verifier (below); on failure the verifier returns corrective
   feedback, which is appended to the conversation and the model is asked to
   retry, up to `max_retries = 2`.

### 3.4.1 The rule-based verifier

The verifier (`src/schemastress/verifier/`) is a few hundred lines of
deterministic Python with **no learned parameters** — this is deliberate,
as it needs no training data and no GPU (a rule-based "Path A"; a trained
classifier "Path B" is deferred to future work). Given a raw model response
and the target schema, `verify(raw, schema)` returns
`(passed, error_summary, retry_feedback)`. Its design has four load-bearing
choices:

- **JSON salvage before validation.** Even under JSON mode, small models
  frequently wrap output in ```` ```json ```` code fences or a prose
  preamble. The verifier attempts, in order: a plain parse; stripping a
  markdown code fence; and extracting the first balanced `{…}`/`[…]` span
  from surrounding prose. A salvaged-and-validated response counts as a pass
  at this layer, but the raw response is always recorded so that analysis
  can quantify how often salvage was needed (the pre-registered
  salvage-attribution check, §3.8).
- **Schema validation** uses `jsonschema`'s `Draft202012Validator`.
- **Multi-error feedback.** Rather than reporting only the first violation,
  the verifier uses `iter_errors` to enumerate *all* current violations, so
  a single retry can fix everything at once instead of churning through
  errors serially.
- **Per-error, actionable advisories.** Each validation error is mapped to
  one of ten categories — missing-required, extra-property, wrong-type,
  enum, `const`, pattern, format, other numeric/length constraints,
  `oneOf`-branch, and a catch-all — and rendered as a numbered instruction
  naming the JSON path and the fix (e.g. *"Field `update` did not match any
  allowed discriminated branch — pick one branch and provide exactly the
  fields it requires"*). The retry message splices in only the schema
  fragment relevant to the broken fields, rather than re-dumping the whole
  schema, keeping the corrective signal focused.

This verifier is **the study's load-bearing intervention**: provider-side
JSON mode delivers syntactically valid JSON; the verifier is what pushes for
*schema* compliance — correct field names, types, enums, required
arguments, and `additionalProperties` discipline.

---

## 3.5 Long-context stress

Stress is applied by a pure transformation of the user prompt before the
model is called, so the schema and decoding-method paths stay unchanged. The
pilot exercises one stressor, **`long_context`**, which prepends a block of
plausible-but-irrelevant distractor tool definitions ahead of the real
query — the classic small-model stressor, in which the relevant request is
buried in unrelated context the model must attend across.

Two stress levels were run:

- **none** — no filler (identity transform); measured **median input ≈341
  tokens**.
- **mid** — a distractor filler block built to an **~8,000-character budget
  (≈2,000 tokens under the harness's 4-characters-per-token heuristic)**,
  which the provider tokenizer measures as a **median input of ≈2,780
  tokens**.

> **Note on the `mid` label.** The pre-registration and the early drafts
> described `mid` as "8k tokens." The harness in fact sizes the filler by an
> ~8,000-*character* budget, so the realised condition is ≈2.8k input
> tokens, not 8k. This chapter uses the measured figure throughout; the
> discrepancy is recorded in §3.9 and in the Results deviation note (§4.7).

A third level, **32k**, was **dropped before collection**. A single
32k-token request structurally exceeds Groq's free-tier 6,000 TPM ceiling —
the request cannot be issued, let alone retried around — so the cell is
uncollectable on the available tier rather than merely expensive. This is a
hard limitation of the tier, documented in
`[[groq-tpm-ceiling-blocks-32k-stress]]`, and it caps the long-context
evidence at the `mid` level.

---

## 3.6 Outcome measures

The measurement stack has three layers (`src/schemastress/metrics/`), of
which the first two are used as outcomes here:

- **L1 — Valid-JSON (VJ):** the output parses as JSON. Reported as a
  secondary, weaker outcome.
- **L2 — Schema-Exact Rate (SER):** the **primary outcome**. A response is
  schema-exact iff it (a) parses as JSON, (b) names the correct tool, and
  (c) validates against that tool's JSON Schema — all required properties
  present with correct types, enum/`const`/format/pattern constraints met,
  and `additionalProperties` discipline respected. SER is the fraction of a
  cell's instances that are schema-exact.
- **L3 — Semantic adequacy:** whether argument *values* match a ground-truth
  equivalence class. This requires per-schema equivalence definitions and is
  **deferred past the pilot**; it is not reported.

Pre-registered **secondary outcomes** (reported for context, not gated by a
hypothesis test) are the valid-JSON rate, latency (mean / P50 / P95 / P99 in
ms), mean verifier retries per instance (verifier method only), and cost per
1,000 successful calls in USD.

---

## 3.7 Evaluation harness and data integrity

The harness (`src/schemastress/harness/`) iterates the cell matrix
(`model → method → stress → instance`) and writes one JSON record per
instance to an **append-only JSONL log**, keyed on
`(instance_id, model_id, decoding_method, stress_level)`. Each record
carries the raw response, the VJ and SER verdicts, latency, input/output
token counts, verifier-retry count, and any transport error. Three
properties of this design matter for the study's integrity:

- **Checkpointed, resumable collection.** Because the log is append-only and
  keyed by cell, an interrupted run (a rate-limit stall, a quota exhaustion,
  or a hard power loss — several of which occurred) resumes from the last
  checkpoint without re-issuing completed calls and without losing collected
  data. Resuming after an interruption is mechanical and, per the
  pre-registration stopping rule, does **not** constitute interim analysis
  or peeking.
- **Canonicalisation before analysis.** Reruns append fresh rows for retried
  cells (an old rate-limit error row and a later success row share a key), so
  raw per-cell counts over-count. Before any metric is computed,
  `scripts/dedup_records.py` collapses each cell key to a single row,
  preferring a non-error row and, among those, the latest — yielding one
  canonical outcome per cell.
- **Rate-limit handling.** To live within Groq's free tier, the harness
  self-heals HTTP 429 responses (honouring the provider's retry hint with
  bounded back-off) and applies **token-aware pacing**, sleeping between
  calls in proportion to each call's token spend against the 6,000 TPM
  budget. A consequence for reporting is that `mid`-cell wall-clock is
  dominated by this deliberate pacing rather than by model compute, so
  latency is compared only between cells collected in the same session
  (Chapter 4, §4.6).

---

## 3.8 Statistical analysis plan (pre-registered)

The full plan is fixed in `paper/PREREGISTRATION.md` (dated 2026-05-14,
before Phase 4 / mid-stress data). Its core commitments:

- **Primary hypotheses**, each tested by a **one-sided two-proportion
  z-test** at α = 0.05, with no multiple-comparison correction (the three
  hypotheses are hierarchically nested and reported as a single story;
  Holm–Bonferroni is offered as a sensitivity check on request):
  - **H1** — constrained > prompt-only (SER, no stress);
  - **H2** — constrained + verifier > constrained (SER, no stress);
  - **H3** — the intervention's SER gain persists under `mid` stress.
- **Confidence intervals.** Every reported rate carries a **bias-corrected
  and accelerated (BCa) bootstrap 95% CI, 10,000 resamples, seed 20APC4630**,
  **clustered on `schema_id`** (whole schemas are resampled, not individual
  instances) so the interval reflects between-schema variation. An
  unclustered bootstrap is reported as a sanity check.
- **Mixed-effects model** to partition variance across nested factors, with
  the pre-registered specification
  `schema_exact ~ decoding_method + stress_level + (1 | domain) + (1 | schema_id)`.
  In practice this is fit two complementary ways (a linear-probability
  `MixedLM` reporting coefficients in probability-difference units, and a
  Bayesian logistic mixed GLM reporting log-odds), because the
  linear-probability fit degenerates where a cell sits at exactly 0% SER
  (perfect separation); the two agree in direction and are reported together.
- **Robustness checks:** **leave-one-domain-out** (H1/H2/H3 must survive
  dropping each of the 8 domains in turn, all p < α), the schema-clustered
  bootstrap above, and **salvage attribution** (how much work JSON salvage
  is doing; if material, verifier SER is re-reported with salvage disabled).
- **Pre-specified exclusions (§4.1 of the pre-registration).** Transport
  errors (HTTP 429/413/5xx) with an *empty* response are excluded from all
  rates — they are infrastructure failures, not model failures. Model errors
  that still produced a non-empty response are *included* (the model said
  something, and that is the unit of measurement). Reported cell *n* values
  are post-exclusion counts.
- **Reporting commitments:** an effect size (risk-difference, SER lift in pp)
  accompanies every p-value; all deviations are gathered in one section
  (§3.9); raw data and code are released at submission under a `v1.0` tag
  with a Zenodo DOI.

---

## 3.9 Deviations from pre-registration

Per the pre-registration's own §5, deviations are listed here with reasons;
the pre-registration document itself is left unedited.

1. **`mid` stress size.** The pre-registration and cycle-3 drafts labelled
   `mid` as "8k tokens." The harness sizes the `mid` filler by an
   ~8,000-*character* budget (≈2,000 tokens; ≈2,780 measured input tokens),
   so the realised condition is ≈2.8k input tokens, not 8k — the label
   conflated characters with tokens (§3.5). All results are reported against
   the measured figure. Direction of effects is unaffected; the H3 /
   interaction result simply describes a ≈2.8k-token stress.
2. **Sample size per cell.** The pre-registration specified 20 instances per
   schema (800 per cell). The realised corpus runs **10 instances per schema
   (400 per cell)**, halving the planned n. All cells are collected at this
   size uniformly; the cell counts in Chapter 4 are the realised n = 400
   (n = 392 for `constrained_plus_verifier @ none` after §4.1 exclusions).
   The reduction lowers statistical power but every pre-registered no-stress
   test still rejects decisively (Chapter 4).
3. **The 32k stress level was dropped** (structurally exceeds Groq's 6,000
   TPM ceiling; §3.5).
4. **A single SLM, not a cross-family panel.** After the four-provider hunt,
   the design settled on Llama-3.1-8B alone (depth over breadth; §3.3).
5. **L3 semantic adequacy is not reported** (requires per-schema
   equivalence definitions; deferred past the pilot; §3.6).
6. **No inferential test on latency.** Latency is reported descriptively;
   the free-tier pacing confound (§3.7) makes cross-session latency
   comparisons unsafe, so no latency hypothesis is tested (as pre-flagged in
   pre-registration §6).

None of these deviations affects the direction or significance of the
headline results; they narrow scope and, in the case of items 1–2, correct
the description of the realised conditions to what was actually run.

---

## 3.10 Reproducibility

The experiment is driven by `configs/headline.yaml` (experiment seed
20APC4630) against the corpus in `src/schemastress/schemas/corpus/`. The
full pipeline is: run the cell matrix with the harness
(`schemastress eval-pilot -o results/runs/headline -s none,mid`), canonicalise
the append-only log (`scripts/dedup_records.py --write`), then regenerate the
inference, mixed-effects, robustness, and latency snapshots
(`scripts/run_inference.py`, `run_mixed_effects.py`, `run_robustness.py`) and
the figures (`scripts/plot_findings.py`). All reported numbers derive from
those machine-generated snapshots rather than hand transcription. The raw
records, the pre-registration, and the analysis scripts are released together
at submission under a `v1.0` git tag with a Zenodo DOI.

---

*This chapter states the design and the pre-registered plan; Chapter 4
reports the results obtained under them, and its numbers are generated from
the snapshots under `paper/`. Where the realised study departed from the
pre-registration, §3.9 records the departure and its reason.*
