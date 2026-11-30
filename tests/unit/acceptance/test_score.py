"""JUnit and coverage scoring. A skip or an empty selector is not a pass."""

from __future__ import annotations

from pathlib import Path

from ai_code_change_agent.acceptance.catalog import CATALOG
from ai_code_change_agent.acceptance.model import CommandResult, GateStatus
from ai_code_change_agent.acceptance.score import (
    parse_junit,
    score_commands,
    score_coverage,
    score_suite,
)


def _xml(body: str) -> str:
    return f"<?xml version='1.0'?><testsuites><testsuite>{body}</testsuite></testsuites>"


def _write(path: Path, body: str) -> None:
    path.write_text(_xml(body), encoding="utf-8")


def test_parse_and_score_a_passing_suite(tmp_path: Path) -> None:
    junit = tmp_path / "junit.xml"
    _write(
        junit,
        '<testcase classname="tests.unit.jira.test_client" name="test_ok" '
        'file="tests/unit/jira/test_client.py" time="0.1"/>',
    )
    cases = parse_junit(junit)
    assert cases[0].status == "passed"
    scored = score_suite(
        cases,
        command="uv run pytest",
        duration_s=1.0,
        exit_code=0,
        coverage_percent=95.0,
        parse_error=None,
    )
    assert scored["G13"].status is GateStatus.PASSED
    assert scored["G21"].status is GateStatus.PASSED
    assert scored["G02"].status is GateStatus.FAILED
    assert scored["G02"].failure_reason == "no test matched the selector"


def test_a_skip_fails_the_gate(tmp_path: Path) -> None:
    junit = tmp_path / "junit.xml"
    _write(
        junit,
        '<testcase classname="tests.e2e.test_pipeline_floci" name="test_flow" '
        'file="tests/e2e/test_pipeline_floci.py"><skipped message="no docker"/></testcase>',
    )
    scored = score_suite(
        parse_junit(junit),
        command="uv run pytest",
        duration_s=1.0,
        exit_code=0,
        coverage_percent=95.0,
        parse_error=None,
    )
    assert scored["G15"].status is GateStatus.FAILED
    assert "skipped" in (scored["G15"].failure_reason or "")


def test_a_failure_and_an_error_are_recorded(tmp_path: Path) -> None:
    junit = tmp_path / "junit.xml"
    _write(
        junit,
        '<testcase name="test_bad" file="tests/e2e/test_pipeline_floci.py">'
        '<failure message="boom"/></testcase>'
        '<testcase name="test_err" file="tests/unit/github/test_publisher_unit.py">'
        '<error message="oops"/></testcase>',
    )
    scored = score_suite(
        parse_junit(junit),
        command="uv run pytest",
        duration_s=2.0,
        exit_code=1,
        coverage_percent=95.0,
        parse_error=None,
    )
    assert scored["G15"].status is GateStatus.FAILED
    assert scored["G14"].status is GateStatus.FAILED
    assert scored["G21"].status is GateStatus.FAILED


def test_coverage_failure_does_not_by_itself_fail_the_suite_gate(tmp_path: Path) -> None:
    junit = tmp_path / "junit.xml"
    _write(junit, '<testcase name="test_ok" file="tests/unit/costs/test_costs.py"/>')
    scored = score_suite(
        parse_junit(junit),
        command="uv run pytest",
        duration_s=1.0,
        exit_code=1,
        coverage_percent=80.0,
        parse_error=None,
    )
    assert scored["G21"].status is GateStatus.PASSED
    assert "coverage threshold" in scored["G21"].evidence


def test_a_nonzero_exit_without_a_coverage_explanation_fails_the_suite(tmp_path: Path) -> None:
    junit = tmp_path / "junit.xml"
    _write(junit, '<testcase name="test_ok" file="tests/unit/costs/test_costs.py"/>')
    scored = score_suite(
        parse_junit(junit),
        command="uv run pytest",
        duration_s=1.0,
        exit_code=2,
        coverage_percent=95.0,
        parse_error=None,
    )
    assert scored["G21"].status is GateStatus.FAILED
    assert scored["G21"].failure_reason == "pytest exit 2"


def test_a_parse_error_fails_every_junit_gate(tmp_path: Path) -> None:
    scored = score_suite(
        (),
        command="uv run pytest",
        duration_s=0.0,
        exit_code=1,
        coverage_percent=None,
        parse_error="not xml",
    )
    assert all(item.status is GateStatus.FAILED for item in scored.values())
    assert len(scored) == sum(1 for spec in CATALOG if spec.kind == "junit")


def test_classname_is_used_when_the_file_attribute_is_absent(tmp_path: Path) -> None:
    junit = tmp_path / "junit.xml"
    _write(junit, '<testcase classname="tests.unit.jira.test_client" name="test_ok"/>')
    cases = parse_junit(junit)
    assert cases[0].file == "tests/unit/jira/test_client.py"


def test_coverage_threshold(tmp_path: Path) -> None:
    path = tmp_path / "coverage.json"
    missing, percent = score_coverage(path, command="pytest", duration_s=1.0)
    assert missing.status is GateStatus.FAILED and percent is None
    path.write_text('{"totals": {"percent_covered": 89.9}}', encoding="utf-8")
    low, low_percent = score_coverage(path, command="pytest", duration_s=1.0)
    assert low.status is GateStatus.FAILED and low_percent == 89.9
    path.write_text('{"totals": {"percent_covered": 90}}', encoding="utf-8")
    ok, ok_percent = score_coverage(path, command="pytest", duration_s=1.0)
    assert ok.status is GateStatus.PASSED and ok_percent == 90.0
    path.write_text("{}", encoding="utf-8")
    bad, _ = score_coverage(path, command="pytest", duration_s=1.0)
    assert bad.status is GateStatus.FAILED


def test_command_results() -> None:
    spec = next(item for item in CATALOG if item.gate_id == "G19")
    passed = score_commands(
        spec,
        [CommandResult(("ruff",), 0, 0.1, "clean", ""), CommandResult(("ruff",), 0, 0.1, "", "")],
    )
    assert passed.status is GateStatus.PASSED
    failed = score_commands(spec, [CommandResult(("ruff",), 1, 0.1, "", "E501")])
    assert failed.status is GateStatus.FAILED
    empty = score_commands(spec, [])
    assert empty.status is GateStatus.FAILED
