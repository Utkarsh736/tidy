"""CLI entry point for tidy — built with Typer."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from tidy import __version__
from tidy.backends.heuristic import HeuristicBackend
from tidy.core.analyzer import analyze
from tidy.core.executor import execute, undo
from tidy.core.planner import plan
from tidy.core.scanner import scan
from tidy.models.config import TidyConfig, default_config_path, load_config
from tidy.utils.display import console, print_config, print_plan, print_summary

app = typer.Typer(
    name="tidy",
    help="Safe, local-first CLI for cleaning messy directories.",
    add_completion=False,
    no_args_is_help=True,
)


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"tidy {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        help="Show version and exit.",
        callback=_version_callback,
        is_eager=True,
    ),
) -> None:
    """tidy — organise your files safely."""


@app.command("scan")
def scan_cmd(
    path: Path = typer.Argument(
        ...,
        exists=True,
        file_okay=False,
        dir_okay=True,
        readable=True,
        resolve_path=True,
        help="Root directory to scan (e.g. ~/Downloads).",
    ),
    apply: bool = typer.Option(
        False,
        "--apply",
        help="Execute the plan (moves). Without this flag only a dry-run is shown.",
    ),
    delete: bool = typer.Option(
        False,
        "--delete",
        help="Also quarantine duplicates (requires --apply). Files go to .tidy/trash/.",
    ),
    delete_empty: bool = typer.Option(
        False,
        "--delete-empty",
        help="Quarantine empty directories (requires --apply --delete).",
    ),
    local_only: bool = typer.Option(
        False,
        "--local-only",
        help="Disable any cloud-backed classifiers.",
    ),
    config_file: Optional[Path] = typer.Option(
        None,
        "--config",
        help="Path to a config.toml (default: ~/.config/tidy/config.toml).",
    ),
    yes: bool = typer.Option(
        False,
        "--yes",
        "-y",
        help="Skip interactive confirmation prompts.",
    ),
) -> None:
    """Scan a directory and propose (or apply) a reorganization plan."""
    # Guardrail: non-TTY + --apply without --yes → refuse
    if apply and not sys.stdin.isatty() and not yes:
        console.print(
            "[red]Refusing to apply changes: stdin is not a TTY and --yes was not given.[/red]"
        )
        raise typer.Exit(code=2)

    if delete and not apply:
        console.print("[yellow]--delete is ignored without --apply.[/yellow]")

    cfg = load_config(config_file)
    if local_only:
        cfg.local_only = True

    # --- Pipeline ---
    console.print(f"[bold]Scanning[/bold] [cyan]{path}[/cyan] …")
    files, scan_errors = scan(path, cfg)

    if scan_errors:
        for e in scan_errors[:5]:
            console.print(f"[dim]scan warning: {e}[/dim]")

    console.print(f"  Found {sum(1 for f in files if not f.is_dir)} files, "
                  f"{sum(1 for f in files if f.is_dir)} directories.")

    backends = [HeuristicBackend()]  # heuristics-only path is always available
    classifications = analyze(files, cfg, path, backends=backends)

    the_plan = plan(
        path,
        files,
        classifications,
        cfg,
        include_deletes=delete,
        delete_empty=delete_empty and delete,
    )
    the_plan.errors.extend(scan_errors)

    print_plan(the_plan, apply=apply, allow_delete=delete)

    if apply:
        if not yes and sys.stdin.isatty():
            confirm = typer.confirm(
                "Apply the plan above?",
                default=False,  # [y/N]
            )
            if not confirm:
                console.print("[yellow]Aborted by user.[/yellow]")
                raise typer.Exit(code=0)

        result = execute(the_plan, cfg, apply=True, allow_delete=delete)
    else:
        result = execute(the_plan, cfg, apply=False, allow_delete=delete)

    print_summary(the_plan, result, apply=apply, allow_delete=delete)

    if result.errors:
        raise typer.Exit(code=1)


@app.command("undo")
def undo_cmd(
    path: Path = typer.Argument(
        Path("."),
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
        help="Root directory that contains .tidy/journal.jsonl.",
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation."),
) -> None:
    """Undo the last tidy session by replaying the journal in reverse."""
    cfg = load_config()
    journal_file = path / cfg.journal_path
    if not journal_file.is_file():
        console.print(f"[red]No journal found at {journal_file}[/red]")
        raise typer.Exit(code=1)

    if not yes and sys.stdin.isatty():
        if not typer.confirm("Undo the last session?", default=False):
            console.print("[yellow]Aborted.[/yellow]")
            raise typer.Exit(code=0)

    result = undo(path, cfg)
    console.print(f"Restored moves      : {result.moved}")
    console.print(f"Restored quarantines: {result.quarantined}")
    if result.errors:
        for e in result.errors:
            console.print(f"[red]• {e}[/red]")
        raise typer.Exit(code=1)
    console.print("[green]Undo complete.[/green]")


@app.command("config")
def config_cmd(
    config_file: Optional[Path] = typer.Option(
        None,
        "--config",
        help="Path to a config.toml.",
    ),
) -> None:
    """Show the effective configuration."""
    cfg = load_config(config_file)
    print_config(cfg)
    console.print(f"\n[dim]Config file search path: {default_config_path()}[/dim]")


if __name__ == "__main__":
    app()
