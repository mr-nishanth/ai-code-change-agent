"""The all-or-nothing repository preflight shared by the worker (`Coordinator.start`) and the
read-only `make run-issue` preflight (scripts/run_issue.py), so both decide alike.

For EVERY repository the Story's keywords map to, before any parent, child, branch, clone,
push, pull request or model call: the owner's credential is resolved (an owner without one fails
before any request), the repository is read live with it (credential valid, repository visible,
pull and push permission as the Git host reports them, organisation SSO/approval hints), the cap and
duplicates are checked and the dependency graph is planned. One failure refuses the whole Story;
every failure is listed with its repository, owner and fixed code (never a secret). A temporary
failure (rate limit, outage) stops at once and stores nothing, so the intake job is retried.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from ai_code_change_agent.application.repositories.live_resolver import selection_failure
from ai_code_change_agent.domain.changes.multirepo import (
    DeclarationError,
    RepositoryDeclaration,
    dependency_order,
    reference_key,
)
from ai_code_change_agent.domain.repositories.resolution import (
    RepositoryVerification,
    ResolutionResult,
)
from ai_code_change_agent.domain.repositories.selection import (
    RepositorySelectionError,
    exact_reference,
    parse_reference,
)


@dataclass
class Preflight:
    resolved: list[tuple[RepositoryDeclaration, Any]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    codes: list[str] = field(default_factory=list)
    failures: list[tuple[str, ResolutionResult]] = field(default_factory=list)
    edges: dict[str, list[str]] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)
    verifications: list[RepositoryVerification] = field(default_factory=list)
    # the first temporary failure (rate limit, outage): nothing else is decided
    retryable: tuple[str, ResolutionResult] | None = None

    @property
    def ok(self) -> bool:
        return self.retryable is None and not self.problems


def named_reference(reference: str, position: int) -> str:
    """A declared repository as it may appear in a report: its validated owner/name, never an
    invalid value (that one is named by its position)."""
    try:
        return parse_reference(reference).full_name
    except RepositorySelectionError:
        return f"repository #{position}"


def problem_line(name: str, result: ResolutionResult) -> str:
    """One refused repository: owner/name, its fixed code, a validated detail and the fix."""
    code = result.failure_code
    detail = result.detail if result.detail not in ("", code, name) else ""
    line = f"{name}: {code}" + (f" ({detail})" if detail else "")
    return line + (f". Fix: {result.advice}" if result.advice else "")


def _safe_text(value: str) -> str:
    return "".join(ch for ch in value if ch.isascii() and (ch.isalnum() or ch in "._/-"))[:100]


def _short(ref: str) -> str:
    return ref.rsplit("/", 1)[-1].lower().replace("_", "-").removesuffix(".git")


def plan_dependencies(
    resolved: Sequence[tuple[RepositoryDeclaration, Any]],
) -> tuple[dict[str, list[str]], list[str], list[str], list[str]]:
    """Pure: the dependency edges (repository key -> upstream keys) and the deterministic order of
    declared, resolved repositories, or the problems and their codes (an undeclared dependency, a
    cycle). Shared by the coordinator's start and the run-issue preflight."""
    keys = [r.repository_key for _, r in resolved]
    problems: list[str] = []
    codes: list[str] = []
    edges: dict[str, list[str]] = {}
    alias: dict[str, str] = {}  # full owner/name (case-insensitive) -> repository key
    short: dict[str, set[str]] = {}  # a bare repository name -> every key it could mean
    for d, r in resolved:
        for name in (reference_key(d.reference), r.repository_key.lower()):
            alias.setdefault(name, r.repository_key)
        for name in (_short(d.reference), _short(r.repository_key)):
            short.setdefault(name, set()).add(r.repository_key)
    for d, r in resolved:
        needs: list[str] = []
        for dep in d.depends_on:
            key = alias.get(reference_key(dep))
            if key is None:
                matches = short.get(_short(dep), set())
                if len(matches) > 1:  # acme/api and globex/api: "api" names neither, never guessed
                    problems.append(
                        f"{r.repository_key}: depends on '{_safe_text(dep)}', which names "
                        f"several selected repositories ({', '.join(sorted(matches))}); write "
                        "owner/name"
                    )
                    codes.append("dependency_ambiguous_repository")
                    continue
                key = next(iter(matches)) if matches else None
            if key is None:
                problems.append(
                    f"{r.repository_key}: depends on an undeclared repository ('{_safe_text(dep)}')"
                )
                codes.append("dependency_unknown_repository")
            elif key not in needs:  # one edge per upstream, however often it is named
                needs.append(key)
        edges[r.repository_key] = needs
    order: list[str] = []
    if not problems:
        try:
            order = dependency_order(keys, edges)
        except DeclarationError as exc:
            problems.append(f"{exc.code} ({exc.detail})")
            codes.append(exc.code)
    return edges, order, problems, codes


async def preflight_repositories(
    resolver: Any,
    declarations: Sequence[RepositoryDeclaration],
    max_repositories: int,
) -> Preflight:
    """Check every selected repository (all or nothing); see the module docstring."""
    out = Preflight()
    if len(declarations) > max_repositories:
        out.problems.append(
            f"too many repositories: {len(declarations)} (limit {max_repositories})"
        )
        out.codes.append("multi_repository_too_many")
    for i, d in enumerate(declarations[:max_repositories], 1):
        name = named_reference(d.reference, i)
        result: ResolutionResult
        try:
            reference = exact_reference(d.reference)
        except RepositorySelectionError as exc:
            result = selection_failure(exc)
        else:
            result = await resolver.authorise(reference)
        if result.verification is not None:
            out.verifications.append(result.verification)
        if result.retryable:  # all or nothing: nothing is decided, the caller retries
            out.retryable = (name, result)
            return out
        if not result.resolved:
            out.problems.append(problem_line(name, result))
            out.codes.append(result.failure_code)
            out.failures.append((name, result))
        elif result.target is None:  # pragma: no cover - the live resolver always sets it
            out.problems.append(f"{name}: repository_target_missing")
            out.codes.append("repository_target_missing")
        else:
            out.resolved.append((d, result))
    ids = [r.repository_id for _, r in out.resolved]
    if len(set(ids)) != len(ids):
        out.problems.append("the same repository is declared twice")
        out.codes.append("repository_declared_twice")
    if not out.problems:
        out.edges, out.order, found, found_codes = plan_dependencies(out.resolved)
        out.problems.extend(found)
        out.codes.extend(found_codes)
    return out
