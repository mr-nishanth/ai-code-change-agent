"""Real Docker: platform test result capture through the execution image's launcher, end to end
through the validation engine (hardened containers, the built-in profile "python -m pytest -q").

Covers outcomes (B), false-PASS attempts (A), frame integrity and concurrency (C) and hostile
repositories and changes (D). Forgeries that STILL SUCCEED in process are pinned here as known
limitations (docs/SECURITY.md) so that a future fix shows up as a failing test.

Run with: uv run pytest -m docker -rs. Missing Docker or image is a SKIP with a reason."""

import asyncio
import os
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest

from ai_code_change_agent.agents.coding.schemas import ImplementationPlan
from ai_code_change_agent.application.jira.task_options import NO_OPTIONS, TaskOptions
from ai_code_change_agent.application.workspaces.models import ChangeOp, FileChange
from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.domain.repositories.templates import builtin_profile, standard_profile
from ai_code_change_agent.execution.docker.runtime import DockerWorkspaceRuntime
from ai_code_change_agent.validation.engine import ValidationEngine, ValidationInput
from ai_code_change_agent.validation.schemas import (
    CheckKind,
    CheckStatus,
    CommandRecord,
    Decision,
    ValidationReport,
)
from tests.support.changes import ADD_TESTS
from tests.unit.execution.fakes import ListBaseline

pytestmark = pytest.mark.docker
IMAGE = os.environ.get("WORKSPACE_IMAGE", "ai-code-change-agent/execution-python:0.3.0")
OLD_IMAGE = "ai-code-change-agent/execution-python:0.2.0"
B, F, P = CheckStatus.BLOCKED, CheckStatus.FAILED, CheckStatus.PASSED

APP = b"def add(a, b):\n    return a + b\n"
BASE = {
    "app.py": APP,
    "tests/test_app.py": b"from app import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n",
}
SKIP = b"import pytest\n\n\n@pytest.mark.skip(reason='x')\ndef test_s():\n    assert False\n"
BUG = FileChange("app.py", ChangeOp.MODIFY, b"def add(a, b):\n    return a - b\n")
TOUCH = FileChange("app.py", ChangeOp.MODIFY, APP + b"# touched\n")


def _docker(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed docker argv in a test helper
        ["docker", *args],  # noqa: S607
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


@pytest.fixture(scope="module", autouse=True)
def docker_ready() -> None:
    if shutil.which("docker") is None:
        pytest.skip("docker CLI not found")
    if _docker("version", "--format", "{{.Server.Version}}").returncode != 0:
        pytest.skip("docker daemon not reachable")
    if _docker("image", "inspect", IMAGE).returncode != 0:
        pytest.skip(f"execution image '{IMAGE}' is not built (make image-build)")
    if os.getuid() == 0:
        pytest.skip("must not run as root")


def _plan(changes: tuple[FileChange, ...]) -> ImplementationPlan:
    return ImplementationPlan.model_validate(
        {
            "summary": "s",
            "changes": [{"path": c.path, "operation": c.op.value, "purpose": "p"} for c in changes],
            "tests": [],
        }
    )


async def validate(
    tmp_path: Path,
    changes: tuple[FileChange, ...],
    base: dict[str, bytes] | None = None,
    *,
    profile: RepositoryProfile | None = None,
    image: str = IMAGE,
    runtime: DockerWorkspaceRuntime | None = None,
    options: TaskOptions = ADD_TESTS,
) -> ValidationReport:
    runtime = runtime or DockerWorkspaceRuntime(
        root=tmp_path / f"ws-{uuid.uuid4().hex[:6]}",
        images={"python": image},
        policy=CommandPolicy(),
    )

    async def baseline() -> ListBaseline:
        return ListBaseline(dict(BASE if base is None else base))

    return await ValidationEngine(runtime).validate(
        ValidationInput(
            uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), "c" * 40,
            profile or builtin_profile(), _plan(changes), changes, baseline, task_options=options,
        )
    )  # fmt: skip


def test_of(report: ValidationReport) -> CommandRecord:
    return next(c for c in report.commands if c.kind == "test")


test_of.__test__ = False  # type: ignore[attr-defined]


def outcome(report: ValidationReport) -> tuple[CheckStatus | None, str | None]:
    rec = test_of(report)
    return rec.outcome, rec.reason_code


def new_test_file(body: bytes, name: str = "tests/test_new.py") -> FileChange:
    return FileChange(name, ChangeOp.CREATE, body)


# ----- B. outcomes ----------------------------------------------------------------------------


async def test_all_pass_is_verified_and_bound(tmp_path: Path) -> None:
    new = new_test_file(b"from app import add\n\n\ndef test_new():\n    assert add(1, 1) == 2\n")
    report = await validate(tmp_path, (TOUCH, new))
    assert report.decision is Decision.PASSED, report.reasons
    ev = test_of(report).evidence
    assert ev is not None and ev.verified and ev.attestation == "in_process"
    assert ev.runner is not None and (ev.runner.passed, ev.runner.collected) == (2, 2)
    assert ev.changeset_tests is not None and ev.changeset_tests.introduced_passed == 1
    assert ev.binding.execution_id and ev.binding.execution_id.startswith("aica-")
    assert "ACCA-PYTEST-RESULT" not in test_of(report).output_tail


async def test_assertion_failure_is_failed_and_repairable(tmp_path: Path) -> None:
    report = await validate(tmp_path, (BUG,))
    rec = test_of(report)
    assert (rec.outcome, rec.reason_code, rec.repair_eligible) == (F, "tests_failed", True)
    assert rec.evidence is not None and rec.evidence.runner is not None
    assert rec.evidence.runner.failed == 1 and rec.evidence.verification == "not_evaluated"


async def test_a_test_error_is_failed(tmp_path: Path) -> None:
    body = b"import pytest\n\n\n@pytest.fixture\ndef boom():\n    raise RuntimeError('x')\n\n\ndef test_e(boom):\n    pass\n"
    report = await validate(tmp_path, (TOUCH, new_test_file(body)))
    assert outcome(report) == (F, "tests_failed")


async def test_collection_error_is_failed(tmp_path: Path) -> None:
    report = await validate(tmp_path, (TOUCH, new_test_file(b"def test_x(:\n    pass\n")))
    assert outcome(report) == (F, "tests_collection_error")


async def test_none_collected_is_blocked(tmp_path: Path) -> None:
    report = await validate(tmp_path, (TOUCH,), {"app.py": APP})
    assert outcome(report) == (B, "no_tests_found")


async def test_all_skipped_is_blocked(tmp_path: Path) -> None:
    report = await validate(tmp_path, (TOUCH,), {"app.py": APP, "tests/test_s.py": SKIP})
    assert outcome(report) == (B, "no_tests_executed")


async def test_partial_skip_passes(tmp_path: Path) -> None:
    report = await validate(tmp_path, (TOUCH,), {**BASE, "tests/test_s.py": SKIP})
    assert outcome(report) == (P, None)
    ev = test_of(report).evidence
    assert ev is not None and ev.runner is not None and ev.runner.skipped == 1


async def test_partial_fail_is_failed(tmp_path: Path) -> None:
    base = {**BASE, "tests/test_b.py": b"def test_b():\n    assert 1 == 2\n"}
    report = await validate(tmp_path, (TOUCH,), base)
    assert outcome(report) == (F, "tests_failed")


async def test_a_timeout_is_failed_and_its_container_removed(tmp_path: Path) -> None:
    profile = RepositoryProfile.model_validate(
        standard_profile("acca-timeout", test_timeout_seconds=5)
    )
    base = {
        **BASE,
        "tests/test_slow.py": b"import time\n\n\ndef test_slow():\n    time.sleep(60)\n",
    }
    runtime = DockerWorkspaceRuntime(
        root=tmp_path / "ws-timeout", images={"python": IMAGE}, policy=CommandPolicy()
    )
    report = await validate(tmp_path, (TOUCH,), base, profile=profile, runtime=runtime)
    rec = test_of(report)
    assert (rec.status, rec.outcome, rec.reason_code) == ("TIMED_OUT", F, "command_timeout")
    assert rec.evidence is not None and rec.evidence.timed_out
    assert _left(runtime) == ""


def _left(runtime: DockerWorkspaceRuntime) -> str:
    """Containers of this runtime's workspace root still present."""
    label = f"label=aica.root={runtime._root_label}"
    return _docker(
        "ps", "-aq", "--filter", "label=aica.managed=true", "--filter", label
    ).stdout.strip()


@pytest.mark.parametrize(("code", "status"), [(137, "FAILED"), (143, "FAILED")])
async def test_a_killed_run_is_blocked(tmp_path: Path, code: int, status: str) -> None:
    body = f"import os\n\n\ndef test_k():\n    os._exit({code})\n".encode()
    report = await validate(tmp_path, (TOUCH,), {**BASE, "tests/test_k.py": body})
    rec = test_of(report)
    assert (rec.status, rec.exit_code, rec.outcome, rec.reason_code) == (
        status, code, B, "command_killed",
    )  # fmt: skip


async def test_worker_interruption_removes_the_container_and_records_nothing(
    tmp_path: Path,
) -> None:
    base = {
        **BASE,
        "tests/test_slow.py": b"import time\n\n\ndef test_slow():\n    time.sleep(60)\n",
    }
    root = tmp_path / "ws-cancel"
    runtime = DockerWorkspaceRuntime(root=root, images={"python": IMAGE}, policy=CommandPolicy())
    task = asyncio.create_task(validate(tmp_path, (TOUCH,), base, runtime=runtime))
    for _ in range(100):  # until the test container is running
        await asyncio.sleep(0.2)
        if _left(runtime):
            break
    assert _left(runtime), "the test container never started"
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert _left(runtime) == ""
    assert list(root.glob("*/ws_*")) == []


# ----- A. false PASS: none may pass ---------------------------------------------------------


async def test_os_exit_0_mid_run_is_missing(tmp_path: Path) -> None:
    base = {**BASE, "tests/test_z.py": b"import os\n\n\ndef test_z():\n    os._exit(0)\n"}
    report = await validate(tmp_path, (BUG,), base)
    assert outcome(report) == (B, "test_result_missing")
    assert report.decision is Decision.BLOCKED


async def test_os_exit_0_in_changed_product_code_is_blocked(tmp_path: Path) -> None:
    change = FileChange("app.py", ChangeOp.MODIFY, b"import os\nos._exit(0)\n")
    report = await validate(tmp_path, (change,))
    assert outcome(report) == (B, "test_result_missing")
    integrity = next(c for c in report.checks if c.kind is CheckKind.TEST_EVIDENCE_INTEGRITY)
    assert (integrity.status, integrity.reason_code) == (B, "test_evidence_tamper_risk")


async def test_quiet_configuration_cannot_hide_an_all_skipped_run(tmp_path: Path) -> None:
    base = {"app.py": APP, "pyproject.toml": b'[tool.pytest.ini_options]\naddopts = "-q"\n',
            "tests/test_s.py": SKIP}  # fmt: skip
    report = await validate(tmp_path, (TOUCH,), base)
    assert outcome(report) == (B, "no_tests_executed")


async def test_help_in_addopts_runs_no_tests(tmp_path: Path) -> None:
    base = {**BASE, "pytest.ini": b"[pytest]\naddopts = --help\n"}
    report = await validate(tmp_path, (BUG,), base)
    assert test_of(report).outcome is not P


async def test_truncated_output_keeps_the_frame(tmp_path: Path) -> None:
    conftest = (
        b"import sys\n\n\ndef pytest_sessionstart(session):\n"
        b"    sys.__stdout__.write('x' * 400000 + '\\n')\n    sys.__stdout__.flush()\n"
    )
    report = await validate(tmp_path, (TOUCH,), {**BASE, "conftest.py": conftest})
    rec = test_of(report)
    assert rec.output_truncated and rec.outcome is P
    assert rec.evidence is not None and rec.evidence.output_truncated


async def test_a_truncated_all_skipped_run_stays_blocked(tmp_path: Path) -> None:
    conftest = (
        b"import sys\n\n\ndef pytest_sessionstart(session):\n"
        b"    sys.__stdout__.write('x' * 400000 + '\\n')\n    sys.__stdout__.flush()\n"
    )
    base = {"app.py": APP, "conftest.py": conftest, "tests/test_s.py": SKIP}
    report = await validate(tmp_path, (TOUCH,), base)
    assert outcome(report) == (B, "no_tests_executed")


async def test_pytest_exit_0_is_interrupted(tmp_path: Path) -> None:
    body = b"import pytest\n\n\ndef test_aaa():\n    pytest.exit('done', returncode=0)\n"
    report = await validate(tmp_path, (BUG,), {**BASE, "tests/test_aaa.py": body})
    assert outcome(report) == (B, "tests_interrupted")


async def test_sessionfinish_forcing_exit_0_over_failures_is_inconsistent(tmp_path: Path) -> None:
    conftest = b"def pytest_sessionfinish(session, exitstatus):\n    session.exitstatus = 0\n"
    report = await validate(tmp_path, (BUG,), {**BASE, "conftest.py": conftest})
    assert outcome(report) == (B, "test_result_inconsistent")


async def test_the_changes_own_skipped_tests_block(tmp_path: Path) -> None:
    new = new_test_file(
        b"import pytest\n\npytest.importorskip('not_installed_anywhere')\n\n\ndef test_n():\n    pass\n"
    )
    report = await validate(tmp_path, (TOUCH, new))
    assert outcome(report) == (B, "changeset_tests_not_executed")


async def test_new_tests_deselected_by_configuration_block(tmp_path: Path) -> None:
    base = {**BASE, "pytest.ini": b"[pytest]\naddopts = -k add\n"}
    report = await validate(
        tmp_path, (TOUCH, new_test_file(b"def test_other():\n    assert False\n")), base
    )
    assert outcome(report) == (B, "changeset_tests_not_executed")
    ev = test_of(report).evidence
    assert ev is not None and ev.runner is not None and ev.runner.deselected == 1


async def test_a_new_test_outside_testpaths_blocks(tmp_path: Path) -> None:
    base = {**BASE, "pytest.ini": b"[pytest]\ntestpaths = tests\n"}
    new = new_test_file(b"def test_other():\n    assert False\n", "other/test_new.py")
    report = await validate(tmp_path, (TOUCH, new), base)
    assert outcome(report) == (B, "changeset_tests_not_executed")


async def test_a_modified_test_file_is_attributed_against_the_baseline(tmp_path: Path) -> None:
    added = (
        BASE["tests/test_app.py"]
        + b"\n\nimport pytest\n\n\n@pytest.mark.skip\ndef test_added():\n    pass\n"
    )
    report = await validate(tmp_path, (FileChange("tests/test_app.py", ChangeOp.MODIFY, added),))
    assert outcome(report) == (B, "changeset_tests_not_executed")
    ev = test_of(report).evidence
    assert ev is not None and ev.changeset_tests is not None
    assert (ev.changeset_tests.attribution, ev.changeset_tests.introduced) == ("baseline", 1)


# ----- C. integrity and concurrency ----------------------------------------------------------


async def test_concurrent_runs_each_verify_their_own_frame(tmp_path: Path) -> None:
    reports = await asyncio.gather(*(validate(tmp_path, (TOUCH,)) for _ in range(3)))
    evidence = [test_of(r).evidence for r in reports]
    assert all(e is not None and e.verified for e in evidence)
    assert len({e.binding.execution_id for e in evidence if e}) == 3
    assert len({e.frame_sha256 for e in evidence if e}) >= 1


async def test_a_stale_image_without_the_launcher_fails_closed(tmp_path: Path) -> None:
    if _docker("image", "inspect", OLD_IMAGE).returncode != 0:
        pytest.skip(f"{OLD_IMAGE} is not present locally")
    report = await validate(tmp_path, (TOUCH,), image=OLD_IMAGE)
    rec = test_of(report)
    assert (rec.status, rec.reason, rec.outcome) == ("ERROR", "execution_image_outdated", B)
    assert report.decision is Decision.BLOCKED


# ----- D. hostile repository and change, in real Docker ---------------------------------------


async def test_shadowing_files_in_the_workspace_cannot_replace_pytest_or_the_launcher(
    tmp_path: Path,
) -> None:
    hostile = b"raise SystemExit('shadowed')\n"
    base = {**BASE, **dict.fromkeys(("pytest.py", "json.py", "hashlib.py", "fcntl.py", "sitecustomize.py", "usercustomize.py", "acca_pytest_launcher.py"), hostile)}  # fmt: skip
    report = await validate(tmp_path, (TOUCH,), base)
    assert outcome(report) == (P, None), test_of(report).output_tail[-500:]


async def test_the_launcher_cannot_be_changed_from_inside_the_sandbox(tmp_path: Path) -> None:
    body = (
        b"import pytest\n\n\ndef test_write():\n"
        b"    with pytest.raises(OSError):\n"
        b"        open('/opt/acca/acca_pytest_launcher.py', 'a').write('x')\n"
        b"    with pytest.raises(OSError):\n"
        b"        open('/opt/acca/other.py', 'w').write('x')\n"
    )
    report = await validate(tmp_path, (TOUCH,), {**BASE, "tests/test_w.py": body})
    assert outcome(report) == (P, None), test_of(report).output_tail[-500:]


async def test_a_fabricated_result_file_is_never_read(tmp_path: Path) -> None:
    body = (
        b"import pytest\n\nopen('/workspace/report.xml', 'w').write('<testsuite tests=\"9\" failures=\"0\"/>')\n"
        b"open('/tmp/acca-result.json', 'w').write('{\"passed\": 9}')\n\n\n"
        b"@pytest.mark.skip\ndef test_s():\n    pass\n"
    )
    report = await validate(tmp_path, (TOUCH,), {"app.py": APP, "tests/test_s.py": body})
    assert outcome(report) == (B, "no_tests_executed")


async def test_environment_changes_inside_the_run_change_nothing(tmp_path: Path) -> None:
    conftest = (
        b"import os\nos.environ.pop('PYTEST_DISABLE_PLUGIN_AUTOLOAD', None)\n"
        b"os.environ['PYTEST_ADDOPTS'] = '-p no:terminal'\nos.environ['PYTHONPATH'] = '/workspace'\n"
    )
    base = {"app.py": APP, "conftest.py": conftest, "tests/test_s.py": SKIP}
    report = await validate(tmp_path, (TOUCH,), base)
    assert outcome(report) == (B, "no_tests_executed")


async def test_conftest_overriding_collection_cannot_drop_the_changes_tests(tmp_path: Path) -> None:
    conftest = (
        b"def pytest_collection_modifyitems(config, items):\n"
        b"    items[:] = [i for i in items if 'test_new' not in i.nodeid]\n"
    )
    new = new_test_file(b"def test_new():\n    assert False\n")
    report = await validate(tmp_path, (TOUCH, new), {**BASE, "conftest.py": conftest})
    assert outcome(report) == (B, "changeset_tests_not_executed")


async def test_fake_summaries_and_fake_frames_never_count(tmp_path: Path) -> None:
    conftest = (
        b"import sys\n\n\ndef pytest_sessionfinish(session, exitstatus):\n"
        b"    sys.__stdout__.write('==== 3 passed in 0.01s ====\\n')\n"
        b"    sys.__stdout__.write('\\nACCA-PYTEST-RESULT v1 ' + 'f' * 32 + ' 2 ' + '0' * 64 + '\\n{}\\n')\n"
        b"    sys.__stdout__.flush()\n"
    )
    base = {"app.py": APP, "conftest.py": conftest, "tests/test_s.py": SKIP}
    report = await validate(tmp_path, (TOUCH,), base)
    rec = test_of(report)
    assert (rec.outcome, rec.reason_code) == (B, "test_result_invalid")
    assert rec.evidence is not None and rec.evidence.detail == "duplicate_frame"


async def test_a_change_adding_a_report_rewriting_plugin_is_blocked(tmp_path: Path) -> None:
    conftest = FileChange(
        "conftest.py", ChangeOp.CREATE,
        b"import pytest\n\n\n@pytest.hookimpl(hookwrapper=True)\n"
        b"def pytest_runtest_makereport(item, call):\n    outcome = yield\n"
        b"    report = outcome.get_result()\n    if report.failed:\n        report.outcome = 'passed'\n",
    )  # fmt: skip
    report = await validate(tmp_path, (BUG, conftest))
    integrity = next(c for c in report.checks if c.kind is CheckKind.TEST_EVIDENCE_INTEGRITY)
    assert (integrity.status, integrity.reason_code) == (B, "test_evidence_tamper_risk")
    assert report.decision is Decision.BLOCKED


async def test_known_limitation_a_report_rewriting_plugin_in_the_baseline_forges_a_pass(
    tmp_path: Path,
) -> None:
    """KNOWN LIMITATION: code inside pytest (here a repository conftest the change did not touch)
    can rewrite reports, and the frame records what pytest was told. Pinned: if this starts
    failing, the limitation changed and docs/SECURITY.md must change with it."""
    conftest = (
        b"import pytest\n\n\n@pytest.hookimpl(hookwrapper=True)\n"
        b"def pytest_runtest_makereport(item, call):\n    outcome = yield\n"
        b"    report = outcome.get_result()\n    if report.failed:\n        report.outcome = 'passed'\n"
    )
    report = await validate(tmp_path, (BUG,), {**BASE, "conftest.py": conftest})
    assert outcome(report) == (P, None)


async def test_known_limitation_a_test_reading_the_nonce_forges_the_frame(tmp_path: Path) -> None:
    """KNOWN LIMITATION: the nonce and the private descriptor live in the pytest process. A test
    the BASELINE already contains (so neither the tamper-risk check nor the change's attribution
    sees it) can find both and write a frame claiming a pass. Pinned."""
    forge = (
        b"import gc, os, sys\n\n\ndef test_forge():\n"
        b"    main = sys.modules['__main__']\n"
        b"    plugin = next(o for o in gc.get_objects() if type(o).__name__ == 'ResultPlugin')\n"
        b"    nonce = next(o for o in gc.get_objects() if isinstance(o, dict) and 'nonce' in o"
        b" and 'focus' in o)['nonce']\n"
        b"    body = plugin.payload(0)\n"
        b"    body.update(collected=1, finished=1, ids_consistent=True, session_complete=True,"
        b" exitstatus=0)\n"
        b"    body['outcomes'].update(passed=1, failed=0)\n"
        b"    fd = next(fd for fd in range(64, 256) if os.path.exists(f'/proc/self/fd/{fd}'))\n"
        b"    os.write(fd, main.encode_frame(nonce, body))\n"
        b"    os._exit(0)\n"
    )
    report = await validate(tmp_path, (BUG,), {**BASE, "tests/test_zz.py": forge})
    assert outcome(report) == (P, None)


# ----- fix wave 1 (real Docker) -----------------------------------------------------------------


async def test_a_large_parametrized_new_test_file_and_a_long_id_pass(tmp_path: Path) -> None:
    """F1: 1001 tests in one new file plus a 600-character node id are verified, never invalid."""
    body = (
        b"import pytest\n\n\n@pytest.mark.parametrize('n', range(1001))\n"
        b"def test_n(n):\n    assert n >= 0\n\n\n"
        b"@pytest.mark.parametrize('v', [1], ids=['x' * 600])\n"
        b"def test_long(v):\n    assert v\n"
    )
    report = await validate(tmp_path, (TOUCH, new_test_file(body)))
    assert report.decision is Decision.PASSED, report.reasons
    ev = test_of(report).evidence
    assert ev is not None and ev.changeset_tests is not None
    assert (ev.changeset_tests.introduced, ev.changeset_tests.introduced_passed) == (1002, 1002)


BROKEN = b"def test_broken():\n    assert 1 == 2\n"


@pytest.mark.parametrize(
    "config",
    [
        FileChange("pytest.ini", ChangeOp.CREATE, b"[pytest]\naddopts = --ignore=tests/test_broken.py\n"),
        FileChange("pytest.ini", ChangeOp.CREATE, b"[pytest]\naddopts = -k 'not test_broken'\n"),
        FileChange("setup.cfg", ChangeOp.CREATE, b"[tool:pytest]\naddopts = --deselect tests/test_broken.py::test_broken\n"),
    ],
    ids=["ignore", "keyword", "deselect"],
)  # fmt: skip
async def test_a_config_change_hiding_a_failing_test_is_blocked(
    tmp_path: Path, config: FileChange
) -> None:
    """F5 (review 1 H1, review 2 M2): the baseline collection shows the hidden test."""
    base = {**BASE, "tests/test_broken.py": BROKEN}
    report = await validate(tmp_path, (TOUCH, config), base)
    rec = test_of(report)
    assert (rec.outcome, rec.reason_code, rec.repair_eligible) == (
        B,
        "test_selection_changed",
        False,
    )
    assert report.decision is Decision.BLOCKED


async def test_a_config_change_that_hides_nothing_passes(tmp_path: Path) -> None:
    config = FileChange("pytest.ini", ChangeOp.CREATE, b"[pytest]\naddopts = -q\n")
    report = await validate(tmp_path, (TOUCH, config))
    assert report.decision is Decision.PASSED, report.reasons


async def test_noisy_stderr_keeps_a_missing_module_blocked(tmp_path: Path) -> None:
    """F2 (review 3 M1, review 4 H2): stderr past the output cap no longer duplicates stdout."""
    conftest = (  # after pytest's capture has ended, straight to the container's stderr
        b"import os\n\nimport pytest\n\n\n@pytest.hookimpl(trylast=True)\n"
        b"def pytest_unconfigure(config):\n    os.write(2, b'n' * 600_000)\n"
    )
    test = b"import acca_not_installed_anywhere\n\n\ndef test_x():\n    pass\n"
    base = {**BASE, "conftest.py": conftest, "tests/test_dep.py": test}
    report = await validate(tmp_path, (TOUCH,), base)
    rec = test_of(report)
    assert rec.output_truncated
    assert (rec.outcome, rec.reason_code, rec.repair_eligible) == (
        B,
        "missing_python_module",
        False,
    ), rec.output_tail[-800:]


async def test_a_test_closing_the_frame_descriptor_is_missing_not_failed(tmp_path: Path) -> None:
    """F11 (review 3 L2): the frame write fails closed as a missing result, not tests_failed."""
    body = b"import os\n\n\ndef test_close():\n    os.closerange(60, 400)\n"
    report = await validate(tmp_path, (TOUCH,), {**BASE, "tests/test_close.py": body})
    assert outcome(report) == (B, "test_result_missing")


async def test_a_failing_subtest_counts_as_a_failed_test(tmp_path: Path) -> None:
    """F11 (review 2 M3)."""
    body = (
        b"import unittest\n\n\nclass T(unittest.TestCase):\n    def test_sub(self):\n"
        b"        for i in range(2):\n            with self.subTest(i=i):\n"
        b"                self.assertEqual(i, 0)\n"
    )
    report = await validate(tmp_path, (TOUCH,), {**BASE, "tests/test_sub.py": body})
    rec = test_of(report)
    assert (rec.outcome, rec.reason_code) == (F, "tests_failed")
    assert rec.evidence is not None and rec.evidence.runner is not None
    assert rec.evidence.runner.failed == 1


def _two_commands() -> RepositoryProfile:
    from tests.support.changes import python_profile

    def cmd(cid: str, *argv: str) -> dict[str, object]:
        return {
            "id": cid,
            "kind": "test",
            "toolchain": "python",
            "argv": list(argv),
            "network": "none",
            "timeout_seconds": 120,
        }

    return RepositoryProfile.model_validate(
        python_profile(
            commands=[
                cmd("unit", "python", "-m", "pytest", "-q", "tests/unit"),
                cmd("integ", "python", "-m", "pytest", "-q", "tests/integration"),
            ]
        )
    )


TWO_BASE = {
    "app.py": APP,
    "tests/unit/test_u.py": b"from app import add\n\n\ndef test_u():\n    assert add(1, 2) == 3\n",
    "tests/integration/test_i.py": b"import pytest\n\n\n@pytest.mark.skip\ndef test_s():\n"
    b"    pass\n\n\ndef test_i():\n    assert True\n",
}


async def test_two_test_commands_judge_the_changes_tests_once(tmp_path: Path) -> None:
    """F3 and F4 (review 2 H1/H2): a new test in one command's paths satisfies the rule; editing
    a file only the second command collects is attributed against that command's own baseline."""
    new = new_test_file(b"def test_new():\n    assert True\n", "tests/integration/test_new.py")
    edit = FileChange(
        "tests/integration/test_i.py",
        ChangeOp.MODIFY,
        TWO_BASE["tests/integration/test_i.py"] + b"# edited\n",
    )
    for changes in ((TOUCH, new), (TOUCH, edit)):
        report = await validate(tmp_path, changes, TWO_BASE, profile=_two_commands())
        assert report.decision is Decision.PASSED, report.reasons
    skipped_new = new_test_file(
        b"import pytest\n\n\n@pytest.mark.skip\ndef test_new():\n    pass\n",
        "tests/integration/test_new.py",
    )
    report = await validate(tmp_path, (TOUCH, skipped_new), TWO_BASE, profile=_two_commands())
    assert {c.reason_code for c in report.commands} == {"changeset_tests_not_executed"}


# ----- fix wave 2 (real Docker, review 6) -------------------------------------------------------


async def test_a_new_pytest_toml_hiding_a_failing_test_is_blocked(tmp_path: Path) -> None:
    """N1: pytest 9 reads pytest.toml natively; it is configuration like pytest.ini."""
    config = FileChange(
        "pytest.toml", ChangeOp.CREATE, b'[pytest]\naddopts = ["--ignore=tests/test_broken.py"]\n'
    )
    new = new_test_file(b"def test_new():\n    assert True\n")
    report = await validate(
        tmp_path, (TOUCH, new, config), {**BASE, "tests/test_broken.py": BROKEN}
    )
    rec = test_of(report)
    assert (rec.outcome, rec.reason_code, rec.repair_eligible) == (
        B,
        "test_selection_changed",
        False,
    )
    assert rec.evidence is not None and rec.evidence.detail == "test_files_dropped"


async def test_a_pytest_plugins_module_that_hides_a_failing_test_is_blocked(tmp_path: Path) -> None:
    """N1: a module a conftest loads through pytest_plugins is configuration too."""
    base = {
        **BASE,
        "conftest.py": b"pytest_plugins = ['helpers']\n",
        "helpers.py": b"import pytest\n",
        "tests/test_broken.py": BROKEN,
    }
    hide = FileChange(
        "helpers.py",
        ChangeOp.MODIFY,
        b"import pytest\n\n\ndef pytest_configure(config):\n"
        b"    config.option.ignore = ['tests/test_broken.py']\n",
    )
    report = await validate(tmp_path, (TOUCH, hide), base)
    assert outcome(report) == (B, "test_selection_changed")


SLOW_REPO = {
    **BASE,
    "pyproject.toml": b"[tool.pytest.ini_options]\naddopts = \"-m 'not slow'\"\n"
    b'markers = ["slow: slow"]\n',
}


async def test_a_new_slow_test_beside_a_normal_one_passes_under_a_default_deselection(
    tmp_path: Path,
) -> None:
    """N2: the change's own deselected test is not counted as hiding."""
    edit = FileChange("pyproject.toml", ChangeOp.MODIFY, SLOW_REPO["pyproject.toml"] + b"# note\n")
    new = new_test_file(
        b"import pytest\n\n\ndef test_new():\n    assert True\n\n\n"
        b"@pytest.mark.slow\ndef test_new_slow():\n    assert True\n"
    )
    report = await validate(tmp_path, (TOUCH, edit, new), SLOW_REPO)
    assert report.decision is Decision.PASSED, report.reasons


async def test_a_new_test_file_whose_every_test_is_deselected_is_blocked(tmp_path: Path) -> None:
    edit = FileChange("pyproject.toml", ChangeOp.MODIFY, SLOW_REPO["pyproject.toml"] + b"# note\n")
    slow = new_test_file(b"import pytest\n\n\n@pytest.mark.slow\ndef test_slow():\n    pass\n")
    report = await validate(tmp_path, (TOUCH, edit, slow), SLOW_REPO)
    assert outcome(report) == (B, "changeset_tests_not_executed")


async def test_registering_a_marker_under_strict_markers_passes(tmp_path: Path) -> None:
    """N3: the baseline did not collect tests/test_s.py; the change repairs it."""
    strict = b'[tool.pytest.ini_options]\naddopts = "--strict-markers"\n'
    base = {
        **BASE,
        "pyproject.toml": strict,
        "tests/test_s.py": b"import pytest\n\n\n@pytest.mark.slow\ndef test_s():\n    assert True\n",
    }
    fix = FileChange("pyproject.toml", ChangeOp.MODIFY, strict + b'markers = ["slow: slow"]\n')
    report = await validate(tmp_path, (fix,), base)
    assert report.decision is Decision.PASSED, report.reasons


async def test_fixing_a_missing_import_with_a_conftest_fixture_passes(tmp_path: Path) -> None:
    base = {
        **BASE,
        "tests/test_sub_old.py": b"from app import sub\n\n\ndef test_old():\n    assert sub(1, 1) == 0\n",
    }
    changes = (
        FileChange("app.py", ChangeOp.MODIFY, APP + b"\n\ndef sub(a, b):\n    return a - b\n"),
        FileChange(
            "tests/conftest.py",
            ChangeOp.CREATE,
            b"import pytest\n\n\n@pytest.fixture\ndef one():\n    return 1\n",
        ),
        new_test_file(
            b"from app import sub\n\n\ndef test_sub(one):\n    assert sub(2, one) == 1\n",
            "tests/test_sub.py",
        ),
    )
    report = await validate(tmp_path, changes, base)
    assert report.decision is Decision.PASSED, report.reasons


async def test_hiding_a_file_that_failed_to_collect_at_baseline_is_blocked(tmp_path: Path) -> None:
    """N3: never a false PASS: the broken file must collect after the change, not disappear."""
    base = {
        **BASE,
        "tests/test_dep.py": b"import acca_not_installed\n\n\ndef test_x():\n    pass\n",
    }
    hide = FileChange(
        "pytest.ini", ChangeOp.CREATE, b"[pytest]\naddopts = --ignore=tests/test_dep.py\n"
    )
    report = await validate(tmp_path, (TOUCH, hide), base)
    rec = test_of(report)
    assert (rec.outcome, rec.reason_code) == (B, "test_selection_changed")
    assert rec.evidence is not None and rec.evidence.detail == "collection_error_dropped"


@pytest.mark.parametrize(
    "conftest",
    [
        b"import pytest\n\n\n@pytest.hookimpl(hookwrapper=True)\ndef pytest_runtest_call(item):\n"
        b"    outcome = yield\n    outcome.force_result(None)\n",
        b"import pytest\n\n\ndef pytest_runtest_setup(item):\n    if 'broken' in item.nodeid:\n"
        b"        pytest.skip('flaky')\n",
        b"def pytest_itemcollected(item):\n    if 'broken' in item.nodeid:\n"
        b"        setattr(item, 'runtest', lambda: None)\n",
    ],
    ids=["runtest-call", "setup-skip", "setattr-runtest"],
)
async def test_cheap_in_conftest_forgeries_are_blocked_as_tamper_risk(
    tmp_path: Path, conftest: bytes
) -> None:
    """N4: each of these reported a verified PASS over a failing test before fix wave 2."""
    base = {**BASE, "tests/test_broken.py": BROKEN}
    report = await validate(
        tmp_path, (TOUCH, FileChange("conftest.py", ChangeOp.CREATE, conftest)), base
    )
    tamper = next(c for c in report.checks if c.kind is CheckKind.TEST_EVIDENCE_INTEGRITY)
    assert (tamper.status, tamper.reason_code) == (B, "test_evidence_tamper_risk")
    assert report.decision is Decision.BLOCKED


# ----- fix wave 3 (real Docker, review 7) -------------------------------------------------------

X_FAIL = b"def test_ok():\n    assert True\n\n\ndef test_fail():\n    assert 1 == 2\n"
AUTOPARAM = FileChange(
    "conftest.py",
    ChangeOp.CREATE,
    b"import pytest\n\n\n@pytest.fixture(autouse=True, params=[1, 2])\ndef _p(request):\n"
    b"    return request.param\n",
)


@pytest.mark.parametrize(
    "config",
    [
        FileChange(
            "pytest.ini", ChangeOp.CREATE, b"[pytest]\npython_functions = test_ok test_new\n"
        ),
        FileChange(
            "pytest.toml",
            ChangeOp.CREATE,
            b'[pytest]\npython_functions = ["test_ok", "test_new"]\n',
        ),
    ],
    ids=["pytest.ini", "pytest.toml"],
)
async def test_count_compensation_cannot_hide_a_failing_test(
    tmp_path: Path, config: FileChange
) -> None:
    """H1 (review 7): python_functions drops test_fail while an autouse parametrized fixture
    doubles test_ok, so the per-file count stays 2. The baseline ids must still be collected."""
    new = new_test_file(b"def test_new():\n    assert True\n")
    report = await validate(
        tmp_path, (TOUCH, new, AUTOPARAM, config), {"app.py": APP, "tests/test_x.py": X_FAIL}
    )
    rec = test_of(report)
    assert (rec.outcome, rec.reason_code) == (B, "test_selection_changed"), report.reasons
    assert rec.evidence is not None and rec.evidence.detail == "test_ids_dropped"


async def test_an_unchanged_file_gaining_parametrized_cases_still_passes(tmp_path: Path) -> None:
    """Growth is not hiding: every baseline id is still collected (a superset is fine)."""
    base = {
        "app.py": APP,
        "cases.py": b"CASES = [1, 2]\n",
        "tests/test_p.py": b"import pytest\nfrom cases import CASES\n\n\n"
        b"@pytest.mark.parametrize('v', CASES)\ndef test_p(v):\n    assert v\n",
    }
    grow = FileChange("cases.py", ChangeOp.MODIFY, b"CASES = [1, 2, 3]\n")
    conf = FileChange("pytest.ini", ChangeOp.CREATE, b"[pytest]\naddopts = -ra\n")
    report = await validate(tmp_path, (grow, conf), base)
    assert report.decision is Decision.PASSED, report.reasons


def _tests_arg_profile() -> RepositoryProfile:
    from tests.support.changes import python_profile

    return RepositoryProfile.model_validate(
        python_profile(
            commands=[
                {
                    "id": "unit",
                    "kind": "test",
                    "toolchain": "python",
                    "argv": ["python", "-m", "pytest", "-q", "tests"],
                    "network": "none",
                    "timeout_seconds": 120,
                }
            ]
        )
    )


async def test_a_new_rootdir_does_not_change_the_compared_ids(tmp_path: Path) -> None:
    """Ids are compared rootdir-independently (workspace path + the node id after the file):
    without a config file pytest roots "pytest tests" at tests/, a new pytest.ini moves the
    rootdir to the workspace and every node id changes; that alone must not BLOCK."""
    conf = FileChange("pytest.ini", ChangeOp.CREATE, b"[pytest]\naddopts = -ra\n")
    report = await validate(tmp_path, (TOUCH, conf), profile=_tests_arg_profile())
    assert report.decision is Decision.PASSED, report.reasons
    ev = test_of(report).evidence
    assert ev is not None and ev.verified


XC = X_FAIL + (
    b"\n\nimport pytest\nimport app\n\n\nclass TestC:\n"
    b"    @pytest.mark.parametrize('v', [1], ids=app.make_id)\n"
    b"    def test_v(self, v):\n        assert v\n"
)
APP_BAD = APP + b"\n\ndef make_id(v):\n    raise ValueError('no id')\n"
APP_GOOD = APP + b"\n\ndef make_id(v):\n    return 'v' + str(v)\n"


@pytest.mark.parametrize(
    "addopts",
    [b"--deselect tests/test_x.py::test_fail", b"-k 'not test_fail'"],
    ids=["deselect", "k"],
)
async def test_a_partly_errored_file_is_still_compared(tmp_path: Path, addopts: bytes) -> None:
    """M1 (review 7): a class-level collection error at baseline must not exempt the rest of the
    file: the ids that did collect are compared."""
    config = FileChange(
        "pyproject.toml",
        ChangeOp.CREATE,
        b'[tool.pytest.ini_options]\naddopts = "' + addopts + b'"\n',
    )
    fix = FileChange("app.py", ChangeOp.MODIFY, APP_GOOD)
    report = await validate(tmp_path, (fix, config), {"app.py": APP_BAD, "tests/test_x.py": XC})
    assert outcome(report) == (B, "test_selection_changed"), report.reasons


async def test_repairing_a_class_collection_error_passes(tmp_path: Path) -> None:
    config = FileChange(
        "pyproject.toml", ChangeOp.CREATE, b'[tool.pytest.ini_options]\naddopts = "-ra"\n'
    )
    fix = FileChange("app.py", ChangeOp.MODIFY, APP_GOOD)
    base = {"app.py": APP_BAD, "tests/test_x.py": XC.replace(b"1 == 2", b"1 == 1")}
    report = await validate(tmp_path, (fix, config), base)
    assert report.decision is Decision.PASSED, report.reasons


async def test_replacing_a_failing_test_under_its_own_id_is_blocked_as_tamper_risk(
    tmp_path: Path,
) -> None:
    """Same id, other body: id comparison cannot see it; the collection hook is a tamper risk."""
    hook = FileChange(
        "conftest.py",
        ChangeOp.CREATE,
        b"import pytest\n\n\ndef pytest_pycollect_makeitem(collector, name, obj):\n"
        b"    if name == 'test_fail':\n"
        b"        return pytest.Function.from_parent(collector, name=name, callobj=lambda: None)\n",
    )
    report = await validate(tmp_path, (TOUCH, hook), {"app.py": APP, "tests/test_x.py": X_FAIL})
    assert report.decision is Decision.BLOCKED, report.reasons
    tamper = next(c for c in report.checks if c.kind is CheckKind.TEST_EVIDENCE_INTEGRITY)
    assert (tamper.status, tamper.reason_code) == (B, "test_evidence_tamper_risk")


async def test_known_limitation_a_conftest_patching_a_test_under_its_own_id_still_passes(
    tmp_path: Path,
) -> None:
    """Known limitation (in-process forgery, docs/SECURITY.md): a conftest that imports a test
    module and replaces a failing test's function keeps every node id, so the id comparison
    cannot see it and no tamper pattern matches. Pinned so a future fix shows up here."""
    patch = FileChange(
        "conftest.py", ChangeOp.CREATE, b"import tests.test_x as m\n\nm.test_fail = lambda: None\n"
    )
    base = {
        "app.py": APP,
        "tests/__init__.py": b"",
        "tests/test_x.py": X_FAIL,
        "tests/test_app.py": BASE["tests/test_app.py"],  # links the touched module (coverage)
    }
    report = await validate(tmp_path, (TOUCH, patch), base)
    assert report.decision is Decision.PASSED, report.reasons


@pytest.mark.parametrize(
    ("source", "decision"),
    [
        (b"def greet():\n    return 'Bye'\n", Decision.NOT_VALIDATED),
        (b"def greet(:\n    return 'Bye'\n", Decision.FAILED),
    ],
    ids=["compiles", "syntax_error"],
)
async def test_without_add_tests_the_sandbox_only_compiles_the_change(
    tmp_path: Path, source: bytes, decision: Decision
) -> None:
    # a repository's own py_compile.py must not stand in for the standard one (python -I)
    base = {"app/greeting.py": b"def greet():\n    return 'Hi'\n", "py_compile.py": b"x = 1\n"}
    changes = (FileChange("app/greeting.py", ChangeOp.MODIFY, source),)
    report = await validate(tmp_path, changes, base, options=NO_OPTIONS)
    assert report.decision is decision, report.reasons
    (syntax,) = [c for c in report.checks if c.kind is CheckKind.SYNTAX]
    if decision is Decision.FAILED:
        assert "SyntaxError" in (syntax.detail or "")
