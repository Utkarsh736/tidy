"""Safety-critical path tests: dry-run, quarantine, undo, scope confinement."""

from __future__ import annotations

from pathlib import Path

import pytest

from tidy.backends.heuristic import HeuristicBackend
from tidy.core.analyzer import analyze
from tidy.core.executor import execute, undo
from tidy.core.planner import plan
from tidy.core.scanner import scan
from tidy.models.config import TidyConfig
from tidy.models.ops import DeleteOp, MoveOp


def _user_files(root: Path) -> set[Path]:
    """Return all files under root, excluding the internal .tidy directory."""
    return {
        p
        for p in root.rglob("*")
        if p.is_file() and ".tidy" not in p.parts
    }


def test_dry_run_never_mutates(sample_tree: Path, config: TidyConfig) -> None:
    """Running without --apply must leave user files unchanged."""
    before = _user_files(sample_tree)
    files, _ = scan(sample_tree, config)
    classifications = analyze(files, config, sample_tree, backends=[HeuristicBackend()])
    the_plan = plan(sample_tree, files, classifications, config, include_deletes=True)

    assert the_plan.moves, "expected some moves in the plan"
    result = execute(the_plan, config, apply=False, allow_delete=True)

    after = _user_files(sample_tree)
    assert before == after
    assert result.moved > 0  # counts what *would* happen
    # Journal must not be created in dry-run
    assert not (sample_tree / ".tidy" / "journal.jsonl").exists()


def test_apply_moves_and_journals(sample_tree: Path, config: TidyConfig) -> None:
    files, _ = scan(sample_tree, config)
    classifications = analyze(files, config, sample_tree, backends=[HeuristicBackend()])
    the_plan = plan(sample_tree, files, classifications, config)

    result = execute(the_plan, config, apply=True, allow_delete=False)
    assert result.moved >= 1
    assert (sample_tree / ".tidy" / "journal.jsonl").is_file()

    # Original files should no longer be at top level for moved ones
    for op in the_plan.moves:
        assert not op.source.exists() or op.source == op.dest_path
        assert op.dest_path.exists()


def test_delete_requires_flag(sample_tree: Path, config: TidyConfig) -> None:
    """Duplicates are only quarantined when allow_delete=True."""
    # Make an exact duplicate
    src = sample_tree / "vacation.jpg"
    dup = sample_tree / "vacation_copy.jpg"
    dup.write_bytes(src.read_bytes())

    files, _ = scan(sample_tree, config)
    classifications = analyze(files, config, sample_tree, backends=[HeuristicBackend()])
    the_plan = plan(sample_tree, files, classifications, config, include_deletes=True)

    # Without allow_delete → skips
    result = execute(the_plan, config, apply=True, allow_delete=False)
    assert dup.exists()  # still there

    # With allow_delete → quarantined
    files2, _ = scan(sample_tree, config)
    cls2 = analyze(files2, config, sample_tree, backends=[HeuristicBackend()])
    plan2 = plan(sample_tree, files2, cls2, config, include_deletes=True)
    result2 = execute(plan2, config, apply=True, allow_delete=True)
    assert result2.quarantined >= 1
    assert not dup.exists()
    trash = list((sample_tree / ".tidy" / "trash").iterdir())
    assert trash


def test_undo_restores(sample_tree: Path, config: TidyConfig) -> None:
    files, _ = scan(sample_tree, config)
    classifications = analyze(files, config, sample_tree, backends=[HeuristicBackend()])
    the_plan = plan(sample_tree, files, classifications, config)

    # Remember original locations of files that will be moved
    moved_sources = [op.source for op in the_plan.moves]
    for s in moved_sources:
        assert s.exists()

    execute(the_plan, config, apply=True, allow_delete=False)

    for s in moved_sources:
        assert not s.exists()

    result = undo(sample_tree, config)
    assert result.moved >= 1

    for s in moved_sources:
        assert s.exists(), f"undo failed to restore {s}"


def test_scope_confinement_symlink_escape(tmp_root: Path, config: TidyConfig) -> None:
    """Symlinks that point outside the root must be ignored."""
    outside = tmp_root.parent / "outside_secret"
    outside.mkdir(exist_ok=True)
    (outside / "secret.txt").write_text("classified")

    link = tmp_root / "escape_link"
    link.symlink_to(outside)

    files, errors = scan(tmp_root, config)
    paths = {str(f.path) for f in files}
    # The symlink itself may appear, but we must not have traversed into outside
    assert str(outside / "secret.txt") not in paths
    assert not any("secret.txt" in str(f.path) for f in files)


def test_heuristic_classifies_extensions(config: TidyConfig, tmp_root: Path) -> None:
    from tidy.models.file_info import FileInfo
    from datetime import datetime, timezone

    backend = HeuristicBackend()
    info = FileInfo(
        path=tmp_root / "doc.pdf",
        size=100,
        extension="pdf",
        mtime=datetime.now(timezone.utc),
        inode=1,
    )
    cls = backend.classify(info, config)
    assert cls.category.value == "Documents"
    assert cls.confidence >= 0.8
    assert cls.backend == "heuristic"


def test_never_crashes_on_bad_file(tmp_root: Path, config: TidyConfig) -> None:
    """One unreadable file must not abort the whole scan."""
    good = tmp_root / "ok.txt"
    good.write_text("fine")
    bad = tmp_root / "unreadable.bin"
    bad.write_bytes(b"x")
    bad.chmod(0o000)

    try:
        files, errors = scan(tmp_root, config)
        # Should still return the good file
        names = {f.path.name for f in files}
        assert "ok.txt" in names
    finally:
        bad.chmod(0o644)  # cleanup so tmp can be removed
