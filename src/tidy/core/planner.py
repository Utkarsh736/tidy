"""Planner — pure function that turns classifications into a Plan of operations."""

from __future__ import annotations

from pathlib import Path

from tidy.models.classification import Category, Classification
from tidy.models.config import TidyConfig
from tidy.models.file_info import FileInfo
from tidy.models.ops import DeleteOp, MoveOp, Plan, SkipOp


def plan(
    root: Path,
    files: list[FileInfo],
    classifications: list[Classification],
    config: TidyConfig,
    *,
    include_deletes: bool = False,
    delete_empty: bool = False,
) -> Plan:
    """Build a deterministic reorganization plan.

    Never touches the filesystem.
    """
    root = root.resolve()
    ops: list = []
    empty_dirs: list[Path] = []
    errors: list[str] = []

    path_to_file = {str(f.path): f for f in files}
    cls_by_source = {c.source: c for c in classifications}

    # Track intended destinations to resolve name conflicts
    reserved: dict[Path, Path] = {}  # dest_path → source

    for cls in classifications:
        src = Path(cls.source)
        info = path_to_file.get(cls.source)

        # Duplicates → quarantine (DeleteOp) when requested
        if cls.is_duplicate:
            if include_deletes:
                ops.append(
                    DeleteOp(
                        source=src,
                        reason=f"Duplicate of {cls.canonical_path}; {cls.reason}",
                        classification_backend=cls.backend,
                    )
                )
            else:
                ops.append(
                    SkipOp(
                        source=src,
                        reason=f"Duplicate of {cls.canonical_path} (use --delete to quarantine)",
                    )
                )
            continue

        if cls.category in (Category.SKIP, Category.UNCLASSIFIED):
            ops.append(
                SkipOp(
                    source=src,
                    reason=cls.reason or cls.category.value,
                )
            )
            continue

        if cls.confidence < config.min_confidence:
            ops.append(
                SkipOp(
                    source=src,
                    reason=f"Low confidence ({cls.confidence:.2f}): {cls.reason}",
                )
            )
            continue

        # Destination: root / Category /
        dest_dir = root / cls.category.value
        dest_name = cls.suggested_name or src.name
        dest_path = dest_dir / dest_name

        # Already in the right place?
        if src.parent.resolve() == dest_dir.resolve() and src.name == dest_name:
            ops.append(SkipOp(source=src, reason="Already correctly placed"))
            continue

        # Conflict resolution: append numeric suffix
        final_name = dest_name
        final_path = dest_path
        counter = 1
        while final_path in reserved or (final_path.exists() and final_path != src):
            stem = Path(dest_name).stem
            suffix = Path(dest_name).suffix
            final_name = f"{stem}_{counter}{suffix}"
            final_path = dest_dir / final_name
            counter += 1
            if counter > 1000:  # safety
                errors.append(f"Could not resolve name conflict for {src}")
                break
        else:
            reserved[final_path] = src
            ops.append(
                MoveOp(
                    source=src,
                    dest_dir=dest_dir,
                    dest_name=final_name if final_name != dest_name else None,
                    reason=cls.reason,
                    classification_backend=cls.backend,
                )
            )

    # Empty directories (report only unless delete_empty)
    for f in files:
        if f.is_dir and f.is_empty_dir:
            empty_dirs.append(f.path)
            if delete_empty:
                ops.append(
                    DeleteOp(
                        source=f.path,
                        reason="Empty directory",
                        classification_backend="heuristic",
                    )
                )

    return Plan(
        root=root,
        operations=ops,
        empty_dirs=empty_dirs,
        errors=errors,
        scanned_files=sum(1 for f in files if not f.is_dir),
        scanned_dirs=sum(1 for f in files if f.is_dir),
    )
