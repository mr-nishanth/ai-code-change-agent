"""Machine-readable and human-readable acceptance reports. Two approval fields, never one."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal, TypedDict

from ai_code_change_agent.acceptance.catalog import CATALOG
from ai_code_change_agent.acceptance.model import (
    LOCAL_ACCOUNT,
    POLICY_VERSION,
    GateResult,
    GateStatus,
    TechnicalAcceptance,
)
from ai_code_change_agent.acceptance.owner import OwnerState, owner_authorization
from ai_code_change_agent.acceptance.score import Case

Checkbox = Literal["unchecked", "marked", "absent"]


class AcceptanceReport(TypedDict):
    policy_version: str
    repository: str
    branch: str
    commit: str
    run_id: str
    timestamp: str
    environment: str
    floci_endpoint: str | None
    aws_account: str
    external_provider_mode: str
    local_only: bool
    technical_acceptance: TechnicalAcceptance
    owner_operational_authorization: dict[str, OwnerState]
    h2: Literal["OPEN"]
    vendor_writes_forced_off: bool
    operator_delivery_enabled: bool
    operator_pr_create_enabled: bool
    operator_jira_reporting_enabled: bool
    synthetic_approval_is_owner_authorization: Literal[False]
    gates: list[dict[str, object]]
    tests_passed: int
    tests_failed: int
    tests_skipped: int
    tests_errors: int
    failed_tests: list[str]
    skipped_tests: list[str]
    coverage_percent: float | None
    ruff: str
    mypy: str
    terraform: str
    end_to_end: str
    failure_injection: str
    security: str
    cost_ledger: str
    technical_blockers: list[str]
    owner_blockers: list[str]
    owner_document_checkboxes: dict[str, Checkbox]
    owner_documents_unchanged: bool


def build_report(
    *,
    repository: str,
    branch: str,
    commit: str,
    run_id: str,
    timestamp: str,
    environment: str,
    floci_endpoint: str | None,
    local_only: bool,
    decision: TechnicalAcceptance,
    results: dict[str, GateResult],
    cases: tuple[Case, ...],
    coverage_percent: float | None,
    checkboxes: dict[str, Checkbox],
    documents_unchanged: bool,
    vendor_writes_forced_off: bool,
    operator_delivery_enabled: bool,
    operator_pr_create_enabled: bool,
    operator_jira_reporting_enabled: bool,
) -> AcceptanceReport:
    owner = owner_authorization()
    ordered = [results[spec.gate_id] for spec in CATALOG]
    failed = [f"{item.file}::{item.name}" for item in cases if item.status == "failed"]
    errors = [f"{item.file}::{item.name}" for item in cases if item.status == "error"]
    skipped = [f"{item.file}::{item.name}" for item in cases if item.status == "skipped"]
    passed = sum(1 for item in cases if item.status == "passed")
    account = LOCAL_ACCOUNT if _passed(results, "G06") else "unverified"
    mode = "local-tests-only" if local_only else "refused"
    technical_blockers = [
        f"{item.gate_id} {item.status.value}: {item.failure_reason or item.actual}"
        for item in ordered
        if item.mandatory and item.status is not GateStatus.PASSED
    ]
    return {
        "policy_version": POLICY_VERSION,
        "repository": repository,
        "branch": branch,
        "commit": commit,
        "run_id": run_id,
        "timestamp": timestamp,
        "environment": environment,
        "floci_endpoint": floci_endpoint,
        "aws_account": account,
        "external_provider_mode": mode,
        "local_only": local_only,
        "technical_acceptance": decision,
        "owner_operational_authorization": owner,
        "h2": "OPEN",
        "vendor_writes_forced_off": vendor_writes_forced_off,
        "operator_delivery_enabled": operator_delivery_enabled,
        "operator_pr_create_enabled": operator_pr_create_enabled,
        "operator_jira_reporting_enabled": operator_jira_reporting_enabled,
        "synthetic_approval_is_owner_authorization": False,
        "gates": [_gate(item) for item in ordered],
        "tests_passed": passed,
        "tests_failed": len(failed),
        "tests_skipped": len(skipped),
        "tests_errors": len(errors),
        "failed_tests": failed[:50],
        "skipped_tests": skipped[:50],
        "coverage_percent": coverage_percent,
        "ruff": _actual(results, "G19"),
        "mypy": _actual(results, "G20"),
        "terraform": _actual(results, "G23"),
        "end_to_end": _actual(results, "G15"),
        "failure_injection": _actual(results, "G16"),
        "security": _actual(results, "G17"),
        "cost_ledger": _actual(results, "G18"),
        "technical_blockers": technical_blockers,
        "owner_blockers": [f"{name}=UNAUTHORIZED" for name in owner],
        "owner_document_checkboxes": checkboxes,
        "owner_documents_unchanged": documents_unchanged,
    }


def write_reports(root: Path, report: AcceptanceReport) -> None:
    work = _work(root)
    (work / "s2128-acceptance-report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (work / "s2128-acceptance-report.md").write_text(_summary(report), encoding="utf-8")
    (work / "s2128-gate-matrix.md").write_text(_matrix(report), encoding="utf-8")
    (work / "s2128-e2e-report.md").write_text(_focus(report, "G15", "End-to-end"), encoding="utf-8")
    (work / "s2128-security-report.md").write_text(_security(report), encoding="utf-8")
    (work / "S2128-HANDOFF.md").write_text(_handoff(report), encoding="utf-8")


def _work(root: Path) -> Path:
    link = root / ".work"
    if link.is_symlink():
        raise OSError(".work is a symlink")
    link.mkdir(exist_ok=True)
    work = link.resolve()
    if not work.is_relative_to(root.resolve()):
        raise OSError(".work resolves outside the repository")
    return work


def _gate(item: GateResult) -> dict[str, object]:
    return {
        "gate_id": item.gate_id,
        "name": item.name,
        "mandatory": item.mandatory,
        "command": item.command,
        "expected": item.expected,
        "actual": item.actual,
        "status": item.status.value,
        "evidence": item.evidence,
        "duration_s": round(item.duration_s, 3),
        "failure_reason": item.failure_reason,
    }


def _passed(results: dict[str, GateResult], gate_id: str) -> bool:
    found = results.get(gate_id)
    return found is not None and found.status is GateStatus.PASSED


def _actual(results: dict[str, GateResult], gate_id: str) -> str:
    found = results.get(gate_id)
    if found is None:
        return "missing"
    return f"{found.status.value}: {found.actual}"


def _summary(report: AcceptanceReport) -> str:
    lines = [
        "# S2128 acceptance report",
        "",
        f"Technical acceptance: **{report['technical_acceptance']}**.",
        "",
        "Owner operational authorization is a separate decision. "
        "Every item below is UNAUTHORIZED. H2 is OPEN. "
        "This run did not grant either.",
        "",
        f"- Repository: `{report['repository']}`",
        f"- Branch: `{report['branch']}`",
        f"- Commit: `{report['commit']}`",
        f"- Run: `{report['run_id']}`",
        f"- Timestamp: {report['timestamp']}",
        f"- Environment: {report['environment']}",
        f"- Floci endpoint: {report['floci_endpoint']}",
        f"- AWS account: {report['aws_account']}",
        f"- External provider mode: {report['external_provider_mode']}",
        f"- Vendor writes forced off: {report['vendor_writes_forced_off']}",
        f"- Operator delivery flag: {report['operator_delivery_enabled']}",
        f"- Operator pull-request flag: {report['operator_pr_create_enabled']}",
        f"- Operator Jira reporting flag: {report['operator_jira_reporting_enabled']}",
        f"- Policy: {report['policy_version']}",
        f"- Tests passed: {report['tests_passed']}",
        f"- Tests failed: {report['tests_failed']}",
        f"- Tests skipped: {report['tests_skipped']}",
        f"- Tests errored: {report['tests_errors']}",
        f"- Coverage: {report['coverage_percent']}",
        f"- Ruff: {report['ruff']}",
        f"- Mypy: {report['mypy']}",
        f"- Terraform: {report['terraform']}",
        f"- End to end: {report['end_to_end']}",
        f"- Failure injection: {report['failure_injection']}",
        f"- Security: {report['security']}",
        f"- Cost ledger: {report['cost_ledger']}",
        f"- Owner documents unchanged: {report['owner_documents_unchanged']}",
        "",
        "## Technical blockers",
        "",
    ]
    lines.extend(f"- {item}" for item in report["technical_blockers"])
    if not report["technical_blockers"]:
        lines.append("- none")
    lines.extend(["", "## Owner blockers", ""])
    lines.extend(f"- {item}" for item in report["owner_blockers"])
    lines.append("")
    return "\n".join(lines)


def _matrix(report: AcceptanceReport) -> str:
    lines = [
        "# S2128 gate matrix",
        "",
        f"Technical acceptance: {report['technical_acceptance']}",
        "",
        "| Gate | Status | Actual | Duration (s) | Failure |",
        "|---|---|---|---|---|",
    ]
    for gate in report["gates"]:
        lines.append(
            "| {gate_id} {name} | {status} | {actual} | {duration_s} | {failure_reason} |".format(
                **{key: str(gate[key]).replace("|", "/") for key in gate}
            )
        )
    lines.append("")
    return "\n".join(lines)


def _focus(report: AcceptanceReport, gate_id: str, title: str) -> str:
    gate = next(item for item in report["gates"] if item["gate_id"] == gate_id)
    return "\n".join(
        [
            f"# S2128 {title}",
            "",
            f"Gate {gate_id}: {gate['status']}.",
            "",
            f"Command: `{gate['command']}`",
            "",
            f"Actual: {gate['actual']}",
            "",
            f"Evidence: {gate['evidence']}",
            "",
            f"Technical acceptance: {report['technical_acceptance']}.",
            "This result does not authorize a real Jira write, a real GitHub pull request, "
            "or a paid model call.",
            "",
        ]
    )


def _security(report: AcceptanceReport) -> str:
    lines = [
        "# S2128 security boundary",
        "",
        f"Technical acceptance: {report['technical_acceptance']}.",
        "H2: OPEN.",
        "Synthetic approval grants owner authorization: false.",
        "",
        "Owner operational authorization:",
        "",
    ]
    for name, state in report["owner_operational_authorization"].items():
        lines.append(f"- {name}: {state}")
    lines.extend(["", "Decision document checkboxes:", ""])
    for name, mark in report["owner_document_checkboxes"].items():
        lines.append(f"- {name}: {mark}")
    lines.extend(
        [
            "",
            f"Documents unchanged during the run: {report['owner_documents_unchanged']}.",
            "A passing suite does not check an owner box and does not enable delivery.",
            "",
        ]
    )
    return "\n".join(lines)


def _handoff(report: AcceptanceReport) -> str:
    return "\n".join(
        [
            "# S2128 handoff",
            "",
            f"Technical acceptance: **{report['technical_acceptance']}**.",
            "Owner operational authorization: **UNAUTHORIZED** on every item. H2 remains **OPEN**.",
            "",
            "These are different decisions. This command does not merge them.",
            "",
            f"- Repository: `{report['repository']}`",
            f"- Branch: `{report['branch']}`",
            f"- Commit: `{report['commit']}`",
            f"- Run: `{report['run_id']}` at {report['timestamp']}",
            f"- External provider mode: {report['external_provider_mode']}",
            f"- Vendor writes forced off: {report['vendor_writes_forced_off']}",
            f"- Operator delivery flag: {report['operator_delivery_enabled']}",
            f"- Operator pull-request flag: {report['operator_pr_create_enabled']}",
            f"- Operator Jira reporting flag: {report['operator_jira_reporting_enabled']}",
            "",
            "Command: `uv run ai-code-change acceptance local`",
            "",
            "The run does not call Anthropic, Bedrock, Jira, GitHub, or production AWS, "
            "and it does not apply Terraform.",
            "",
            "## Technical blockers",
            "",
            *([f"- {item}" for item in report["technical_blockers"]] or ["- none"]),
            "",
            "## Owner blockers",
            "",
            *([f"- {item}" for item in report["owner_blockers"]]),
            "",
            "Next milestone: the owner marks the four S2126 decision documents. "
            "Do not start a live vendor run from this report.",
            "",
        ]
    )
