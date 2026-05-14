# SchemaStress Corpus — Authoring Spec

This file is the contract for authoring schema/instance files under
`src/schemastress/schemas/corpus/<domain>/`. It is consumed by per-domain
authoring agents. Worked examples already exist in
`src/schemastress/schemas/corpus/calendar/` and
`src/schemastress/schemas/corpus/search/` — read those before authoring.

## Why this exists

SchemaStress is a BSc Honours thesis evaluating schema-compliance of small
language models (specifically Llama-3.1-8B-Instant on Groq) doing tool
calls. The corpus is the load-bearing artifact: 8 domains × 5 schemas × 10
instances = 400 evaluation items. Schema *quality* matters more than
*quantity* — bad schemas will produce noisy, indefensible results.

## File layout

```
src/schemastress/schemas/corpus/<domain>/
  <schema_id>.json         # Draft 2020-12 JSON Schema
  <schema_id>.jsonl        # 10 ground-truth instances (one JSON object per line)
```

`<schema_id>` should be `<domain>_<operation>`, e.g. `payments_charge`,
`messaging_send`. Confound variants append `_synonyms` or `_distractors`,
e.g. `payments_charge_synonyms`.

## Schema file format (strict)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "<schema_id>",
  "title": "<schema_id>",
  "description": "<one-sentence purpose, optionally noting the structural feature>",
  "type": "object",
  "properties": { ... },
  "required": [ ... ],
  "additionalProperties": false
}
```

Hard rules:
- `additionalProperties: false` at every object level (top-level AND every nested object).
- Draft 2020-12 `$schema` URL exactly as shown.
- No `$ref` cycles, no recursion. Bounded `oneOf` (≤ 4 arms).
- `enum` fields: 3–5 plausible values.
- String formats: use `"date-time"`, `"email"`, `"uri"` where appropriate.
- Numeric bounds: explicit `minimum`/`maximum` on every numeric field.
- Discriminated unions: use a `const` field (typically named `field`, `mode`,
  `action`, `op`) as the discriminator inside each `oneOf` arm.

## Instance file format

Each line is one JSON object:

```json
{"id": "<schema_id>_001", "schema_id": "<schema_id>", "user_query": "<English request>", "ground_truth": { ... }}
```

Hard rules:
- 10 instances per schema, IDs zero-padded `001..010`.
- `ground_truth` MUST validate against the schema (no missing required
  fields, no extra fields beyond `additionalProperties`).
- `user_query` is varied natural-language English with realistic phrasing.
- Vary edge cases across the 10 instances: minimum/maximum numeric values,
  optional fields present in some / absent in others, every enum value
  exercised at least once where possible, varied string contents.
- Dates: use today (2026-05-13) or near-future dates.
- The instances should be authored as if a user actually said them — don't
  use placeholders like "foo" or "test".

## The 5-schema pattern per domain

Each domain needs **3 base schemas + 2 confound variants**.

### Base 1 — Flat
Primitive-typed args only, no nesting.
Reference: `src/schemastress/schemas/corpus/search/search_basic.json`.

### Base 2 — Nested + enum
One nested object property plus an enum field somewhere.
Reference: `src/schemastress/schemas/corpus/calendar/calendar_find_event.json`
or `src/schemastress/schemas/corpus/search/search_filtered.json`.

### Base 3 — Discriminated union
A `oneOf` field with arms discriminated by a `const`.
Reference: `src/schemastress/schemas/corpus/calendar/calendar_update_event.json`
or `src/schemastress/schemas/corpus/search/search_typed.json`.

### Confound 1 — Near-synonym fields (`*_synonyms`)
Take one of the base schemas and rename fields to plausible near-synonyms
(e.g., `title`→`subject`, `recipient`→`addressee`, `query`→`search_term`,
`amount`→`value`, `path`→`location`). The user query continues using the
original natural-language phrasing; the model must map English to the
renamed schema fields. Include at least one pair of fields with
**overlapping semantic meaning** where only one is the right slot for a
given user query (e.g., both `subject` and `topic` exist; user says "about
X" — does that go in subject or topic? Make one of them required and the
other optional, so the schema disambiguates if read carefully).

### Confound 2 — Distractor enums / overlapping required (`*_distractors`)
Take one of the base schemas and:
- Expand an enum to 5+ values where several look plausible for a single
  user query but only one is correct (e.g., `priority: [low, normal, high,
  urgent, critical]` — user says "important" — which one?).
- AND/OR add a second required field whose meaning overlaps the first
  (e.g., `category` and `tag` both required, user query mentions one term —
  pick the right slot).

The point of confound variants is to **stress the model's grounding from
natural language to schema field selection**, not to be malicious or
ambiguous. There should always be a defensible correct answer.

## Worked example — calendar_create_event

`calendar_create_event.json`:
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "calendar_create_event",
  "title": "calendar_create_event",
  "description": "Create a calendar event. Includes a string-array attendee list with format constraints.",
  "type": "object",
  "properties": {
    "title": {"type": "string", "minLength": 1},
    "start_iso8601": {"type": "string", "format": "date-time"},
    "end_iso8601": {"type": "string", "format": "date-time"},
    "attendees": {"type": "array", "items": {"type": "string", "format": "email"}, "uniqueItems": true}
  },
  "required": ["title", "start_iso8601", "end_iso8601"],
  "additionalProperties": false
}
```

`calendar_create_event.jsonl` (first 3 of 10):
```
{"id": "calendar_create_event_001", "schema_id": "calendar_create_event", "user_query": "Schedule a meeting titled 'Thesis sync' on 2026-06-01 from 10:00 to 11:00 local time, invite ishanka@sab.ac.lk.", "ground_truth": {"title": "Thesis sync", "start_iso8601": "2026-06-01T10:00:00", "end_iso8601": "2026-06-01T11:00:00", "attendees": ["ishanka@sab.ac.lk"]}}
{"id": "calendar_create_event_002", "schema_id": "calendar_create_event", "user_query": "Create event 'Dentist appointment' on 2026-05-20 from 14:30 to 15:00, no attendees.", "ground_truth": {"title": "Dentist appointment", "start_iso8601": "2026-05-20T14:30:00", "end_iso8601": "2026-05-20T15:00:00"}}
{"id": "calendar_create_event_003", "schema_id": "calendar_create_event", "user_query": "Book 'Team standup' for tomorrow 09:00 to 09:15 with alice@example.com, bob@example.com.", "ground_truth": {"title": "Team standup", "start_iso8601": "2026-05-14T09:00:00", "end_iso8601": "2026-05-14T09:15:00", "attendees": ["alice@example.com", "bob@example.com"]}}
```

## Validation before you finish

Run this from repo root to confirm every instance validates against its schema:

```powershell
python -c "import json, jsonschema; from pathlib import Path; d=Path('src/schemastress/schemas/corpus/<DOMAIN>'); [jsonschema.validate(json.loads(line)['ground_truth'], json.loads((d/(p.stem+'.json')).read_text(encoding='utf-8'))) for p in d.glob('*.jsonl') for line in p.read_text(encoding='utf-8').splitlines() if line.strip()]; print('OK')"
```

If anything raises, fix the instance OR the schema until `OK` prints.

## Deliverable per domain

- 5 `.json` files + 5 `.jsonl` files (50 instances total) under
  `src/schemastress/schemas/corpus/<domain>/`.
- All schemas valid Draft 2020-12.
- All instances validate against their schemas.
- Return a brief report: file list, any decisions you made about the
  confound variants, any validation issues you hit and how you resolved them.
