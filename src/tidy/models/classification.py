"""Classification result from any backend."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class Category(str, Enum):
    """Default taxonomy categories."""

    DOCUMENTS = "Documents"
    PHOTOS = "Photos"
    AUDIO = "Audio"
    VIDEO = "Video"
    ARCHIVES = "Archives"
    CODE = "Code"
    INSTALLERS = "Installers"
    UNCLASSIFIED = "Unclassified"
    SKIP = "Skip"  # intentionally leave alone


class Classification(BaseModel):
    """Structured classification produced by every backend.

    Never free-text; always schema-validated.
    """

    source: str = Field(..., description="Absolute path of the classified file")
    category: Category = Field(..., description="Chosen taxonomy category")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score [0,1]")
    reason: str = Field(..., description="Human-readable justification")
    backend: str = Field(..., description="Name of the backend that produced this")
    suggested_name: Optional[str] = Field(
        default=None, description="Optional suggested filename after move"
    )
    is_duplicate: bool = Field(default=False, description="True if this is a duplicate")
    canonical_path: Optional[str] = Field(
        default=None, description="Path of the canonical copy if duplicate"
    )

    @field_validator("confidence")
    @classmethod
    def clamp_confidence(cls, v: float) -> float:
        return max(0.0, min(1.0, v))
