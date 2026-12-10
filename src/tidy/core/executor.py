"""Executor — applies a Plan only when authorized; journals before acting."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from tidy.core.journal import Journal
from tidy.models.config import TidyConfig
from tidy.models.ops import DeleteOp, MoveOp, Plan, SkipOp


@dataclass
class ExecutionResult:
    moved: int = 0
    quarantined: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)


def execute(
    plan: Plan,
    config: TidyConfig,
    *,
    apply: bool = False,
    allow_delete: bool = False,
) -> ExecutionResult:
    """Apply *plan*.

    Safety:
    - If *apply* is False → no-op (dry-run).
    - Deletes only happen when *allow_delete* is True.
    - Every mutation is journaled **before** the filesystem change.
    - Deletes are quarantines into ``root/.tidy/trash/``.
    """
    result = ExecutionResult()
    root = plan.root
    journal = Journal(root, config.journal_path)

    if not apply:
        # Dry-run: just count what would happen
        for op in plan.operations:
            if isinstance(op, MoveOp):
                result.moved += 1
            elif isinstance(op, DeleteOp):
                if allow_delete:
                    result.quarantined += 1
                else:
                    result.skipped += 1
            else:
                result.skipped += 1
        return result

    # Real execution
    trash_root = root / config.trash_dirname
    trash_root.mkdir(parents=True, exist_ok=True)

    for op in plan.operations:
        try:
            if isinstance(op, SkipOp):
                result.skipped += 1
                continue

            if isinstance(op, MoveOp):
                dest = op.dest_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                # Journal first
                journal.append("move", op.source, dest)
                # Also journal mkdir if we created the category folder
                shutil.move(str(op.source), str(dest))
                result.moved += 1

            elif isinstance(op, DeleteOp):
                if not allow_delete:
                    result.skipped += 1
                    continue
                # Quarantine
                dest = trash_root / op.source.name
                # Avoid collisions in trash
                counter = 1
                while dest.exists():
                    dest = trash_root / f"{op.source.stem}_{counter}{op.source.suffix}"
                    counter += 1
                journal.append("delete", op.source, dest)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(op.source), str(dest))
                result.quarantined += 1

        except OSError as exc:
            result.errors.append(f"{op.source}: {exc}")

    return result


def undo(root: Path, config: TidyConfig) -> ExecutionResult:
    """Replay the last journal session in reverse."""
    result = ExecutionResult()
    journal = Journal(root, config.journal_path)
    entries = journal.last_session_entries()

    if not entries:
        result.errors.append("No journal entries found to undo.")
        return result

    # Reverse order
    for entry in reversed(entries):
        if entry.op == "session_end":
            continue
        try:
            if entry.op == "move" and entry.dest:
                src = Path(entry.dest)
                dest = Path(entry.source)
                if src.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(src), str(dest))
                    result.moved += 1
                else:
                    result.errors.append(f"Missing file for undo: {src}")
            elif entry.op == "delete" and entry.dest:
                # Restore from trash
                src = Path(entry.dest)
                dest = Path(entry.source)
                if src.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(src), str(dest))
                    result.quarantined += 1  # meaning restored
                else:
                    result.errors.append(f"Missing quarantined file: {src}")
        except OSError as exc:
            result.errors.append(str(exc))

    # Mark session as undone so a second undo does not re-apply
    journal.clear_session_marker()
    return result
