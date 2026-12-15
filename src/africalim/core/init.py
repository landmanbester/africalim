"""Create a local reduction project without starting a reduction."""

import sys
from pathlib import Path

from africalim.utils.scaffold import create_project


def init(project_id: str, pol: bool = False, github_user: str | None = None) -> None:
    """Render the Stokes I project and report its location."""
    try:
        if pol:
            raise ValueError("The polarisation profile is not available yet. Use --no-pol for Stokes I.")
        project = create_project(Path.cwd(), project_id, github_user)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    print(f"Created {project.name}. Follow {project.name}/README.md before preparing a run.")
