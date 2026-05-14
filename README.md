# SchemaStress

Schema-exact tool-call compliance benchmark for Small Language Models.

Companion code for the BSc Honours thesis *Enhancing Schema Compliance in Small
Language Models for Robust Agentic Tool Interactions* (Sabaragamuwa University
of Sri Lanka, 2026), supervised by Dr. UAP Ishanka.

## What it does

Measures how reliably an LLM/SLM emits tool calls that exactly match a target
JSON-Schema under realistic stressors (long contexts, noisy returns, conflicting
schemas, multi-turn correction). Three layers are reported separately:

1. **Valid-JSON** — output parses as JSON.
2. **Schema-Exact Rate (SER)** — JSON-Schema validates, correct `tool_name`,
   all required arguments present and well-typed.
3. **Semantic adequacy** — argument values match the ground-truth equivalence class.

Plus systems metrics: crash-avoid rate, recovery steps, latency tails,
cost per 1k successful calls.

## Status

Phase 0 (scaffolding). Phase 1 (harness + schema corpus) is next.

## Quickstart

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .[dev]
pytest -q
schemastress version
schemastress eval --config configs/headline.yaml --dry-run
```

## Layout

```
src/schemastress/   package — harness, schemas, verifier, decoding, metrics, models
configs/            experiment + model YAMLs
tests/              CI fixtures (metric math + smoke tests)
results/            run outputs (parquet, JSON, plots) — git-ignored
paper/              thesis + poster sources
docs/               proposal + slides
```

## License

MIT — see [LICENSE](LICENSE).
