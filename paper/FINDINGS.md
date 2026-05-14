# SchemaStress — Interim Findings

Snapshot date: 2026-05-14 (post-cleanup)
Records source: `results/runs/headline/records.jsonl` (n = 956 after exclusions; pre-cleanup file backed up at `records.jsonl.bak` with n = 2,760)
Model under study: `llama-3.1-8b-instant` on Groq (sole SLM, see `[[feedback-no-local-gpu]]`)

Run status: **partial, post-cleanup**. The headline experiment ran
further than initially assumed but Groq free-tier TPM and TPD rate
limits caused ~65% of attempts to return HTTP 429 with no model
response. After excluding transport-error records per pre-registered
rule §4.1, the cells with usable data are:

| Cell                                | n   | Note                                     |
| ----------------------------------- | --- | ---------------------------------------- |
| prompt_only @ none                  | 400 | Complete                                 |
| prompt_only @ mid                   | 116 | Partial — needs rerun                    |
| prompt_only @ high                  | 0   | All attempts were rate-limit errors      |
| constrained_json_schema @ none      | 400 | Complete — **headline result**           |
| constrained_json_schema @ mid       | 3   | Effectively no data                      |
| constrained_plus_verifier @ none    | 36  | Small but useful early signal            |
| constrained_plus_verifier @ mid     | 1   | No data                                  |

---

## 1. Headline result (Phase 3, no stress)

Constrained decoding on both the SLM (Llama-3.1-8B via Groq JSON mode +
in-prompt schema) and the strong-LLM headroom anchor (Anthropic Haiku
via native tool-use). n = 400 per cell, no stress, no verifier yet:

| Method / model                                  | n   | strict VJ | salvage VJ | **SER**    | lat median |
| ----------------------------------------------- | --- | --------- | ---------- | ---------- | ---------- |
| Llama 8B — prompt_only                          | 400 | 87.7%     | 96.3%      | 0.0%       | 273 ms     |
| **Llama 8B — constrained_json_schema**          | 400 | 100.0%    | 100.0%     | **93.5%**  | 4,336 ms   |
| Haiku — prompt_only                             | 400 | 0.0%      | 97.3%      | 0.0%       | 1,175 ms   |
| **Haiku — constrained (Anthropic tool-use)**    | 400 | 100.0%    | 100.0%     | **79.2%**  | 1,231 ms   |

**The Llama+JSON-mode cell beats Haiku+tool-use by +14.3 pp SER.** A
small open SLM with cheap guardrails (JSON mode plus the schema
embedded in the system prompt) hits 93.5% schema-exactness; a frontier
LLM's native tool-use API hits only 79.2% on the same corpus. The
delta is robust across all 8 domains (see §6).

Why this happens, traced in §6: Anthropic's tool-use validates the
input *structurally* against the `input_schema` (correct top-level
properties, types, required fields) but is lenient about
**discriminated-union (`oneOf`)** branch matching — it accepts an
unwrapped branch payload as the top-level tool input. Llama, given the
full schema in its system prompt, doesn't take that shortcut: it
produces the full nested structure because that's what the prompt
literally describes.

The SER delta vs the poster's projected +28.4 pp (68.4 → 96.8) is
~3× larger on the measured side: SLM baseline is effectively 0%
rather than 68.4%, so the lift from constrained decoding alone is
+93.5 pp — bigger than the original poster claim.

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

## 4. Long-context stress: revised picture after cleanup

**Correction:** the earlier "VJ collapses 87.7% → 28.7% under stress"
finding was contaminated by HTTP 429 records counted as not-valid-JSON.
After excluding transport-error records (pre-registration §4.1):

| Stress level         | n   | Valid-JSON | SER | Mean latency |
| -------------------- | --- | ---------- | --- | ------------ |
| none (0 ctx tokens)  | 400 | 87.7%      | 0%  | 316 ms       |
| mid (8k ctx tokens)  | 116 | **99.1%**  | 0%  | **23,195 ms** |

The model handles 8k context **fine for JSON validity** — VJ is
essentially perfect when the API gets to respond. What collapses
under stress is **latency** (316 ms → 23.2 s; ~73× slower) and the
empirical hit rate against the rate-limit budget. SER stays at 0%
across both stress levels because the failure mode is schema-
paraphrasing, not lack of JSON structure — the model emits JSON-
shaped output with the wrong field names regardless of context.

The high (32k) cell is dropped per
`[[groq-tpm-ceiling-blocks-32k-stress]]`.

This revision makes the RQ1 narrative tighter: long context doesn't
break JSON formatting, it slows the model down and amplifies the
schema-paraphrasing problem the verifier is built to catch.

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
| Latency overhead +14.6% / +120 ms  | +1,196% / +3,781 ms (mean); +13× (median) | ❌ Contradicts; reframe as honest trade-off |
| (not in original poster) — **SLM+JSON-mode beats LLM+tool-use on SER** | **93.5% vs 79.2%, +14.3 pp** | ✅ **New central result; add to poster** |

## Poster-numbers update punch list

Before printing the final poster, update the following cells:

1. **SER baseline 68.4 → 0.0** (and the implied "+28.4 pp gain" → "+93.5 pp gain"). The thesis case becomes *stronger*, not weaker — the SLM's untreated schema-exactness is effectively zero, so the constrained-decoding lift is dramatic.
2. **Valid-JSON 82.7 → 87.7** (baseline) and **99.5 → 100.0** (constrained). Small adjustments, both favorable.
3. **Drop or redefine "Tool-selection 94.7%"**. The current corpus has one ground-truth tool per instance, so the metric collapses to trivial. Either remove or replace with "Cross-tool confusion under distractors" (which the `_distractors` schema variants in the corpus can measure).
4. **Latency**: replace "+14.6% / +120 ms" with measured numbers and reframe ("constrained decoding trades ~3.8 s/call for +93.5 pp SER"). Honest framing protects the viva.
5. **Stress levels**: replace "8k / 16k / 32k" with "0k / 8k" — 32k is dropped per `[[groq-tpm-ceiling-blocks-32k-stress]]`.

## 5b. Where the verifier *cannot* help: API-side grammars

Early Phase 4 evidence on Haiku (`constrained_plus_verifier`, n = 90
so far at time of writing, with the run continuing) shows the
retry-with-feedback loop **does not rescue oneOf-unwrap failures on
Anthropic tool-use**:

* 80 of 90: passed on first attempt (no retries needed)
* 10 of 90: hit `max_retries = 2` and still failed
* **All 10 residual failures are `oneof_branch`** — exactly the
  discriminated-union unwrapping pattern from §6.

Mechanism: Anthropic's tool-use enforces the schema **server-side**
inside its API grammar. The verifier's retry feedback travels through
the user message — it can ask the model to "pick one branch and
provide exactly the fields it requires," but the API grammar still
considers an unwrapped branch a valid input, so the model receives no
upstream pressure to change shape.

The Llama path (JSON mode + schema-in-prompt) does not have this
ceiling: the schema constraint lives in the prompt itself, and the
verifier can amend the prompt with corrective feedback. **Same
verifier, asymmetric efficacy** — this is a meaningful finding for
the thesis discussion, not a verifier bug.

Implication: a tiny rule-based verifier is **more impactful on the
SLM-with-prompted-schema stack than on the LLM-with-native-tool-use
stack**, even though the LLM has a stronger raw baseline. Cheap
guardrails win again.

## Pre-registered statistical inference (snapshot)

The full inference output (BCa CIs, hypothesis tests) is written to
`paper/inference_snapshot.md` whenever the data shifts. Headline
findings as of 2026-05-14:

| Hypothesis                              | z     | p (one-sided) | Verdict |
| --------------------------------------- | ----- | ------------- | ------- |
| H1-Llama (constrained > prompt_only)    | 26.50 | ~10⁻¹⁵⁵       | **reject H0** |
| H1-Haiku (constrained > prompt_only)    | 22.91 | ~10⁻¹¹⁶       | **reject H0** |
| H2-Llama (verifier > constrained)       | 1.58  | 0.057         | underpowered (n_verifier = 36) |
| H2-Haiku (verifier > constrained)       | 0.19  | 0.425         | underpowered (n_verifier ~ 50) |
| Post-hoc: SER(Llama const) > SER(Haiku const) | 5.87 | ~10⁻⁹     | **reject H0**, +14.3 pp |

H1 is **decisively confirmed on both models**. H2 is currently
underpowered because the verifier cells are still in flight; once the
800-instance verifier matrix completes, the projected n for H2 should
resolve power concerns.

## 5c. The Haiku gap is driven *entirely* by discriminated-union schemas

Feature-conditional analysis on the 40-schema corpus reveals a
remarkably clean dichotomy in Anthropic tool-use:

| JSON Schema feature | Schemas with feature | Haiku SER with | Haiku SER without |
| ------------------- | -------------------- | -------------- | ----------------- |
| **`oneOf`**         | 8                    | **0.0%**       | **99.1%**         |
| **`const`**         | 8                    | **0.0%**       | **99.1%**         |
| `format`            | 11                   | 72.7%          | 81.7%             |
| `pattern`           | 11                   | 72.7%          | 81.7%             |
| `minLength`         | 33                   | 77.9%          | 85.7%             |
| `enum`              | 22                   | 89.5%          | 66.7%             |

(`const` and `oneOf` co-occur in this corpus — every discriminated
union uses `const` field values as branch discriminators.)

The 8 affected schemas are exactly the ones with top-level
discriminated unions: `calendar_update_event`, `devices_action`,
`files_modify`, `geo_route_plan`, `messaging_compose`,
`payments_method_attach`, `records_update`, `search_typed`. **Every
single instance of every single one of these schemas fails on Haiku.**
The other 32 schemas pass at ≥80% (most at 100%).

**Refined central finding:** the Llama 8B win over Haiku tool-use
(+14.3 pp aggregate SER) is *not* a uniform "SLM beats LLM" story —
it is entirely the discriminated-union sub-problem. On flat
non-`oneOf` schemas (32 of 40), Haiku tool-use reaches **99.1%
SER**, marginally beating Llama's 93.5% overall. The 8 `oneOf`
schemas drag Haiku down to 0% on those instances, which is what
produces the headline gap.

This is a more interesting story than "small model beats big model":
*Anthropic's tool-use API is excellent at structurally simple
schemas and structurally incapable of handling top-level
discriminated unions, regardless of model capability behind it.*
Llama+JSON-mode+schema-in-prompt has no such ceiling because the
schema constraint is data in the prompt rather than a property of
the grammar.

## 6. Haiku failure-mode taxonomy: discriminated unions dominate

83 of 400 Haiku constrained calls failed SER. The failure-mode
breakdown is **extremely concentrated**:

| Category                          | Count | Share |
| --------------------------------- | ----- | ----- |
| `oneof_branch` (discriminated UN) | 80    | 96%   |
| `extra_property`                  | 3     | 4%    |

By domain, the oneOf failures are uniform (~10 per domain), which is
consistent with one discriminated-union schema per domain absorbing
*all 10 of its instances* as failures. Example from
`calendar_update_event.json` (a `oneOf` over three update-field
variants):

* **Schema requires**: `{"event_id": "...", "update": {"field": "title", "value": "Meeting"}}`
* **Haiku tool-use emits**: `{"field": "title", "value": "Final thesis review"}`

Haiku **unwraps the discriminated union** — it emits one valid branch
of the inner `oneOf` as the top-level tool input, dropping the outer
`event_id` and `update:` wrapper entirely. Anthropic's API accepts
this server-side, but the JSON Schema validator rejects it because the
top-level object doesn't match the schema. Llama, with the schema in
its system prompt as plain text, never makes this substitution and
hence wins on these schemas.

**This is the Phase 4 verifier's biggest opportunity on Haiku.** The
verifier's `CAT_ONEOF` advisory already produces feedback like
"`update` did not match any allowed discriminated branch — pick one
branch and provide exactly the fields it requires." If Haiku follows
that retry feedback, the headline cell projects to ≥95% SER —
matching or beating the Llama Phase 3 cell.

## Confound-variant analysis (pre-registered subgroup, §3.4)

Breaking the 400 `constrained_json_schema @ none` records down by
corpus variant type (clean / `_synonyms` / `_distractors`):

| Variant       | n   | VJ     | SER       | Δ SER vs clean |
| ------------- | --- | ------ | --------- | -------------- |
| clean         | 240 | 100%   | **97.5%** | — (baseline)   |
| `_synonyms`   | 80  | 100%   | **85.0%** | **−12.5 pp**   |
| `_distractors`| 80  | 100%   | **90.0%** | **−7.5 pp**    |

The corpus design lands. Confound variants degrade SER as intended,
with **near-synonym field names (`_synonyms`) being the strongest
confound** — 12.5 pp worse than clean schemas at the same intervention
level. Distractor fields (extra plausible-but-wrong properties) are
intermediate. Clean schemas hit 97.5% SER under constrained decoding
alone — the verifier's recoverable headroom there is small.

Failure-mode breakdown by variant (n = 26 failed records):

| Variant       | null_emitted | schema_paraphrasing | empty_string | oneof_branch |
| ------------- | ------------ | ------------------- | ------------ | ------------ |
| clean         | 1            | 3                   | 0            | 2            |
| `_synonyms`   | 5            | 4                   | 3            | 0            |
| `_distractors`| **8 / 8**    | 0                   | 0            | 0            |

**Key observation:** distractors fail *exclusively* by null-emission —
when faced with multiple plausible fields, the model declines to guess
and emits `null` for required strings rather than paraphrasing. This is
a qualitatively different failure mode from the synonym case and has a
crisp verifier mapping: the retry message "field `X` must be of type
`string` — got `null`" tells the model exactly what to do.

Implication for the verifier's job: most of the recoverable SER lift
comes from null-emission (14 of 26 failures, 54%) and schema-
paraphrasing (7 of 26, 27%) — both squarely in the verifier's
designed-to-handle categories.

## Early Phase 4 signal (n = 36, descriptive only)

After cleanup, 36 instances of `constrained_plus_verifier @ none`
have model responses. **SER = 100%, mean retries = 0.** This is too
small to count as a pre-registered Phase 4 result, but it is
consistent with the hypothesis that the verifier closes the residual
6.5% SER gap from constrained-only — at minimum it does no harm on
the instances it has seen.

One open thread before the full rerun: mean latency on this cell is
**19,302 ms**, ~5× the `constrained_json_schema @ none` latency
(4,097 ms) despite mean_retries = 0. Possible causes (none yet
verified): tenacity backoff inflating recorded latency, longer
output tokens triggered by a different system-prompt shape, or
these 36 instances landing on schemas that happen to produce
larger outputs. To be diagnosed before the rerun so the final
latency claim is defensible.

## Gaps — what is NOT measured yet

These cells are required before the poster can claim the full
intervention stack and before the thesis Results chapter is complete:

- `prompt_only @ mid` — 116 / 800 done; needs 684 more
- `constrained_json_schema @ mid` — 3 / 800; effectively a rerun
- `constrained_plus_verifier @ none` — 36 / 800; promising but small
- `constrained_plus_verifier @ mid` — 1 / 800; effectively a rerun
- Verifier-retry counts, FP / FN, P99 latency-with-retry — depend on
  the cells above being populated at scale
- ~~Anthropic Haiku headline cell~~ ✅ **Complete (2026-05-14)** — 800
  instances × 2 methods done; central headline result is in §1.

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
