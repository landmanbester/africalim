"""Image and runtime arguments read by hip-cargo."""

import os
from pathlib import Path

CONTAINER_IMAGE = "ghcr.io/landmanbester/africalim:latest"


def __getattr__(name: str) -> list[str]:
    """Prepare host directories only when hip-cargo requests Docker or Podman arguments."""
    if name not in {"RUN_ARGS_DOCKER", "RUN_ARGS_PODMAN"}:
        raise AttributeError(name)

    # The container runs as the invoking UID. Create its bind sources as that
    # user, otherwise Docker creates root-owned directories on first use.
    home = Path.home()
    args = ["--userns=keep-id"] if name == "RUN_ARGS_PODMAN" else []
    args.extend(["--env", f"HOME={home}", "--env", "AFRICALIM_PROVIDER", "--env", "AFRICALIM_MODEL"])
    for variable, default in (("XDG_CONFIG_HOME", ".config"), ("XDG_DATA_HOME", ".local/share")):
        root = Path(os.environ.get(variable) or home / default)
        directory = root / "africalim"
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        args.extend(["--env", f"{variable}={root}"])
        if directory != Path.cwd():  # hip-cargo already binds the working directory
            args.extend(["-v", f"{directory}:{directory}:rw"])

    corpus = home / ".cache/africalim/corpus"
    if corpus.is_dir() and corpus != Path.cwd():
        args.extend(["-v", f"{corpus}:{corpus}:ro"])
    return args
