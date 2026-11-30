"""Score JUnit cases and coverage into gate results. Nothing is marked passed unseen."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from ai_code_change_agent.acceptance.catalog import CATALOG
from ai_code_change_agent.acceptance.model import (
    COVERAGE_MIN,
    CommandResult,
    GateResult,
    GateSpec,
    GateStatus,
)


@dataclass(frozen=True)
class Case:
    file: str
    name: str
    status: str
    message: str


def parse_junit(path: Path) -> tuple[Case, ...]:
    # Local pytest report written by this command, not a remote document.
    root = ET.fromstring(path.read_text(encoding="utf-8"))  # noqa: S314
    found: list[Case] = []
    for node in root.iter("testcase"):
        status, message = _status(node)
        found.append(Case(_file_of(node), node.get("name") or "", status, message))
    return tuple(found)


def blocked(spec: GateSpec, reason: str) -> GateResult:
    return GateResult(
        spec.gate_id,
        spec.name,
        spec.mandatory,
        spec.command_text,
        spec.expected,
        "not run",
        GateStatus.BLOCKED,
        reason,
        0.0,
        reason,
    )


def score_commands(spec: GateSpec, results: list[CommandResult]) -> GateResult:
    duration = sum(item.duration_s for item in results)
    text = " | ".join(f"{' '.join(item.argv)} -> {item.exit_code}" for item in results)
    failed = [item for item in results if item.exit_code != 0]
    if not results or failed:
        code = failed[0].exit_code if failed else 1
        tail = ""
        if failed:
            tail = (failed[0].stderr or failed[0].stdout)[-500:]
        return _result(
            spec,
            GateStatus.FAILED,
            f"exit {code}",
            f"{text} {tail}".strip(),
            duration,
            f"exit {code}",
        )
    return _result(spec, GateStatus.PASSED, "exit 0", text, duration, None)


def score_suite(
    cases: tuple[Case, ...],
    *,
    command: str,
    duration_s: float,
    exit_code: int | None,
    coverage_percent: float | None,
    parse_error: str | None,
) -> dict[str, GateResult]:
    scored: dict[str, GateResult] = {}
    for spec in CATALOG:
        if spec.kind != "junit":
            continue
        scored[spec.gate_id] = _junit_gate(
            spec,
            cases,
            command=command,
            duration_s=duration_s,
            exit_code=exit_code,
            coverage_percent=coverage_percent,
            parse_error=parse_error,
        )
    return scored


def score_coverage(
    path: Path, *, command: str, duration_s: float
) -> tuple[GateResult, float | None]:
    spec = _spec("G22")
    if not path.is_file():
        return (
            _result(
                spec, GateStatus.FAILED, "missing", "coverage file missing", duration_s, "missing"
            ),
            None,
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        percent = float(payload["totals"]["percent_covered"])
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        return (
            _result(spec, GateStatus.FAILED, "unreadable", str(exc), duration_s, "unreadable"),
            None,
        )
    if percent + 1e-9 < COVERAGE_MIN:
        actual = f"{percent:.2f}%"
        reason = f"coverage {actual} is below {COVERAGE_MIN:.0f}%"
        return _result(spec, GateStatus.FAILED, actual, reason, duration_s, reason), percent
    actual = f"{percent:.2f}%"
    return (
        _result(spec, GateStatus.PASSED, actual, f"{command} {actual}", duration_s, None),
        percent,
    )


def _junit_gate(
    spec: GateSpec,
    cases: tuple[Case, ...],
    *,
    command: str,
    duration_s: float,
    exit_code: int | None,
    coverage_percent: float | None,
    parse_error: str | None,
) -> GateResult:
    if parse_error:
        return _result(spec, GateStatus.FAILED, "unreadable", parse_error, duration_s, parse_error)
    matched = cases if spec.entire_suite else tuple(item for item in cases if _selected(item, spec))
    if not matched:
        reason = (
            "no test matched the selector" if not spec.entire_suite else "pytest reported no tests"
        )
        return _result(spec, GateStatus.FAILED, reason, reason, duration_s, reason)
    bad = [item for item in matched if item.status != "passed"]
    names = "; ".join(f"{item.file}::{item.name} {item.status}" for item in bad[:10])
    if bad:
        skipped = sum(1 for item in bad if item.status == "skipped")
        failed = sum(1 for item in bad if item.status != "skipped")
        reason = f"{failed} failed, {skipped} skipped"
        return _result(spec, GateStatus.FAILED, reason, names or reason, duration_s, reason)
    evidence = f"{len(matched)} passed; {command}"
    if spec.entire_suite and exit_code not in (None, 0):
        coverage_explains = (
            exit_code == 1
            and coverage_percent is not None
            and (coverage_percent + 1e-9 < COVERAGE_MIN)
        )
        if not coverage_explains:
            reason = f"pytest exit {exit_code}"
            return _result(spec, GateStatus.FAILED, reason, evidence, duration_s, reason)
        evidence = f"{evidence}; exit {exit_code} is the coverage threshold"
    return _result(spec, GateStatus.PASSED, f"{len(matched)} passed", evidence, duration_s, None)


def _selected(case: Case, spec: GateSpec) -> bool:
    path = case.file.replace("\\", "/")
    for selector in spec.selectors:
        if selector.endswith("/"):
            if path.startswith(selector):
                return True
        elif path == selector or path.endswith("/" + selector):
            return True
    return False


def _file_of(node: ET.Element) -> str:
    file = node.get("file")
    if file:
        return file.replace("\\", "/")
    parts = (node.get("classname") or "").split(".")
    return "/".join(parts) + ".py" if parts and parts != [""] else ""


def _status(node: ET.Element) -> tuple[str, str]:
    for tag, status in (("failure", "failed"), ("error", "error"), ("skipped", "skipped")):
        child = node.find(tag)
        if child is not None:
            return status, (child.get("message") or "")[:300]
    return "passed", ""


def _spec(gate_id: str) -> GateSpec:
    for spec in CATALOG:
        if spec.gate_id == gate_id:
            return spec
    raise KeyError(gate_id)


def _result(
    spec: GateSpec,
    status: GateStatus,
    actual: str,
    evidence: str,
    duration_s: float,
    failure_reason: str | None,
) -> GateResult:
    return GateResult(
        spec.gate_id,
        spec.name,
        spec.mandatory,
        spec.command_text,
        spec.expected,
        actual,
        status,
        evidence[:2000],
        duration_s,
        failure_reason,
    )
