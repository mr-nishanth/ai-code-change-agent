"""Image build/check helper, runtime image-missing distinction and the worker start check."""

from __future__ import annotations

import io
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from scripts import check_execution_image as cei

from ai_code_change_agent.composition import require_execution_image
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.core.errors import ConfigurationError
from ai_code_change_agent.execution.docker import runtime as rt

ROOT = Path(__file__).resolve().parents[2]
IMAGE = "ai-code-change-agent/execution-python:0.3.0"


class FakeDocker:
    def __init__(self, *, inspect_rc: int = 1, stderr: str = "Error: No such image: x") -> None:
        self.calls: list[Sequence[str]] = []
        self.kwargs: list[dict[str, Any]] = []
        self.inspect_rc, self.stderr = inspect_rc, stderr

    def __call__(self, cmd: Sequence[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(cmd))
        self.kwargs.append(kwargs)
        if cmd[1] == "image":
            out = "sha256:" + "ab" * 32 if self.inspect_rc == 0 else ""
            return subprocess.CompletedProcess(cmd, self.inspect_rc, out, self.stderr)
        self.inspect_rc = 0  # the build succeeded: the tag now exists
        return subprocess.CompletedProcess(cmd, 0, "", "")


def _run(args: list[str], fake: FakeDocker, env: dict[str, str], tmp: Path) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = cei.main(args, run=fake, env=env, root=tmp, out=out, err=err)
    return code, out.getvalue(), err.getvalue()


def test_canonical_image_and_dockerfile_agree(tmp_path: Path) -> None:
    target = cei.TARGETS["execution"]
    assert cei.resolve_image(target, {}, tmp_path) == IMAGE
    assert (ROOT / target.context / "Dockerfile").is_file()
    assert "WORKSPACE_IMAGE=" + IMAGE in (ROOT / ".env.example").read_text()


def test_image_name_from_env_then_single_dotenv_key(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("SECRET_TOKEN=do-not-read\nWORKSPACE_IMAGE=x/y:1\n")
    t = cei.TARGETS["execution"]
    assert cei.resolve_image(t, {}, tmp_path) == "x/y:1"
    assert cei.resolve_image(t, {"WORKSPACE_IMAGE": "a/b:2"}, tmp_path) == "a/b:2"
    with pytest.raises(ValueError):
        cei.resolve_image(t, {"WORKSPACE_IMAGE": "bad image;rm"}, tmp_path)


def test_status_and_check_report_missing_with_actionable_hint(tmp_path: Path) -> None:
    code, out, err = _run(["status"], FakeDocker(), {}, tmp_path)
    assert (code, out.strip()) == (1, f"image {IMAGE}: missing")
    code, _, err = _run(["check"], FakeDocker(), {}, tmp_path)
    assert code == 1
    assert "Run: make image-build" in err


def test_status_present_prints_short_id(tmp_path: Path) -> None:
    code, out, _ = _run(["status"], FakeDocker(inspect_rc=0), {}, tmp_path)
    assert code == 0
    assert out.strip() == f"image {IMAGE}: present (id {'ab' * 6})"


def test_docker_down_is_not_reported_as_missing(tmp_path: Path) -> None:
    fake = FakeDocker(stderr="Cannot connect to the Docker daemon")
    code, out, err = _run(["check"], fake, {}, tmp_path)
    assert code == 1
    assert "missing" not in out
    assert "make image-build" not in err


def test_build_skips_when_tag_exists_unless_forced(tmp_path: Path) -> None:
    fake = FakeDocker(inspect_rc=0)
    code, out, _ = _run(["build"], fake, {}, tmp_path)
    assert code == 0
    assert "skipped" in out
    assert all(call[1] != "build" for call in fake.calls)
    fake = FakeDocker(inspect_rc=0)
    _run(["build", "--force"], fake, {}, tmp_path)
    assert any(call[1] == "build" for call in fake.calls)


def test_build_without_ca_has_no_secret_and_uses_buildkit_never_pulls(tmp_path: Path) -> None:
    fake = FakeDocker()
    code, _, _ = _run(["build"], fake, {}, tmp_path)
    assert code == 0
    cmd = next(c for c in fake.calls if c[1] == "build")
    assert "--secret" not in cmd
    assert "--pull" not in cmd  # the Dockerfile base is pinned by digest; no flag weakens it
    assert cmd[-1] == str(tmp_path / "docker/execution")
    kw = next(k for c, k in zip(fake.calls, fake.kwargs, strict=True) if c[1] == "build")
    assert kw["env"]["DOCKER_BUILDKIT"] == "1"


def test_build_passes_ca_only_as_secret_when_file_is_readable(tmp_path: Path) -> None:
    ca = tmp_path / "ca.pem"
    ca.write_text("throwaway placeholder, never opened by the helper")
    fake = FakeDocker()
    code, out, _ = _run(["build"], fake, {cei.CA_ENV: str(ca)}, tmp_path)
    cmd = next(c for c in fake.calls if c[1] == "build")
    assert code == 0
    assert cmd[cmd.index("--secret") + 1] == f"id=corporate_ca,src={ca}"
    assert "placeholder" not in out
    assert not any("--build-arg" in c for c in fake.calls)


def test_unreadable_ca_is_ignored_with_a_warning(tmp_path: Path) -> None:
    fake = FakeDocker()
    code, _, err = _run(["build"], fake, {cei.CA_ENV: str(tmp_path / "nope.pem")}, tmp_path)
    assert code == 0
    assert "warning" in err
    assert all("--secret" not in c for c in fake.calls)


class LabelledDocker(FakeDocker):
    """An image that exists with the given result-protocol label (None: no labels)."""

    def __init__(self, protocol: str | None) -> None:
        super().__init__(inspect_rc=0)
        self.protocol = protocol

    def __call__(self, cmd: Sequence[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        if cmd[1] == "image" and "{{json .Config.Labels}}" in cmd:
            self.calls.append(list(cmd))
            labels = (
                "null"
                if self.protocol is None
                else ('{"ai-code-change-agent.test-result-protocol":"' + self.protocol + '"}')
            )
            return subprocess.CompletedProcess(cmd, 0, labels + "\n", "")
        if cmd[1] == "build":
            self.protocol = "v2"  # the rebuilt image carries the Dockerfile's label
        return super().__call__(cmd, **kwargs)


def _dockerfile(tmp: Path) -> None:
    (tmp / "docker" / "execution").mkdir(parents=True)
    (tmp / "docker" / "execution" / "Dockerfile").write_text(
        'FROM x\nLABEL ai-code-change-agent.test-result-protocol="v2" \\\n      a="b"\n'
    )


@pytest.mark.parametrize("protocol", ["v1", None])
def test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(
    tmp_path: Path, protocol: str | None
) -> None:
    """F8: "make image-build" is the advised remedy, so it must rebuild an existing tag whose label
    is older than the Dockerfile's (the same tag built from an older launcher)."""
    _dockerfile(tmp_path)
    code, out, err = _run(["check"], LabelledDocker(protocol), {}, tmp_path)
    assert code == 1 and "outdated" in out and "Run: make image-build" in err
    fake = LabelledDocker(protocol)
    code, out, _ = _run(["build"], fake, {}, tmp_path)
    assert code == 0 and any(call[1] == "build" for call in fake.calls)
    assert "skipped" not in out


def test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(tmp_path: Path) -> None:
    _dockerfile(tmp_path)
    code, out, _ = _run(["check"], LabelledDocker("v2"), {}, tmp_path)
    assert code == 0 and "present" in out
    fake = LabelledDocker("v2")
    code, out, _ = _run(["build"], fake, {}, tmp_path)
    assert code == 0 and "skipped" in out
    assert all(call[1] != "build" for call in fake.calls)


@pytest.mark.parametrize("name", ["execution", "browser"])
def test_dockerfiles_use_ca_secret_only_for_the_install_step(name: str) -> None:
    text = (ROOT / "docker" / name / "Dockerfile").read_text()
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert "--mount=type=secret,id=corporate_ca,required=false" in code
    assert "update-ca-certificates" not in code
    assert "--trusted-host" not in code
    assert "PYTHONHTTPSVERIFY" not in code
    assert "--require-hashes" in code
    assert "--no-deps" in code
    assert "@sha256:" in code.split("FROM", 1)[1].splitlines()[0]
    for line in code.splitlines():
        if line.startswith(("ENV", "ARG", "COPY")) and "corporate" in line.lower():
            pytest.fail(line)
    assert "COPY requirements.txt" in code
    assert "COPY . " not in code


@pytest.mark.parametrize("name", ["execution", "browser"])
def test_build_context_is_only_dockerfile_and_requirements(name: str) -> None:
    text = (ROOT / "docker" / name / ".dockerignore").read_text()
    lines = [x for x in text.splitlines() if x and not x.startswith("#")]
    assert lines[0] == "*"
    assert {"!Dockerfile", "!requirements.txt"} <= set(lines)


def test_the_execution_image_ships_the_result_launcher_root_owned_and_read_only() -> None:
    """Platform test result capture: the launcher is copied into the image (not mounted), owned
    by root and read-only, at the path the runtime runs; the build context allows only it."""
    from ai_code_change_agent.application.workspaces.models import LAUNCHER_PATH

    text = (ROOT / "docker" / "execution" / "Dockerfile").read_text()
    code = [line for line in text.splitlines() if not line.lstrip().startswith("#")]
    copy = [line for line in code if line.startswith("COPY") and "acca_pytest_launcher.py" in line]
    assert copy == [f"COPY --chown=0:0 --chmod=0444 acca_pytest_launcher.py {LAUNCHER_PATH}"]
    assert any("ai-code-change-agent.test-result-protocol" in line for line in code)
    # the directory exists before the COPY, traversable (a --chmod=0444 parent would not be)
    assert "RUN install -d -o 0 -g 0 -m 0755 /opt/acca" in code
    assert code.index("RUN install -d -o 0 -g 0 -m 0755 /opt/acca") < code.index(copy[0])
    ignore = (ROOT / "docker" / "execution" / ".dockerignore").read_text().splitlines()
    assert "!acca_pytest_launcher.py" in ignore
    assert (ROOT / "docker" / "execution" / "acca_pytest_launcher.py").is_file()


def test_every_current_reference_names_the_capture_image_tag() -> None:
    """A stale tag anywhere a person or a test picks the image would run validation on an image
    without the launcher (which fails closed as BLOCKED, but should not be the default)."""
    stale = "execution-python:0.2.0"
    current = [
        ".env.example",
        "Makefile",
        "README.md",
        "scripts/check_execution_image.py",
        "docker/execution/Dockerfile",
        "docs/CONFIGURATION.md",
        "docs/ARCHITECTURE.md",
        "docs/GETTING-STARTED.md",
        "docs/DOCKER-DEBUGGING.md",
        "docs/PYTHON-EXECUTION-AND-RESEARCH.md",
        "docs/decisions/ADR-013-multi-repository-fan-out.md",
        "tests/e2e/world.py",
        "tests/support/crash_worker.py",
    ]
    for name in current:
        assert stale not in (ROOT / name).read_text(), name
    # this file and the stale-image Docker test name the old tag on purpose
    deliberate = {"test_execution_image.py", "test_result_capture_docker.py"}
    for path in (ROOT / "tests").rglob("*.py"):
        if path.name not in deliberate:
            assert stale not in path.read_text(), path


def test_runtime_distinguishes_image_missing_from_other_start_failures() -> None:
    assert rt._image_missing(b"docker: Error response from daemon: No such image: a:b")
    assert rt._image_missing("Unable to find image 'a:b' locally")
    assert not rt._image_missing(b"docker: invalid reference format")
    assert "make image-build" in rt.IMAGE_BUILD_HINT


def _settings(**kw: Any) -> Settings:
    return Settings(_env_file=None, **kw)


def test_worker_start_refuses_missing_image_with_actionable_message() -> None:
    s = _settings(workspace_root="/var/acca-test", workspace_image=IMAGE)
    with pytest.raises(ConfigurationError, match="Run: make image-build"):
        require_execution_image(s, lambda _image: "missing")
    with pytest.raises(ConfigurationError, match="Docker is not reachable"):
        require_execution_image(s, lambda _image: "docker_unavailable")
    seen: list[str] = []

    def present(image: str) -> str:
        seen.append(image)
        return "present"

    require_execution_image(s, present)
    assert seen == [IMAGE]


def test_worker_start_check_is_skipped_without_execution_settings() -> None:
    require_execution_image(_settings(), lambda _image: pytest.fail("must not be called"))


def test_check_image_present_never_pulls(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 1, b"", b"Error: No such image: a:b")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert rt.check_image_present("a:b") == "missing"
    assert calls == [["docker", "image", "inspect", "--format", "{{json .Config.Labels}}", "a:b"]]


@pytest.mark.parametrize(
    ("labels", "state"),
    [
        (b'{"ai-code-change-agent.test-result-protocol":"v4","x":"y"}', "present"),
        (b'{"ai-code-change-agent.test-result-protocol":"v3"}', "outdated"),
        (b'{"ai-code-change-agent.test-result-protocol":"v2"}', "outdated"),
        (b'{"ai-code-change-agent.test-result-protocol":"v1"}', "outdated"),
        (b'{"org.opencontainers.image.title":"t"}', "outdated"),
        (b"null", "outdated"),
        (b"not json", "outdated"),
    ],
)
def test_check_image_present_reads_the_result_protocol_label(
    monkeypatch: pytest.MonkeyPatch, labels: bytes, state: str
) -> None:
    """F8: an image built before the current result protocol (an older tag, or the same tag built
    from an older launcher) is refused at worker start, before any job is paid for."""

    def fake_run(cmd: list[str], **_kw: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(cmd, 0, labels + b"\n", b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert rt.check_image_present("a:b") == state


def test_worker_start_refuses_an_image_older_than_the_result_protocol() -> None:
    s = _settings(workspace_root="/var/acca-test", workspace_image=IMAGE)
    with pytest.raises(ConfigurationError, match="test result protocol") as raised:
        require_execution_image(s, lambda _image: "outdated")
    assert "make image-build" in str(raised.value)


def test_the_dockerfile_label_is_the_protocol_the_worker_requires() -> None:
    from ai_code_change_agent.application.workspaces.models import TEST_RESULT_PROTOCOL

    text = (ROOT / "docker" / "execution" / "Dockerfile").read_text()
    assert f'ai-code-change-agent.test-result-protocol="{TEST_RESULT_PROTOCOL}"' in text
    assert launcher_protocol() == TEST_RESULT_PROTOCOL


def launcher_protocol() -> str:
    from tests.support.result_frames import launcher_module

    value: str = launcher_module().PROTOCOL
    return value
