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
    v = harness.verdict(env_report(), PASS, SANDBOX, 0)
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
    v = harness.verdict(report, PASS, SANDBOX, 0)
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
    v = harness.verdict(env_report(), counts, effective, code)
    assert v["all_selected_tests_passed_none_skipped"] is False
    assert v["counts_as_linux_acceptance"] is False


def _hooks(
    monkeypatch: pytest.MonkeyPatch,
    report: Mapping[str, object],
    counts: dict[str, int],
    effective: Mapping[str, object] | None,
    code: int = 0,
) -> list[str]:
    ran: list[str] = []
    monkeypatch.setattr(harness, "fingerprint", lambda: report)

    def run_tests(evidence: Path) -> tuple[int, dict[str, int]]:
        ran.append("tests")
        if effective is not None:
            evidence.write_text(json.dumps(effective))
        return code, counts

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
