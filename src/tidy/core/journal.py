"""Append-only JSONL journal for undo support."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field


class JournalEntry(BaseModel):
    """One recorded filesystem mutation."""

    ts: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    op: str  # "move" | "delete" | "mkdir"
    source: str
    dest: Optional[str] = None
    session_id: str = ""


class Journal:
    """Manages the append-only journal under ``root/.tidy/journal.jsonl``."""

    def __init__(self, root: Path, journal_rel: str = ".tidy/journal.jsonl") -> None:
        self.root = root.resolve()
        self.path = self.root / journal_rel
        self.session_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")

    def ensure_dir(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, op: str, source: Path, dest: Path | None = None) -> None:
        self.ensure_dir()
        entry = JournalEntry(
            op=op,
            source=str(source),
            dest=str(dest) if dest else None,
            session_id=self.session_id,
        )
        with self.path.open("a", encoding="utf-8") as f:
            f.write(entry.model_dump_json() + "\n")

    def read_all(self) -> list[JournalEntry]:
        if not self.path.is_file():
            return []
        entries: list[JournalEntry] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(JournalEntry.model_validate_json(line))
            except Exception:
                continue
        return entries

    def last_session_entries(self) -> list[JournalEntry]:
        """Return entries belonging to the most recent session_id."""
        all_entries = self.read_all()
        if not all_entries:
            return []
        last_sid = all_entries[-1].session_id
        # Collect contiguous trailing block with that session_id
        result: list[JournalEntry] = []
        for e in reversed(all_entries):
            if e.session_id == last_sid:
                result.append(e)
            else:
                break
        result.reverse()
        return result

    def clear_session_marker(self) -> None:
        """Write a marker so next undo does not re-apply the same session."""
        self.append("session_end", self.root, None)
