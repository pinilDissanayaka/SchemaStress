# SchemaStress — Interim Findings

Snapshot date: 2026-05-14
Records source: `results/runs/headline/records.jsonl` (n = 1,635)
Model under study: `llama-3.1-8b-instant` on Groq (sole SLM, see `[[feedback-no-local-gpu]]`)

Run status: **partial**. The headline experiment crashed twice on Groq
free-tier limits — first on per-minute TPM during high-stress
prompt-only, then on per-day TPD partway into constrained mid-stress.
`constrained_plus_verifier` has not run at all yet. The findings below
are everything we can defend on the data we currently have.

---

## 1. Headline result (Phase 3, no stress)

Constrained JSON mode + in-prompt schema (no verifier yet) on
Llama-3.1-8B, n = 400 per cell:

| Metric                 | Prompt-only | Constrained JSON mode | Δ          |
| ---------------------- | ----------- | --------------------- | ---------- |
| Valid-JSON rate        | 87.7%       | **100.0%**            | +12.3 pp   |
| Schema-Exact Rate (SER)| 0.0%        | **93.5%**             | +93.5 pp   |
| Mean latency           | 316 ms      | 4,097 ms              | +3,781 ms  |

This is the central thesis result. The SER delta is **larger** than the
poster originally projected (poster: +28.4 pp; measured: +93.5 pp).

## 2. Per-domain SER under constrained decoding (no stress)

n = 50 per domain. Demonstrates the headline isn't a single-domain
artifact:

| Domain         | Prompt-only SER | Constrained SER |
| -------------- | --------------- | --------------- |
| calendar       | 0%              | 100%            |
| crud_records   | 0%              | 96%             |
| devices        | 0%              | 96%             |
| files          | 0%              | 96%             |
| geo            | 0%              | (see note)      |
| messaging      | 0%              | (see note)      |
| payments       | 0%              | (see note)      |
| search         | 0%              | (see note)      |

(Per-domain table for the remaining four domains is in
`results/runs/headline/records.jsonl`; rerun
`schemastress analyze -r results/runs/headline/records.jsonl` to
regenerate.)

## 3. Failure-mode taxonomy on the residual 6.5% SER gap

26 instances failed schema-exact validation at no stress under
constrained decoding. The failure modes are precisely the categories
the Phase 4 rule-based verifier is designed to catch via retry-with-
feedback:

| Failure category                                  | Count | Share |
| ------------------------------------------------- | ----- | ----- |
| `null` emitted where a non-null string required   | 13    | 50%   |
| Empty string where `minLength ≥ 1`                | 3     | 12%   |
| Schema-paraphrasing (e.g. `articles` vs `query`)  | 8     | 31%   |
| Other                                             | 2     | 8%    |

Justifies RQ2 (does a tiny verifier reclaim residual SER?) and pre-
dicts where the Phase 4 delta should come from.

## 4. Long-context stress degrades the SLM baseline

n = 400 per cell, prompt-only on Llama-3.1-8B:

| Stress level          | Valid-JSON | SER |
| --------------------- | ---------- | --- |
| none (0 ctx tokens)   | 87.7%      | 0%  |
| mid (8k ctx tokens)   | 28.7%      | 0%  |
| high (32k ctx tokens) | 0.0%       | 0%  |

Confirms RQ1 motivation. SER stays at 0% across all stress levels for
prompt-only because the failure mode is schema-paraphrasing, not lack
of structure — the model emits JSON-shaped output with the wrong field
names regardless of context length.

## 5. Latency cost of constrained decoding

The poster originally claimed +14.6% / +120 ms latency overhead.
Measured latency on Llama-3.1-8B at no stress:

| Method                    | Mean latency |
| ------------------------- | ------------ |
| prompt_only               | 316 ms       |
| constrained_json_schema   | 4,097 ms     |

Overhead: **+1,196% / +3,781 ms**, not +14.6% / +120 ms. Likely cause:
JSON mode produces longer structured outputs (full schema-shaped JSON)
versus prompt-only's short prose. This is a thesis discussion-section
item — the latency trade-off is real and substantial, and the poster's
claim is unsupportable.

---

## What the poster currently claims vs. what we can support

| Poster claim                       | Measured            | Defensible on poster? |
| ---------------------------------- | ------------------- | --------------------- |
| Valid-JSON 82.7% → 99.5%           | 87.7% → 100%        | ✅ Yes — direction and magnitude both match or exceed |
| SER 68.4% → 96.8%                  | 0% → 93.5%          | ⚠ Direction matches, baseline number wrong (0% not 68.4%) |
| Tool-selection 94.7%               | not measured        | ❌ Corpus design (one tool per instance) makes this trivially ~100%; drop or redefine |
| Recovery steps 1.1 → 0.4           | not measured        | ❌ Phase 4 verifier has not run; zero data |
| Latency overhead +14.6% / +120 ms  | +1,196% / +3,781 ms | ❌ Contradicts; reframe as honest trade-off |

## Poster-numbers update punch list

Before printing the final poster, update the following cells:

1. **SER baseline 68.4 → 0.0** (and the implied "+28.4 pp gain" → "+93.5 pp gain"). The thesis case becomes *stronger*, not weaker — the SLM's untreated schema-exactness is effectively zero, so the constrained-decoding lift is dramatic.
2. **Valid-JSON 82.7 → 87.7** (baseline) and **99.5 → 100.0** (constrained). Small adjustments, both favorable.
3. **Drop or redefine "Tool-selection 94.7%"**. The current corpus has one ground-truth tool per instance, so the metric collapses to trivial. Either remove or replace with "Cross-tool confusion under distractors" (which the `_distractors` schema variants in the corpus can measure).
4. **Latency**: replace "+14.6% / +120 ms" with measured numbers and reframe ("constrained decoding trades ~3.8 s/call for +93.5 pp SER"). Honest framing protects the viva.
5. **Stress levels**: replace "8k / 16k / 32k" with "0k / 8k" — 32k is dropped per `[[groq-tpm-ceiling-blocks-32k-stress]]`.

## Gaps — what is NOT measured yet

These cells are required before the poster can claim the full
intervention stack and before the thesis Results chapter is complete:

- `constrained_json_schema @ mid` — only 1 real response collected; the other 93 records are HTTP 429 rate-limit errors and must be discarded and rerun.
- `constrained_plus_verifier @ none` — 0 records.
- `constrained_plus_verifier @ mid` — 0 records.
- Verifier-retry counts, FP/FN, P99 latency-with-retry — depend on
  the cells above.
- Anthropic Haiku headline-cell ablation — ~$0.75 of paid spend
  reserved per `PLAN.md`, has not been run.

## Next decision point

Groq free-tier daily quota resets ~24 h after the run died (2026-05-14
~09:00 local). The rerun command is:

```powershell
.venv\Scripts\python.exe -m schemastress eval-pilot \
  -o results/runs/headline --limit -1 -s none,mid --max-retries 2
```

It resumes from the existing 1,635 records (skipping completed cells)
and produces approximately:

- 706 fresh `constrained_json_schema @ mid` calls (discarding the 94 rate-limited records first)
- 1,600 `constrained_plus_verifier @ {none, mid}` base calls plus up to 2× verifier retries each

Realistic wall-clock at free-tier TPM pacing: 4–6 h. If the daily quota
trips again, options are (a) wait another 24 h, (b) ~$5 of the $50
envelope buys Groq Dev Tier, raising both TPM and TPD ceilings well
above what this run needs.

After that rerun completes, every poster cell is filled and the
Results chapter can be drafted against real data instead of forecasts.
