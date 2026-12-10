"""Stub backend for testing / demonstration of the ClassifierBackend protocol."""

from __future__ import annotations

from tidy.models.classification import Category, Classification
from tidy.models.config import TidyConfig
from tidy.models.file_info import FileInfo


class StubBackend:
    """Always returns UNCLASSIFIED with low confidence.

    Useful as a placeholder for Jev / LLM backends before they are wired up.
    """

    name = "stub"

    def is_available(self) -> bool:
        return True

    def classify(
        self,
        file: FileInfo,
        config: TidyConfig,
        candidate_folders: list[str] | None = None,
    ) -> Classification:
        return Classification(
            source=str(file.path),
            category=Category.UNCLASSIFIED,
            confidence=0.1,
            reason="Stub backend — no intelligence applied",
            backend=self.name,
        )
