"""Rich-based terminal output helpers."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from tidy.core.executor import ExecutionResult
from tidy.models.ops import DeleteOp, MoveOp, Plan, SkipOp

console = Console()


def print_plan(plan: Plan, *, apply: bool = False, allow_delete: bool = False) -> None:
    """Pretty-print the reorganization plan."""
    title = "Dry-run plan" if not apply else "Execution plan"
    console.print(Panel(f"[bold]{title}[/bold]  —  root: [cyan]{plan.root}[/cyan]"))

    table = Table(show_header=True, header_style="bold magenta", expand=True)
    table.add_column("Op", style="bold", width=10)
    table.add_column("Source", overflow="fold")
    table.add_column("Destination / Reason", overflow="fold")

    for op in plan.operations:
        if isinstance(op, MoveOp):
            dest = str(op.dest_path.relative_to(plan.root)) if op.dest_path.is_relative_to(plan.root) else str(op.dest_path)
            table.add_row(
                "[green]MOVE[/green]",
                str(op.source.relative_to(plan.root)) if op.source.is_relative_to(plan.root) else str(op.source),
                f"→ {dest}\n[dim]{op.reason}[/dim]",
            )
        elif isinstance(op, DeleteOp):
            label = "[red]QUARANTINE[/red]" if allow_delete else "[yellow]DUPLICATE[/yellow]"
            table.add_row(
                label,
                str(op.source.relative_to(plan.root)) if op.source.is_relative_to(plan.root) else str(op.source),
                op.reason,
            )
        elif isinstance(op, SkipOp):
            # Omit pure skips from the main table to reduce noise; summary covers them
            pass

    if table.row_count:
        console.print(table)
    else:
        console.print("[dim]No moves or quarantines proposed.[/dim]")

    if plan.empty_dirs:
        console.print(f"\n[yellow]Empty directories found:[/yellow] {len(plan.empty_dirs)}")
        for d in plan.empty_dirs[:10]:
            rel = d.relative_to(plan.root) if d.is_relative_to(plan.root) else d
            console.print(f"  [dim]{rel}[/dim]")
        if len(plan.empty_dirs) > 10:
            console.print(f"  [dim]… and {len(plan.empty_dirs) - 10} more[/dim]")

    if plan.errors:
        console.print("\n[red]Scan/plan errors:[/red]")
        for e in plan.errors:
            console.print(f"  • {e}")


def print_summary(
    plan: Plan,
    result: ExecutionResult,
    *,
    apply: bool,
    allow_delete: bool,
) -> None:
    """Human-readable end-of-run summary."""
    mode = "APPLIED" if apply else "DRY-RUN"
    console.print()
    console.rule(f"[bold]Summary ({mode})[/bold]")

    skips = len(plan.skips)
    console.print(f"  Scanned files : {plan.scanned_files}")
    console.print(f"  Scanned dirs  : {plan.scanned_dirs}")
    console.print(f"  Moves         : {result.moved}")
    console.print(f"  Quarantined   : {result.quarantined}")
    console.print(f"  Skipped       : {result.skipped + skips}")
    if result.errors:
        console.print(f"  [red]Errors        : {len(result.errors)}[/red]")
        for e in result.errors[:5]:
            console.print(f"    • {e}")

    if not apply:
        console.print(
            "\n[dim]This was a dry-run. Re-run with [bold]--apply[/bold] to execute moves."
            " Add [bold]--delete[/bold] to also quarantine duplicates.[/dim]"
        )
    else:
        console.print(
            "\n[green]Done.[/green] Use [bold]tidy undo[/bold] inside the target directory to reverse."
        )


def print_config(config: object) -> None:
    """Show effective configuration."""
    from tidy.models.config import TidyConfig

    assert isinstance(config, TidyConfig)
    console.print(Panel("[bold]Effective configuration[/bold]"))
    console.print(f"  Staging age (days) : {config.staging_age_days}")
    console.print(f"  Min confidence     : {config.min_confidence}")
    console.print(f"  Hash min size      : {config.hash_min_size} bytes")
    console.print(f"  Max scan depth     : {config.max_scan_depth}")
    console.print(f"  Local only         : {config.local_only}")
    console.print(f"  Cache enabled      : {config.cache_enabled}")
    console.print("\n  Taxonomy categories:")
    for cat, exts in config.taxonomy.items():
        console.print(f"    [cyan]{cat}[/cyan]: {', '.join(exts[:8])}{'…' if len(exts) > 8 else ''}")
