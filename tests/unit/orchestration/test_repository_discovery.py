"""What planning provisions, stores and logs about a repository's manifests."""

import json
from pathlib import Path
from typing import Any

from structlog.testing import capture_logs

from ai_code_change_agent.application.artifacts.hashing import canonical_json, load_verified
from ai_code_change_agent.application.artifacts.models import ArtifactKind
from ai_code_change_agent.application.artifacts.redaction import find_secrets
from ai_code_change_agent.application.artifacts.service import prepare_for_storage
from ai_code_change_agent.domain.changes.states import AttemptStatus as S
from ai_code_change_agent.domain.dependencies.inventory import (
    InventoryNotice,
    ManifestRecord,
    RepositoryInventory,
)
from ai_code_change_agent.domain.dependencies.manifests import (
    ManifestDiscoveryResult,
)
from ai_code_change_agent.execution.docker.dependencies import DockerDependencyPreparer
from ai_code_change_agent.orchestration.steps import (
    MAX_STORED_INVENTORY_CHARS,
    CodeChangeSteps,
    RepositoryDependenciesDoc,
)
from tests.support.dependencies import discover_dependencies_from_files
from tests.support.dependency_fakes import PublishedVerifier, StaticEgress
from tests.support.workflow import make_rig
from tests.unit.execution.test_dependency_preparer import FakeDocker
from tests.unit.orchestration.test_automatic_workflow import (
    FakePreparer,
    _patch_baseline_files,
    run,
)


async def _stored(rig: Any) -> RepositoryDependenciesDoc:
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    scope = CodeChangeSteps._scope(att)
    (meta,) = [
        m for m in await rig.artifacts.list(scope) if m.kind is ArtifactKind.REPOSITORY_DEPENDENCIES
    ]
    return await load_verified(
        rig.artifacts, scope, meta.id, meta.sha256, RepositoryDependenciesDoc
    )


def _event(logs: list[Any], name: str) -> dict[str, Any]:
    (found,) = [line for line in logs if line["event"] == name]
    return dict(found)


async def test_planning_provisions_requirements_behind_a_build_only_pyproject(
    tmp_path: Path,
) -> None:
    preparer = FakePreparer(tmp_path / "deps")
    rig = await make_rig(tmp_path, approval_mode="automatic", dependencies=preparer)
    token = "ghp_" + "a1B2" * 10
    _patch_baseline_files(
        rig,
        {
            "pyproject.toml": b'[build-system]\nrequires = ["setuptools"]\n',
            "requirements.txt": b"flask==3.1.0\n",
            "poetry.lock": b"",
            ".python-version": b"3.9\n",
            f"{token}/requirements.txt": f"{token}\n".encode(),
            "pytest.ini": f"[pytest]\ntestpaths = {token} tests\n".encode(),
        },
    )
    with capture_logs() as logs:
        assert await run(rig) is S.COMPLETED
    assert [r.requirement() for r in preparer.calls[0]] == ["flask==3.1.0"]

    doc = await _stored(rig)
    assert doc.warnings == [
        "pyproject_declares_no_dependencies",
        "python_version_file_unsupported",
        "unread_poetry_lock",
    ]
    assert {m.path for m in doc.inventory.manifests} >= {"pyproject.toml", "requirements.txt"}
    assert doc.to_result().inventory == doc.inventory
    assert doc.to_result().warnings == tuple(doc.warnings)
    text = doc.model_dump_json()
    assert token not in text and find_secrets(text) == []

    line = _event(logs, "repository_dependencies_discovered")
    assert (line["source_kind"], line["provisioned"]) == ("requirements.txt", 1)
    assert line["manifests"] == len(doc.inventory.manifests)
    assert (
        "unread_poetry_lock" in line["warnings"] and "unstorable_path_omitted" in line["warnings"]
    )
    assert token not in json.dumps(logs, default=str)


async def test_competing_lockfiles_block_planning_and_log_a_safe_detail(tmp_path: Path) -> None:
    rig = await make_rig(tmp_path, approval_mode="automatic")
    _patch_baseline_files(
        rig,
        {
            "pyproject.toml": b"[tool.poetry]\npackage-mode = false\n",
            "uv.lock": b"version = 1\n",
            "poetry.lock": b"",
        },
    )
    with capture_logs() as logs:
        assert await run(rig) is S.BLOCKED
    att = await rig.deps.changes.get_attempt(rig.attempt_id)
    assert att.failure_code == "dependency_manifest_conflict"
    line = _event(logs, "repository_dependencies_refused")
    assert (line["code"], line["detail"]) == (
        "dependency_manifest_conflict",
        "uv_lock_and_poetry_lock",
    )
    # the safe inventory summary: counts and fixed codes only
    assert (line["manifests"], line["lockfiles"]) == (3, 2)
    assert "uv_lock_and_poetry_lock" in line["conflicts"]
    assert "source_kind" not in line
    ((_, text),) = rig.reporter.reports
    assert "dependency_manifest_conflict" in text and "dependency preparation" in text
    assert "keep the lockfile of the package manager the repository uses" in text
    assert "temporary cause" not in text


def test_an_artifact_stored_before_the_inventory_still_loads() -> None:
    old = (
        b'{"build_system":[],"optional":{},"provisioned":[{"extras":[],"hashes":[],'
        b'"name":"flask","specifiers":["==3.1.0"]}],"requires_python":null,"runtime":[],'
        b'"source_kind":"requirements.txt","sources":["requirements.txt"],"test_dev":[]}'
    )
    result = RepositoryDependenciesDoc.model_validate_json(old).to_result()
    assert [r.requirement() for r in result.provisioned] == ["flask==3.1.0"]
    assert (result.warnings, result.inventory) == ((), RepositoryInventory())


def test_a_stored_inventory_is_bounded() -> None:
    files = {"requirements.txt": b"flask\n"}
    refs = "".join(f"-r {'r' * 200}{i}.txt\n" for i in range(20))
    for n in range(150):
        files[f"svc{n:03}/requirements.txt"] = refs.encode()
        for i in range(20):
            files[f"svc{n:03}/{'r' * 200}{i}.txt"] = b""
    found = discover_dependencies_from_files(files)
    doc = RepositoryDependenciesDoc.from_result(found)
    assert len(canonical_json(doc)) < MAX_STORED_INVENTORY_CHARS + 5_000
    assert "requirements.txt" in {m.path for m in doc.inventory.manifests}
    assert InventoryNotice("inventory_truncated_for_storage") in doc.inventory.warnings
    assert [r.name for r in doc.to_result().provisioned] == ["flask"]


def test_an_inventory_the_secret_scanner_refuses_is_withheld() -> None:
    """The domain filters by shape; the scanner stays the authority."""
    leaked = ManifestRecord(
        path="ghp_" + "a1B2" * 10,
        type="requirements",
        project_root=".",
        package_manager="pip",
        language="python",
    )
    found = ManifestDiscoveryResult(inventory=RepositoryInventory(manifests=(leaked,)))
    doc = RepositoryDependenciesDoc.from_result(found)
    assert doc.inventory == RepositoryInventory(warnings=(InventoryNotice("inventory_withheld"),))
    prepare_for_storage(ArtifactKind.REPOSITORY_DEPENDENCIES, canonical_json(doc))


def test_an_unaffected_repository_keeps_its_bundle_key(tmp_path: Path) -> None:
    found = discover_dependencies_from_files(
        {
            "pyproject.toml": b'[project]\nname = "x"\ndependencies = ["flask>=3.0"]\n'
            b'[dependency-groups]\ndev = ["pytest>=8.3"]\n',
            "requirements.txt": b"click\n",
            "poetry.lock": b"",
        }
    )
    stored = RepositoryDependenciesDoc.model_validate_json(
        canonical_json(RepositoryDependenciesDoc.from_result(found))
    ).to_result()
    assert [r.cache_token() for r in stored.provisioned] == ["flask>=3.0", "pytest>=8.3"]
    preparer = DockerDependencyPreparer(
        root=tmp_path,
        image="img",
        index_url="https://pypi.org/simple",
        runner=FakeDocker(),
        egress=StaticEgress(),
        verifier=PublishedVerifier(),
    )
    assert preparer.key(stored.provisioned) == preparer.key(found.provisioned)
