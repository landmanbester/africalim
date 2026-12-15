"""Packaging and container dispatch work without native dependencies."""

import sys
from importlib.metadata import requires
from pathlib import Path
from unittest.mock import patch

import pytest
from hip_cargo.utils.config import get_container_run_args
from packaging.requirements import Requirement
from typer.testing import CliRunner

from africalim.cli import app

pytestmark = pytest.mark.unit


def test_install_modes() -> None:
    """Check the installed metadata that hip-cargo uses for preflight."""
    requirements = [Requirement(line) for line in requires("africalim") or ()]

    def packages(python: str, extra: str) -> set[str]:
        env = {"python_version": python, "python_full_version": python + ".0", "extra": extra}
        return {req.name for req in requirements if req.marker is None or req.marker.evaluate(env)}

    base = {"hip-cargo", "typer"}
    assert packages("3.10", "") == packages("3.11", "") == base
    assert packages("3.10", "full") == base
    assert {"pydantic-ai", "gitpython", "tomli-w"} <= packages("3.11", "full")


@pytest.mark.skipif(sys.version_info >= (3, 11), reason="3.10 is always lightweight")
@pytest.mark.parametrize(
    "args",
    [
        ["init", "--project-id", "123", "--no-pol"],
        ["config", "path"],
        ["config", "show"],
        ["config", "set", "--key", "model.default_model", "--value", "test"],
        ["export"],
        ["janskie", "--question", "offline"],
    ],
)
def test_lightweight_dispatch(args: list[str]) -> None:
    """Auto falls back before any core import. Native must surface the preflight error."""
    runner = CliRunner()
    with patch("hip_cargo.utils.runner.run_in_container") as dispatch:
        result = runner.invoke(app, args)
        assert result.exit_code == 0, result.exception
        dispatch.assert_called_once()
        assert dispatch.call_args.args[0].__name__ == "_".join(args[:2] if args[0] == "config" else args[:1])
        result = runner.invoke(app, [*args, "--backend", "native"])
        assert isinstance(result.exception, ImportError)
        assert "africalim[full]" in str(result.exception)
        dispatch.assert_called_once()


@pytest.mark.parametrize("runtime", ["docker", "podman"])
def test_container_state_mounts(runtime: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Mount only the application's state and cached corpus, keeping key values off argv."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret-test-key")
    corpus = tmp_path / ".cache/africalim/corpus"
    corpus.mkdir(parents=True)
    args = get_container_run_args("africalim", runtime)
    for directory in (tmp_path / "config/africalim", tmp_path / "data/africalim"):
        assert directory.is_dir()
        assert f"{directory}:{directory}:rw" in args
    assert f"{corpus}:{corpus}:ro" in args
    assert "secret-test-key" not in " ".join(args)
