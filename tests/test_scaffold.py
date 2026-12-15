"""Exercise the same project files as an installed user, without starting a worker."""

import sys
from pathlib import Path
from runpy import run_path

import pytest
import yaml
from typer.testing import CliRunner

from africalim.cli import app
from africalim.core.init import init
from africalim.utils.scaffold import create_project

pytestmark = pytest.mark.unit


def test_init_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    args = ["init", "--project-id", "00123", "--no-pol"]
    if sys.version_info < (3, 11):
        # The lightweight wrapper is tested separately. No runtime is needed here.
        init("00123")
    else:
        result = CliRunner().invoke(app, args)
        assert result.exit_code == 0, result.exception
    root = tmp_path / "project-00123"
    assert yaml.safe_load((root / "project.yml").read_text())["project-id"] == "00123"
    assert yaml.safe_load((root / "products.yml").read_text())["products"] == []
    for name in ("Dockerfile", ".dockerignore", "uv.lock", "wiki/index.md", "AGENTS.md", ".github/workflows/ci.yml"):
        assert (root / name).is_file()
    assert not (root / ".git").exists()
    assert not (root / ".venv").exists()
    assert not (root / "site.yml").exists()
    for path in root.rglob("*"):
        if path.is_file():
            content = path.read_text()
            for leak in ("/home/", "/scratch/", str(tmp_path), "<PROJECT_", "<PACKAGE_NAME>"):
                assert leak not in content, path
    marker = root / "project.yml"
    marker.write_text("observer changes")
    with pytest.raises(SystemExit):
        init("00123")
    assert marker.read_text() == "observer changes"


def test_init_under_src(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "src" / "other"
    root.mkdir(parents=True)
    monkeypatch.chdir(root)
    project = create_project(root, "A_07", "Example-Org")
    cab = yaml.safe_load((project / "src/project_a_07/cabs/prepare.yml").read_text())["cabs"]["prepare"]
    assert cab["command"] == "project_a_07.core.prepare.prepare"
    assert cab["image"] == "ghcr.io/example-org/project-a-07:latest"


@pytest.mark.parametrize("value", ["", "../bad", "/tmp", "a/b", ".", "a:b", "a b", "x" * 65])
def test_bad_ids(tmp_path: Path, value: str) -> None:
    with pytest.raises(ValueError):
        create_project(tmp_path, value)
    assert not list(tmp_path.iterdir())


def test_refuse_unsafe_destinations_and_pol(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        init("123", pol=True)
    with pytest.raises(ValueError):
        create_project(tmp_path, "123", "bad/owner")
    assert not list(tmp_path.iterdir())
    (tmp_path / "project-123").symlink_to(tmp_path / "missing")
    with pytest.raises(FileExistsError):
        create_project(tmp_path, "123")


def _configure(root: Path, polcal: str | None) -> None:
    project = yaml.safe_load((root / "project.yml").read_text())
    block = project["blocks"][0]
    block.update({"id": "0007", "instrument": "Array", "band": "L", "ref-ant": 0})
    block["fields"] = dict(primary="P", secondary="S", target="T", polcal=polcal)
    (root / "project.yml").write_text(yaml.safe_dump(project))
    site = yaml.safe_load((root / "site.example.yml").read_text())
    site.update({"block-id": "0007", "attempt": "a1", "reviewed": True})
    for key in ("raw-ms", "workdir", "primary-model", "secondary-model", "pfb-venv", "qc-venv"):
        site[key] = f"/worker/{key}"
    (root / "site.yml").write_text(yaml.safe_dump(site))


@pytest.mark.parametrize("polcal", [None, "C"])
def test_prepare(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, polcal: str | None) -> None:
    root = create_project(tmp_path, "123")
    monkeypatch.chdir(root)
    prepare = run_path("src/project_123/core/prepare.py")["prepare"]
    _configure(root, polcal)
    prepare()
    target = Path("runs/0007/a1")
    assert (target / "flagging/calibrator.yml").is_file()
    recipe = yaml.safe_load((target / "recipe.yml").read_text())["reduction"]
    steps = recipe["steps"]
    assert ("split-polcal" in steps) == ("flag-save-polcal" in steps) == bool(polcal)
    assert all(step["skip"] is True for step in steps.values())
    assert recipe["inputs"]["raw-ms"]["writable"] is False
    order = list(steps)
    assert order.index("flag-save-primary") < order.index("flag-primary")
    assert order.index("deconv-target") < order.index("degrid-target") < order.index("selfcal-target")
    assert order.index("selfcal-target") < order.index("image-target-sc1")
    assert steps["image-target-sc1"]["params"]["weight-column"] == "WEIGHT_SPECTRUM_SC1"
    with pytest.raises(ValueError, match="new attempt"):
        prepare()


@pytest.mark.parametrize(
    ("file", "before", "after", "error"),
    [
        ("site.yml", "reviewed: true", "reviewed: false", "Review"),
        ("site.yml", "a1", "../a1", "Invalid attempt"),
        ("site.yml", "/worker/raw-ms", "relative.ms", "absolute worker"),
        ("project.yml", "target: T", "target: null", "target"),
        ("recipes/stages/target.yml", "secondary.qc/G", "wrong.qc/G", "missing gain"),
        ("recipes/stages/target.yml", "WEIGHT_SPECTRUM_1GC", "WEIGHT_SPECTRUM", "fresh columns"),
        ("recipes/stages/imaging.yml", "WEIGHT_SPECTRUM_ROUND", "WEIGHT_SPECTRUM", "data and weights"),
        ("recipes/stages/selfcal.yml", "_main.mds", "_other.mds", "component model"),
        ("recipes/stages/setup.yml", "as_split", "missing", "flag backup"),
    ],
)
def test_invalid_attempt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, file: str, before: str, after: str, error: str
) -> None:
    root = create_project(tmp_path, "123")
    monkeypatch.chdir(root)
    _configure(root, None)
    path = Path(file)
    path.write_text(path.read_text().replace(before, after))
    with pytest.raises(ValueError, match=error):
        run_path("src/project_123/core/prepare.py")["prepare"]()
    assert not Path("runs/0007").exists()
