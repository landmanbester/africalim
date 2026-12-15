from typing import Annotated, Literal

import typer
from hip_cargo import StimelaMeta, stimela_cab


@stimela_cab(
    name="init",
    info="Create a Stokes I reduction project in the current directory.",
)
def init(
    project_id: Annotated[
        str,
        typer.Option(
            ...,
            help="Project identifier, distinct from observing block IDs.",
        ),
    ],
    pol: Annotated[
        bool,
        typer.Option(
            help="Reserve polarisation processing for a future profile.",
        ),
    ] = False,
    github_user: Annotated[
        str | None,
        typer.Option(
            help="Optional owner for the project image on GHCR.",
        ),
    ] = None,
    backend: Annotated[
        Literal["auto", "native", "apptainer", "singularity", "docker", "podman"],
        typer.Option(
            help="Execution backend.",
        ),
        StimelaMeta(
            skip=True,
        ),
    ] = "auto",
    always_pull_images: Annotated[
        bool,
        typer.Option(
            help="Always pull container images, even if cached locally.",
        ),
        StimelaMeta(
            skip=True,
        ),
    ] = False,
):
    """
    Create a Stokes I reduction project in the current directory.
    """
    params = dict(
        project_id=project_id,
        pol=pol,
        github_user=github_user,
    )

    if backend == "native" or backend == "auto":
        # Only a missing install falls back to the container, so only the
        # imports and the pre-flight are guarded; the core call is not.
        try:
            from hip_cargo.utils.runner import preflight  # noqa: E402

            # Check the extras this run needs and remote must_exist URIs before any work.
            preflight(init, params)
            from africalim.core.init import init as init_core  # noqa: E402
        except ImportError as exc:
            # A failed import from this package is a bug, not a missing install.
            if backend == "native" or (exc.name or "").split(".")[0] == "africalim":
                raise
            typer.echo(f"Cannot run natively ({exc!r}); falling back to a container.", err=True)
        else:
            init_core(**params)
            return

    # Resolve container image from installed package metadata
    from hip_cargo.utils.config import get_container_image  # noqa: E402
    from hip_cargo.utils.runner import run_in_container  # noqa: E402

    image = get_container_image("africalim")
    if image is None:
        raise RuntimeError("No Container URL in africalim metadata.")

    run_in_container(
        init,
        params,
        image=image,
        backend=backend,
        always_pull_images=always_pull_images,
    )
