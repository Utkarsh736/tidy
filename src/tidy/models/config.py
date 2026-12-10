"""Configuration model and loading."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

# Python 3.11+ has tomllib
try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]


DEFAULT_TAXONOMY: dict[str, list[str]] = {
    "Documents": [".pdf", ".doc", ".docx", ".odt", ".txt", ".rtf", ".md", ".epub", ".csv", ".xls", ".xlsx", ".ppt", ".pptx"],
    "Photos": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".bmp", ".tiff", ".tif", ".raw", ".cr2", ".nef"],
    "Audio": [".mp3", ".flac", ".wav", ".aac", ".ogg", ".m4a", ".wma", ".opus", ".aiff"],
    "Video": [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v", ".mpeg", ".mpg"],
    "Archives": [".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".iso"],
    "Code": [".py", ".js", ".ts", ".jsx", ".tsx", ".rs", ".go", ".c", ".cpp", ".h", ".hpp", ".java", ".kt", ".swift", ".rb", ".php", ".sh", ".bash", ".zsh", ".sql", ".html", ".css", ".json", ".yaml", ".yml", ".toml", ".xml", ".vue", ".svelte"],
    "Installers": [".deb", ".rpm", ".AppImage", ".snap", ".flatpak", ".exe", ".msi", ".dmg", ".pkg", ".apk"],
}

# Directories commonly used as temporary/staging areas
DEFAULT_STAGING_DIRS = {
    "Downloads",
    "download",
    "tmp",
    "temp",
    "Temporary",
    "Desktop",
    "Inbox",
    "incoming",
}

# Filename patterns that indicate copies / duplicates
COPY_PATTERNS = [
    r" copy\b",
    r"\(copy\)",
    r"\(\d+\)",
    r"_copy",
    r"-copy",
    r" Copy\b",
]


class TidyConfig(BaseModel):
    """Effective configuration for a tidy run."""

    taxonomy: dict[str, list[str]] = Field(default_factory=lambda: dict(DEFAULT_TAXONOMY))
    staging_dirs: set[str] = Field(default_factory=lambda: set(DEFAULT_STAGING_DIRS))
    staging_age_days: int = Field(default=30, ge=1)
    min_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    hash_min_size: int = Field(default=1024, description="Only hash files larger than this (bytes)")
    max_scan_depth: int = Field(default=20, ge=1)
    follow_symlinks: bool = False
    local_only: bool = False
    cache_enabled: bool = True
    trash_dirname: str = ".tidy/trash"
    journal_path: str = ".tidy/journal.jsonl"
    cache_path: str = ".tidy/cache.json"
    # Backend preferences
    prefer_local_model: bool = False
    jem_api_key: Optional[str] = None
    ollama_model: str = "qwen2.5:3b"
    llm_provider: Optional[str] = None  # "groq" | "openrouter" | "gemini" | "ollama"

    def category_for_extension(self, ext: str) -> Optional[str]:
        """Return the taxonomy category that owns this extension, or None."""
        ext = ext.lower().lstrip(".")
        if not ext:
            return None
        dotted = f".{ext}"
        for cat, exts in self.taxonomy.items():
            if dotted in exts or ext in exts:
                return cat
        return None

    def all_known_extensions(self) -> set[str]:
        result: set[str] = set()
        for exts in self.taxonomy.values():
            for e in exts:
                result.add(e.lower().lstrip("."))
        return result


def xdg_config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))


def default_config_path() -> Path:
    return xdg_config_home() / "tidy" / "config.toml"


def load_config(path: Optional[Path] = None) -> TidyConfig:
    """Load config from TOML, falling back to defaults."""
    cfg_path = path or default_config_path()
    data: dict[str, Any] = {}
    if cfg_path.is_file():
        with cfg_path.open("rb") as f:
            raw = tomllib.load(f)
        # Flatten common sections
        if "taxonomy" in raw and isinstance(raw["taxonomy"], dict):
            data["taxonomy"] = raw["taxonomy"]
        for key in (
            "staging_age_days",
            "min_confidence",
            "hash_min_size",
            "max_scan_depth",
            "follow_symlinks",
            "local_only",
            "cache_enabled",
            "prefer_local_model",
            "ollama_model",
            "llm_provider",
        ):
            if key in raw:
                data[key] = raw[key]
        if "staging_dirs" in raw:
            data["staging_dirs"] = set(raw["staging_dirs"])
        if "jem_api_key" in raw:
            data["jem_api_key"] = raw["jem_api_key"]
        # Env override for secrets
        env_key = os.environ.get("TIDY_JEM_API_KEY")
        if env_key:
            data["jem_api_key"] = env_key
    return TidyConfig(**data)
