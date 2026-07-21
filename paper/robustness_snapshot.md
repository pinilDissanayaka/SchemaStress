# Pre-registered robustness checks

Source: 3592 records (post-§4.1 exclusion).

## Leave-one-domain-out for H1 (constrained > prompt-only)

Pre-registration §3.5 threshold: the claim survives only if every leave-one-out p-value stays below alpha = 0.05.

### Llama-3.1-8B

| Dropped domain | n_constr | SER_constr | n_prompt | SER_prompt | z | p (one-sided) | survives? |
|----------------|----------|------------|----------|------------|---|---------------|-----------|
| -calendar | 350 | 92.6% | 350 | 0.0% | 24.56 | 1.69e-133 | YES |
| -crud_records | 350 | 93.1% | 350 | 0.0% | 24.70 | 5.16e-135 | YES |
| -devices | 350 | 93.1% | 350 | 0.0% | 24.70 | 5.16e-135 | YES |
| -files | 350 | 93.1% | 350 | 0.0% | 24.70 | 5.16e-135 | YES |
| -geo | 350 | 92.6% | 350 | 0.0% | 24.56 | 1.69e-133 | YES |
| -messaging | 350 | 94.3% | 350 | 0.0% | 24.99 | 4.29e-138 | YES |
| -payments | 350 | 94.3% | 350 | 0.0% | 24.99 | 4.29e-138 | YES |
| -search | 350 | 94.9% | 350 | 0.0% | 25.13 | 1.17e-139 | YES |

### Claude Haiku 4.5

| Dropped domain | n_constr | SER_constr | n_prompt | SER_prompt | z | p (one-sided) | survives? |
|----------------|----------|------------|----------|------------|---|---------------|-----------|
| -calendar | 350 | 79.1% | 350 | 0.0% | 21.41 | 5.38e-102 | YES |
| -crud_records | 350 | 79.1% | 350 | 0.0% | 21.41 | 5.38e-102 | YES |
| -devices | 350 | 79.1% | 350 | 0.0% | 21.41 | 5.38e-102 | YES |
| -files | 350 | 79.1% | 350 | 0.0% | 21.41 | 5.38e-102 | YES |
| -geo | 350 | 79.1% | 350 | 0.0% | 21.41 | 5.38e-102 | YES |
| -messaging | 350 | 79.1% | 350 | 0.0% | 21.41 | 5.38e-102 | YES |
| -payments | 350 | 79.1% | 350 | 0.0% | 21.41 | 5.38e-102 | YES |
| -search | 350 | 80.0% | 350 | 0.0% | 21.60 | 8.51e-104 | YES |

## Salvage attribution

### Salvage attribution on Llama prompt_only @ none

- Strict valid-JSON:    351/400 = 87.8%
- Salvage-aware VJ:     385/400 = 96.2% (+8.5 pp)
- Schema-exact (strict): 0/400 = 0.0%

Interpretation: salvage-aware reporting lifts VJ by 8.5 pp but does not change SER. The headline finding does NOT rely on JSON salvage — schema-exactness still requires correct field names, which neither markdown-stripping nor span-extraction provides.
