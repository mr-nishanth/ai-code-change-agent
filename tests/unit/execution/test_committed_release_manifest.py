"""The committed release manifest is the approved identity: it must load and name an immutable,
digest-pinned reference. A hand edit that breaks the schema is red here, not at worker start."""

from __future__ import annotations

from ai_code_change_agent.execution.browser.protocol import PLAYWRIGHT_VERSION
from ai_code_change_agent.execution.docker.release_manifest import (
    DEFAULT_BROWSER_MANIFEST,
    DEFAULT_MANIFEST,
    load_browser_release_manifest,
    load_release_manifest,
)


def test_the_committed_browser_manifest_is_valid_digest_pinned_and_matches_the_client() -> None:
    manifest = load_browser_release_manifest()
    assert DEFAULT_BROWSER_MANIFEST.is_file()
    assert "@sha256:" in manifest.reference and ":" not in manifest.repository.split("/")[-1]
    assert manifest.platform in ("linux/amd64", "linux/arm64")
    assert manifest.playwright_version == PLAYWRIGHT_VERSION  # the client in this checkout


def test_the_committed_manifest_is_valid_and_digest_pinned() -> None:
    manifest = load_release_manifest()
    assert DEFAULT_MANIFEST.is_file()
    assert "@sha256:" in manifest.reference and ":" not in manifest.repository.split("/")[-1]
    assert manifest.platform in ("linux/amd64", "linux/arm64")
