"""What the workflow steps need from a toolchain's dependency handling (execution adapters,
docs/architecture/LLD.md). The steps decide when to discover, merge and bundle; the toolchain only
knows how, for its own manifests and package format."""

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from ai_code_change_agent.application.dependencies.ports import DependencyBundle
from ai_code_change_agent.domain.dependencies.manifests import ManifestDiscoveryResult
from ai_code_change_agent.domain.dependencies.policy import DependencyRequest


class DependencyToolchain(Protocol):
    async def discover(self, baseline_tree: Path) -> ManifestDiscoveryResult:
        """The repository's declared dependencies at baseline. Raises an error carrying a
        `dependency_*` code when they are refused (after logging what the repository holds)."""
        ...

    def merge(
        self, discovered: ManifestDiscoveryResult, plan_dependencies: Sequence[str]
    ) -> tuple[DependencyRequest, ...]:
        """The discovered dependencies merged with the plan's requests (deterministic)."""
        ...

    async def bundle(self, requests: tuple[DependencyRequest, ...]) -> DependencyBundle | None:
        """The trusted, hash-locked bundle for `requests`; None when nothing was requested."""
        ...
