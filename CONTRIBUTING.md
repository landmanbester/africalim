# Contributing to africalim

Thanks for your interest. africalim is intentionally narrow in scope while it finds its footing — please read this before opening a PR.

## Project scope

africalim is an open-source agentic harness for radio-interferometry tooling. The first release (`v0.1.0`) ships exactly **one agent** (`janskie`, a general-purpose Q&A bot) plus the shared infrastructure (logger, consent manager, model factory, retrieval primitives) that future agents will reuse.

The authoritative scope document is `plans/africalim_technical_spec.md`. The active execution plan is `plans/initialise_africalim.md`. **Any deviation from those documents needs to be discussed in an issue first.**

### Out of scope for v0.1.0

- Any agent other than `janskie`.
- The remote interaction-aggregator endpoint (server-side).
- Upload retry / batching / network-failure handling.
- `africalim corpus sync` (manual cloning is fine for v0.1.0).
- Embedding-based retrieval.
- Non-CLI frontends (e.g. web UIs beyond the deferred Streamlit review app).

### What's not in scope without prior approval

- Adding new dependencies.
- Adding new agents (saved for v0.2.0+).
- Changing the SQLite schema after Milestone 2 lands — use migrations instead.

## Architectural invariants

Reviewers check every PR against these:

1. **`cli/X.py` ↔ `core/X.py` ↔ `cabs/X.yml` are 1:1.** Identical filenames; one `@stimela_cab` function per `cli/X.py`; flat `core/`.
2. **`cli/X.py` round-trips through `cabs/X.yml`.** `tests/test_roundtrip.py` compares generated cabs with committed YAML, regenerates CLI source byte for byte and checks core parameter names and Typer registration. All custom logic lives in `core/X.py`.
3. **Shared infrastructure lives in `utils/`**, not in `core/`. The harness layer (consent, deps, logger, models, pricing, retrieval, runner, user_config, corpus_config) is in `utils/`; `core/` is reserved for one-file-per-CLI-command implementations.
4. **Import path types from `hip_cargo`.** Use `File`, `Directory`, `MS` or `URI` with `parser=parse_upath`.
5. **Help/info string spacing.** `info=`/`help=` literals must not match `\.[^\s\n]` (period-followed-by-non-space). Avoid `e.g.`, `i.e.`, dotted-key examples in info strings.
6. **Shared infrastructure is injected via `HarnessDeps`**. Agents never `from africalim.utils...` directly — they receive what they need.
7. **Interaction logging happens once, in `utils/runner.py`'s `run_agent` wrapper.** Agents do not log directly.

If your change touches any of these invariants, link to the issue where the deviation was approved.

## Adding a new command (or agent)

1. **Write `src/africalim/cli/<name>.py`** using an existing command as a template. Adapt the parameters, `params` dictionary and lazy core import. Keep `--backend` and `--always-pull-images` marked with `skip=True`. In auto mode the wrapper guards `preflight` and the core import for container fallback. Run the core call in `else` so an import failure during execution propagates without repeating work.
2. **Write `src/africalim/core/<name>.py`** with the actual implementation. Plain Python; raise exceptions on bad input (Typer's `CliRunner` maps `SystemExit(1)` to `exit_code == 1`). For agents specifically, `core/<name>.py` collects the schemas, system prompt, `build_agent`, and the entry-point function in one flat file — no `core/<name>/` subpackage.
3. **Wire it into `src/africalim/cli/__init__.py`** with `app.command(name="<name>")(...)` (or under a Typer subgroup if you want subcommand grouping like `africalim config show`).
4. **Run `uv run hip-cargo generate-cabs --module 'src/africalim/cli/*.py' --output-dir src/africalim/cabs`** (the pre-commit hook also does this on every commit). Inspect `cabs/<name>.yml` for sanity.
5. **Run `uv run pytest tests/test_roundtrip.py`.** The tests discover new commands automatically. To regenerate a wrapper after a hip-cargo upgrade, run `uv run hip-cargo generate-function --cab-file src/africalim/cabs/<name>.yml --output-file src/africalim/cli/<name>.py --config-file pyproject.toml`.
6. **Add tests** under `tests/unit/test_<name>.py`. Agents use `pydantic_ai.models.test.TestModel` (no real API calls in CI).

## Development setup

Use Python 3.11+ for native development. The dev group includes the test group, which requests `africalim[full]`. Keep every native requirement in that extra and mark each with `python_version >= '3.11'`. Python 3.10 runs only the lightweight install, CLI, container dispatch and round-trip tests.

```bash
uv sync --locked --extra full --python 3.11
uv run pre-commit install
```

Then iterate with:

```bash
uv run pytest
uv run ruff check src tests
uv run ruff format src tests
```

## Maintaining the scaffold

`src/africalim/utils/scaffold.py` uses the templates from the installed hip-cargo release and overlays the files ending in `.in` under `src/africalim/scaffold/`. The generated project uses the hip-cargo preflight and CLI/cab round trips. Keep its editable project inputs separate from worker settings and observation data.

If you change the project dependencies, generate a disposable project with ID `123`, run `uv lock` inside it and copy its lock back to `src/africalim/scaffold/uv.lock.in`, replacing the local package name `project-123` with `<PROJECT_NAME>`. Verify a second ID using `uv sync --locked --extra full`, `uv run pytest` and a local Docker build. Test preparation with and without a polcal field, then prevalidate the resulting recipe in the separate Stimela controller. Never use real observations for these tests.

## Commit messages

Pre-commit enforces [conventional commits](https://www.conventionalcommits.org/) from this allowlist:

`feat`, `fix`, `refactor`, `perf`, `docs`, `deps`, `chore`, `ci`, `style`, `test`, `build`

Use a scope when it helps: `feat(janskie): add caveat truncation`.

## Pull requests

- Keep PRs small and milestone-scoped (see `plans/initialise_africalim.md`).
- Update `plans/progress.md` when you complete a milestone task.
- Verify CI green before requesting review.
- New tests for any new behaviour. We aim for ≥85% coverage on `core/`.
