"""The Python dependency toolchain: today's manifest discovery, request merge and wheel bundle,
unchanged (ADR-010). Wraps discover_repository_dependencies, merge_dependency_requests and the
DependencyPreparer."""

import asyncio
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ai_code_change_agent.application.dependencies.ports import DependencyBundle, DependencyPreparer
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.dependencies.inventory import RepositoryInventory
from ai_code_change_agent.domain.dependencies.manifests import (
    ManifestDiscoveryResult,
    discover_repository_dependencies,
    inventory_repository_tree,
    merge_dependency_requests,
    safe_policy_detail,
)
from ai_code_change_agent.domain.dependencies.policy import (
    DependencyFailureCode,
    DependencyPolicyError,
    DependencyRequest,
)

_log = get_logger("workflow")


def inventory_summary(
    inventory: RepositoryInventory, warnings: Sequence[str] = ()
) -> dict[str, Any]:
    """Counts and fixed codes only, for a log line about a repository's dependency files."""
    return {
        "manifests": len(inventory.manifests),
        "lockfiles": len(inventory.lockfiles),
        "python_declarations": len(inventory.python_declarations),
        "test_configs": len(inventory.test_configs),
        "excluded": len(inventory.excluded),
        "warnings": sorted({*warnings, *(n.code for n in inventory.warnings)}),
        "conflicts": sorted({n.code for n in inventory.conflicts}),
    }


class PythonDependencyToolchain:
    """`DependencyToolchain` for Python repositories."""

    def __init__(
        self,
        *,
        max_packages: int,
        index_url: str,
        preparer: DependencyPreparer | None,
    ) -> None:
        self.max_packages = max_packages
        self.index_url = index_url  # the only index a manifest may name
        self.preparer = preparer

    async def discover(self, baseline_tree: Path) -> ManifestDiscoveryResult:
        try:
            return await asyncio.to_thread(
                discover_repository_dependencies,
                baseline_tree,
                max_packages=self.max_packages,
                expected_index_url=self.index_url,
            )
        except DependencyPolicyError as exc:
            # what the repository holds, so the refusal can be understood (never raises)
            inventory = await asyncio.to_thread(inventory_repository_tree, baseline_tree)
            _log.warning(
                "repository_dependencies_refused",
                code=exc.code,
                detail=safe_policy_detail(exc),
                **inventory_summary(inventory),
            )
            raise

    def merge(
        self, discovered: ManifestDiscoveryResult, plan_dependencies: Sequence[str]
    ) -> tuple[DependencyRequest, ...]:
        return merge_dependency_requests(
            discovered, plan_dependencies, max_packages=self.max_packages
        )

    async def bundle(self, requests: tuple[DependencyRequest, ...]) -> DependencyBundle | None:
        if not requests:
            return None
        if self.preparer is None:
            raise DependencyPolicyError(DependencyFailureCode.PREPARATION_UNAVAILABLE)
        return await self.preparer.prepare(requests)
