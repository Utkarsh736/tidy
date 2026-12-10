"""Operations and the reorganization plan."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, Field


class OpType(str, Enum):
    MOVE = "move"
    DELETE = "delete"  # actually quarantine
    SKIP = "skip"


class MoveOp(BaseModel):
    """Move a file to a destination directory (and optional rename)."""

    op: Literal["move"] = "move"
    source: Path
    dest_dir: Path
    dest_name: Optional[str] = None  # None → keep original name
    reason: str = ""
    classification_backend: str = "heuristic"

    @property
    def dest_path(self) -> Path:
        name = self.dest_name if self.dest_name else self.source.name
        return self.dest_dir / name


class DeleteOp(BaseModel):
    """Quarantine a file (never hard-delete)."""

    op: Literal["delete"] = "delete"
    source: Path
    reason: str = ""
    classification_backend: str = "heuristic"


class SkipOp(BaseModel):
    """Explicitly leave a file alone."""

    op: Literal["skip"] = "skip"
    source: Path
    reason: str = ""


Operation = Annotated[Union[MoveOp, DeleteOp, SkipOp], Field(discriminator="op")]


class Plan(BaseModel):
    """Complete reorganization plan produced by the Planner."""

    root: Path
    operations: list[Operation] = Field(default_factory=list)
    empty_dirs: list[Path] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    scanned_files: int = 0
    scanned_dirs: int = 0

    @property
    def moves(self) -> list[MoveOp]:
        return [o for o in self.operations if isinstance(o, MoveOp)]

    @property
    def deletes(self) -> list[DeleteOp]:
        return [o for o in self.operations if isinstance(o, DeleteOp)]

    @property
    def skips(self) -> list[SkipOp]:
        return [o for o in self.operations if isinstance(o, SkipOp)]
