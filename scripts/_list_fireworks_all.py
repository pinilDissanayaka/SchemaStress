import os
import sys
from pathlib import Path

import httpx

p = Path(".env")
for line in p.read_text().splitlines():
    line = line.strip()
    if not line or line.startswith("#") or "=" not in line:
        continue
    k, _, v = line.partition("=")
    os.environ[k.strip()] = v.strip().strip('"').strip("'")

key = os.environ.get("FIREWORKS_API_KEY")
if not key:
    print("no FIREWORKS_API_KEY", file=sys.stderr)
    sys.exit(1)

r = httpx.get(
    "https://api.fireworks.ai/inference/v1/models",
    headers={"Authorization": f"Bearer {key}"},
    timeout=30.0,
)
r.raise_for_status()
for m in r.json().get("data", []):
    print(m["id"])
