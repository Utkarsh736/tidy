"""File metadata collected by the scanner."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class FileInfo(BaseModel):
    """Immutable snapshot of a file's metadata at scan time."""

    path: Path
    size: int = Field(..., ge=0)
    extension: str = Field(default="", description="Lowercase extension without leading dot")
    mime: Optional[str] = Field(default=None)
    mtime: datetime
    inode: int
    blake3: Optional[str] = Field(default=None, description="Hex digest if hashed")
    is_dir: bool = False
    is_symlink: bool = False
    is_empty_dir: bool = False
    depth: int = 0

    model_config = {"arbitrary_types_allowed": True}

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def parent_name(self) -> str:
        return self.path.parent.name
