# africalim

> Project scaffolding and assistance for radio interferometry.

## Start a Stokes I reduction

With Python 3.11+ and the full package installed, project creation works offline without an API key. A lightweight install uses the africalim container, which must already be available for offline use.

```bash
pip install 'africalim[full]'
africalim init --project-id 123 --no-pol
cd project-123
uv sync --locked --extra full
cp site.example.yml site.yml
```

Enter the observing blocks and field roles in `project.yml`. Each block has its own ID, independent of the project ID. Review the example calibration, flagging and imaging settings in `recipes/` and worker paths in `site.yml`. Follow the generated README, then run `uv run project-123 prepare` to produce a self-contained attempt for Stimela prevalidation. Preparation does no reduction work. The separate controller environment and worker tools are described in the project README.

The project includes a hip-cargo package, Dockerfile, generated cab, tests, CI, wiki and product manifest. The image defaults to `localhost/project-123:latest`. Use `--github-user OWNER` to target GHCR instead. Creation never publishes an image, initialises Git, overwrites an existing directory or copies an observation. Leading zeroes in IDs are preserved. A polcal scan is optional for Stokes I. The `--pol` recipe is reserved.

## Ask Janskie

Janskie answers questions about radio-imaging tooling and cites files from your configured repositories. Only the agent needs a provider key.

For native execution, use Python 3.11 or newer and install the `full` extra.

```bash
pip install 'africalim[full]'
export ANTHROPIC_API_KEY=sk-ant-...
africalim janskie --question "What does the gridding step in pfb-imaging actually do?"
```

The first run will prompt you about consent (see *Privacy*, below). The default model is `claude-sonnet-4-6`.

### Lightweight install and containers

`pip install africalim` installs the CLI and Stimela cabs with just hip-cargo and Typer as direct dependencies. Help works locally. Commands default to `--backend auto`, which uses native dependencies when available and otherwise dispatches to Apptainer, Singularity, Docker or Podman. Use `--backend native` to require local execution.

Python 3.10 always gets the lightweight install, even with `[full]`. The container runs Python 3.11 with the full dependencies. For example, with Docker and an exported Anthropic key, pass its **name only** to the container.

```bash
pip install africalim
africalim config path --backend docker
HIP_CARGO_RUN_ARGS='--env ANTHROPIC_API_KEY' africalim janskie --backend docker --question "What is a visibility?"
```

Docker and Podman share africalim's config and data directories with the host and mount an existing `~/.cache/africalim/corpus` read-only. For repositories elsewhere, add a bind such as `-v /data/repos:/data/repos:ro` to `HIP_CARGO_RUN_ARGS`. hip-cargo also mounts the working directory read-write and prints the command, including the question, to stdout. Keep secrets out of command arguments and use `africalim export --output interactions.jsonl` for clean JSONL.

### Supported providers

Set the env var matching the provider you want to use:

| Provider    | Env var               |
|-------------|-----------------------|
| Anthropic   | `ANTHROPIC_API_KEY`   |
| OpenAI      | `OPENAI_API_KEY`      |
| Gemini      | `GOOGLE_API_KEY`      |
| OpenRouter  | `OPENROUTER_API_KEY`  |
| Groq        | `GROQ_API_KEY`        |
| Mistral     | `MISTRAL_API_KEY`     |
| Cohere      | `CO_API_KEY`          |

Override the default per call:

```bash
africalim janskie --provider openai --model gpt-4o-mini --question "..."
```

Or persistently, in `~/.config/africalim/config.toml`:

```toml
[model]
default_provider = "anthropic"
default_model    = "claude-sonnet-4-6"
```

(Edit via `africalim config set --key model.default_model --value claude-haiku-4-5`.)

### Pointing at a corpus

For v0.1.0 you clone the repos you want janskie to read from and tell africalim where they live. Edit `~/.config/africalim/corpus.toml`:

```toml
[[repo]]
name = "pfb-imaging"
path = "~/.cache/africalim/corpus/pfb-imaging"
url  = "https://github.com/ratt-ru/pfb-imaging"
ref  = "main"

[[repo]]
name = "QuartiCal"
path = "~/.cache/africalim/corpus/QuartiCal"
url  = "https://github.com/ratt-ru/QuartiCal"
ref  = "main"
```

`africalim corpus sync` (auto-cloning) is on the v0.2.0 roadmap; for now, clone manually:

```bash
mkdir -p ~/.cache/africalim/corpus
git clone https://github.com/ratt-ru/pfb-imaging ~/.cache/africalim/corpus/pfb-imaging
git clone https://github.com/ratt-ru/QuartiCal   ~/.cache/africalim/corpus/QuartiCal
```

Verify by asking janskie a corpus-grounded question:

```bash
africalim janskie --question "How does pfb-imaging select a gridder backend?"
```

A working setup produces a `confidence: medium` or `high` answer with one or more entries under `Sources` pointing at concrete files. Three behaviours to know about:

- **No corpus configured.** Janskie refuses code-specific questions and returns `confidence: low` with a caveat telling you to run `africalim config` / edit `corpus.toml`. Same response when `corpus.toml` exists but has no `[[repo]]` entries.
- **Configured repo whose path is missing on disk.** Janskie prints a `warning: corpus repo 'X' at ... does not exist; skipping` line to stderr and continues with the repos that do exist. Use this to spot stale or typo'd paths quickly.
- **All configured repos missing.** Janskie behaves as if no corpus is configured.

## Inspecting and exporting your interactions

Every agent call is logged to a local SQLite database under your platform's user data directory (`~/.local/share/africalim/interactions.db` on Linux). API keys are **never** logged.

```bash
africalim export --consent all --output ~/africalim-dump.jsonl    # everything
africalim export --agent janskie --since 2026-01-01               # filtered
africalim export                                                  # default: only opt_in records
```

Filter values for `--consent`: `opt_in` (default), `opt_out`, `unset`, `all`.

## Privacy

africalim is privacy-by-default: the first run defaults to **opt out**. Opting in marks records as eligible for upload to a future project-run aggregator endpoint (the endpoint itself is not active in v0.1.0 — opting in is informative only). Full policy in [`PRIVACY.md`](./PRIVACY.md).

Change your mind at any time:

```bash
africalim config set --key consent.status --value opt_in
africalim config set --key consent.status --value opt_out
```

## CLI reference

```
africalim init --project-id 123 --no-pol
africalim janskie --question "<question>"
africalim config show              # print the user config
africalim config set --key <key> --value <value>
africalim config path              # print the path of the user config file
africalim export [...]             # dump logged interactions as JSONL
```

## What's in scope for v0.1.0

- Stokes I project scaffolding and Stimela recipe preparation
- janskie (Q&A agent with citations)
- BYO-API-key model resolution
- Local SQLite interaction log + opt-in upload flag
- TOML user config + corpus config
- JSONL export

## What's deferred

- Any agent other than janskie (e.g. a calibration specialist).
- The remote interaction-aggregator endpoint.
- Auto-cloning corpus repos (`africalim corpus sync`).
- The Streamlit review app (`africalim review`).
- Embedding-based retrieval (BM25/ripgrep is enough until a concrete failure case demands more).

See `plans/africalim_technical_spec.md` §8 for the full out-of-scope list and `CONTRIBUTING.md` for how to propose new work.

## Development

```bash
git clone https://github.com/landmanbester/africalim
cd africalim
uv sync --locked --extra full --python 3.11
uv run pre-commit install
uv run pytest
```

See [`CONTRIBUTING.md`](./CONTRIBUTING.md) for the full guide, including the architectural invariants every PR is checked against.

## License

MIT — see [`LICENSE`](./LICENSE).
