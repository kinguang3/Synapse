from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import pathspec

from synapse.core.paths import relative_posix
from synapse.ingestion.ignore import DEFAULT_IGNORED_DIRS, load_ignore_spec
from synapse.parsers.registry import ParserRegistry

_BINARY_SAMPLE = 8192
_BINARY_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".gz",
    ".tar",
    ".7z",
    ".rar",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".pyc",
    ".pyo",
    ".class",
    ".jar",
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".mp3",
    ".mp4",
    ".mov",
    ".avi",
    ".sqlite",
    ".db",
}


@dataclass(slots=True)
class FileInfo:
    path: Path
    relative_path: str
    size_bytes: int
    mtime_ns: int
    language: str | None


@dataclass(slots=True)
class ScanResult:
    files: list[FileInfo] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class Scanner:
    def __init__(
        self,
        registry: ParserRegistry,
        *,
        max_file_bytes: int = 2_000_000,
        follow_symlinks: bool = False,
    ) -> None:
        self._registry = registry
        self._max_file_bytes = max_file_bytes
        self._follow_symlinks = follow_symlinks

    def scan(self, root: Path) -> ScanResult:
        root = root.resolve()
        spec = load_ignore_spec(root)
        supported = self._registry.supported_suffixes
        result = ScanResult()

        stack = [root]
        seen_dirs: set[str] = set()
        while stack:
            current = stack.pop()
            try:
                current_id = os.path.normcase(str(current.resolve()))
            except OSError as exc:
                result.errors.append(f"{current}: {exc}")
                continue
            if current_id in seen_dirs:
                continue
            seen_dirs.add(current_id)
            try:
                entries = list(os.scandir(current))
            except OSError as exc:
                relative = "." if current == root else relative_posix(root, current)
                result.errors.append(f"{relative}: {exc}")
                continue

            for entry in entries:
                try:
                    is_dir = entry.is_dir(follow_symlinks=self._follow_symlinks)
                    is_file = False if is_dir else entry.is_file(follow_symlinks=True)
                except OSError as exc:
                    result.errors.append(f"{entry.name}: {exc}")
                    continue
                if is_dir:
                    if entry.name in DEFAULT_IGNORED_DIRS:
                        continue
                    if not self._follow_symlinks and entry.is_symlink():
                        continue
                    directory = Path(entry.path)
                    try:
                        relative_dir = relative_posix(root, directory) + "/"
                    except ValueError:
                        continue
                    if self._is_ignored(spec, relative_dir):
                        continue
                    stack.append(directory)
                    continue
                if not is_file or entry.name.startswith("."):
                    continue
                path = Path(entry.path)
                suffix = path.suffix.lower()
                if suffix in _BINARY_SUFFIXES or suffix not in supported:
                    continue
                relative = relative_posix(root, path)
                if self._is_ignored(spec, relative):
                    continue
                try:
                    stat = entry.stat(follow_symlinks=True)
                except OSError as exc:
                    result.errors.append(f"{relative}: {exc}")
                    continue
                if stat.st_size > self._max_file_bytes:
                    continue
                try:
                    if not self._looks_like_text(path):
                        continue
                except OSError as exc:
                    result.errors.append(f"{relative}: {exc}")
                    continue
                result.files.append(
                    FileInfo(
                        path=path,
                        relative_path=relative,
                        size_bytes=stat.st_size,
                        mtime_ns=stat.st_mtime_ns,
                        language=self._registry.language_for(path),
                    )
                )
        result.files.sort(key=lambda item: item.relative_path)
        return result

    @staticmethod
    def _is_ignored(spec: pathspec.PathSpec, relative_path: str) -> bool:
        return spec.match_file(relative_path)

    @staticmethod
    def _looks_like_text(path: Path) -> bool:
        with path.open("rb") as handle:
            return b"\x00" not in handle.read(_BINARY_SAMPLE)
