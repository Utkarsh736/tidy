"""Shared fixtures for tidy tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from tidy.models.config import TidyConfig


@pytest.fixture
def tmp_root(tmp_path: Path) -> Path:
    """A temporary directory that acts as the tidy root."""
    return tmp_path


@pytest.fixture
def sample_tree(tmp_root: Path) -> Path:
    """Create a realistic messy Downloads-like tree."""
    # Documents
    (tmp_root / "report.pdf").write_bytes(b"%PDF-1.4 fake")
    (tmp_root / "notes.txt").write_text("hello world")
    # Photos
    (tmp_root / "vacation.jpg").write_bytes(b"\xff\xd8\xff\xe0fakejpeg")
    (tmp_root / "vacation (1).jpg").write_bytes(b"\xff\xd8\xff\xe0fakejpeg")  # same content → dup
    # Audio
    (tmp_root / "song.mp3").write_bytes(b"ID3fake")
    # Already organised
    docs = tmp_root / "Documents"
    docs.mkdir()
    (docs / "already.pdf").write_bytes(b"%PDF already")
    # Empty dir
    (tmp_root / "empty_folder").mkdir()
    # Staging-like nested
    dl = tmp_root / "Downloads"
    dl.mkdir()
    (dl / "installer.deb").write_bytes(b"deb package")
    # Code
    (tmp_root / "script.py").write_text("print('hi')")
    # Unknown
    (tmp_root / "mystery.xyz").write_bytes(b"???")
    return tmp_root


@pytest.fixture
def config() -> TidyConfig:
    return TidyConfig()
