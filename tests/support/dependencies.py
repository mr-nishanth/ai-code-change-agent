"""Dependency discovery over an in-memory file map, so tests need no checkout on disk. The
parsing is the production `_discover`."""

import heapq
from collections.abc import Mapping

from ai_code_change_agent.domain.dependencies.inventory import DirEntry
from ai_code_change_agent.domain.dependencies.manifests import (
    MAX_MANIFEST_BYTES,
    MAX_TOTAL_MANIFEST_BYTES,
    ManifestDiscoveryResult,
    _discover,
)
from ai_code_change_agent.domain.dependencies.paths import validate_manifest_relpath
from ai_code_change_agent.domain.dependencies.policy import (
    DependencyFailureCode,
    DependencyPolicyError,
    TargetEnvironment,
)


def _directory_tree(files: Mapping[str, bytes]) -> dict[str, dict[str, DirEntry]]:
    """directory -> its entries, for an in-memory file map (a directory wins over a file)."""
    tree: dict[str, dict[str, DirEntry]] = {"": {}}
    for path, content in files.items():
        parts = path.split("/")
        parent = ""
        for part in parts[:-1]:
            tree.setdefault(parent, {})[part] = DirEntry(part, "directory")
            parent = f"{parent}/{part}" if parent else part
        existing = tree.setdefault(parent, {}).get(parts[-1])
        if existing is None:
            tree[parent][parts[-1]] = DirEntry(parts[-1], "file", len(content))
    return tree


class MappingRepoReader:
    """In-memory ``_RepoReader`` over verified baseline file bytes."""

    def __init__(self, files: Mapping[str, bytes]) -> None:
        self._files: dict[str, bytes] = {}
        for raw_path, content in files.items():
            # Keep normal repo files accessible; unsafe paths simply won't match valid names.
            norm = raw_path
            while norm.startswith("./"):
                norm = norm[2:]
            self._files[norm] = content
        self._total_bytes = 0
        self._tree: dict[str, dict[str, DirEntry]] | None = None

    def exists_regular(self, relpath: str) -> bool:
        clean = validate_manifest_relpath(relpath)
        return clean in self._files

    def list_dir(self, relpath: str, limit: int) -> tuple[list[DirEntry], bool]:
        if self._tree is None:
            self._tree = _directory_tree(self._files)
        entries = self._tree.get(relpath, {})
        names = heapq.nsmallest(limit + 1, entries)
        return [entries[name] for name in names[:limit]], len(names) > limit

    def read_bytes(self, relpath: str) -> bytes:
        clean = validate_manifest_relpath(relpath)
        data = self._files.get(clean)
        if data is None:
            raise DependencyPolicyError(
                DependencyFailureCode.MANIFEST_INVALID, detail=f"missing_include:{clean}"
            )
        if len(data) > MAX_MANIFEST_BYTES:
            raise DependencyPolicyError(
                DependencyFailureCode.LIMIT_EXCEEDED, detail=f"manifest_too_large:{clean}"
            )
        return data

    def read_text(self, relpath: str) -> str:
        clean = validate_manifest_relpath(relpath)
        data = self.read_bytes(clean)
        self._total_bytes += len(data)
        if self._total_bytes > MAX_TOTAL_MANIFEST_BYTES:
            raise DependencyPolicyError(
                DependencyFailureCode.LIMIT_EXCEEDED, detail="total_manifest_bytes_exceeded"
            )
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            raise DependencyPolicyError(
                DependencyFailureCode.MANIFEST_INVALID, detail=f"invalid_utf8:{clean}"
            ) from None


def discover_dependencies_from_files(
    files: Mapping[str, bytes],
    *,
    max_packages: int = 60,
    target_env: TargetEnvironment | None = None,
    expected_index_url: str | None = None,
) -> ManifestDiscoveryResult:
    """Safely discover and parse dependency manifests from an in-memory file map."""
    return _discover(
        MappingRepoReader(files),
        max_packages=max_packages,
        target_env=target_env,
        expected_index_url=expected_index_url,
    )
