from __future__ import annotations

from pathlib import Path

import typer

from schemastress import __version__

app = typer.Typer(
    name="schemastress",
    help="SchemaStress — schema-exact tool-call compliance benchmark for SLMs.",
    no_args_is_help=True,
    add_completion=False,
)


@app.command()
def version() -> None:
    """Print the SchemaStress version."""
    typer.echo(__version__)


@app.command()
def eval(
    config: Path = typer.Option(..., "--config", "-c", help="Path to experiment YAML."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Validate config without running."),
) -> None:
    """Run a SchemaStress evaluation experiment.

    Phase 0 stub — actual implementation lands in Phase 1.
    """
    if not config.exists():
        raise typer.BadParameter(f"Config not found: {config}")
    typer.echo(f"[stub] loaded config: {config}")
    if dry_run:
        typer.echo("[stub] dry-run OK")
        return
    typer.echo("[stub] eval not yet implemented — Phase 1 wires the harness.")


@app.command("list-schemas")
def list_schemas() -> None:
    """List schemas in the corpus with their instance counts."""
    from schemastress.schemas import load_corpus

    entries = load_corpus()
    if not entries:
        typer.echo("No schemas in corpus.")
        return
    for e in entries:
        typer.echo(f"{e.domain}/{e.id}  ({len(e.instances)} instances)")
    typer.echo(f"\nTotal: {len(entries)} schemas, {sum(len(e.instances) for e in entries)} instances")


@app.command()
def analyze(
    records_path: Path = typer.Option(
        Path("results/runs/pilot/records.parquet"),
        "--records-path",
        "-r",
        help="Path to records file (parquet or jsonl).",
    ),
    top_failures: int = typer.Option(
        10, "--top-failures", help="Show the top N failure-mode messages."
    ),
) -> None:
    """Print headline / per-domain / per-schema / failure-mode breakdowns."""
    from schemastress.analysis import (
        failure_modes,
        headline_metrics,
        load_records,
        per_domain_metrics,
        per_schema_metrics,
    )

    records = load_records(records_path)
    if not records:
        typer.echo(f"No records found at {records_path}")
        raise typer.Exit(code=1)

    typer.echo(f"Loaded {len(records)} records from {records_path}\n")

    typer.echo("=== HEADLINE (model x stress x method) ===")
    typer.echo(
        f"{'model':<14} {'stress':<6} {'method':<28} {'n':<4} "
        f"{'VJ':<6} {'sVJ':<6} {'SER':<6} "
        f"{'lat_med':<8} {'lat_p95':<8} {'retries':<8}"
    )
    typer.echo(
        "  (VJ=strict valid-JSON; sVJ=salvage-aware (markdown/prose stripped); "
        "lat in ms; retries=mean verifier retries)"
    )
    typer.echo("-" * 110)
    for c in headline_metrics(records):
        typer.echo(
            f"{c['model_id']:<14} {c['stress_level']:<6} {c['decoding_method']:<28} "
            f"{c['n']:<4} {c['valid_json_rate']:<6.3f} {c['salvage_valid_json_rate']:<6.3f} "
            f"{c['schema_exact_rate']:<6.3f} "
            f"{c['median_latency_ms']:<8.0f} {c['p95_latency_ms']:<8.0f} "
            f"{c['mean_verifier_retries']:<8.2f}"
        )

    typer.echo("\n=== PER DOMAIN ===")
    typer.echo(f"{'domain':<12} {'stress':<6} {'method':<28} {'n':<4} {'SER':<6}")
    typer.echo("-" * 70)
    for c in per_domain_metrics(records):
        typer.echo(
            f"{c['domain']:<12} {c['stress_level']:<6} {c['decoding_method']:<28} "
            f"{c['n']:<4} {c['schema_exact_rate']:<6.3f}"
        )

    typer.echo("\n=== PER SCHEMA ===")
    typer.echo(f"{'schema_id':<26} {'stress':<6} {'method':<28} {'n':<4} {'SER':<6}")
    typer.echo("-" * 80)
    for c in per_schema_metrics(records):
        typer.echo(
            f"{c['schema_id']:<26} {c['stress_level']:<6} {c['decoding_method']:<28} "
            f"{c['n']:<4} {c['schema_exact_rate']:<6.3f}"
        )

    typer.echo(f"\n=== TOP {top_failures} FAILURE MODES ===")
    fails = failure_modes(records, top_n=top_failures)
    if not fails:
        typer.echo("  (no failures)")
    for err, count in fails:
        typer.echo(f"  [{count}x] {err}")


@app.command("eval-pilot")
def eval_pilot(
    models_config: Path = typer.Option(
        Path("configs/models.yaml"), "--models-config", "-m", help="Models YAML."
    ),
    output_dir: Path = typer.Option(
        Path("results/runs/pilot"), "--output-dir", "-o", help="Run output directory."
    ),
    limit: int = typer.Option(
        6, "--limit", "-n", help="Cap instances per (model, method) cell. Use -1 for no cap."
    ),
    include_baseline: bool = typer.Option(
        False, "--include-baseline", help="Also call the Anthropic baseline (paid)."
    ),
    max_retries: int = typer.Option(
        2, "--max-retries", help="Max verifier retry attempts per failing call (Phase 4)."
    ),
    stress_levels: str = typer.Option(
        "none,mid",
        "--stress-levels",
        "-s",
        help="Comma-separated stress levels: none, mid, high.",
    ),
) -> None:
    """Run the pilot eval on the schema corpus.

    Writes per-call records to <output_dir>/records.jsonl (append-only,
    resumable) and a parquet snapshot to <output_dir>/records.parquet.
    Prints per-cell aggregate metrics on completion.
    """
    from schemastress.harness import run_pilot

    if not models_config.exists():
        raise typer.BadParameter(f"Models config not found: {models_config}")

    def _progress(done: int, total: int) -> None:
        typer.echo(f"  [{done}/{total}]", err=False)

    cap = None if limit < 0 else limit
    levels = [s.strip() for s in stress_levels.split(",") if s.strip()]
    result = run_pilot(
        models_config_path=models_config,
        output_dir=output_dir,
        limit=cap,
        stress_levels=levels,
        include_baseline=include_baseline,
        max_retries=max_retries,
        progress_cb=_progress,
    )

    typer.echo("\nPer-cell metrics:")
    typer.echo(
        f"{'model':<14} {'stress':<6} {'method':<28} {'n':<4} {'VJ':<6} "
        f"{'SER':<6} {'lat_ms':<8} {'retries':<8}"
    )
    typer.echo("-" * 95)
    for cell in result["cells"]:
        typer.echo(
            f"{cell['model_id']:<14} {cell['stress_level']:<6} "
            f"{cell['decoding_method']:<28} {cell['n']:<4} "
            f"{cell['valid_json_rate']:<6.3f} {cell['schema_exact_rate']:<6.3f} "
            f"{cell['mean_latency_ms']:<8.0f} {cell['mean_verifier_retries']:<8.2f}"
        )
    typer.echo(f"\nLog: {output_dir / 'records.jsonl'}")
    typer.echo(f"Parquet: {output_dir / 'records.parquet'}")
