"""The acceptance harness decides what counts as Linux acceptance; these tests pin that decision.

Nothing here starts Docker: the engine facts and the pytest result are injected."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import pytest
from scripts import linux_sandbox_acceptance as harness

ID = "sha256:" + "a" * 64
PASS = {"tests": 34, "failures": 0, "errors": 0, "skipped": 0}
SANDBOX: dict[str, object] = {"sandbox": {"capabilities": "0000000000000000"}}


def info(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "OSType": "linux",
        "OperatingSystem": "Ubuntu 24.04.2 LTS",
        "KernelVersion": "6.11.0-1018-azure",
        "SecurityOptions": ["name=apparmor", "name=seccomp,profile=builtin", "name=cgroupns"],
    }
    return base | over


def reasons(**over: object) -> list[str]:
    args: dict[str, object] = {
        "info": info(), "system": "Linux", "release": "6.11.0-1018-azure",
        "host_env": "", "endpoint": "unix:///var/run/docker.sock",
    }  # fmt: skip
    return harness.genuineness_reasons(**(args | over))  # type: ignore[arg-type]


def env_report(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "genuine_linux_docker_engine": True,
        "not_genuine_because": [],
        "image_identity": "verified",
        "pinned_image_id": ID,
    }
    return base | over


def test_a_native_rootful_linux_engine_on_a_local_socket_is_genuine() -> None:
    assert reasons() == []


@pytest.mark.parametrize(
    ("over", "needle"),
    [
        ({"system": "Darwin"}, "this host is Darwin"),
        ({"system": "Windows"}, "this host is Windows"),
        ({"info": info(OperatingSystem="Docker Desktop")}, "Docker Desktop"),
        ({"endpoint": "tcp://10.0.0.5:2375"}, "not on a local unix socket"),
        ({"endpoint": "ssh://builder@host"}, "not on a local unix socket"),
        ({"host_env": "tcp://remote:2376", "endpoint": "unix:///x"}, "not on a local unix socket"),
        (
            {"info": info(SecurityOptions=["name=seccomp,profile=builtin", "name=rootless"])},
            "rootless",
        ),
        ({"info": info(KernelVersion="6.6.0-linuxkit")}, "kernel is not the host"),
        ({"info": info(OSType="windows")}, "not a Linux engine"),
        ({"info": {}}, "kernel is not the host"),
    ],
)
def test_an_environment_that_is_not_a_native_local_rootful_linux_engine_is_refused(
    over: dict[str, object], needle: str
) -> None:
    assert any(needle in r for r in reasons(**over))


def test_the_pin_must_equal_the_image_the_tag_resolves_to() -> None:
    assert harness.image_identity(ID, ID) == "verified"
    assert harness.image_identity(ID, "") == "no_pin"
    assert harness.image_identity(ID, None) == "no_pin"
    assert harness.image_identity(ID, "latest") == "invalid_pin"
    assert harness.image_identity(ID, "sha256:" + "b" * 64) == "mismatch"
    assert harness.image_identity("error: no such image", ID) == "unresolved"
    assert harness.image_identity("", ID) == "unresolved"


def test_a_clean_run_on_a_genuine_engine_counts_as_acceptance() -> None:
    v = harness.verdict(
        env_report(), PASS, SANDBOX, 0, files_run=harness.TESTS, image_identity_after="verified"
    )
    assert v["counts_as_linux_acceptance"] is True
    assert v["all_selected_tests_passed_none_skipped"] is True


@pytest.mark.parametrize(
    "report",
    [
        env_report(genuine_linux_docker_engine=False, not_genuine_because=["Darwin"]),
        env_report(image_identity="no_pin"),
        env_report(image_identity="mismatch"),
        env_report(image_identity="invalid_pin"),
        env_report(image_identity="unresolved"),
    ],
)
def test_a_passing_run_does_not_count_without_a_genuine_engine_and_a_verified_pin(
    report: Mapping[str, object],
) -> None:
    v = harness.verdict(
        report, PASS, SANDBOX, 0, files_run=harness.TESTS, image_identity_after="verified"
    )
    assert v["all_selected_tests_passed_none_skipped"] is True
    assert v["counts_as_linux_acceptance"] is False


@pytest.mark.parametrize(
    ("counts", "effective", "code"),
    [
        ({}, SANDBOX, 0),  # no junit: pytest never reported
        (PASS | {"tests": 0}, SANDBOX, 0),  # zero tests
        (PASS | {"skipped": 1}, SANDBOX, 0),  # any skip
        (PASS | {"failures": 1}, SANDBOX, 1),
        (PASS | {"errors": 1}, SANDBOX, 1),
        (PASS, {}, 0),  # no sandbox evidence record
        (PASS, SANDBOX, 1),  # pytest itself failed
    ],
)
def test_a_missing_empty_skipped_failed_or_unrecorded_run_never_counts(
    counts: dict[str, int], effective: Mapping[str, object], code: int
) -> None:
    v = harness.verdict(
        env_report(), counts, effective, code,
        files_run=harness.TESTS, image_identity_after="verified",
    )  # fmt: skip
    assert v["all_selected_tests_passed_none_skipped"] is False
    assert v["counts_as_linux_acceptance"] is False


def _hooks(
    monkeypatch: pytest.MonkeyPatch,
    report: Mapping[str, object],
    counts: Mapping[str, int],
    effective: Mapping[str, object] | None,
    code: int = 0,
    files: tuple[str, ...] = harness.TESTS,
    after: str = ID,
) -> list[str]:
    ran: list[str] = []
    monkeypatch.setattr(harness, "fingerprint", lambda: report)
    monkeypatch.setattr(harness, "resolve_image_id", lambda: after)

    def run_tests(evidence: Path) -> tuple[int, dict[str, int], tuple[str, ...]]:
        ran.append("tests")
        if effective is not None:
            evidence.write_text(json.dumps(effective))
        return code, dict(counts), files

    monkeypatch.setattr(harness, "run_tests", run_tests)
    return ran


def test_require_linux_refuses_a_non_linux_host_before_any_test_and_still_writes_evidence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    ran = _hooks(monkeypatch, env_report(
        genuine_linux_docker_engine=False, not_genuine_because=["this host is Darwin"]
    ), PASS, SANDBOX)  # fmt: skip
    evidence = tmp_path / "e.json"
    assert harness.main(["--require-linux", "--evidence", str(evidence)]) == 2
    assert ran == []
    written = json.loads(evidence.read_text())
    assert written["counts_as_linux_acceptance"] is False
    assert "Darwin" in json.dumps(written["refused"])


@pytest.mark.parametrize("identity", ["no_pin", "mismatch", "invalid_pin", "unresolved"])
def test_require_linux_refuses_when_the_image_identity_is_not_verified(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, identity: str
) -> None:
    ran = _hooks(monkeypatch, env_report(image_identity=identity), PASS, SANDBOX)
    evidence = tmp_path / "e.json"
    assert harness.main(["--require-linux", "--evidence", str(evidence)]) == 2
    assert ran == []
    assert json.loads(evidence.read_text())["counts_as_linux_acceptance"] is False


def test_a_fully_passing_genuine_run_exits_zero_and_records_acceptance(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _hooks(monkeypatch, env_report(), PASS, SANDBOX)
    evidence = tmp_path / "e.json"
    assert harness.main(["--require-linux", "--evidence", str(evidence)]) == 0
    assert json.loads(evidence.read_text())["counts_as_linux_acceptance"] is True


@pytest.mark.parametrize(
    ("counts", "effective", "code"),
    [(PASS | {"skipped": 2}, SANDBOX, 0), (PASS | {"failures": 1}, SANDBOX, 1), (PASS, None, 0)],
)
def test_a_skipped_failed_or_unrecorded_run_exits_nonzero(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    counts: dict[str, int],
    effective: Mapping[str, object] | None,
    code: int,
) -> None:
    _hooks(monkeypatch, env_report(), counts, effective, code)
    evidence = tmp_path / "e.json"
    assert harness.main(["--require-linux", "--evidence", str(evidence)]) != 0
    assert json.loads(evidence.read_text())["counts_as_linux_acceptance"] is False


def test_a_stale_evidence_file_cannot_pass_for_this_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    evidence = tmp_path / "e.json"
    evidence.write_text(json.dumps({"counts_as_linux_acceptance": True, "sandbox": {}}))
    _hooks(monkeypatch, env_report(), PASS, None)  # this run records nothing
    assert harness.main(["--require-linux", "--evidence", str(evidence)]) != 0
    assert json.loads(evidence.read_text())["counts_as_linux_acceptance"] is False


def test_the_evidence_holds_no_environment_values_and_no_credentials_in_endpoints(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    secret = "ghp_TOPSECRETTOKEN123"
    monkeypatch.setenv("GITHUB_TOKEN", secret)
    monkeypatch.setenv("JIRA_API_TOKEN", secret)
    monkeypatch.setenv("DOCKER_HOST", f"tcp://user:{secret}@remote:2376")
    assert secret not in harness.redact(f"tcp://user:{secret}@remote:2376")
    _hooks(monkeypatch, env_report(), PASS, SANDBOX)
    evidence = tmp_path / "e.json"
    harness.main(["--evidence", str(evidence)])
    assert secret not in evidence.read_text()


def test_a_selected_test_file_that_ran_nothing_does_not_count() -> None:
    v = harness.verdict(
        env_report(),
        PASS,
        SANDBOX,
        0,
        files_run=harness.TESTS[:-1],
        image_identity_after="verified",
    )
    assert v["counts_as_linux_acceptance"] is False
    assert v["selected_files_without_results"] == [harness.TESTS[-1]]


def test_the_image_must_still_be_the_pinned_one_after_the_tests(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _hooks(monkeypatch, env_report(pinned_image_id=ID), PASS, SANDBOX, after="sha256:" + "c" * 64)
    evidence = tmp_path / "e.json"
    assert harness.main(["--require-linux", "--evidence", str(evidence)]) != 0
    written = json.loads(evidence.read_text())
    assert written["counts_as_linux_acceptance"] is False
    assert written["image_identity_after_tests"] == "mismatch"


def test_a_relative_evidence_path_is_made_absolute_because_the_tests_change_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: list[Path] = []
    _hooks(monkeypatch, env_report(), PASS, SANDBOX)
    inner = harness.run_tests

    def spy(evidence: Path) -> tuple[int, dict[str, int], tuple[str, ...]]:
        seen.append(evidence)
        return inner(evidence)

    monkeypatch.setattr(harness, "run_tests", spy)
    monkeypatch.chdir(tmp_path)
    assert harness.main(["--evidence", "var/e.json"]) == 0
    assert seen[0].is_absolute()


def test_a_crash_before_the_run_leaves_no_stale_passing_record(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    evidence = tmp_path / "e.json"
    evidence.write_text(json.dumps({"counts_as_linux_acceptance": True}))

    def boom() -> dict[str, object]:
        raise RuntimeError("docker info was not json")

    monkeypatch.setattr(harness, "fingerprint", boom)
    assert harness.main(["--require-linux", "--evidence", str(evidence)]) != 0
    written = json.loads(evidence.read_text())
    assert written["counts_as_linux_acceptance"] is False
    assert "docker info was not json" in written["error"]


def test_a_malformed_junit_file_is_a_failed_run_not_a_traceback(tmp_path: Path) -> None:
    bad = tmp_path / "junit.xml"
    bad.write_text("<testsuite")
    assert harness.read_junit(bad) == ({}, ())


def test_junit_reports_the_counts_and_the_files_that_produced_results(tmp_path: Path) -> None:
    junit = tmp_path / "junit.xml"
    junit.write_text(
        '<testsuites><testsuite tests="2" failures="0" errors="0" skipped="0">'
        '<testcase classname="tests.integration.test_docker_workspace" name="a"/>'
        '<testcase classname="tests.integration.test_linux_sandbox_acceptance" name="b"/>'
        "</testsuite></testsuites>"
    )
    counts, files = harness.read_junit(junit)
    assert counts["tests"] == 2
    assert set(files) == {
        "tests/integration/test_docker_workspace.py",
        "tests/integration/test_linux_sandbox_acceptance.py",
    }


def test_provenance_records_the_run_and_the_pin_source_and_nothing_else(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_TOPSECRETTOKEN123")
    p = harness.provenance(
        {
            "GITHUB_SHA": "abc", "GITHUB_RUN_ID": "7", "ImageVersion": "20260101.1",
            "IMAGE_PIN_SOURCE": "built-in-this-run", "GITHUB_TOKEN": "ghp_TOPSECRETTOKEN123",
            "HOME": "/home/runner",
        }
    )  # fmt: skip
    assert p == {
        "GITHUB_SHA": "abc", "GITHUB_RUN_ID": "7", "ImageVersion": "20260101.1",
        "IMAGE_PIN_SOURCE": "built-in-this-run",
    }  # fmt: skip


def test_verdict_has_no_permissive_defaults() -> None:
    with pytest.raises(TypeError):
        harness.verdict(env_report(), PASS, SANDBOX, 0)  # type: ignore[call-arg]


def test_junit_counts_add_up_over_every_testsuite(tmp_path: Path) -> None:
    junit = tmp_path / "junit.xml"
    junit.write_text(
        "<testsuites>"
        '<testsuite tests="3" failures="0" errors="0" skipped="0"/>'
        '<testsuite tests="2" failures="1" errors="0" skipped="1"/>'
        "</testsuites>"
    )
    assert harness.read_junit(junit)[0] == {"tests": 5, "failures": 1, "errors": 0, "skipped": 1}


def test_pytest_is_started_without_options_taken_from_the_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PYTEST_ADDOPTS", "-k nothing --deselect tests/x.py::t")
    monkeypatch.setenv("PYTEST_PLUGINS", "evil")
    monkeypatch.setenv("WORKSPACE_IMAGE_ID", ID)
    seen: dict[str, object] = {}

    class Done:
        returncode = 0

    def fake(argv: list[str], **kw: object) -> Done:
        seen.update(kw)
        return Done()

    monkeypatch.setattr("subprocess.run", fake)
    harness.run_tests(tmp_path / "e.json")
    env = seen["env"]
    assert isinstance(env, dict)
    assert "PYTEST_ADDOPTS" not in env and "PYTEST_PLUGINS" not in env
    assert env["WORKSPACE_IMAGE_ID"] == ID  # the pin still reaches the tests


def test_the_engine_runtime_and_user_namespace_facts_are_recorded() -> None:
    extra = harness.engine_facts(
        {
            "DefaultRuntime": "runc", "Runtimes": {"runc": {}, "io.containerd.runc.v2": {}},
            "SecurityOptions": ["name=seccomp,profile=builtin", "name=userns"],
            "Driver": "overlayfs",
        }
    )  # fmt: skip
    assert extra["docker_default_runtime"] == "runc"
    assert extra["docker_runtimes"] == ["io.containerd.runc.v2", "runc"]
    assert extra["userns_remap_active"] is True
    assert extra["docker_storage_driver"] == "overlayfs"
    assert harness.engine_facts({})["userns_remap_active"] is False


# ---- the browser profile: the same decision, the browser's tests, image and evidence record ------


@pytest.fixture(autouse=True)
def _python_profile_again() -> object:
    yield
    harness.use_profile("python")  # a profile switch never leaks into another test


BROWSER = {"browser": {"CapEff": "0000000000000000", "image_id": ID}}


def test_the_browser_profile_selects_its_own_tests_image_and_pin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    harness.use_profile("browser")
    assert harness.TESTS == (
        "tests/integration/test_browser_runtime_docker.py",
        "tests/integration/test_browser_login_redirect_docker.py",
    )
    seen: list[tuple[str, ...]] = []

    def fake_docker(*args: str) -> str:
        seen.append(args)
        return ID

    monkeypatch.setattr(harness, "_docker", fake_docker)
    monkeypatch.setenv("BROWSER_IMAGE", "ghcr.io/o/browser@sha256:" + "a" * 64)
    monkeypatch.setenv("WORKSPACE_IMAGE", "not-this-one")
    assert harness.resolve_image_id() == ID
    assert seen[0][-1] == "ghcr.io/o/browser@sha256:" + "a" * 64


def test_a_browser_run_counts_only_with_the_browser_record() -> None:
    harness.use_profile("browser")
    sandbox_only = harness.verdict(
        env_report(), PASS, SANDBOX, 0, files_run=harness.TESTS, image_identity_after="verified"
    )
    assert sandbox_only["counts_as_linux_acceptance"] is False  # the python record is not it
    ok = harness.verdict(
        env_report(), PASS, BROWSER, 0, files_run=harness.TESTS, image_identity_after="verified"
    )
    assert ok["counts_as_linux_acceptance"] is True and ok["profile"] == "browser"


def test_a_browser_record_for_another_image_does_not_count() -> None:
    harness.use_profile("browser")
    other = {"browser": {"image_id": "sha256:" + "d" * 64}}
    pinned = env_report(pinned_image_id=ID)
    no_id = harness.verdict(
        pinned, PASS, {"browser": {}}, 0, files_run=harness.TESTS, image_identity_after="verified"
    )
    wrong = harness.verdict(
        pinned, PASS, other, 0, files_run=harness.TESTS, image_identity_after="verified"
    )
    right = harness.verdict(
        pinned, PASS, {"browser": {"image_id": ID}}, 0,
        files_run=harness.TESTS, image_identity_after="verified",
    )  # fmt: skip
    assert no_id["counts_as_linux_acceptance"] is False
    assert wrong["counts_as_linux_acceptance"] is False
    assert right["counts_as_linux_acceptance"] is True


def test_the_python_profile_still_needs_the_sandbox_record() -> None:
    v = harness.verdict(
        env_report(), PASS, BROWSER, 0, files_run=harness.TESTS, image_identity_after="verified"
    )
    assert v["counts_as_linux_acceptance"] is False and v["profile"] == "python"


def test_a_browser_run_exits_zero_and_names_its_profile_in_the_evidence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _hooks(monkeypatch, env_report(), PASS, BROWSER, files=harness.PROFILES["browser"].tests)
    evidence = tmp_path / "e.json"
    assert (
        harness.main(["--require-linux", "--profile", "browser", "--evidence", str(evidence)]) == 0
    )
    written = json.loads(evidence.read_text())
    assert written["counts_as_linux_acceptance"] is True and written["profile"] == "browser"


def test_an_unknown_profile_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        harness.main(["--profile", "node", "--evidence", str(tmp_path / "e.json")])


def test_the_python_profile_selects_the_dependency_installer_and_plugin_docker_tests() -> None:
    selected = set(harness.PROFILES["python"].tests)
    assert {
        "tests/integration/test_dependency_bundle_docker.py",
        "tests/integration/test_pytest_plugins_docker.py",
        "tests/integration/test_resolver_tls_docker.py",
    } <= selected
    # one test there needs the superseded 0.2.0 image, so it would always skip: it stays outside
    assert "tests/integration/test_result_capture_docker.py" not in selected
