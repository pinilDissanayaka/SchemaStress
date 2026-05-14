# SchemaStress — Research Completion Plan

Companion plan for the BSc Honours thesis *Enhancing Schema Compliance in Small
Language Models for Robust Agentic Tool Interactions* (Sabaragamuwa University
of Sri Lanka, supervisor Dr. UAP Ishanka).

This document goes from "approved proposal" to "submitted thesis." The poster
target numbers (SER 96.8%, Valid-JSON 99.5%) define the result shape; this plan
is what it takes to actually produce those numbers reproducibly.

---

## Where things stand

- Proposal written (PDF) with RQ1–RQ5, methodology, budget, Gantt.
- Poster drafted with target results (planned/forecast layout, not measured yet).
- Phase 0 scaffolding **done**: package, configs, CLI, smoke tests, venv, ruff clean.
- Compute: **no local GPU.** All models run via API — SLMs on Groq
  (OpenAI-compatible, supports JSON-schema response_format + grammar mode),
  LLM headroom baseline on Anthropic. $50 envelope reframed as API spend.

---

## Reality check on scope

The proposal is ambitious for $50 and one student: 3–5 SLMs × 4 interventions ×
stress sweeps × LoRA/QLoRA + DPO is easily a small lab's effort. This plan uses
a **tiered structure**: a *core deliverable* committed to, plus *stretch* items
if time/budget allow. The core matches what the poster claims.

---

## Plan at a glance

| Phase | Weeks | Output                                            | API spend |
| ----- | ----- | ------------------------------------------------- | --------- |
| 0     | 1     | Repo scaffolding, deps, smoke tests               | $0        |
| 1     | 2–4   | SchemaStress harness + schema corpus              | $0        |
| 2     | 5     | Baseline runs (prompt-only on the SLM)           | $0 (Groq free tier) |
| 3     | 6     | Constrained decoding intervention                 | $0 (Groq free tier) |
| 4     | 7     | Tiny rule-based verifier (Path A)                 | $0        |
| 5     | 8     | Full ablation matrix + stress sweeps              | $0 (Groq free tier) |
| 6     | 9–10  | **Stretch:** LoRA + DPO — **cut** (needs GPU)     | n/a       |
| 7     | 11    | Statistical analysis + pre-registration           | $0        |
| 8     | 12–14 | Thesis write-up + poster refresh                  | $0        |
| 9     | 15–16 | Supervisor review + submission + archive          | $0        |
| —     | —     | Anthropic headroom snapshot (headline cell only)  | ~$1       |

Total projected spend: **~$1**. Groq's free tier covers the SLM eval
entirely (subject to its per-minute rate limits, which the harness paces
around). Anthropic Haiku is invoked only on the no-stress headline cell
to give a headroom comparison; ~800 calls ≈ $0.75. The $50 envelope is
essentially untouched and can absorb a paid Groq upgrade if rate limits
prove blocking, or a Together top-up if Groq drops a needed model.

**Note on Phase 6:** LoRA/DPO requires training-grade GPU access, which is no
longer in scope. It moves to "future work" in the discussion chapter. This is
acceptable for a BSc thesis per the original risk register.

---

## Phase 0 — Setup *(Week 1 — DONE)*

1. **Repo scaffolding** — `schemastress/` with `harness/`, `schemas/`,
   `verifier/`, `decoding/`, `metrics/`, `models/`, `stressors/`. Add
   `pyproject.toml`, ruff, pytest, MIT license, README.
2. **Environment** — Python 3.10+, `typer`, `pydantic`, `jsonschema`,
   `pandas`, `scipy`. Phase 2 deps gated under the `models` extra
   (`openai`, `anthropic`, `httpx`, `tenacity` — no torch/transformers).
3. **Compute plan** — no local GPU. Groq free tier covers all SLM calls;
   Anthropic carries ~$1 of headroom-cell calls. $50 envelope is reserved
   as slack for a paid provider top-up if a model becomes unavailable.
4. **Model shortlist (FINAL — depth over breadth):**
   - `llama-3.1-8b-instant` on **Groq** (sole SLM under study).
   - `claude-haiku-4-5-20251001` on **Anthropic** (headroom anchor,
     headline cell only).
   - Required env vars at runtime: `GROQ_API_KEY`, `ANTHROPIC_API_KEY`.
   - **Methodology change vs. proposal (FLAG TO DR. ISHANKA):** the
     proposal targeted 3–5 SLMs across families. The realized study uses
     **one SLM (Llama-3.1-8B)** in depth. Cross-family and cross-scale
     claims are both dropped — provider-driven, not scientific. Reframe
     as **"in-depth constrained-decoding study on a production-ready
     SLM."** Defensible for a BSc thesis: most agentic deployments run
     on a single SLM rather than an ensemble, so depth on one model is
     arguably more practically relevant than thin breadth across many.
   - **Provider history (record in methodology):** local transformers
     (no GPU) → Fireworks AI (frontier-only catalog) → Together AI
     (free credit exhausted) → Groq (only 1 general SLM) → tried
     adding OpenRouter (`llama-3.2-3b:free`) but the upstream provider
     was persistently rate-limited. Four-provider hunt is itself a
     finding about the open-SLM serverless market and belongs in the
     limitations section.

### Phase 0 acceptance — all green ✅

- `pip install -e .[dev]` succeeds.
- `pytest -q` → 6/6 pass.
- `ruff check src tests` → all clean.
- `schemastress version` and `schemastress eval --dry-run` work.

---

## Phase 1 — SchemaStress harness *(Weeks 2–4)*

**Deliverable:** single command `python -m schemastress.eval --config <yaml>`
produces all metrics.

### 1.1 Schema corpus (target 40 schemas, 800 instances per poster)

- 8 domains × 5 schemas: **search, calendar, payments, CRUD-records,
  messaging, files, geo, devices**.
- For each: a "clean" schema + 1–2 confound variants (near-synonym field
  names, distractor enums, overlapping required fields).
- Validators built on the JSON-Schema fragments analyzed in [5] (no recursive
  `$ref` cycles, bounded `oneOf`).

### 1.2 Instance generator

Given `(schema, intent_template)` emit `(user_query, ground_truth_call)`.
20 instances per schema → 800 total.

### 1.3 Stress injectors (composable decorators)

- `long_context(n_tokens)` — pad with unrelated tool defs / chat history at
  8k / 16k / 32k.
- `noisy_return(rate)` — corrupt prior tool returns with malformed JSON,
  truncation.
- `schema_conflict(k)` — include k near-duplicate tools in the registry.
- `multi_turn(k)` — force k rounds of validator feedback / retry.

### 1.4 Metric module — three layers measured separately

| Layer                  | What                                                                          |
| ---------------------- | ----------------------------------------------------------------------------- |
| L1 Valid-JSON          | parser succeeds                                                               |
| L2 Schema-Exact (SER)  | JSON-Schema validates + correct `tool_name` + all required args present/typed |
| L3 Semantic adequacy   | arg values match the ground-truth equivalence class                           |

Plus: Crash-Avoid Rate, Recovery Steps, latency (mean / P95 / P99),
`$ /1k successful calls`.

### 1.5 CI fixtures

10 unit tests verifying metric math on hand-crafted outputs. This is what
makes the artifact credible at submission.

### Phase 1 acceptance

- `schemastress list-schemas` enumerates ≥40 schemas.
- Harness produces a parquet file with all metric layers populated on a
  10-instance dummy run.
- Metric unit tests pass.

---

## Phase 2 — Baselines *(Week 5)*

1. Run **prompt-only** on 3 SLMs + 1 LLM × 800 instances × 3 stress levels
   (none / mid / high) ≈ 9,600 calls per model.
2. Use bootstrap confidence intervals on every reported number.
3. Lock results in `results/baselines.parquet`. **This is the "before"
   column** — do not re-run after this point.

---

## Phase 3 — Intervention 1: Constrained decoding *(Week 6)*

1. Use **Groq `response_format={"type": "json_object"}`** for the SLMs —
   the schema itself is embedded in the system prompt because Groq's API
   does NOT accept a `schema` field server-side (unlike Fireworks/Together).
   This reframes Phase 3 as **"JSON mode + in-prompt schema vs prompt-only"**
   rather than "schema-enforced vs prompt-only." The Phase 4 verifier is
   now the load-bearing piece — it's what actually enforces field types,
   enums, and required-arg presence. Document this honestly in the thesis:
   it's arguably *more* practically relevant since JSON-mode is what most
   production deployments have access to today.
2. For the Anthropic baseline (headline cell only), use **tool use** with
   the schema declared as a tool definition — Anthropic's structural
   equivalent of constrained decoding.
3. Re-run the headline cells. **Expect Valid-JSON ≥ 95%** on Groq SLMs
   under JSON mode (lower than schema-enforced because the model can
   still emit valid-JSON-but-wrong-schema). Schema-exact rate is what the
   verifier reclaims in Phase 4.
4. **Decision point:** if Valid-JSON < 90% on a Groq SLM, investigate
   prompt engineering before progressing — the verifier shouldn't be
   carrying *that* much load.

---

## Phase 4 — Intervention 2: Tiny verifier *(Week 7)*

Two paths — pick based on time:

- **Path A (fast — what the poster says):** rule-based verifier, ~300 LOC.
  Checks tool name ∈ registry, required args present, types & enums match,
  regex-validatable strings parse. Re-emit with structured feedback when
  invalid. **Do this first.**
- **Path B (stretch — more publishable):** 30M-param distilbert-based
  classifier trained on `(output, valid?)` pairs mined from Phase 3. Only
  pursue if Path A leaves ≥3% residual SER gap.

Add an `uncertainty_gated` flag: invoke verifier only when decoder
log-prob entropy > threshold. Measure FP / FN, retry count, P99 impact.

---

## Phase 5 — Stress sweeps + ablations *(Week 8)*

| Cell | Decoding    | Verifier            | Stress | Notes               |
| ---- | ----------- | ------------------- | ------ | ------------------- |
| A    | prompt-only | none                | none   | RQ1 control         |
| B    | constrained | none                | none   | RQ1 effect          |
| C    | constrained | rule-based          | none   | RQ2 effect          |
| D    | constrained | rule-based          | mid    | RQ1+RQ2 under stress|
| E    | constrained | rule-based          | high   | RQ5 tail behavior   |
| F    | constrained | uncertainty-gated   | mid    | RQ2 placement       |

Per model. ~12 cells × 3 models × 800 = 28,800 calls. **Cache aggressively.**

---

## Phase 6 — LoRA + DPO *(out of scope — no local GPU)*

LoRA/QLoRA + DPO training requires training-grade GPU access which is no
longer in the compute envelope. **RQ3 moves to "future work" in the
discussion chapter.** Acceptable for a BSc thesis per the original risk
register; the harness is designed so an external collaborator can rerun
Phase 6 against any new checkpoint without modifying the eval pipeline.

If GPU access materializes later (university cluster, Kaggle, Colab Pro+),
the original Phase 6 plan still applies:

1. Mine ~2k counterexamples from Phases 2–5 (model emitted X, ground truth Y).
2. LoRA on one SLM (`Llama-3.2-3B`) — 1 epoch, rank 16, ~3 GPU-hours.
3. Build pairwise `(chosen, rejected)` set from counterexamples → DPO one pass.
4. Re-eval and report SER delta.

---

## Phase 7 — Statistical analysis *(Week 11)*

1. Bootstrap (10k resamples) CIs for SER per cell.
2. Two-proportion z-tests for headline deltas (baseline vs. constrained vs.
   constrained + verifier).
3. Mixed-effects logistic regression:
   `valid ~ intervention + stress + (1 | schema_family) + (1 | model)` via
   `statsmodels.MixedLM`.
4. **Pre-register the analysis plan as a markdown file in the repo before
   running Phase 7** — the proposal promised this; credibility win at viva.

---

## Phase 8 — Write-up *(Weeks 12–14)*

1. **Thesis chapters**: Intro → Lit Review → Method → Results → Discussion →
   Conclusion. Reuse 60–70% of proposal text for Intro / LitRev / Method.
2. **Figures**: SER bar chart per intervention, latency CDF (mean / P95 / P99),
   error-mode pie, ablation heatmap. Generate from one notebook so they
   regenerate from updated data.
3. **Poster refresh**: replace placeholder numbers with measured numbers. Add
   the methodology figure from the existing draft.
4. **Reproducibility README**:
   `pip install -e . && python -m schemastress.eval --config configs/headline.yaml`
   should regenerate Table 1.

---

## Phase 9 — Submission *(Weeks 15–16)*

1. Internal review with Dr. Ishanka — leave 10 days for feedback rounds.
2. Final formatting per Sabaragamuwa University template.
3. Push public repo, tag `v1.0`, archive on Zenodo for a DOI (free; cite in thesis).

---

## Risks and cuts under pressure

- **Budget overrun.** Cut Qwen-7B first (most expensive per call). Reduce
  instances 800 → 400. Drop the high-stress sweep cell.
- **Groq JSON mode under-performs.** Groq does not enforce schemas
  server-side at all — only "valid JSON object." Mitigation: rely on the
  Phase 4 verifier to enforce field types/enums/required args, and lean
  on prompt-side schema specification. Document the limitation honestly —
  it *is* part of the contribution.
- **Groq de-lists Llama-3.1-8B.** This is now a single point of failure
  for the entire SLM eval. Mitigation: $5–10 Together top-up unlocks
  Llama-3.1-8B-Turbo as a drop-in replacement; the harness's
  `runner:` field abstracts the swap to one config line. The $50
  envelope is explicitly reserved for this contingency.
- **Groq free tier rate-limits.** ~30 req/min for `llama-3.1-8b-instant`.
  Use `tenacity` with exponential backoff in the harness and pace eval
  requests below the cap. Parquet checkpointing per call so partial
  runs resume without re-spending compute or hitting limits twice.
- **API rate limits / outages.** `tenacity` retries with jitter; checkpoint
  per-call results to parquet so a partial run can resume without re-spending.
- **Time pressure.** Phases 1 + 2 + 3 + 4 + 7 + 8 are the minimum viable
  thesis. Everything else is bonus.

---

## Open questions before next phase

1. Calendar dates for the 6-month Gantt (start and submission deadline).
2. Confirm Phase 6 (LoRA/DPO) moving to future work is acceptable to Dr. Ishanka.
3. Whether to add a second hosted-LLM baseline (e.g. GPT-4o-mini) for a
   provider-diversity check, or keep Anthropic Haiku as the sole headroom.

---

## Acceptance criteria (success = thesis-defensible)

- [ ] SER ≥ 95–98 % on at least two open SLMs under moderate stress.
- [ ] ≥ 80 % crash-avoidance improvement vs. prompt-only baselines.
- [ ] ≥ 50 % lower cost per successful call than the LLM baseline.
- [ ] P99 latency within +10 % of SLM prompt-only.
- [ ] Public repo with one-command reproduction of headline table.
- [ ] Thesis submitted and signed off by Dr. Ishanka.
