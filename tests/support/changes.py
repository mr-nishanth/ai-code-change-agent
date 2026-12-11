"""In-memory change store and request fixtures (unit tests only)."""

import uuid
from dataclasses import replace
from datetime import UTC, datetime
from types import TracebackType
from typing import Any, Self

from ai_code_change_agent.application.changes.ports import AttemptListing
from ai_code_change_agent.application.changes.service import CodeChangeService
from ai_code_change_agent.application.jira.task_options import TaskOptions
from ai_code_change_agent.domain.changes.errors import ChangeConflictError
from ai_code_change_agent.domain.changes.models import (
    Approval,
    CodeChangeAttempt,
    CodeChangeRequest,
    TaskOption,
)
from ai_code_change_agent.domain.repositories.target import RepositoryTarget


def _default_target() -> RepositoryTarget:
    return RepositoryTarget(
        provider="github",
        owner="acme",
        name="shop-service",
        provider_repository_id="424242",
        default_branch="main",
        resolved_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


class _State:
    def __init__(self) -> None:
        self.requests: dict[uuid.UUID, CodeChangeRequest] = {}
        self.attempts: dict[uuid.UUID, CodeChangeAttempt] = {}
        self.approvals: list[Approval] = []
        self.revocations: dict[tuple[uuid.UUID, uuid.UUID], str] = {}
        self.uses: dict[tuple[uuid.UUID, uuid.UUID], tuple[str, str]] = {}
        self.created: dict[uuid.UUID, datetime] = {}
        self.threads: dict[uuid.UUID, list[str]] = {}


class MemoryChangeStore:
    def __init__(self, state: _State) -> None:
        self.s = state

    async def get_request(self, request_id: uuid.UUID) -> CodeChangeRequest | None:
        return self.s.requests.get(request_id)

    lock_request = get_request

    async def update_request(self, request: CodeChangeRequest) -> None:
        self.s.requests[request.id] = request

    async def get_attempt(self, attempt_id: uuid.UUID) -> CodeChangeAttempt | None:
        return self.s.attempts.get(attempt_id)

    lock_attempt = get_attempt

    async def list_attempts(self, request_id: uuid.UUID) -> list[CodeChangeAttempt]:
        return sorted(
            (a for a in self.s.attempts.values() if a.request_id == request_id),
            key=lambda a: a.number,
        )

    async def add_attempt(self, attempt: CodeChangeAttempt) -> None:
        self.s.attempts[attempt.id] = attempt
        self.s.created[attempt.id] = datetime.now(UTC)

    async def update_attempt(self, attempt: CodeChangeAttempt, *, expected_version: int) -> None:
        if self.s.attempts[attempt.id].row_version != expected_version:
            raise ChangeConflictError("attempt_changed_concurrently")
        self.s.attempts[attempt.id] = attempt

    async def add_approval(self, approval: Approval) -> None:
        self.s.approvals.append(approval)

    async def list_approvals(self, attempt_id: uuid.UUID) -> list[Approval]:
        return [a for a in self.s.approvals if a.attempt_id == attempt_id]

    async def add_revocation(
        self, attempt_id: uuid.UUID, approval_id: uuid.UUID, seal: str
    ) -> None:
        self.s.revocations[(attempt_id, approval_id)] = seal

    async def list_revocations(self, attempt_id: uuid.UUID) -> list[tuple[uuid.UUID, str]]:
        return [
            (approval_id, seal)
            for (stored_attempt, approval_id), seal in self.s.revocations.items()
            if stored_attempt == attempt_id
        ]

    async def claim_approval_use(
        self, attempt_id: uuid.UUID, approval_id: uuid.UUID, manifest_sha256: str, seal: str
    ) -> bool:
        key = (attempt_id, approval_id)
        current = self.s.uses.get(key)
        if current is None:
            self.s.uses[key] = (manifest_sha256, seal)
            return True
        return current == (manifest_sha256, seal)

    async def list_recent_attempts(self, limit: int) -> list[AttemptListing]:
        now = datetime.now(UTC)
        listings = []
        for attempt_id, attempt in self.s.attempts.items():
            created = self.s.created.get(attempt_id, now)
            listings.append(AttemptListing(attempt, created, created))
        return sorted(listings, key=lambda x: x.created_at, reverse=True)[: max(limit, 0)]

    async def record_agent_thread(self, attempt_id: uuid.UUID, thread_id: str) -> None:
        runs = self.s.threads.setdefault(attempt_id, [])
        if thread_id not in runs:
            runs.append(thread_id)

    async def agent_threads(self, attempt_id: uuid.UUID) -> list[str]:
        return list(self.s.threads.get(attempt_id, []))


class MemoryChangeUow:
    def __init__(self, state: _State) -> None:
        self._state = state
        self.store = MemoryChangeStore(state)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None

    async def commit(self) -> None:
        return None


class MemoryChanges:
    def __init__(self) -> None:
        self.state = _State()

    def uow(self) -> MemoryChangeUow:
        return MemoryChangeUow(self.state)

    def service(self, **kw: Any) -> CodeChangeService:
        return CodeChangeService(self.uow, **kw)

    def add_request(
        self,
        *,
        repository_id: uuid.UUID | None = None,
        profile_version_id: uuid.UUID | None = None,
        key: str = "SHOP-1",
        project: str = "SHOP",
        target: RepositoryTarget | None = None,
    ) -> CodeChangeRequest:
        if target is None and repository_id is not None:
            target = _default_target()  # an assigned request always carries its live-checked target
        req = CodeChangeRequest(
            uuid.uuid4(), "10001", key, project, repository_id, profile_version_id, target=target
        )
        self.state.requests[req.id] = req
        return req

    def force(self, attempt_id: uuid.UUID, **changes: Any) -> None:
        self.state.attempts[attempt_id] = replace(self.state.attempts[attempt_id], **changes)


def python_profile(key: str = "shop-service", **over: Any) -> dict[str, Any]:
    def cmd(cid: str, kind: str, *argv: str) -> dict[str, Any]:
        return {
            "id": cid,
            "kind": kind,
            "toolchain": "python",
            "argv": list(argv),
            "network": "none",
            "timeout_seconds": 120,
        }

    doc: dict[str, Any] = {
        "schema_version": 1,
        "repository_key": key,
        "languages": ["Python"],
        "toolchains": ["python"],
        "capabilities": ["test_run", "lint_run"],
        "command_policy": "default-v1",
        "validation_policy": "standard",
        "commands": [
            cmd("test", "test", "python", "-m", "pytest", "-q"),
            cmd("lint", "lint", "ruff", "check", "app"),
        ],
    }
    doc.update(over)
    return doc


# the "Add tests" task option: validation writes and runs tests (without it no test runs)
ADD_TESTS = TaskOptions(frozenset({TaskOption.ADD_TESTS}))
