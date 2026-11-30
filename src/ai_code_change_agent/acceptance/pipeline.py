"""One local acceptance run. Static checks, one pytest process, then the decision."""

from __future__ import annotations

import uuid
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from ai_code_change_agent.acceptance.catalog import CATALOG, COMMAND_TIMEOUT_S, PYTEST_TIMEOUT_S
from ai_code_change_agent.acceptance.decide import decide
from ai_code_change_agent.acceptance.model import (
    AcceptanceCommandError,
    AcceptanceError,
    CommandResult,
    GateResult,
    GateSpec,
    GateStatus,
    GitInfo,
)
from ai_code_change_agent.acceptance.owner import checkbox_state, document_hashes
from ai_code_change_agent.acceptance.report import AcceptanceReport, build_report, write_reports
from ai_code_change_agent.acceptance.runner import SubprocessRunner
from ai_code_change_agent.acceptance.safety import Safety, inspect_safety, read_git
from ai_code_change_agent.acceptance.score import (
    Case,
    blocked,
    parse_junit,
    score_commands,
    score_coverage,
    score_suite,
)
from ai_code_change_agent.core.config import Settings

Emit = Callable[[str], None]


class CommandRunner(Protocol):
    def run(self, argv: Sequence[str], *, cwd: Path, timeout: float) -> CommandResult: ...


def run_local(
    root: Path,
    *,
    runner: CommandRunner | None = None,
    settings: Settings | None = None,
    git: GitInfo | None = None,
    credentials_ok: bool | None = None,
    emit: Emit | None = None,
) -> AcceptanceReport:
    """Evaluate every mandatory gate. The CLI maps the decision onto the exit code."""
    root = root.resolve()
    if not root.is_dir():
        raise AcceptanceError(f"not a directory: {root}")
    say = emit or (lambda _line: None)
    info = git if git is not None else read_git(root)
    settings, operator, vendor_writes_forced_off = _settings_for_run(settings)
    checker = None if credentials_ok is None else (lambda _settings: credentials_ok)
    safety = inspect_safety(root, info, settings=settings, credentials=checker)
    before = document_hashes(root)
    results: dict[str, GateResult] = {"G01": _safety_gate(safety)}
    say(f"[G01] {results['G01'].status.value} {safety.reason or 'local'}")
    cases: tuple[Case, ...] = ()
    coverage: float | None = None
    active: CommandRunner = runner or SubprocessRunner()
    if safety.may_run_static:
        for spec in CATALOG:
            if spec.kind != "commands":
                continue
            say(f"[{spec.gate_id}] {spec.command_text}")
            results[spec.gate_id] = _commands(spec, active, root, say)
    else:
        _block(results, "commands", safety.reason or "static checks refused")
    if safety.may_run_suite:
        work = _ensure_work(root)
        command = _pytest(work)
        say("[pytest] " + " ".join(command))
        try:
            ran = active.run(command, cwd=root, timeout=PYTEST_TIMEOUT_S)
        except AcceptanceCommandError as exc:
            ran = CommandResult(command, 126, 0.0, "", str(exc))
        _write_log(work / "s2128-pytest.log", ran)
        junit = work / "s2128-junit.xml"
        cov = work / "s2128-coverage.json"
        parsed, error = _cases(junit)
        cases = parsed
        coverage_result, coverage = score_coverage(
            cov, command=" ".join(command), duration_s=ran.duration_s
        )
        results.update(
            score_suite(
                cases,
                command=" ".join(command),
                duration_s=ran.duration_s,
                exit_code=ran.exit_code,
                coverage_percent=coverage,
                parse_error=error,
            )
        )
        results["G22"] = coverage_result
        say(f"[G21] {results['G21'].status.value} {results['G21'].actual}")
        say(f"[G22] {results['G22'].status.value} {results['G22'].actual}")
    else:
        _block(results, "junit", safety.reason or "suite refused")
        _block(results, "coverage", safety.reason or "suite refused")
    after = document_hashes(root)
    unchanged = before == after
    if not unchanged:
        results["G01"] = _failed(results["G01"], "owner decision documents changed during the run")
        say("[G01] FAILED owner decision documents changed")
    decision = decide(
        [results[spec.gate_id] for spec in CATALOG],
        catalog=CATALOG,
        local_only=safety.local_only,
    )
    report = build_report(
        repository=str(root),
        branch=safety.branch,
        commit=safety.commit,
        run_id=uuid.uuid4().hex,
        timestamp=datetime.now(UTC).isoformat(),
        environment=safety.app_env,
        floci_endpoint=safety.endpoint,
        local_only=safety.local_only,
        decision=decision,
        results=results,
        cases=cases,
        coverage_percent=coverage,
        checkboxes=checkbox_state(root),
        documents_unchanged=unchanged,
        vendor_writes_forced_off=vendor_writes_forced_off,
        operator_delivery_enabled=operator["code_change_delivery_enabled"],
        operator_pr_create_enabled=operator["github_pr_create_enabled"],
        operator_jira_reporting_enabled=operator["jira_reporting_enabled"],
    )
    if safety.may_write_report:
        write_reports(root, report)
    say(f"TECHNICAL_ACCEPTANCE={decision}")
    say("OWNER_OPERATIONAL_AUTHORIZATION=UNAUTHORIZED")
    return report


def _settings_for_run(
    settings: Settings | None,
) -> tuple[Settings, dict[str, bool], bool]:
    """Use the caller's settings, or load them with vendor writes forced off.

    The forced path does not edit ``.env``. Init values override the file. The child
    process also receives the same three variables as false.
    """
    if settings is not None:
        return (
            settings,
            {
                "code_change_delivery_enabled": settings.code_change_delivery_enabled,
                "github_pr_create_enabled": settings.github_pr_create_enabled,
                "jira_reporting_enabled": settings.jira_reporting_enabled,
            },
            False,
        )
    raw = Settings()
    forced = Settings(
        code_change_delivery_enabled=False,
        github_pr_create_enabled=False,
        jira_reporting_enabled=False,
    )
    return (
        forced,
        {
            "code_change_delivery_enabled": raw.code_change_delivery_enabled,
            "github_pr_create_enabled": raw.github_pr_create_enabled,
            "jira_reporting_enabled": raw.jira_reporting_enabled,
        },
        True,
    )


def _safety_gate(safety: Safety) -> GateResult:
    spec = CATALOG[0]
    status = GateStatus.PASSED if safety.reason is None else GateStatus.FAILED
    return GateResult(
        spec.gate_id,
        spec.name,
        spec.mandatory,
        spec.command_text,
        spec.expected,
        safety.reason or "local",
        status,
        safety.reason or "local checkout and loopback endpoint",
        0.0,
        safety.reason,
    )


def _commands(spec: GateSpec, runner: CommandRunner, root: Path, say: Emit) -> GateResult:
    done: list[CommandResult] = []
    work = _ensure_work(root)
    for argv in spec.commands:
        timeout = COMMAND_TIMEOUT_S[spec.gate_id]
        try:
            result = runner.run(argv, cwd=root, timeout=timeout)
        except AcceptanceCommandError as exc:
            result = CommandResult(tuple(argv), 126, 0.0, "", str(exc))
        done.append(result)
        _write_log(work / f"s2128-{spec.gate_id}.log", result)
        say(f"[{spec.gate_id}] exit {result.exit_code} {' '.join(argv)}")
    return score_commands(spec, done)


def _block(results: dict[str, GateResult], kind: str, reason: str) -> None:
    for spec in CATALOG:
        if spec.kind == kind:
            results[spec.gate_id] = blocked(spec, reason)


def _failed(current: GateResult, reason: str) -> GateResult:
    text = reason if current.failure_reason is None else f"{current.failure_reason}; {reason}"
    return GateResult(
        current.gate_id,
        current.name,
        current.mandatory,
        current.command,
        current.expected,
        text,
        GateStatus.FAILED,
        text,
        current.duration_s,
        text,
    )


def _pytest(work: Path) -> tuple[str, ...]:
    return (
        "uv",
        "run",
        "pytest",
        "-q",
        "--tb=line",
        f"--junitxml={work / 's2128-junit.xml'}",
        f"--cov-report=json:{work / 's2128-coverage.json'}",
    )


def _cases(path: Path) -> tuple[tuple[Case, ...], str | None]:
    if not path.is_file():
        return (), "junit file missing"
    try:
        return parse_junit(path), None
    except (ET.ParseError, OSError) as exc:
        return (), str(exc)


def _ensure_work(root: Path) -> Path:
    link = root / ".work"
    if link.is_symlink():
        raise AcceptanceError(".work is a symlink")
    link.mkdir(exist_ok=True)
    work = link.resolve()
    if not work.is_relative_to(root.resolve()):
        raise AcceptanceError(".work resolves outside the repository")
    return work


def _write_log(path: Path, result: CommandResult) -> None:
    path.write_text(result.stdout + "\n" + result.stderr, encoding="utf-8")
