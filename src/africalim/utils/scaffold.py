"""Compose the offline reduction profile from installed hip-cargo and africalim resources."""

import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from hip_cargo.core.generate_cabs import generate_cabs
from hip_cargo.templates import TEMPLATES_DIR

PROFILE = Path(__file__).resolve().parents[1] / "scaffold"

# hip_cargo.core.init.init also installs dependencies and commits the tree.
# Use its shipped templates directly so creation needs neither git nor a network.
HIP_FILES = {
    "Dockerfile": "Dockerfile",
    "gitignore": ".gitignore",
    "python-version": ".python-version",
    "pre-commit-config.yaml": ".pre-commit-config.yaml",
    "dependabot.yml": ".github/dependabot.yml",
    "workflows/ci.yml": ".github/workflows/ci.yml",
    "test_extras.py": "tests/test_extras.py",
    "test_roundtrip.py": "tests/test_roundtrip.py",
    "cli_multi.py": "src/<PACKAGE_NAME>/cli/__init__.py",
    "onboard_cli.py": "src/<PACKAGE_NAME>/cli/prepare.py",
}


def create_project(parent: Path, project_id: str, github_user: str | None = None) -> Path:
    """Populate a fresh directory, leaving existing files and symlinks untouched."""
    if not re.fullmatch(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*", project_id) or len(project_id) > 64:
        raise ValueError("Use a project ID of up to 64 letters or digits separated by hyphens or underscores.")
    if github_user is not None and not re.fullmatch(r"[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*", github_user):
        raise ValueError("Invalid GitHub owner.")
    target = parent / f"project-{project_id}"
    if target.exists() or target.is_symlink():
        raise FileExistsError(f"{target.name} already exists. No files changed.")

    name = target.name.lower().replace("_", "-")
    package = name.replace("-", "_")
    registry = f"ghcr.io/{github_user.lower()}" if github_user else "localhost"
    image = f"{registry}/{name}:latest"
    values = {
        "<PROJECT_ID>": project_id,
        "<PROJECT_NAME>": name,
        "<PACKAGE_NAME>": package,
        "<CLI_COMMAND>": name,
        "<IMAGE>": image,
        "<DESCRIPTION>": f"Stokes I reduction for project {project_id}.",
        "<DEFAULT_BRANCH>": "main",
    }

    def render(text: str) -> str:
        for key, value in values.items():
            text = text.replace(key, value)
        return text

    with TemporaryDirectory(dir=parent, prefix=".africalim-") as tmp:
        root = Path(tmp) / target.name
        for source, dest in HIP_FILES.items():
            content = (TEMPLATES_DIR / source).read_text(encoding="utf-8")
            if source == "Dockerfile":
                content = content.replace("# LICENSE is required by pyproject's license-files glob.\n", "")
                content = content.replace("COPY README.md LICENSE ./", "COPY README.md ./")
            if source in {"cli_multi.py", "onboard_cli.py"}:
                content = content.replace("onboard", "prepare").replace(
                    "Print setup instructions for CI/CD, PyPI publishing, and GitHub configuration.",
                    "Validate reviewed inputs and prepare a Stokes I recipe without executing it.",
                )
            path = root / render(dest)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render(content), encoding="utf-8")

        for source in sorted(PROFILE.rglob("*.in")):
            relative = source.relative_to(PROFILE).with_suffix("").as_posix()
            path = root / relative.replace("src/package/", f"src/{package}/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render(source.read_text(encoding="utf-8")), encoding="utf-8")

        with (root / ".gitignore").open("a", encoding="utf-8") as ignore:
            ignore.write("\n/site.yml\n/logs/\n/products/\n*.ms/\n*.dt/\n*.mds/\n*.qc/\nstimela.*.deps\n")
        pkg = root / "src" / package
        (pkg / "cabs").mkdir()
        for subdir in ("core", "cabs"):
            (pkg / subdir / "__init__.py").touch()
        # hip-cargo infers the package from the first src/ segment. The
        # caller's working directory may itself be inside a src/ checkout.
        module = Path(os.path.relpath(pkg / "cli/prepare.py"))
        generate_cabs([module], image=image, output_dir=pkg / "cabs")
        root.rename(target)
    return target
