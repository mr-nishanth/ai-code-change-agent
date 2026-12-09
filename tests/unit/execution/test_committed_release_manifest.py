"""The committed release manifest is the approved identity: it must load and name an immutable,
digest-pinned reference. A hand edit that breaks the schema is red here, not at worker start."""

from __future__ import annotations

from ai_code_change_agent.execution.docker.release_manifest import (
    DEFAULT_MANIFEST,
    load_release_manifest,
)


def test_the_committed_manifest_is_valid_and_digest_pinned() -> None:
    manifest = load_release_manifest()
    assert DEFAULT_MANIFEST.is_file()
    assert "@sha256:" in manifest.reference and ":" not in manifest.repository.split("/")[-1]
    assert manifest.platform in ("linux/amd64", "linux/arm64")
