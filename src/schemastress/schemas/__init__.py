"""Schema corpus loader.

Each domain lives in a subdirectory under `corpus/`. A schema is a JSON file
`<id>.json`; the matching instances are at `<id>.jsonl` (one JSON record per
line). `load_corpus()` returns a list of `SchemaEntry` objects pairing them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CORPUS_DIR: Path = Path(__file__).parent / "corpus"


@dataclass(frozen=True)
class Instance:
    id: str
    schema_id: str
    user_query: str
    ground_truth: dict[str, Any]


@dataclass(frozen=True)
class SchemaEntry:
    id: str
    domain: str
    schema: dict[str, Any]
    instances: list[Instance]


def load_corpus(corpus_dir: Path | None = None) -> list[SchemaEntry]:
    """Load all (schema, instances) pairs under `corpus_dir`.

    Schemas are detected by the `.json` extension; instances are read from
    the sibling `.jsonl`. Missing instance files are tolerated (entry will
    have an empty `instances` list) so a schema can be added before its
    instances are written.
    """
    root = corpus_dir or CORPUS_DIR
    if not root.exists():
        return []
    entries: list[SchemaEntry] = []
    for schema_path in sorted(root.glob("*/*.json")):
        schema_id = schema_path.stem
        domain = schema_path.parent.name
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        instances_path = schema_path.with_suffix(".jsonl")
        instances: list[Instance] = []
        if instances_path.exists():
            for line in instances_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                instances.append(
                    Instance(
                        id=rec["id"],
                        schema_id=rec["schema_id"],
                        user_query=rec["user_query"],
                        ground_truth=rec["ground_truth"],
                    )
                )
        entries.append(
            SchemaEntry(id=schema_id, domain=domain, schema=schema, instances=instances)
        )
    return entries
