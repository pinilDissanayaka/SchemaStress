"""Descriptive corpus-composition plots.

Generates 4 PNGs under results/corpus/ showing what is IN the SchemaStress
corpus. These are descriptive, NOT measured findings — no API calls have
been made yet. Phase 2 baseline plots will replace/augment these.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

CORPUS = Path(__file__).resolve().parent.parent / "src" / "schemastress" / "schemas" / "corpus"
OUT = Path(__file__).resolve().parent.parent / "results" / "corpus"
OUT.mkdir(parents=True, exist_ok=True)


def classify(schema_id: str) -> str:
    if schema_id.endswith("_synonyms"):
        return "confound: synonyms"
    if schema_id.endswith("_distractors"):
        return "confound: distractors"
    # Heuristics for base 3
    s = SCHEMAS[schema_id]
    props = s.get("properties", {})
    has_oneof = any("oneOf" in v for v in props.values() if isinstance(v, dict))
    has_nested = any(isinstance(v, dict) and v.get("type") == "object" for v in props.values())
    has_enum = any(isinstance(v, dict) and "enum" in v for v in props.values())
    if has_oneof:
        return "base: discriminated union"
    if has_nested or has_enum:
        return "base: nested + enum"
    return "base: flat"


def count_required(schema: dict) -> int:
    return len(schema.get("required", []))


def count_enum_values(schema: dict) -> int:
    """Total enum values across all top-level properties (incl. nested one level)."""
    total = 0
    for v in schema.get("properties", {}).values():
        if not isinstance(v, dict):
            continue
        if "enum" in v:
            total += len(v["enum"])
        if v.get("type") == "object":
            for vv in v.get("properties", {}).values():
                if isinstance(vv, dict) and "enum" in vv:
                    total += len(vv["enum"])
        if "oneOf" in v:
            for arm in v["oneOf"]:
                for vv in arm.get("properties", {}).values():
                    if isinstance(vv, dict) and "enum" in vv:
                        total += len(vv["enum"])
    return total


def has_feature(schema: dict, feature: str) -> bool:
    blob = json.dumps(schema)
    if feature == "oneOf":
        return '"oneOf"' in blob
    if feature == "enum":
        return '"enum"' in blob
    if feature == "format:date-time":
        return '"date-time"' in blob
    if feature == "format:email":
        return '"email"' in blob
    if feature == "pattern":
        return '"pattern"' in blob
    if feature == "nested object":
        for v in schema.get("properties", {}).values():
            if isinstance(v, dict) and v.get("type") == "object":
                return True
        return False
    if feature == "array":
        for v in schema.get("properties", {}).values():
            if isinstance(v, dict) and v.get("type") == "array":
                return True
        return False
    return False


SCHEMAS: dict[str, dict] = {}
DOMAINS: dict[str, list[str]] = defaultdict(list)
for sp in sorted(CORPUS.glob("*/*.json")):
    SCHEMAS[sp.stem] = json.loads(sp.read_text(encoding="utf-8"))
    DOMAINS[sp.parent.name].append(sp.stem)

TYPES = [
    "base: flat",
    "base: nested + enum",
    "base: discriminated union",
    "confound: synonyms",
    "confound: distractors",
]
COLORS = {
    "base: flat":              "#4C78A8",
    "base: nested + enum":     "#54A24B",
    "base: discriminated union": "#F58518",
    "confound: synonyms":      "#E45756",
    "confound: distractors":   "#B279A2",
}

# ---------- Figure 1: schemas per domain, stacked by type ----------
fig, ax = plt.subplots(figsize=(10, 5.5))
domains = sorted(DOMAINS)
bottom = [0] * len(domains)
for t in TYPES:
    counts = [
        sum(1 for sid in DOMAINS[d] if classify(sid) == t)
        for d in domains
    ]
    ax.bar(domains, counts, bottom=bottom, label=t, color=COLORS[t], edgecolor="white")
    bottom = [b + c for b, c in zip(bottom, counts)]
ax.set_ylabel("Schemas")
ax.set_title("SchemaStress corpus — schemas per domain by type (descriptive, pre-baseline)")
ax.set_ylim(0, 6)
ax.legend(loc="upper right", fontsize=9, framealpha=0.95)
ax.grid(axis="y", linestyle=":", alpha=0.4)
plt.xticks(rotation=20, ha="right")
plt.tight_layout()
fig.savefig(OUT / "01_schemas_per_domain.png", dpi=150)
plt.close(fig)

# ---------- Figure 2: required-fields distribution by schema type ----------
by_type_required: dict[str, list[int]] = defaultdict(list)
for sid, schema in SCHEMAS.items():
    by_type_required[classify(sid)].append(count_required(schema))

fig, ax = plt.subplots(figsize=(10, 5.5))
positions = range(len(TYPES))
data = [by_type_required[t] for t in TYPES]
bp = ax.boxplot(
    data,
    positions=positions,
    widths=0.55,
    patch_artist=True,
    medianprops={"color": "black", "linewidth": 1.5},
)
for patch, t in zip(bp["boxes"], TYPES):
    patch.set_facecolor(COLORS[t])
    patch.set_alpha(0.85)
ax.set_xticks(list(positions))
ax.set_xticklabels(TYPES, rotation=15, ha="right")
ax.set_ylabel("Required top-level fields")
ax.set_title("Schema complexity — required-field count by schema type")
ax.grid(axis="y", linestyle=":", alpha=0.4)
plt.tight_layout()
fig.savefig(OUT / "02_required_fields_by_type.png", dpi=150)
plt.close(fig)

# ---------- Figure 3: enum-value count, base vs confound ----------
enum_counts_by_type: dict[str, list[int]] = defaultdict(list)
for sid, schema in SCHEMAS.items():
    enum_counts_by_type[classify(sid)].append(count_enum_values(schema))

fig, ax = plt.subplots(figsize=(10, 5.5))
xs = list(range(len(TYPES)))
means = [
    (sum(enum_counts_by_type[t]) / len(enum_counts_by_type[t])) if enum_counts_by_type[t] else 0
    for t in TYPES
]
ax.bar(xs, means, color=[COLORS[t] for t in TYPES], edgecolor="white")
for i, t in enumerate(TYPES):
    vals = enum_counts_by_type[t]
    ax.scatter([i] * len(vals), vals, color="black", alpha=0.5, s=20, zorder=3)
ax.set_xticks(xs)
ax.set_xticklabels(TYPES, rotation=15, ha="right")
ax.set_ylabel("Total enum values across schema")
ax.set_title("Enum density by schema type — confound:distractors deliberately inflated")
ax.grid(axis="y", linestyle=":", alpha=0.4)
plt.tight_layout()
fig.savefig(OUT / "03_enum_density_by_type.png", dpi=150)
plt.close(fig)

# ---------- Figure 4: feature coverage across the 40 schemas ----------
features = [
    "nested object",
    "oneOf",
    "enum",
    "array",
    "format:date-time",
    "format:email",
    "pattern",
]
coverage = [sum(1 for s in SCHEMAS.values() if has_feature(s, f)) for f in features]

fig, ax = plt.subplots(figsize=(10, 5.5))
bars = ax.barh(features, coverage, color="#4C78A8", edgecolor="white")
for bar, val in zip(bars, coverage):
    ax.text(val + 0.3, bar.get_y() + bar.get_height() / 2,
            f"{val}/40", va="center", fontsize=9)
ax.set_xlim(0, 42)
ax.set_xlabel("Schemas using feature (out of 40)")
ax.set_title("JSON-Schema feature coverage across the corpus")
ax.grid(axis="x", linestyle=":", alpha=0.4)
plt.tight_layout()
fig.savefig(OUT / "04_feature_coverage.png", dpi=150)
plt.close(fig)

print(f"Wrote 4 PNGs to {OUT}")
for p in sorted(OUT.glob("*.png")):
    print(" -", p.name)

# Sanity print: corpus shape
print("\nCorpus shape:")
print(f"  domains:  {len(domains)}")
print(f"  schemas:  {len(SCHEMAS)}")
total_instances = 0
for sp in sorted(CORPUS.glob("*/*.jsonl")):
    total_instances += sum(1 for ln in sp.read_text(encoding="utf-8").splitlines() if ln.strip())
print(f"  instances: {total_instances}")
type_counts = Counter(classify(sid) for sid in SCHEMAS)
for t in TYPES:
    print(f"  {t:<28} {type_counts[t]}")
