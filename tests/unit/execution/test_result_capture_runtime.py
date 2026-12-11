"""Platform test result capture in the runtime: the docker client gets the capture request on
stdin, the test command runs through the image's launcher with unchanged hardening, the end of
stdout is kept in a bounded ring, and a stale image fails closed."""

import json
import sys
from pathlib import Path

import pytest

from ai_code_change_agent.application.workspaces.models import (
    ApprovedCommand,
    CommandStatus,
    ResultCapture,
)
from ai_code_change_agent.domain.repositories.command_policy import CommandKind
from ai_code_change_agent.execution.docker.process import ProcessResult, SubprocessRunner
from ai_code_change_agent.validation.test_evidence import FRAME_TAIL_BYTES, LAUNCHER_PATH
from tests.support.result_frames import NONCE
from tests.unit.execution.fakes import IMAGE, FakeRunner, created

PYTEST = ApprovedCommand(
    "tests", "python", CommandKind.TEST, ("python", "-m", "pytest", "-q", "tests"), ".", 60
)
CAPTURE = ResultCapture(NONCE, ("tests/test_new.py",))


def _stdin(fake: FakeRunner) -> bytes:
    stdin = fake.stdins[-1]
    assert stdin is not None
    return stdin


def _pairs(cli: list[str]) -> dict[str, str]:
    return {cli[i]: cli[i + 1] for i in range(len(cli) - 1) if cli[i].startswith("--")}


async def test_a_captured_test_command_runs_through_the_launcher(tmp_path: Path) -> None:
    runtime, fake, h = await created(tmp_path)
    result = await runtime.run_command(h, PYTEST, capture=CAPTURE)
    (cli,) = fake.runs()
    assert cli[cli.index(IMAGE) :] == [
        IMAGE,
        "/usr/local/bin/python3",
        "-P",
        "-s",
        LAUNCHER_PATH,
        "-q",
        "tests",
    ]
    assert "--interactive" in cli[: cli.index(IMAGE)]
    request = json.loads(_stdin(fake).split(b"\n")[0])
    assert request == {
        "nonce": NONCE,
        "focus": ["tests/test_new.py"],
        "collect_only": False,
        "workspace": "/workspace",
        "module": True,
    }
    assert _stdin(fake).endswith(b"\n")
    # the execution id is the container's name, never reused
    assert result.execution_id == cli[cli.index("--name") + 1]
    assert result.execution_id.startswith("aica-")


async def test_capture_changes_nothing_in_the_sandbox_hardening(tmp_path: Path) -> None:
    runtime, fake, h = await created(tmp_path)
    await runtime.run_command(h, PYTEST)
    await runtime.run_command(h, PYTEST, capture=CAPTURE)
    plain, captured = fake.runs()
    image_at = captured.index(IMAGE)
    without = [a for a in captured[:image_at] if a != "--interactive"]
    names = (plain.index("--name") + 1, without.index("--name") + 1)
    plain_flags = [a for i, a in enumerate(plain[: plain.index(IMAGE)]) if i != names[0]]
    captured_flags = [a for i, a in enumerate(without) if i != names[1]]
    assert plain_flags == captured_flags  # same mounts, limits, user, env, network, seccomp
    assert _pairs(captured)["--network"] == "none" and "--read-only" in captured
    assert "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1" in captured
    assert not any("acca" in a for a in captured[:image_at] if a.startswith("type=bind"))


@pytest.mark.parametrize(
    ("argv", "args"),
    [
        (("pytest",), []),
        (("pytest", "-x", "tests"), ["-x", "tests"]),
        (("python", "-m", "pytest"), []),
        (("python", "-m", "pytest", "-x", "-q", "tests"), ["-x", "-q", "tests"]),
    ],
)
async def test_every_pytest_form_keeps_its_arguments(
    tmp_path: Path, argv: tuple[str, ...], args: list[str]
) -> None:
    runtime, fake, h = await created(tmp_path)
    command = ApprovedCommand("t", "python", CommandKind.TEST, argv, ".", 60)
    await runtime.run_command(h, command, capture=ResultCapture(NONCE))
    (cli,) = fake.runs()
    assert cli[cli.index(LAUNCHER_PATH) + 1 :] == args


async def test_a_baseline_collect_only_request_is_marked_in_the_request(tmp_path: Path) -> None:
    runtime, fake, h = await created(tmp_path)
    await runtime.run_command(
        h, PYTEST, capture=ResultCapture(NONCE, ("tests/test_old.py",), collect_only=True)
    )
    request = json.loads(_stdin(fake).split(b"\n")[0])
    assert request["collect_only"] is True and request["focus"] == ["tests/test_old.py"]
    (cli,) = fake.runs()
    assert "--collect-only" not in cli  # the launcher adds it; the approved argv is unchanged


async def test_a_command_that_is_not_pytest_cannot_be_captured(tmp_path: Path) -> None:
    runtime, fake, h = await created(tmp_path)
    ruff = ApprovedCommand("lint", "python", CommandKind.LINT, ("ruff", "check", "src"), ".", 30)
    result = await runtime.run_command(h, ruff, capture=CAPTURE)
    assert (result.status, result.reason) == (
        CommandStatus.BLOCKED,
        "test_result_unsupported_runner",
    )
    assert fake.runs() == []


async def test_an_image_without_the_launcher_fails_closed(tmp_path: Path) -> None:
    runtime, fake, h = await created(tmp_path)
    stale = (
        f"/usr/local/bin/python3: can't open file '{LAUNCHER_PATH}': "
        "[Errno 2] No such file or directory\n"
    ).encode()
    fake.on_run = lambda argv: ProcessResult(2, b"", stale, False, False)
    result = await runtime.run_command(h, PYTEST, capture=CAPTURE)
    assert (result.status, result.reason) == (CommandStatus.ERROR, "execution_image_outdated")
    # the same message without capture is the command's own output (never a runtime verdict)
    plain = await runtime.run_command(h, PYTEST)
    assert plain.status is CommandStatus.FAILED


async def test_the_tail_ring_reaches_the_command_result(tmp_path: Path) -> None:
    runtime, fake, h = await created(tmp_path)
    fake.on_run = lambda argv: ProcessResult(0, b"head", b"", True, False, b"the end")
    result = await runtime.run_command(h, PYTEST, capture=CAPTURE)
    assert (result.output_truncated, result.stdout_tail) == (True, b"the end")


async def test_without_capture_nothing_is_sent_on_stdin(tmp_path: Path) -> None:
    runtime, fake, h = await created(tmp_path)
    await runtime.run_command(h, PYTEST)
    (cli,) = fake.runs()
    assert "--interactive" not in cli and fake.stdins == [None]


# ----- the process runner -------------------------------------------------------------------


async def test_the_runner_writes_stdin_once_and_closes_it() -> None:
    script = "import sys; data = sys.stdin.buffer.read(); sys.stdout.buffer.write(data[::-1])"
    result = await SubprocessRunner().run(
        [sys.executable, "-c", script], deadline=30, max_output=1024, stdin=b"abc\n"
    )
    assert (result.exit_code, result.stdout) == (0, b"\ncba")


async def test_the_runner_keeps_head_and_a_bounded_tail() -> None:
    script = "import sys; sys.stdout.write('h' * 1000 + 'm' * 300000 + 'END'); sys.stdout.flush()"
    result = await SubprocessRunner().run(
        [sys.executable, "-c", script], deadline=30, max_output=4096, tail=100
    )
    assert result.truncated and result.stdout == b"h" * 1000 + b"m" * 3096
    assert result.stdout_tail == b"m" * 97 + b"END"


async def test_the_tail_is_complete_when_nothing_was_cut() -> None:
    script = "import sys; sys.stdout.write('abc')"
    result = await SubprocessRunner().run(
        [sys.executable, "-c", script], deadline=30, max_output=4096, tail=FRAME_TAIL_BYTES
    )
    assert (result.truncated, result.stdout, result.stdout_tail) == (False, b"abc", b"abc")


async def test_a_child_that_never_reads_stdin_does_not_hang_the_runner() -> None:
    result = await SubprocessRunner().run(
        [sys.executable, "-c", "import os; os.close(0)"],
        deadline=30,
        max_output=1024,
        stdin=b"x" * 1_000_000,
    )
    assert result.exit_code == 0


# ----- fix wave 1 -------------------------------------------------------------------------------


def _command(*argv: str) -> ApprovedCommand:
    return ApprovedCommand("tests", "python", CommandKind.TEST, argv, ".", 60)


@pytest.mark.parametrize(
    ("argv", "module"),
    [
        (("python", "-m", "pytest", "-q"), True),
        (("pytest", "-q"), False),
    ],
)
async def test_the_request_names_the_commands_path_mode(
    tmp_path: Path, argv: tuple[str, ...], module: bool
) -> None:
    """F11: only "python -m pytest" puts the working directory first on sys.path; the console
    script "pytest" runs with its own path semantics."""
    runtime, fake, h = await created(tmp_path)
    await runtime.run_command(h, _command(*argv), capture=CAPTURE)
    assert json.loads(_stdin(fake).split(b"\n")[0])["module"] is module


@pytest.mark.parametrize(
    "argv",
    [
        ("python", "-W", "error", "-m", "pytest"),
        ("python", "-X", "dev", "-m", "pytest"),
        ("python", "-O", "-m", "pytest"),  # would strip assert statements
        ("python3", "-m", "pytest"),
    ],
)
async def test_interpreter_options_before_dash_m_pytest_are_refused_by_the_command_policy(
    tmp_path: Path, argv: tuple[str, ...]
) -> None:
    """F11 (documented, not widened): the platform command policy admits only the prefixes
    "pytest" and "python -m pytest", so a test command with interpreter options never reaches
    capture; nothing runs."""
    runtime, fake, h = await created(tmp_path)
    result = await runtime.run_command(h, _command(*argv), capture=CAPTURE)
    assert (result.status, result.reason) == (CommandStatus.BLOCKED, "command_rejected_by_policy")
    assert fake.runs() == []


async def test_stdout_truncation_is_reported_apart_from_stderr(tmp_path: Path) -> None:
    runtime, fake, h = await created(tmp_path)
    fake.on_run = lambda argv: ProcessResult(
        0, b"out", b"e" * 10, True, False, b"out", stdout_truncated=False, stdout_bytes=3
    )
    result = await runtime.run_command(h, PYTEST, capture=CAPTURE)
    assert (result.output_truncated, result.stdout_truncated, result.stdout_bytes) == (
        True,
        False,
        3,
    )


async def test_the_subprocess_runner_counts_stdout_and_cuts_only_the_stream_that_overflowed() -> (
    None
):
    script = "import sys; sys.stdout.write('o' * 10); sys.stderr.write('e' * 5000)"
    result = await SubprocessRunner().run(
        [sys.executable, "-c", script], deadline=30, max_output=1000, stdin=b"", tail=100
    )
    assert result.truncated and result.stdout_truncated is False and result.stdout_bytes == 10
    script = "import sys; sys.stdout.write('o' * 5000)"
    result = await SubprocessRunner().run(
        [sys.executable, "-c", script], deadline=30, max_output=1000, stdin=b"", tail=100
    )
    assert result.stdout_truncated is True and result.stdout_bytes == 5000
