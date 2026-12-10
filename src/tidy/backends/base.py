"""ClassifierBackend protocol — every intelligence layer implements this."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from tidy.models.classification import Classification
from tidy.models.config import TidyConfig
from tidy.models.file_info import FileInfo


@runtime_checkable
class ClassifierBackend(Protocol):
    """Protocol that all classification backends must satisfy.

    Implementations must never raise for individual files; return an
    Unclassified result instead so the pipeline can continue safely.
    """

    name: str

    def classify(
        self,
        file: FileInfo,
        config: TidyConfig,
        candidate_folders: list[str] | None = None,
    ) -> Classification:
        """Classify a single file and return a structured Classification."""
        ...

    def is_available(self) -> bool:
        """Return True if this backend can be used (API key present, model loaded, …)."""
        ...
