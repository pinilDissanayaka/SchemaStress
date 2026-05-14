"""List Groq models matching the SchemaStress shortlist families.

Queries Groq's OpenAI-compatible /v1/models endpoint and prints any
model whose ID contains 'llama', 'qwen', 'gemma', or 'mistral'.

Setup:
    1. Register at https://console.groq.com (free tier; no card required).
    2. Add to .env:
           GROQ_API_KEY=your_key_here
    3. Run: python scripts/list_groq_models.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DOTENV_PATH = REPO_ROOT / ".env"

FAMILIES = ("llama", "qwen", "gemma", "mistral")


def _load_dotenv() -> None:
    if not DOTENV_PATH.exists():
        return
    for raw_line in DOTENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def main() -> int:
    _load_dotenv()
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        print("ERROR: GROQ_API_KEY not set", file=sys.stderr)
        return 1

    import httpx

    resp = httpx.get(
        "https://api.groq.com/openai/v1/models",
        headers={"Authorization": f"Bearer {key}"},
        timeout=30.0,
    )
    resp.raise_for_status()
    payload = resp.json()
    raw_list = payload if isinstance(payload, list) else payload.get("data", [])
    ids = sorted(m["id"] for m in raw_list if isinstance(m, dict) and "id" in m)

    print(f"Total models visible to this key: {len(ids)}\n")

    for fam in FAMILIES:
        matches = [mid for mid in ids if fam in mid.lower()]
        # Drop frontier-size models (Groq sometimes hosts 70B/120B/MoE)
        small = [
            mid for mid in matches
            if not any(big in mid.lower() for big in ("70b", "405b", "120b", "mixtral", "32b"))
        ]
        print(f"--- {fam} (~<=10B, {len(small)} matches) ---")
        for mid in small:
            print(f"  {mid}")
        print()

    print("--- full catalog ---")
    for mid in ids:
        print(f"  {mid}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
