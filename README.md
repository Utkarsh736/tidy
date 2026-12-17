# tidy

**A safe, local-first CLI tool for cleaning messy directories on Linux.**

`tidy` scans a target directory (e.g. `~/Downloads`), detects stranded files and duplicates, and proposes a reorganization plan. Nothing is ever moved or deleted unless you explicitly opt in.

```
scan → classify → plan → (opt-in) execute → journal → undo
```



https://github.com/user-attachments/assets/15dc17d8-5756-405b-916e-7ebcedaa381c



## Design principles

- **Safe by default** — `tidy scan <path>` is always a dry-run.
- **Explicit consent** — moves require `--apply`; quarantines require `--apply --delete`.
- **Reversible** — every mutation is journaled; `tidy undo` restores the last session.
- **Local-first** — works fully offline with deterministic heuristics. No telemetry, no daemon, no database.
- **Scope confinement** — never follows symlinks that escape the given root.

## Install

```bash
# Recommended
uv tool install tidy

# Or with pipx
pipx install tidy

# From source
git clone https://github.com/Utkarsh736/tidy.git
cd tidy
uv sync
uv run tidy --help
```

## Quick start

```bash
# Dry-run (safe, prints plan only)
tidy scan ~/Downloads

# Apply moves
tidy scan ~/Downloads --apply

# Also quarantine duplicates into .tidy/trash/
tidy scan ~/Downloads --apply --delete

# Undo the last session
cd ~/Downloads && tidy undo
```

## CLI

| Command | Description |
|---------|-------------|
| `tidy scan <path>` | Dry-run plan |
| `tidy scan <path> --apply` | Execute moves |
| `tidy scan <path> --apply --delete` | Moves + quarantine duplicates |
| `tidy undo [path]` | Restore last session |
| `tidy config` | Show effective configuration |
| `tidy --version` | Print version |

### Flags

- `--apply` — execute the plan
- `--delete` — quarantine duplicates (requires `--apply`)
- `--delete-empty` — also quarantine empty directories
- `--local-only` — disable any cloud-backed classifiers
- `--yes` / `-y` — skip interactive confirmation
- `--config PATH` — use a custom config.toml

## Default taxonomy

Files are sorted into:

| Category   | Extensions (sample)                          |
|------------|----------------------------------------------|
| Documents  | pdf, docx, txt, md, csv, xlsx …               |
| Photos     | jpg, png, heic, raw …                        |
| Audio      | mp3, flac, wav, ogg …                        |
| Video      | mp4, mkv, mov, webm …                        |
| Archives   | zip, tar, gz, 7z, rar …                      |
| Code       | py, js, rs, go, html, json …                 |
| Installers | deb, rpm, AppImage, exe, dmg …               |

Override via `~/.config/tidy/config.toml`:

```toml
staging_age_days = 30
min_confidence = 0.5

[taxonomy]
Documents = [".pdf", ".txt", ".md"]
Photos = [".jpg", ".png"]
# …
```

## Intelligence layers (fallback chain)

1. **Deterministic heuristics** — always on, zero cost, offline.
2. **Jev-style decision model** — lightweight classifier (hosted API or local 0.8B). *Pluggable stub included.*
3. **General LLM** — Groq / OpenRouter / Gemini free tiers or local Ollama. *Opt-in; disabled by `--local-only`.*

All backends implement the same `ClassifierBackend` protocol and emit structured `Classification` objects (Pydantic-validated). Invalid model output → marked unclassified, never guessed destructively.

## Safety guarantees

| Guarantee | Mechanism |
|-----------|-----------|
| Dry-run by default | No filesystem writes unless `--apply` |
| Quarantine, not delete | Files go to `.tidy/trash/` |
| Undo | Append-only `.tidy/journal.jsonl` |
| Scope confinement | Symlinks that escape the root are refused |
| Non-TTY protection | `--apply` without a TTY requires `--yes` |
| No single-file crash | Errors are logged; pipeline continues |

## Project layout

```
src/tidy/
├── backends/          # ClassifierBackend protocol + heuristic + stub
├── core/              # Scanner → Analyzer → Planner → Executor → Journal
├── models/            # Pydantic models (Classification, Plan, Config, …)
├── utils/             # Rich display helpers
└── cli.py             # Typer entry point
tests/                 # Safety-critical path coverage
```

## Development

```bash
uv sync --extra dev
uv run pytest --cov=tidy
uv run ruff check src tests
uv run mypy src
```

## License

MIT
