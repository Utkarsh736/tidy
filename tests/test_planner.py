"""Planner unit tests."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from tidy.models.classification import Category, Classification
from tidy.models.config import TidyConfig
from tidy.models.file_info import FileInfo
from tidy.core.planner import plan


def _info(path: Path, size: int = 10) -> FileInfo:
    return FileInfo(
        path=path,
        size=size,
        extension=path.suffix.lstrip("."),
        mtime=datetime.now(timezone.utc),
        inode=hash(str(path)) % 10**8,
    )


def test_already_in_category_is_skipped(tmp_path: Path) -> None:
    docs = tmp_path / "Documents"
    docs.mkdir()
    f = docs / "a.pdf"
    f.write_bytes(b"pdf")
    info = _info(f)
    cls = Classification(
        source=str(f),
        category=Category.DOCUMENTS,
        confidence=0.9,
        reason="ext",
        backend="heuristic",
    )
    p = plan(tmp_path, [info], [cls], TidyConfig())
    assert len(p.moves) == 0
    assert any("Already" in s.reason for s in p.skips)


def test_low_confidence_skipped(tmp_path: Path) -> None:
    f = tmp_path / "x.xyz"
    f.write_bytes(b"x")
    info = _info(f)
    cls = Classification(
        source=str(f),
        category=Category.UNCLASSIFIED,
        confidence=0.1,
        reason="unknown",
        backend="heuristic",
    )
    p = plan(tmp_path, [info], [cls], TidyConfig(min_confidence=0.5))
    assert len(p.moves) == 0
