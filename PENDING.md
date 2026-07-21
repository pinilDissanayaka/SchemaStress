# SchemaStress — Pending to Thesis Submission

Living checklist. Tick items as they land. Last updated: 2026-07-18.

## Data collection (COMPLETE — 2026-07-21)
- [x] `constrained_json_schema @ mid` → 400/400
- [x] `constrained_plus_verifier @ mid` → 400/400

_All headline cells now full. Final push used a fresh Groq free-tier account key
(swapped into `.env`) to get past the daily-quota wall — note for Methods/repro:
data was collected across >1 free-tier account, all `llama-3.1-8b-instant`._

_Resume command (if a cell ever needs topping up again):_
`.venv/Scripts/schemastress.exe eval-pilot -o results/runs/headline -s mid --limit -1 --max-retries 2`

## Analysis (COMPLETE — 2026-07-21)
- [x] Dedup records (`scripts/dedup_records.py`) — 3736→2400 rows; parquet refreshed
- [x] Re-run mixed-effects + robustness (`run_mixed_effects.py`, `run_robustness.py`)
- [x] Regenerate figures (`plot_findings.py`) — 6 headline PNGs
- [x] Update snapshot files (inference / mixed_effects / verifier_latency / robustness)

## Writing
- [x] Ch.1 Intro — drafted 2026-07-21 (`paper/INTRODUCTION_CHAPTER.md`)
- [x] Ch.2 Related Work — drafted 2026-07-21 (`paper/RELATED_WORK_CHAPTER.md`); reuses proposal's 27 refs
- [x] Ch.3 Methodology — drafted 2026-07-21 (`paper/METHODOLOGY_CHAPTER.md`); includes §3.9 Deviations from pre-registration
- [x] Abstract — drafted 2026-07-21 (`paper/ABSTRACT.md`)
- [x] Conclusion — drafted 2026-07-21 (`paper/CONCLUSION_CHAPTER.md`, Ch.6)
- [x] Ch.4 Results — reconciled against final numbers (2026-07-21; added §4.3.4 RQ1×RQ2 interaction)
- [x] Ch.5 Discussion — reconciled against final numbers (2026-07-21)
- [x] Poster — final number refresh (2026-07-21)
- [x] FINDINGS.md — cycle-4 data-complete block added

## Submission
- [x] One-command reproduction check + README — `scripts/reproduce.py` (--check passes); raw records committed; README rewritten (2026-07-21)
- [ ] Format to university template
- [ ] Supervisor review (Dr. Ishanka)
- [ ] Public repo + `v1.0` tag + Zenodo DOI
