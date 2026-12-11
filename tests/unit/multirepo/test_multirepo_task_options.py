"""Multi-repository Stories and the Jira task options: the parent report derives each completed
child's validation outcome from its delivered report, and an upstream contract from a run that
skipped validation is marked for the dependent."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from ai_code_change_agent.application.artifacts.hashing import store_model
from ai_code_change_agent.application.artifacts.models import ArtifactKind, ArtifactScope
from ai_code_change_agent.application.delivery.manifest import DeliveryManifest
from ai_code_change_agent.application.multirepo.models import ChildStatus
from ai_code_change_agent.domain.changes.models import TaskOption
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.validation.schemas import Decision, ValidationReport
from tests.support.live_repos import declare
from tests.unit.multirepo.test_multirepo import (
    artifact_service,
    begin,
    by_key,
    make_real,
    published_backend,
)


async def test_an_upstream_that_skipped_validation_marks_its_contract(tmp_path: Path) -> None:
    coordinator, store, _, _, changes, _ = await published_backend(tmp_path)
    backend = by_key(store, "backend-api")
    assert backend.attempt_id is not None
    web = await begin(store, changes, "web-app")
    ctx = await coordinator.context_for(web.id)
    assert ctx is not None and [c.validated for c in ctx.upstream_contracts] == [True]
    attempt = changes.attempts[backend.attempt_id]
    changes.attempts[attempt.id] = replace(attempt, task_options=(TaskOption.SKIP_VALIDATION,))
    ctx = await coordinator.context_for(web.id)
    assert ctx is not None and [c.validated for c in ctx.upstream_contracts] == [False]


async def test_the_parent_report_states_each_childs_real_validation_outcome(
    tmp_path: Path,
) -> None:
    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, _, _, changes = make_real(artifacts)
    parent = await coordinator.start(
        uuid.uuid4(), "SHOP-100", declare("Repository: acme/a\nRepository: acme/b\n")
    )
    for key, decision in (("a", Decision.PASSED), ("b", Decision.NOT_VALIDATED)):
        attempt = await begin(store, changes, key)
        scope = ArtifactScope(attempt.request_id, attempt.id)
        report = ValidationReport(
            decision=decision, base_commit_sha="c" * 40, validation_policy="standard",
            changeset_sha256="d" * 64, changed_files=[], checks=[], commands=[],
        )  # fmt: skip
        stored = await store_model(artifacts, scope, ArtifactKind.VALIDATION_REPORT, report)
        manifest = DeliveryManifest(
            issue_key="SHOP-100", request_id=str(attempt.request_id), attempt_id=str(attempt.id),
            attempt_number=1, repository_id=str(uuid.uuid4()), base_commit_sha="c" * 40,
            plan_sha256="a" * 64, changeset_ref="art_c", changeset_sha256="d" * 64,
            validation_report_ref=stored.ref, validation_report_sha256=stored.sha256,
            result_tree_hash="e" * 64, branch=f"aica/{key}", commit_message="m",
            commit_time=datetime(2026, 12, 1, tzinfo=UTC),
        )  # fmt: skip
        m = await store_model(artifacts, scope, ArtifactKind.DELIVERY_MANIFEST, manifest)
        changes.attempts[attempt.id] = replace(
            attempt, status=AttemptStatus.COMPLETED, manifest_ref=m.ref, manifest_sha256=m.sha256
        )
        await store.update_child(
            by_key(store, key).id,
            frozenset({ChildStatus.RUNNING}),
            status=ChildStatus.COMPLETED,
            branch=f"aica/{key}",
        )
    loaded, children = await store.load(parent.id)
    text = await coordinator.summary(loaded, children, "SHOP-100")
    a_part, b_part = text.split("2. ", 1)
    assert "Validation: PASSED" in a_part
    assert (
        "Validation: NOT VALIDATED: validation was skipped on request of Jira issue SHOP-100"
        in b_part
    )
    assert "PASSED" not in b_part


async def test_a_childs_taken_branch_is_explained_in_the_parent_report(tmp_path: Path) -> None:
    artifacts = artifact_service(tmp_path / "artifacts")
    coordinator, store, _, _, changes = make_real(artifacts)
    parent = await coordinator.start(
        uuid.uuid4(), "SHOP-100", declare("Repository: acme/a\nRepository: acme/b\n")
    )
    attempt = await begin(store, changes, "a")
    scope = ArtifactScope(attempt.request_id, attempt.id)
    manifest = DeliveryManifest(
        issue_key="SHOP-100", request_id=str(attempt.request_id), attempt_id=str(attempt.id),
        attempt_number=1, repository_id=str(uuid.uuid4()), base_commit_sha="c" * 40,
        plan_sha256="a" * 64, changeset_ref="art_c", changeset_sha256="d" * 64,
        validation_report_ref="art_v", validation_report_sha256="b" * 64,
        result_tree_hash="e" * 64, branch="KAN/SHOP-100", commit_message="m",
        commit_time=datetime(2026, 12, 1, tzinfo=UTC),
    )  # fmt: skip
    stored = await store_model(artifacts, scope, ArtifactKind.DELIVERY_MANIFEST, manifest)
    attempt = replace(
        attempt,
        status=AttemptStatus.FAILED,
        failure_code="branch_conflict",
        manifest_ref=stored.ref,
        manifest_sha256=stored.sha256,
    )
    changes.attempts[attempt.id] = attempt
    await coordinator.child_finished(by_key(store, "a").id, attempt)
    loaded, children = await store.load(parent.id)
    text = await coordinator.summary(loaded, children, "SHOP-100")
    assert "Reason: branch_conflict" in text
    assert "Branch KAN/SHOP-100 already exists in the repository" in text
