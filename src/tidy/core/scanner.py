"""Filesystem scanner — confined to the given root, never follows escaping symlinks."""

from __future__ import annotations

import os
import stat
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from tidy.models.config import TidyConfig
from tidy.models.file_info import FileInfo

# Optional MIME detection
try:
    import magic

    _MAGIC = magic.Magic(mime=True)
except Exception:  # pragma: no cover
    _MAGIC = None


def _safe_resolve(path: Path, root: Path) -> Optional[Path]:
    """Resolve path and ensure it stays under root. Return None if it escapes."""
    try:
        resolved = path.resolve()
        root_resolved = root.resolve()
        # Commonpath raises ValueError if on different drives (Windows) or no common path
        if os.path.commonpath([str(resolved), str(root_resolved)]) != str(root_resolved):
            return None
        return resolved
    except (OSError, ValueError):
        return None


def _mime_of(path: Path) -> Optional[str]:
    if _MAGIC is None:
        return None
    try:
        return _MAGIC.from_file(str(path))
    except Exception:
        return None


def _stat_file(path: Path, root: Path, depth: int) -> Optional[FileInfo]:
    """Collect metadata for a single path. Returns None on error or escape."""
    try:
        st = path.lstat()  # do not follow symlink for the stat itself
    except OSError:
        return None

    is_symlink = stat.S_ISLNK(st.st_mode)
    is_dir = stat.S_ISDIR(st.st_mode) and not is_symlink

    # Symlink handling: refuse to follow if it escapes the root
    if is_symlink:
        target = _safe_resolve(path, root)
        if target is None:
            return None  # escaping symlink — ignore
        # We still record the symlink itself, not its target contents
        # (we never traverse into symlink dirs)

    try:
        mtime = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc)
    except (OSError, OverflowError, ValueError):
        mtime = datetime.now(timezone.utc)

    ext = path.suffix.lower().lstrip(".") if path.suffix else ""
    mime = None if is_dir else _mime_of(path)

    is_empty_dir = False
    if is_dir:
        try:
            is_empty_dir = not any(path.iterdir())
        except OSError:
            is_empty_dir = False

    return FileInfo(
        path=path,
        size=st.st_size if not is_dir else 0,
        extension=ext,
        mime=mime,
        mtime=mtime,
        inode=st.st_ino,
        is_dir=is_dir,
        is_symlink=is_symlink,
        is_empty_dir=is_empty_dir,
        depth=depth,
    )


def scan(
    root: Path,
    config: TidyConfig,
    *,
    max_workers: int = 8,
) -> tuple[list[FileInfo], list[str]]:
    """Walk *root* and return (files, errors).

    Scope confinement:
    - Never follows symlinks that escape *root*.
    - Stops at *config.max_scan_depth*.
    - Skips the internal ``.tidy`` directory.
    """
    root = root.resolve()
    if not root.is_dir():
        return [], [f"Not a directory: {root}"]

    files: list[FileInfo] = []
    errors: list[str] = []
    tidy_dir = root / ".tidy"

    # Collect candidate paths first (depth-first with os.walk is fine)
    candidates: list[tuple[Path, int]] = []

    for dirpath, dirnames, filenames in os.walk(
        root,
        topdown=True,
        followlinks=False,  # never follow symlinks
        onerror=lambda e: errors.append(str(e)),
    ):
        current = Path(dirpath)
        try:
            depth = len(current.relative_to(root).parts)
        except ValueError:
            # somehow escaped — skip
            dirnames.clear()
            continue

        # Prune .tidy and excessive depth
        dirnames[:] = [
            d
            for d in dirnames
            if d != ".tidy"
            and not (current / d).is_symlink()  # do not descend into symlink dirs
            and depth + 1 <= config.max_scan_depth
        ]

        # Also record the directory itself (for empty-dir detection)
        if current != root:
            candidates.append((current, depth))

        for name in filenames:
            candidates.append((current / name, depth + 1))

    # Parallel metadata collection
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            pool.submit(_stat_file, path, root, depth): path for path, depth in candidates
        }
        for fut in as_completed(futures):
            path = futures[fut]
            try:
                info = fut.result()
                if info is not None:
                    files.append(info)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{path}: {exc}")

    # Stable ordering for reproducibility
    files.sort(key=lambda f: str(f.path))
    return files, errors
