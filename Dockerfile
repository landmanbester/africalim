FROM ghcr.io/astral-sh/uv:0.13.14 AS uv

FROM python:3.11-slim

# System dependencies required at runtime inside the container:
# - ripgrep:         janskie's search_codebase tool prefers it over its Python
#                    fallback for much faster searches on real corpora.
# - git:             gitpython (used by get_repo_version) reads most data
#                    directly from the .git/ object database, but prints a
#                    loud "Bad git executable" warning at first use if the
#                    binary is missing. Installing git silences that and
#                    future-proofs is_dirty() edge cases that do shell out.
# - ca-certificates: HTTPS for any remote git/network operations (e.g. when
#                    a future `corpus sync` clones corpus repos from inside
#                    the container).
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ripgrep \
        git \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Defensive: if any future minimal base image drops git, suppress
# gitpython's startup chatter rather than letting it pollute stderr on
# every janskie invocation.
ENV GIT_PYTHON_REFRESH=quiet

WORKDIR /app

COPY --from=uv /uv /usr/local/bin/uv

# Install the same base dependencies as CI, including the locked hip-cargo.
COPY pyproject.toml uv.lock ./
RUN uv export --locked --no-dev --no-emit-project --no-header -o /tmp/requirements.txt \
    && uv pip install --system --no-cache -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

COPY README.md LICENSE ./
COPY src/ src/

# Install africalim. The base install pulls in everything janskie needs at
# runtime; there is no `[full]` extra in v0.1.0.
RUN uv pip install --system --no-cache --no-deps .

# Make CLI available
CMD ["africalim", "--help"]
