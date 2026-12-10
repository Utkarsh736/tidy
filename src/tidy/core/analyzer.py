"""Analyzer — runs the fallback classification chain and detects duplicates."""

from __future__ import annotations

import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Optional

from tidy.backends.base import ClassifierBackend
from tidy.backends.heuristic import HeuristicBackend
from tidy.models.classification import Category, Classification
from tidy.models.config import TidyConfig
from tidy.models.file_info import FileInfo

# Optional blake3
try:
    import blake3

    def _hash_file(path: Path, max_bytes: int | None = None) -> str:
        h = blake3.blake3()
        with path.open("rb") as f:
            if max_bytes is None:
                while True:
                    chunk = f.read(1 << 20)
                    if not chunk:
                        break
                    h.update(chunk)
            else:
                remaining = max_bytes
                while remaining > 0:
                    chunk = f.read(min(1 << 20, remaining))
                    if not chunk:
                        break
                    h.update(chunk)
                    remaining -= len(chunk)
        return h.hexdigest()

except ImportError:  # pragma: no cover

    def _hash_file(path: Path, max_bytes: int | None = None) -> str:
        import hashlib

        h = hashlib.sha256()
        with path.open("rb") as f:
            while True:
                chunk = f.read(1 << 20)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()


def _cache_key(file: FileInfo, backend_name: str) -> str:
    return f"{file.path}|{file.size}|{file.mtime.isoformat()}|{backend_name}"


def _load_cache(cache_path: Path) -> dict[str, dict]:
    if not cache_path.is_file():
        return {}
    try:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save_cache(cache_path: Path, cache: dict[str, dict]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, indent=None), encoding="utf-8")
    tmp.replace(cache_path)


def analyze(
    files: list[FileInfo],
    config: TidyConfig,
    root: Path,
    backends: list[ClassifierBackend] | None = None,
    *,
    compute_hashes: bool = True,
) -> list[Classification]:
    """Classify every file and mark duplicates.

    Fallback chain: supplied backends → always ends with HeuristicBackend.
    """
    if backends is None:
        backends = []

    # Ensure heuristic is always last resort
    names = {b.name for b in backends}
    if "heuristic" not in names:
        backends = list(backends) + [HeuristicBackend()]

    # Filter to available backends
    available = [b for b in backends if b.is_available()]
    if not available:
        available = [HeuristicBackend()]

    # Load cache
    cache: dict[str, dict] = {}
    cache_path = root / config.cache_path
    if config.cache_enabled:
        cache = _load_cache(cache_path)

    classifications: list[Classification] = []
    candidate_folders = list(config.taxonomy.keys())

    def classify_one(file: FileInfo) -> Classification:
        if file.is_dir:
            return Classification(
                source=str(file.path),
                category=Category.SKIP,
                confidence=1.0,
                reason="Directory",
                backend="heuristic",
            )

        for backend in available:
            key = _cache_key(file, backend.name)
            if config.cache_enabled and key in cache:
                try:
                    return Classification.model_validate(cache[key])
                except Exception:
                    pass  # stale / invalid → recompute

            try:
                result = backend.classify(file, config, candidate_folders)
                if config.cache_enabled:
                    cache[key] = result.model_dump(mode="json")
                # Accept first result that is not low-confidence unclassified
                # (heuristic always produces something; higher backends may pass)
                if result.category != Category.UNCLASSIFIED or result.confidence >= config.min_confidence:
                    return result
                # otherwise try next backend
            except Exception as exc:  # noqa: BLE001
                # Never crash on one file
                continue

        # Absolute fallback
        return HeuristicBackend().classify(file, config, candidate_folders)

    # Sequential for simplicity & cache safety; can be parallelised later
    for f in files:
        if not f.is_dir:
            classifications.append(classify_one(f))

    # --- Duplicate detection (size + hash) ---
    if compute_hashes:
        _detect_duplicates(files, classifications, config)

    if config.cache_enabled and cache:
        try:
            _save_cache(cache_path, cache)
        except OSError:
            pass

    return classifications


def _detect_duplicates(
    files: list[FileInfo],
    classifications: list[Classification],
    config: TidyConfig,
) -> None:
    """Group by (size, blake3) and mark non-canonical copies."""
    # Only regular files with size > 0
    by_size: dict[int, list[FileInfo]] = defaultdict(list)
    path_to_file = {str(f.path): f for f in files if not f.is_dir and f.size > 0}
    for f in path_to_file.values():
        by_size[f.size].append(f)

    # Hash only size-colliding groups
    hash_groups: dict[tuple[int, str], list[FileInfo]] = defaultdict(list)

    for size, group in by_size.items():
        if len(group) < 2:
            continue
        if size < config.hash_min_size:
            # Small files: treat same-size as potential dupes without hashing
            # (or hash them anyway — cheap)
            pass
        for f in group:
            try:
                digest = _hash_file(f.path)
                f.blake3 = digest  # type: ignore[misc]
                hash_groups[(size, digest)].append(f)
            except OSError:
                continue

    # For each hash group, pick canonical (oldest mtime, then shortest path)
    path_to_cls = {c.source: c for c in classifications}

    for (size, digest), group in hash_groups.items():
        if len(group) < 2:
            continue
        group_sorted = sorted(group, key=lambda x: (x.mtime, len(str(x.path)), str(x.path)))
        canonical = group_sorted[0]
        for dup in group_sorted[1:]:
            cls = path_to_cls.get(str(dup.path))
            if cls is not None:
                cls.is_duplicate = True
                cls.canonical_path = str(canonical.path)
                cls.reason += f"; duplicate of {canonical.path.name}"
