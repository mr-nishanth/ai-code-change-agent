"""Code change use cases: the only way attempts change state or receive approvals.

Each method is one transaction: the attempt row is locked, the domain method decides, the request
status projection is updated in the same transaction. A mutation that loses an optimistic race
(`ConcurrentModificationError`) is retried as a whole method in a new unit of work (bounded, full
jitter; DYNAMODB-DATA-MODEL.md 5.1); genuine conflicts are not retried.
"""

import asyncio
import uuid
from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from typing import Any

from ai_code_change_agent.application.changes.ports import AttemptListing, ChangeUnitOfWork
from ai_code_change_agent.application.retry import Sleep, retry_concurrent
from ai_code_change_agent.domain.changes.approval_seal import ApprovalAuthority
from ai_code_change_agent.domain.changes.errors import (
    ActiveAttemptError,
    ApprovalRequiredError,
    ChangeNotFoundError,
    ChangeValidationError,
    ImmutableAssignmentError,
)
from ai_code_change_agent.domain.changes.models import (
    Approval,
    ApprovalDecision,
    ApprovalGate,
    CodeChangeAttempt,
    CodeChangeRequest,
    RepairEvidence,
    TaskOption,
)
from ai_code_change_agent.domain.changes.revisions import RevisionLink, newest_delivered
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.domain.repositories.target import RepositoryTarget

UowFactory = Callable[[], ChangeUnitOfWork]
S = AttemptStatus


class CodeChangeService:
    def __init__(
        self,
        uow: UowFactory,
        *,
        max_repairs: int = 1,
        sleep: Sleep = asyncio.sleep,
        authority: ApprovalAuthority | None = None,
    ) -> None:
        self._uow = uow
        self._max_repairs = max_repairs
        self._sleep = sleep
        self._authority = authority

    async def get_request(self, request_id: uuid.UUID) -> CodeChangeRequest:
        async with self._uow() as uow:
            req = await uow.store.get_request(request_id)
        if req is None:
            raise ChangeNotFoundError("request_not_found")
        return req

    async def get_attempt(self, attempt_id: uuid.UUID) -> CodeChangeAttempt:
        async with self._uow() as uow:
            att = await uow.store.get_attempt(attempt_id)
        if att is None:
            raise ChangeNotFoundError("attempt_not_found")
        return att

    async def list_attempts(self, request_id: uuid.UUID) -> list[CodeChangeAttempt]:
        """Every attempt of the request, by number (a consistent read)."""
        async with self._uow() as uow:
            return await uow.store.list_attempts(request_id)

    async def approvals(self, attempt_id: uuid.UUID) -> list[Approval]:
        async with self._uow() as uow:
            attempt = await uow.store.get_attempt(attempt_id)
            if attempt is None:
                return []
            return await self._accepted(uow, attempt)

    async def recent_attempts(self, limit: int) -> list[AttemptListing]:
        """Newest first, at most `limit` (attempt listing, eventually consistent)."""
        async with self._uow() as uow:
            return await uow.store.list_recent_attempts(limit)

    @retry_concurrent
    async def record_agent_thread(self, attempt_id: uuid.UUID, thread_id: str) -> None:
        """Index an agent run's checkpoint thread (`attempt:<aid>:...`) under its attempt."""
        if not thread_id.startswith(f"attempt:{attempt_id}:"):
            raise ValueError("thread id does not belong to the attempt")
        async with self._uow() as uow:
            await uow.store.record_agent_thread(attempt_id, thread_id)
            await uow.commit()

    async def agent_threads(self, attempt_id: uuid.UUID) -> list[str]:
        async with self._uow() as uow:
            return await uow.store.agent_threads(attempt_id)

    @retry_concurrent
    async def assign_repository(
        self,
        request_id: uuid.UUID,
        repository_id: uuid.UUID,
        profile_version_id: uuid.UUID,
        *,
        target: RepositoryTarget | None = None,
        resolution: Mapping[str, Any] | None = None,
    ) -> CodeChangeRequest:
        """Set from the resolver's result. Another repository is always refused; a different
        profile version of the same repository only when no attempt is active. A live-resolved
        `target` (its `repository_id` must match) is stored with it, once: a stored target is
        never replaced, so retries keep the identity resolved first."""
        if target is not None and target.repository_id != repository_id:
            raise ChangeValidationError("repository_target_mismatch")
        async with self._uow() as uow:
            req = await uow.store.lock_request(request_id)
            if req is None:
                raise ChangeNotFoundError("request_not_found")
            if req.repository_id is not None:
                if req.repository_id != repository_id:
                    raise ImmutableAssignmentError("repository_already_assigned")
                if req.profile_version_id == profile_version_id:
                    if req.target is not None or target is None:
                        return req  # idempotent; a stored target is never replaced
                elif any(not a.terminal for a in await uow.store.list_attempts(request_id)):
                    # A newer profile version of the same repository may replace a stale one,
                    # but only between attempts: a running attempt keeps its pinned profile.
                    raise ImmutableAssignmentError("repository_already_assigned")
            req = replace(
                req,
                repository_id=repository_id,
                profile_version_id=profile_version_id,
                target=req.target or target,
                resolution=req.resolution or resolution,
            )
            await uow.store.update_request(req)
            await uow.commit()
            return req

    @retry_concurrent
    async def record_resolution(
        self, request_id: uuid.UUID, resolution: Mapping[str, Any]
    ) -> CodeChangeRequest:
        """Store the resolution snapshot once; a stored one is never replaced."""
        async with self._uow() as uow:
            req = await uow.store.lock_request(request_id)
            if req is None:
                raise ChangeNotFoundError("request_not_found")
            if req.resolution is not None:
                return req
            req = replace(req, resolution=resolution)
            await uow.store.update_request(req)
            await uow.commit()
            return req

    @retry_concurrent
    async def refuse_request(self, request_id: uuid.UUID) -> bool:
        """Intake refused the request (for example its repository failed the live check): no attempt
        will start from this intake (it is never re-run), so the status projection becomes the
        terminal BLOCKED instead of staying RECEIVED. Only a request that never had an attempt
        changes, and only once: a redelivered intake job writes nothing. True when it changed."""
        async with self._uow() as uow:
            req = await uow.store.lock_request(request_id)
            if req is None:
                raise ChangeNotFoundError("request_not_found")
            if req.current_attempt_id is not None or req.status != "RECEIVED":
                return False
            await uow.store.update_request(replace(req, status=AttemptStatus.BLOCKED.value))
            await uow.commit()
            return True

    @retry_concurrent
    async def start_attempt(
        self, request_id: uuid.UUID, *, revision: RevisionLink | None = None
    ) -> CodeChangeAttempt:
        """A new attempt, or the active one (idempotent: a re-delivered intake never adds one).

        With `revision` (ADR-022) the new attempt is a same-PR revision linked to the attempt that
        delivered the pull request: it starts from the pull request's head (`head_sha`, pinned as
        its baseline) and carries the pull request it may update. Re-running the same revision
        returns its attempt; an active attempt of anything else refuses it
        (`revision_already_running`), never returns that other attempt."""
        async with self._uow() as uow:
            req = await uow.store.lock_request(request_id)
            if req is None:
                raise ChangeNotFoundError("request_not_found")
            if req.repository_id is None or req.profile_version_id is None:
                raise ActiveAttemptError("repository_not_assigned")
            if req.target is None:
                raise ChangeValidationError("repository_target_missing")
            attempts = await uow.store.list_attempts(request_id)
            if revision is not None:
                mine = [a for a in attempts if a.revision_id == revision.revision_id]
                if mine:
                    return mine[0]  # the same revision re-run (a crash, a lost lease)
            active = [a for a in attempts if not a.terminal]
            if active:
                if revision is not None:
                    raise ActiveAttemptError("revision_already_running")
                return active[0]
            attempt = CodeChangeAttempt(
                id=uuid.uuid4(),
                request_id=req.id,
                number=len(attempts) + 1,
                repository_id=req.repository_id,
                profile_version_id=req.profile_version_id,
                target=req.target,
            )
            if revision is not None:
                parent = next((a for a in attempts if a.id == revision.parent_attempt_id), None)
                if parent is None or parent.pr_number != revision.pr_number:
                    raise ChangeValidationError("revision_parent_invalid")
                newest = newest_delivered(attempts)
                if (
                    newest is None
                    or newest.id != parent.id
                    or newest.pr_head_sha != revision.head_sha
                ):
                    # another revision was delivered since this one was checked: never start a
                    # model run from a head that is no longer the pull request's (ADR-022)
                    raise ChangeValidationError("revision_parent_stale")
                attempt = replace(
                    attempt,
                    base_commit_sha=revision.head_sha,
                    parent_attempt_id=revision.parent_attempt_id,
                    revision_id=revision.revision_id,
                    revision_number=revision.revision_number,
                    pr_number=revision.pr_number,
                    pr_url=revision.pr_url,
                    pr_branch=revision.pr_branch,
                )
            await uow.store.add_attempt(attempt)
            await self._project(uow, req, attempt)
            await uow.commit()
            return attempt

    @retry_concurrent
    async def start_repository_attempt(
        self,
        request_id: uuid.UUID,
        repository_id: uuid.UUID,
        profile_version_id: uuid.UUID,
        *,
        target: RepositoryTarget | None = None,
    ) -> CodeChangeAttempt:
        """A multi-repository child's attempt: a new one, or the active one for this repository
        of the request (idempotent: a re-run job never adds a second). `target` (the child's
        authorised repository; its `repository_id` must match) is stored on a new attempt."""
        if target is not None and target.repository_id != repository_id:
            raise ChangeValidationError("repository_target_mismatch")
        async with self._uow() as uow:
            req = await uow.store.lock_request(request_id)
            if req is None:
                raise ChangeNotFoundError("request_not_found")
            if req.repository_id is not None:
                raise ImmutableAssignmentError("single_repository_request")
            attempts = await uow.store.list_attempts(request_id)
            active = [a for a in attempts if not a.terminal and a.repository_id == repository_id]
            if active:
                return active[0]
            attempt = CodeChangeAttempt(
                id=uuid.uuid4(),
                request_id=req.id,
                number=max((a.number for a in attempts), default=0) + 1,
                repository_id=repository_id,
                profile_version_id=profile_version_id,
                target=target,
            )
            await uow.store.add_attempt(attempt)
            await uow.commit()
            return attempt

    @retry_concurrent
    async def _mutate(
        self,
        attempt_id: uuid.UUID,
        change: Callable[[CodeChangeAttempt, list[Approval]], CodeChangeAttempt],
    ) -> CodeChangeAttempt:
        async with self._uow() as uow:
            current = await uow.store.lock_attempt(attempt_id)
            if current is None:
                raise ChangeNotFoundError("attempt_not_found")
            approvals = await self._accepted(uow, current)
            updated = change(current, approvals)
            await uow.store.update_attempt(updated, expected_version=current.row_version)
            req = await uow.store.lock_request(updated.request_id)
            if req is not None:
                await self._project(uow, req, updated)
            await uow.commit()
            return updated

    @staticmethod
    async def _project(
        uow: ChangeUnitOfWork, req: CodeChangeRequest, att: CodeChangeAttempt
    ) -> None:
        if req.repository_id is None:  # multi-repository: the parent execution owns the status
            return
        await uow.store.update_request(
            replace(req, current_attempt_id=att.id, status=att.status.value)
        )

    async def transition(
        self,
        attempt_id: uuid.UUID,
        target: AttemptStatus,
        *,
        failure_code: str | None = None,
        repair: RepairEvidence | None = None,
    ) -> CodeChangeAttempt:
        return await self._mutate(
            attempt_id,
            lambda a, ap: a.transition(
                target, ap, max_repairs=self._max_repairs, failure_code=failure_code, repair=repair
            ),
        )

    async def record_agent_usage(
        self, attempt_id: uuid.UUID, model_calls: int, tool_calls: int
    ) -> CodeChangeAttempt:
        """Add one agent phase run's calls to the attempt's durable counters."""
        return await self._mutate(attempt_id, lambda a, _: a.record_usage(model_calls, tool_calls))

    async def record_task_options(
        self, attempt_id: uuid.UUID, options: Iterable[TaskOption]
    ) -> CodeChangeAttempt:
        """Snapshot the Story's task options on the attempt, once (see
        CodeChangeAttempt.record_task_options); later jobs read `attempt.task_options`."""
        chosen = tuple(options)
        return await self._mutate(attempt_id, lambda a, _: a.record_task_options(chosen))

    async def record_delivery(
        self, attempt_id: uuid.UUID, *, pr_number: int, pr_url: str, branch: str, head_sha: str
    ) -> CodeChangeAttempt:
        """Persist the delivered pull request pointer (ADR-022) on the attempt."""
        return await self._mutate(
            attempt_id,
            lambda a, _: a.record_delivery(
                pr_number=pr_number, pr_url=pr_url, branch=branch, head_sha=head_sha
            ),
        )

    async def pin_baseline(self, attempt_id: uuid.UUID, commit_sha: str) -> CodeChangeAttempt:
        return await self._mutate(attempt_id, lambda a, _: a.pin_baseline(commit_sha))

    async def record_plan(self, attempt_id: uuid.UUID, ref: str, sha256: str) -> CodeChangeAttempt:
        return await self._mutate(attempt_id, lambda a, _: a.record_plan(ref, sha256))

    async def record_manifest(
        self, attempt_id: uuid.UUID, ref: str, sha256: str
    ) -> CodeChangeAttempt:
        return await self._mutate(attempt_id, lambda a, _: a.record_manifest(ref, sha256))

    @retry_concurrent
    async def decide(
        self,
        attempt_id: uuid.UUID,
        gate: ApprovalGate,
        artifact_sha256: str,
        decision: ApprovalDecision,
        actor: str,
        *,
        reason: str | None = None,
        caller_identity: str | None = None,
        actor_verified: bool = False,
    ) -> tuple[Approval, CodeChangeAttempt]:
        """Record an operator decision bound to the exact artifact hash. A rejection ends the
        attempt (REJECTED); an approval leaves the transition to the workflow, which re-checks
        the approval against the current artifact before acting on it."""
        async with self._uow() as uow:
            attempt = await uow.store.lock_attempt(attempt_id)
            if attempt is None:
                raise ChangeNotFoundError("attempt_not_found")
            approval = attempt.decide(
                gate,
                artifact_sha256,
                decision,
                actor,
                reason=reason,
                caller_identity=caller_identity,
                actor_verified=actor_verified,
            )
            if self._authority is not None:
                if not self._authority.actor_allowed(actor):
                    raise ChangeValidationError("actor_not_authorised")
                approval = self._authority.seal(approval, attempt.repository_id)
            await uow.store.add_approval(approval)
            if decision is ApprovalDecision.REJECTED:
                rejected = attempt.transition(S.REJECTED)
                await uow.store.update_attempt(rejected, expected_version=attempt.row_version)
                req = await uow.store.lock_request(attempt.request_id)
                if req is not None:
                    await self._project(uow, req, rejected)
                attempt = rejected
            await uow.commit()
            return approval, attempt

    async def _accepted(self, uow: ChangeUnitOfWork, attempt: CodeChangeAttempt) -> list[Approval]:
        """Approvals the workflow may act on. With no authority, every stored row counts
        (development and test without a signing key). With an authority, a row counts only
        when the seal, actor, repository, and expiry match and no revocation row exists.
        A revocation row counts even when its seal was overwritten."""
        rows = await uow.store.list_approvals(attempt.id)
        if self._authority is None:
            return rows
        # Deleting the row needs DeleteItem on APRX#. The worker policy denies that.
        # An unrestricted principal (account root, including default Floci) still can.
        revoked = {
            approval_id for approval_id, _seal in await uow.store.list_revocations(attempt.id)
        }
        moment = self._authority.now()
        return [
            row
            for row in rows
            if row.id not in revoked
            and self._authority.authentic(row, attempt.repository_id, now=moment)
        ]

    @retry_concurrent
    async def revoke(self, attempt_id: uuid.UUID, approval_id: uuid.UUID) -> None:
        """Record a signed revocation. A later delivery of that approval fails closed."""
        if self._authority is None:
            raise ChangeValidationError("approval_authority_unavailable")
        async with self._uow() as uow:
            attempt = await uow.store.lock_attempt(attempt_id)
            if attempt is None:
                raise ChangeNotFoundError("attempt_not_found")
            rows = await uow.store.list_approvals(attempt_id)
            match = next((row for row in rows if row.id == approval_id), None)
            if match is None or not self._authority.authentic(
                match, attempt.repository_id, now=self._authority.now()
            ):
                raise ChangeValidationError("approval_not_authentic")
            seal = self._authority.revocation_seal(attempt.id, approval_id, attempt.repository_id)
            await uow.store.add_revocation(attempt.id, approval_id, seal)
            await uow.commit()

    @retry_concurrent
    async def authorize_delivery(self, attempt_id: uuid.UUID, manifest_sha256: str) -> None:
        """Last check before a pull request is created. Missing, forged, expired, revoked,
        or already-used-for-another-manifest approvals fail closed. The same manifest may
        be claimed again so a retry of one delivery is not a second delivery."""
        if self._authority is None:
            return
        async with self._uow() as uow:
            attempt = await uow.store.lock_attempt(attempt_id)
            if attempt is None:
                raise ChangeNotFoundError("attempt_not_found")
            approval = attempt.valid_approval(
                ApprovalGate.FINAL, await self._accepted(uow, attempt)
            )
            if approval is None or approval.artifact_sha256 != manifest_sha256:
                raise ApprovalRequiredError("final_approval_required")
            seal = self._authority.use_seal(
                attempt.id, approval.id, attempt.repository_id, manifest_sha256
            )
            claimed = await uow.store.claim_approval_use(
                attempt.id, approval.id, manifest_sha256, seal
            )
            if not claimed:
                raise ApprovalRequiredError("approval_replayed")
            await uow.commit()
