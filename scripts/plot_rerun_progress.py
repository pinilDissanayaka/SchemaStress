"""Live progress plot for the mid-stress rerun.

Reads results/runs/headline/records.jsonl, groups by (decoding_method,
stress_level), and plots cumulative record count over time. Saves PNG
to results/figures/rerun_progress.png and prints a text summary.
"""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

RECORDS = Path("results/runs/headline/records.jsonl")
OUT_FULL = Path("results/figures/rerun_progress.png")
OUT_LIVE = Path("results/figures/rerun_progress_live.png")
TARGET_PER_CELL = 400
LIVE_HOURS = 12

CELLS = [
    ("prompt_only", "none"),
    ("prompt_only", "mid"),
    ("constrained_json_schema", "none"),
    ("constrained_json_schema", "mid"),
    ("constrained_plus_verifier", "none"),
    ("constrained_plus_verifier", "mid"),
]


def _parse_ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def main() -> None:
    if not RECORDS.exists():
        raise SystemExit(f"no records at {RECORDS}")

    per_cell: dict[tuple[str, str], list[datetime]] = defaultdict(list)
    for line in RECORDS.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("model_id") != "llama-3.1-8b":
            continue
        if r.get("error") and not r.get("raw_response"):
            continue
        key = (r["decoding_method"], r.get("stress_level", "none"))
        per_cell[key].append(_parse_ts(r["timestamp"]))

    for k in per_cell:
        per_cell[k].sort()

    colors = plt.get_cmap("tab10").colors
    now = datetime.now(timezone.utc)
    live_cutoff = now.timestamp() - LIVE_HOURS * 3600

    for out_path, ts_filter, title_suffix, fmt in [
        (OUT_FULL, None, "full history", "%m-%d %H:%M"),
        (OUT_LIVE, live_cutoff, f"last {LIVE_HOURS}h", "%H:%M"),
    ]:
        fig, ax = plt.subplots(figsize=(11, 6))
        any_data = False
        for i, key in enumerate(CELLS):
            ts_all = per_cell.get(key, [])
            if ts_filter is not None:
                ts_view = [t for t in ts_all if t.timestamp() >= ts_filter]
                if not ts_view:
                    continue
                base = len(ts_all) - len(ts_view)
                y = list(range(base + 1, len(ts_all) + 1))
                ts_plot = ts_view
            else:
                ts_plot = ts_all
                y = list(range(1, len(ts_all) + 1))
            if not ts_plot:
                continue
            any_data = True
            ax.plot(ts_plot, y, marker=".", markersize=4, linewidth=1.4,
                    color=colors[i % len(colors)],
                    label=f"{key[0]} @ {key[1]}  n={len(ts_all)}")

        if not any_data:
            plt.close(fig)
            continue
        ax.axhline(TARGET_PER_CELL, color="gray", linestyle="--", linewidth=0.7,
                   label=f"target n={TARGET_PER_CELL}")
        ax.set_xlabel("timestamp (UTC)")
        ax.set_ylabel("cumulative records")
        ax.set_title(f"SchemaStress mid-stress rerun — {title_suffix}")
        ax.legend(loc="upper left", fontsize=8)
        ax.grid(True, alpha=0.3)
        ax.xaxis.set_major_formatter(mdates.DateFormatter(fmt))
        fig.autofmt_xdate()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.tight_layout()
        fig.savefig(out_path, dpi=110)
        plt.close(fig)
        print(f"saved {out_path}")
    print()
    print(f"{'method':<28} {'stress':<5} {'n':>5} {'target':>6}  {'first':<20} {'last':<20}")
    print("-" * 92)
    for key in CELLS:
        ts = per_cell.get(key, [])
        if not ts:
            print(f"{key[0]:<28} {key[1]:<5} {0:>5} {TARGET_PER_CELL:>6}  (none)")
            continue
        first = ts[0].strftime("%Y-%m-%d %H:%M:%S")
        last = ts[-1].strftime("%Y-%m-%d %H:%M:%S")
        print(f"{key[0]:<28} {key[1]:<5} {len(ts):>5} {TARGET_PER_CELL:>6}  {first}  {last}")

    recent = sorted(
        t for ts in per_cell.values() for t in ts if (now - t).total_seconds() < 900
    )
    if len(recent) >= 2:
        span_s = (recent[-1] - recent[0]).total_seconds()
        rate = len(recent) / span_s * 60 if span_s > 0 else 0
        print(f"\nlast-15-min rate: {rate:.2f} records/min ({len(recent)} records)")


if __name__ == "__main__":
    main()
