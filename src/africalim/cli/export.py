from typing import Annotated, Literal

import typer
from hip_cargo import File, StimelaMeta, parse_upath, stimela_cab


@stimela_cab(
    name="export",
    info="Export logged interactions as JSONL.",
)
def export(
    output: Annotated[
        File | None,
        typer.Option(
            parser=parse_upath,
            help="JSONL output file (stdout if omitted).",
        ),
        StimelaMeta(
            path_policies={
                "write_parent": True,
            },
        ),
    ] = None,
    consent: Annotated[
        str,
        typer.Option(
            help="Consent filter: opt_in (default), opt_out, unset, all.",
        ),
    ] = "opt_in",
    agent: Annotated[
        str | None,
        typer.Option(
            help="Filter by agent name.",
        ),
    ] = None,
    since: Annotated[
        str | None,
        typer.Option(
            help="ISO 8601 inclusive lower bound on timestamp.",
        ),
    ] = None,
    until: Annotated[
        str | None,
        typer.Option(
            help="ISO 8601 inclusive upper bound on timestamp.",
        ),
    ] = None,
    limit: Annotated[
        int,
        typer.Option(
            help="Max records to read from the log before filtering.",
        ),
    ] = 10000,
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
    Export logged interactions as JSONL.
    """
    params = dict(
        output=output,
        consent=consent,
        agent=agent,
        since=since,
        until=until,
        limit=limit,
    )

    if backend == "native" or backend == "auto":
        # Only a missing install falls back to the container, so only the
        # imports and the pre-flight are guarded; the core call is not.
        try:
            from hip_cargo.utils.runner import preflight  # noqa: E402

            # Check the extras this run needs and remote must_exist URIs before any work.
            preflight(export, params)
            from africalim.core.export import export as export_core  # noqa: E402
        except ImportError as exc:
            # A failed import from this package is a bug, not a missing install.
            if backend == "native" or (exc.name or "").split(".")[0] == "africalim":
                raise
            typer.echo(f"Cannot run natively ({exc!r}); falling back to a container.", err=True)
        else:
            export_core(**params)
            return

    # Resolve container image from installed package metadata
    from hip_cargo.utils.config import get_container_image  # noqa: E402
    from hip_cargo.utils.runner import run_in_container  # noqa: E402

    image = get_container_image("africalim")
    if image is None:
        raise RuntimeError("No Container URL in africalim metadata.")

    run_in_container(
        export,
        params,
        image=image,
        backend=backend,
        always_pull_images=always_pull_images,
    )
