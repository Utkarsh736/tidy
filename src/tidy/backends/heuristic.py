"""Deterministic heuristic classifier — always available, zero cost."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from tidy.models.classification import Category, Classification
from tidy.models.config import COPY_PATTERNS, TidyConfig
from tidy.models.file_info import FileInfo


class HeuristicBackend:
    """Rule-based classifier using extension, name patterns, and age."""

    name = "heuristic"

    def is_available(self) -> bool:
        return True

    def classify(
        self,
        file: FileInfo,
        config: TidyConfig,
        candidate_folders: list[str] | None = None,
    ) -> Classification:
        # Directories are never moved by heuristics
        if file.is_dir:
            return Classification(
                source=str(file.path),
                category=Category.SKIP,
                confidence=1.0,
                reason="Directory (report-only)",
                backend=self.name,
            )

        # Empty files are low priority
        if file.size == 0:
            return Classification(
                source=str(file.path),
                category=Category.UNCLASSIFIED,
                confidence=0.3,
                reason="Empty file",
                backend=self.name,
            )

        # Extension → category mapping
        cat_name = config.category_for_extension(file.extension)
        if cat_name:
            try:
                category = Category(cat_name)
            except ValueError:
                category = Category.UNCLASSIFIED
            confidence = 0.85
            reason = f"Extension .{file.extension} maps to {cat_name}"
        else:
            category = Category.UNCLASSIFIED
            confidence = 0.2
            reason = f"Unknown extension .{file.extension or '(none)'}"

        # Boost / adjust for copy-like filenames
        name_lower = file.name.lower()
        for pattern in COPY_PATTERNS:
            if re.search(pattern, name_lower, re.IGNORECASE):
                # Keep category but flag that it looks like a copy
                reason += f"; filename matches copy pattern '{pattern.strip()}'"
                confidence = min(confidence, 0.7)
                break

        # Files sitting in staging directories for a long time are "stranded"
        parent = file.path.parent.name
        if parent in config.staging_dirs:
            age_days = self._age_days(file.mtime)
            if age_days >= config.staging_age_days:
                reason += f"; stranded in staging dir '{parent}' for {age_days:.0f} days"
                confidence = max(confidence, 0.6)

        # Parent name already matches a taxonomy folder → likely already organized
        if parent in {c.value for c in Category}:
            return Classification(
                source=str(file.path),
                category=Category.SKIP,
                confidence=0.9,
                reason=f"Already inside taxonomy folder '{parent}'",
                backend=self.name,
            )

        return Classification(
            source=str(file.path),
            category=category,
            confidence=confidence,
            reason=reason,
            backend=self.name,
        )

    @staticmethod
    def _age_days(mtime: datetime) -> float:
        now = datetime.now(timezone.utc)
        if mtime.tzinfo is None:
            mtime = mtime.replace(tzinfo=timezone.utc)
        return (now - mtime).total_seconds() / 86400.0
