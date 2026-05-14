"""Phase 0 smoke tests — confirm the package imports and CLI is wired."""
from __future__ import annotations

from pathlib import Path

import yaml
from typer.testing import CliRunner

import schemastress
from schemastress.cli import app

runner = CliRunner()


def test_package_has_version() -> None:
    assert isinstance(schemastress.__version__, str)
    assert schemastress.__version__


def test_subpackages_import() -> None:
    import importlib

    for sub in ("decoding", "harness", "metrics", "models", "schemas", "stressors", "verifier"):
        importlib.import_module(f"schemastress.{sub}")


def test_cli_version_command() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0, result.output
    assert schemastress.__version__ in result.output


def test_headline_config_is_valid_yaml() -> None:
    config_path = Path(__file__).parent.parent / "configs" / "headline.yaml"
    assert config_path.exists()
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    assert data["experiment"]["name"] == "headline"
    assert data["corpus"]["instances_per_schema"] == 20


def test_models_config_is_valid_yaml() -> None:
    config_path = Path(__file__).parent.parent / "configs" / "models.yaml"
    assert config_path.exists()
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    roles = {m["role"] for m in data["models"]}
    assert "slm" in roles
    assert "llm_baseline" in roles


def test_cli_eval_dry_run(tmp_path: Path) -> None:
    config = tmp_path / "tiny.yaml"
    config.write_text("experiment: { name: tiny }\n", encoding="utf-8")
    result = runner.invoke(app, ["eval", "--config", str(config), "--dry-run"])
    assert result.exit_code == 0, result.output
    assert "dry-run OK" in result.output
