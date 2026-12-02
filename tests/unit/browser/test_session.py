"""Browser session: docker argv of every step, the JSON Lines exchange, cleanup and orphans.

Docker and the runner are faked; nothing here starts a container.
"""

import asyncio
import json
import sys
from collections.abc import Callable, Sequence
from typing import Any

import pytest

from ai_code_change_agent.execution.browser import protocol, session
from ai_code_change_agent.execution.browser.session import (
    BrowserCommandError,
    BrowserLimits,
    BrowserSession,
    BrowserSessionError,
    SubprocessSpawner,
    reap_orphans,
)
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.execution.docker.resolver_network import OWNER_HOST

READY = b'{"event":"ready","version":1,"playwright":"1.64.1"}\n'
GATEWAY = "172.30.0.1"


@pytest.fixture(autouse=True)
def _fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session, "_POLL_SECONDS", 0.0)
    monkeypatch.setattr(session, "_DETACH_WAIT", 0.0)


class Docker:
    """Fake ProcessRunner. rules: (substring of the joined argv, exit code) checked in order."""

    def __init__(self, rules: Sequence[tuple[str, int]] = (), ps: str = "", nets: str = "") -> None:
        self.rules, self.ps, self.nets = list(rules), ps, nets
        self.calls: list[list[str]] = []
        self.hang_on: str | None = None
        self.hanging = asyncio.Event()
        self.proxy_ready = True

    def sub(self, *words: str) -> list[list[str]]:
        return [c for c in self.calls if c[1 : 1 + len(words)] == list(words)]

    async def run(self, argv: Sequence[str], *, deadline: float, max_output: int) -> ProcessResult:
        argv = list(argv)
        self.calls.append(argv)
        joined = " ".join(argv)
        if self.hang_on and self.hang_on in joined:
            self.hanging.set()
            await asyncio.Event().wait()
        code = next((c for needle, c in self.rules if needle in joined), 0)
        out = b""
        if argv[1:3] == ["network", "inspect"]:
            out = GATEWAY.encode() + b"\n"
        elif argv[1] == "logs" and self.proxy_ready:
            out = b"browser-proxy ready\n"
        elif argv[1] == "ps":
            out = self.ps.encode()
        elif argv[1:3] == ["network", "ls"]:
            out = self.nets.encode()
        return ProcessResult(code, out, b"", False, False)


def _echo(req: dict[str, Any]) -> list[bytes]:
    if req["cmd"] == "close":
        return [_line({"id": req["id"], "ok": True, "result": {}}), b""]
    return [_line({"id": req["id"], "ok": True, "result": {"cmd": req["cmd"], **req["args"]}})]


def _line(obj: dict[str, Any]) -> bytes:
    return json.dumps(obj).encode() + b"\n"


class Duplex:
    def __init__(
        self,
        ready: bytes | None = READY,
        reply: Callable[[dict[str, Any]], list[bytes]] = _echo,
    ) -> None:
        self.lines: asyncio.Queue[bytes] = asyncio.Queue()
        if ready is not None:
            self.lines.put_nowait(ready)
        self.reply, self.written = reply, []  # type: ignore[var-annotated]
        self.killed = self.stdin_closed = False

    async def readline(self) -> bytes:
        return await self.lines.get()

    async def write(self, data: bytes) -> None:
        self.written.append(json.loads(data))
        for out in self.reply(self.written[-1]):
            self.lines.put_nowait(out)

    def close_stdin(self) -> None:
        self.stdin_closed = True

    def kill(self) -> None:
        self.killed = True
        self.lines.put_nowait(b"")

    async def wait(self) -> int:
        return 0

    def stderr_tail(self) -> str:
        return ""


class Spawner:
    def __init__(self, duplex: Duplex | None = None, error: OSError | None = None) -> None:
        self.duplex, self.error = duplex or Duplex(), error
        self.argv: list[list[str]] = []

    async def spawn(self, argv: Sequence[str]) -> Duplex:
        self.argv.append(list(argv))
        if self.error:
            raise self.error
        return self.duplex


def _opts(docker: Docker, spawner: Spawner | None = None, **kw: Any) -> dict[str, Any]:
    return {"runner": docker, "spawn": spawner or Spawner(), **kw}


async def _open_and_close(docker: Docker, spawner: Spawner, **kw: Any) -> BrowserSession:
    async with BrowserSession.open(**_opts(docker, spawner, **kw)) as s:
        return s


def _value(argv: list[str], flag: str) -> list[str]:
    return [argv[i + 1] for i, a in enumerate(argv) if a == flag]


# -- startup argv ------------------------------------------------------------------------------


async def test_steps_run_in_order_with_the_exact_hardening() -> None:
    docker, spawner = Docker(), Spawner()
    s = await _open_and_close(docker, spawner)
    steps = [" ".join(c[1:3]) if c[1] in ("network",) else c[1] for c in docker.calls]
    assert steps == [
        "ps", "network ls", "network create", "network inspect", "network ls",
        "run", "network connect", "logs", "run", "run", "rm", "network rm",
    ]  # fmt: skip
    create = docker.sub("network", "create")[0]
    assert create[2:6] == ["--driver", "bridge", "--internal", "--label"] or "--internal" in create
    proxy, browser, _helper = docker.sub("run")  # the helper is asserted in its own test
    assert docker.sub("network", "connect")[0][-2:] == ["bridge", s.proxy_container]

    for flag in ("--read-only", "--init"):
        assert flag in proxy and flag in browser
    assert _value(proxy, "--cap-drop") == ["ALL"] and _value(browser, "--cap-drop") == ["ALL"]
    assert _value(proxy, "--security-opt") == ["no-new-privileges"]
    assert _value(proxy, "--user") == ["65534:65534"]
    assert _value(proxy, "--pids-limit") == ["128"] and _value(proxy, "--memory") == ["128m"]
    assert _value(proxy, "--network") == [s.network] == _value(browser, "--network")
    assert proxy[proxy.index("--pull") + 1] == "never"
    tail = proxy[proxy.index(protocol.DEFAULT_IMAGE) :]
    assert tail[1:4] == ["python3", "-B", "/proxy/browser_proxy.py"]
    assert _value(proxy, "--log-opt") == ["max-size=10m", "max-file=2"]  # a page can flood its log
    assert tail[tail.index("--port") + 1] == "3128"
    assert tail[tail.index("--lifetime") + 1] == "1860"
    assert tail[tail.index("--deny-ip") + 1] == GATEWAY

    assert _value(browser, "--cap-add") == ["SYS_CHROOT"]
    assert _value(browser, "--security-opt") == [
        "no-new-privileges",
        f"seccomp={session._SECCOMP_PROFILE}",
    ]
    assert _value(browser, "--user") == ["pwuser"]
    assert _value(browser, "--pids-limit") == ["256"]
    assert _value(browser, "--memory") == ["1024m"] == _value(browser, "--memory-swap")
    assert _value(browser, "--cpus") == ["1.0"] and _value(browser, "--shm-size") == ["256m"]
    assert _value(browser, "--ulimit") == ["nofile=4096:4096"]
    assert _value(browser, "--tmpfs") == [
        "/tmp:rw,nosuid,nodev,size=256m",  # noqa: S108
        "/home/pwuser:rw,nosuid,nodev,size=64m",
    ]
    assert _value(browser, "--env") == ["HOME=/home/pwuser"]
    assert browser[-3:] == [protocol.DEFAULT_IMAGE, "sleep", "1800"]


async def test_nothing_is_published_privileged_or_mounted_beyond_four_read_only_files() -> None:
    docker = Docker()
    await _open_and_close(docker, Spawner())
    allowed = {
        session._PROXY_SCRIPT, session._DESTINATIONS, session._RUNNER_SCRIPT, session._PROTOCOL_SCRIPT,
    }  # fmt: skip
    mounts: list[str] = []
    for argv in docker.calls:
        joined = " ".join(argv)
        for bad in (
            "--publish",
            "--privileged",
            "docker.sock",
            "--volume",
            "--device",
            "--network host",
            "host.docker",
        ):
            assert bad not in joined
        assert "-p" not in argv and "-v" not in argv
        mounts += _value(argv, "--mount")
    assert len(mounts) == 4
    for m in mounts:
        fields = dict(f.split("=", 1) for f in m.split(",") if "=" in f)
        assert m.endswith(",readonly") and fields["type"] == "bind"
        assert fields["src"] in {str(p) for p in allowed}
    assert session._PROXY_SCRIPT.name == "browser_proxy.py" and session._PROXY_SCRIPT.is_file()
    assert session._DESTINATIONS.is_file() and session._SECCOMP_PROFILE.is_file()


async def test_every_resource_carries_the_ownership_labels() -> None:
    docker = Docker()
    s = await _open_and_close(docker, Spawner())
    for argv, role in (
        (docker.sub("network", "create")[0], "browser-net"),
        (docker.sub("run")[0], "browser-proxy"),
        (docker.sub("run")[1], "browser"),
    ):
        labels = set(_value(argv, "--label"))
        assert {
            "aica.managed=true",
            f"aica.role={role}",
            f"aica.session={s.id}",
            f"aica.owner.host={OWNER_HOST}",
        } <= labels
        assert any(label.startswith("aica.owner.pid=") for label in labels)
    assert len(s.id) == 24 and s.container.endswith(s.id) and s.network.endswith(s.id)


async def test_limits_https_option_and_spawn_argv() -> None:
    docker, spawner = Docker(), Spawner()
    limits = BrowserLimits(
        memory_mb=512, cpus=0.5, pids=64, shm_mb=128, tmpfs_mb=32, lifetime_seconds=60
    )
    s = await _open_and_close(docker, spawner, limits=limits, ignore_https_errors=True, image="img")
    browser = docker.sub("run")[1]
    assert _value(browser, "--memory") == ["512m"] and _value(browser, "--cpus") == ["0.5"]
    assert _value(browser, "--pids-limit") == ["64"] and _value(browser, "--shm-size") == ["128m"]
    assert browser[-3:] == ["img", "sleep", "60"]
    assert spawner.argv == [
        ["docker", "exec", "-i", s.container, "python3", "/runner/runner.py",
         "--proxy", f"http://{s.proxy_container}:3128", "--ignore-https-errors"],
    ]  # fmt: skip


async def test_seccomp_profile_must_match_the_pinned_hash(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(protocol, "SECCOMP_SHA256", "0" * 64)
    docker = Docker()
    with pytest.raises(BrowserSessionError) as exc:
        await _open_and_close(docker, Spawner())
    assert exc.value.code == "seccomp_profile_mismatch" and docker.calls == []


# -- startup failures clean exactly what was created ------------------------------------------


@pytest.mark.parametrize(
    ("rule", "code", "removed", "net_removed"),
    [
        ("network create", "network_create_failed", [], True),
        ("network inspect", "network_inspect_failed", [], True),
        ("browser_proxy.py", "proxy_start_failed", ["proxy"], True),
        ("network connect", "proxy_start_failed", ["proxy"], True),
        ("logs", "proxy_not_ready", ["proxy"], True),
        ("sleep", "browser_start_failed", ["proxy", "browser"], True),
    ],
)
async def test_startup_failure_cleans_up_what_was_created(
    rule: str, code: str, removed: list[str], net_removed: bool
) -> None:
    docker = Docker()
    spawner = Spawner()
    docker.rules = [(rule, 1)]
    with pytest.raises(BrowserSessionError) as exc:
        await _open_and_close(docker, spawner)
    assert exc.value.code == code
    rm = docker.sub("rm", "-f")
    names = [n for c in rm for n in c[3:]]
    assert len(names) == len(removed)
    assert all(any(w in n for n in names) for w in removed)
    assert bool(docker.sub("network", "rm")) is net_removed
    assert not spawner.argv


async def test_runner_spawn_failure_cleans_up() -> None:
    docker = Docker()
    with pytest.raises(BrowserSessionError) as exc:
        await _open_and_close(docker, Spawner(error=FileNotFoundError("docker")))
    assert exc.value.code == "runner_start_failed"
    assert len(docker.sub("rm", "-f")[0]) == 5 and docker.sub("network", "rm")


async def test_proxy_that_never_logs_ready_times_out() -> None:
    docker = Docker()
    docker.proxy_ready = False
    with pytest.raises(BrowserSessionError) as exc:
        await _open_and_close(docker, Spawner(), limits=BrowserLimits(start_timeout_seconds=0.05))
    assert exc.value.code == "proxy_not_ready" and docker.sub("rm", "-f")


@pytest.mark.parametrize(
    ("ready", "code"),
    [
        (b'{"event":"fatal","error":{"code":"internal_error","message":"x"}}\n', "runner_fatal"),
        (b"", "runner_not_ready"),
        (b"not json\n", "runner_not_ready"),
        (b'{"event":"ready","version":99}\n', "runner_not_ready"),
        (b'{"id":1,"ok":true,"result":{}}\n', "runner_not_ready"),
        (None, "runner_not_ready"),  # never answers: start timeout
    ],
)
async def test_runner_that_is_not_ready_fails_and_is_cleaned_up(
    ready: bytes | None, code: str
) -> None:
    docker, duplex = Docker(), Duplex(ready=ready)
    with pytest.raises(BrowserSessionError) as exc:
        await _open_and_close(
            docker, Spawner(duplex), limits=BrowserLimits(start_timeout_seconds=0.1)
        )
    assert exc.value.code == code
    assert duplex.killed and duplex.stdin_closed
    assert len(docker.sub("rm", "-f")[0]) == 5 and docker.sub("network", "rm")


async def test_cancellation_during_startup_still_cleans_up() -> None:
    docker = Docker()
    docker.hang_on = "browser_proxy.py"  # hangs inside the proxy "docker run"

    async def go() -> None:
        async with BrowserSession.open(**_opts(docker)):
            pass

    task = asyncio.create_task(go())
    await asyncio.wait_for(docker.hanging.wait(), 5)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    docker.hang_on = None
    assert docker.sub("rm", "-f") and docker.sub("network", "rm")


# -- requests ----------------------------------------------------------------------------------


async def test_requests_are_serialised_and_matched_by_id() -> None:
    docker, duplex = Docker(), Duplex()
    async with BrowserSession.open(**_opts(docker, Spawner(duplex))) as s:
        results = await asyncio.gather(
            s.request("open", url="https://example.com"), s.request("info"), s.request("ping")
        )
        assert results[0] == {"cmd": "open", "url": "https://example.com"}
        assert [r["id"] for r in duplex.written] == [1, 2, 3]
        assert [r["cmd"] for r in duplex.written] == ["open", "info", "ping"]
    assert duplex.written[-1]["cmd"] == "close"  # a polite close before the kill
    assert duplex.killed
    assert docker.calls[-2][1:3] == ["rm", "-f"] and docker.calls[-1][1:3] == ["network", "rm"]


async def test_stale_events_and_other_ids_are_skipped() -> None:
    def reply(req: dict[str, Any]) -> list[bytes]:
        return [
            _line({"event": "something_else"}),
            _line({"id": 999, "ok": True, "result": {"stale": True}}),
            _line({"id": req["id"], "ok": True, "result": {"fresh": True}}),
        ]

    async with BrowserSession.open(**_opts(Docker(), Spawner(Duplex(reply=reply)))) as s:
        assert await s.request("ping") == {"fresh": True}


async def test_ok_false_is_a_command_error_and_the_session_stays_usable() -> None:
    def reply(req: dict[str, Any]) -> list[bytes]:
        if req["cmd"] == "click":
            err = {"code": "element_not_found", "message": "no such button"}
            return [_line({"id": req["id"], "ok": False, "error": err})]
        return _echo(req)

    async with BrowserSession.open(**_opts(Docker(), Spawner(Duplex(reply=reply)))) as s:
        with pytest.raises(BrowserCommandError) as exc:
            await s.request("click", role="button", name="x")
        assert (exc.value.code, exc.value.message) == ("element_not_found", "no such button")
        assert await s.request("ping") == {"cmd": "ping"}


async def test_error_without_an_id_belongs_to_the_current_request() -> None:
    def reply(req: dict[str, Any]) -> list[bytes]:
        err = {"code": "invalid_json", "message": "bad"}
        return [_line({"id": None, "ok": False, "error": err})]

    async with BrowserSession.open(**_opts(Docker(), Spawner(Duplex(reply=reply)))) as s:
        with pytest.raises(BrowserCommandError) as exc:
            await s.request("ping")
        assert exc.value.code == "invalid_json"


async def test_runner_exit_mid_request_breaks_the_session() -> None:
    docker = Docker()
    async with BrowserSession.open(**_opts(docker, Spawner(Duplex(reply=lambda r: [b""])))) as s:
        with pytest.raises(BrowserSessionError) as exc:
            await s.request("ping")
        assert exc.value.code == "runner_exited"
        with pytest.raises(BrowserSessionError) as again:
            await s.request("ping")
        assert again.value.code == "session_broken"
    assert docker.sub("rm", "-f")


async def test_request_timeout_uses_the_limit_or_the_commands_own_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    limits = BrowserLimits(request_timeout_seconds=0.05)
    async with BrowserSession.open(
        **_opts(Docker(), Spawner(Duplex(reply=lambda r: [])), limits=limits)
    ) as s:
        with pytest.raises(BrowserSessionError) as exc:
            await s.request("ping")
        assert exc.value.code == "request_timeout"
    monkeypatch.setattr(session, "_TIMEOUT_MARGIN", 0.0)
    limits = BrowserLimits(request_timeout_seconds=30)
    async with BrowserSession.open(
        **_opts(Docker(), Spawner(Duplex(reply=lambda r: [])), limits=limits)
    ) as s:
        with pytest.raises(BrowserSessionError) as exc:
            await s.request("open", url="https://x.test", timeout_ms=50)
        assert exc.value.code == "request_timeout"


@pytest.mark.parametrize(
    ("line", "code"),
    [
        (b"x" * (protocol.MAX_RESPONSE_BYTES + 10) + b"\n", "response_too_large"),
        (b"{broken\n", "invalid_response"),
        (b"[1,2]\n", "invalid_response"),
        (b'{"id":1,"ok":true,"result":"text"}\n', "invalid_response"),
        (b'{"event":"browser_crashed"}\n', "browser_crashed"),
        (b'{"event":"fatal","error":{}}\n', "runner_fatal"),
    ],
)
async def test_bad_lines_are_transport_errors(line: bytes, code: str) -> None:
    async with BrowserSession.open(**_opts(Docker(), Spawner(Duplex(reply=lambda r: [line])))) as s:
        with pytest.raises(BrowserSessionError) as exc:
            await s.request("ping")
        assert exc.value.code == code


async def test_oversized_line_reported_by_the_stream_is_a_transport_error() -> None:
    class Overrun(Duplex):
        async def readline(self) -> bytes:
            if self.written:
                raise ValueError("Separator is not found, and chunk exceed the limit")
            return await super().readline()

    async with BrowserSession.open(**_opts(Docker(), Spawner(Overrun()))) as s:
        with pytest.raises(BrowserSessionError) as exc:
            await s.request("ping")
        assert exc.value.code == "response_too_large"


async def test_request_larger_than_the_protocol_allows_is_not_sent() -> None:
    duplex = Duplex()
    async with BrowserSession.open(**_opts(Docker(), Spawner(duplex))) as s:
        with pytest.raises(BrowserSessionError) as exc:
            await s.request("fill", label="a", text="x" * protocol.MAX_REQUEST_BYTES)
        assert exc.value.code == "request_too_large" and duplex.written == []


async def test_cancellation_during_a_request_still_cleans_up() -> None:
    docker, duplex = Docker(), Duplex(reply=lambda r: [])
    sent = asyncio.Event()

    async def go() -> None:
        async with BrowserSession.open(**_opts(docker, Spawner(duplex))) as s:
            sent.set()
            await s.request("ping")

    task = asyncio.create_task(go())
    await asyncio.wait_for(sent.wait(), 5)
    await asyncio.sleep(0.05)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert duplex.killed and docker.sub("rm", "-f") and docker.sub("network", "rm")


# -- cleanup -----------------------------------------------------------------------------------


async def test_repeated_cleanup_does_nothing_more() -> None:
    docker = Docker()
    s = await _open_and_close(docker, Spawner())
    count = len(docker.calls)
    await s._cleanup()
    await s._cleanup()
    assert len(docker.calls) == count


async def test_cleanup_tolerates_failing_docker_and_retries_the_network_three_times() -> None:
    docker = Docker()
    spawner = Spawner()
    async with BrowserSession.open(**_opts(docker, spawner)) as s:
        docker.rules = [("rm -f", 1), ("network rm", 1)]
    assert len(docker.sub("network", "rm")) == 3
    removed = docker.sub("rm", "-f")[-1]  # the containers were removed (attempted) too
    assert s.container in removed and s.proxy_container in removed
    assert docker.sub("network", "rm")[0][-1] == s.network


async def test_cleanup_tolerates_docker_that_cannot_be_started() -> None:
    class Gone(Docker):
        async def run(
            self, argv: Sequence[str], *, deadline: float, max_output: int
        ) -> ProcessResult:
            if self.calls and argv[1] in ("rm", "network") and argv[2] in ("-f", "rm"):
                raise FileNotFoundError("docker")
            return await super().run(argv, deadline=deadline, max_output=max_output)

    async with BrowserSession.open(**_opts(Gone(), Spawner())):
        pass


# -- orphans -----------------------------------------------------------------------------------


async def test_reap_orphans_removes_only_dead_owners_on_this_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import os
    import time

    now = int(time.time())
    monkeypatch.setattr(session, "pid_alive", lambda pid: pid == 222)
    ps = "\n".join(
        [
            f"aica-browser-aaaaaaaaaa browser 111 {now}",
            f"aica-browser-proxy-aaaaaaaaaa browser-proxy 111 {now}",
            f"aica-browser-bbbbbbbbbb browser 222 {now}",  # owner alive
            f"aica-browser-cccccccccc browser {os.getpid()} {now}",  # this very process
            f"aica-egress-dddddddddd egress 111 {now}",  # not ours
            f"aica-browser-eeeeeeeeee browser notapid {now}",
            f"other-name browser 111 {now}",
            "garbage",
            f"aica-browser-ffffffffff browser 222 {now - 5 * 3600}",  # alive pid but far too old
        ]
    )
    nets = (
        f"aica-browser-net-aaaaaaaaaa 111 {now}\naica-browser-net-bbbbbbbbbb 222 {now}\n"
        f"bridge 111 {now}"
    )
    docker = Docker(ps=ps, nets=nets)
    removed = await reap_orphans(docker)
    assert removed == [
        "aica-browser-aaaaaaaaaa",
        "aica-browser-proxy-aaaaaaaaaa",
        "aica-browser-ffffffffff",
        "aica-browser-net-aaaaaaaaaa",
    ]
    assert [c[1:] for c in docker.calls if c[1] in ("rm",) or c[1:3] == ["network", "rm"]] == [
        ["rm", "-f", "aica-browser-aaaaaaaaaa"],
        ["rm", "-f", "aica-browser-proxy-aaaaaaaaaa"],
        ["rm", "-f", "aica-browser-ffffffffff"],
        ["network", "rm", "aica-browser-net-aaaaaaaaaa"],
    ]
    host_filter = f"label=aica.owner.host={OWNER_HOST}"
    assert all(
        host_filter in c for c in docker.calls if c[1] == "ps" or c[1:3] == ["network", "ls"]
    )


async def test_reap_orphans_reports_only_what_docker_removed_and_survives_failures() -> None:
    docker = Docker(rules=[("rm -f", 1)], ps="aica-browser-aaaaaaaaaa browser 111 1")
    assert await reap_orphans(docker) == []
    assert await reap_orphans(Docker(rules=[("ps", 1), ("network ls", 1)])) == []


async def test_open_reaps_orphans_first() -> None:
    docker = Docker()
    await _open_and_close(docker, Spawner())
    assert docker.calls[0][1] == "ps" and docker.calls[1][1:3] == ["network", "ls"]


# -- default spawner ---------------------------------------------------------------------------


async def test_subprocess_spawner_exchanges_lines_with_a_real_process() -> None:
    code = "import sys; print(sys.stdin.readline().upper(), end=''); sys.stderr.write('diag')"
    duplex = await SubprocessSpawner().spawn([sys.executable, "-c", code])
    await duplex.write(b"hello\n")
    assert await duplex.readline() == b"HELLO\n"
    assert await duplex.readline() == b""
    duplex.close_stdin()
    assert await duplex.wait() == 0
    assert duplex.stderr_tail() == "diag"


# -- the gateway is blackholed from a helper, never by giving the browser NET_ADMIN ---------------


async def test_a_helper_blackholes_the_gateway_and_only_it_has_net_admin() -> None:
    docker = Docker()
    s = await _open_and_close(docker, Spawner())
    runs = docker.sub("run")
    proxy, browser, helper = runs
    assert "NET_ADMIN" not in " ".join(proxy) and "NET_ADMIN" not in " ".join(browser)
    assert _value(helper, "--network") == [f"container:{s.container}"]
    assert _value(helper, "--cap-add") == ["NET_ADMIN"] and _value(helper, "--cap-drop") == ["ALL"]
    assert "no-new-privileges" in _value(helper, "--security-opt")
    assert helper[-5:] == ["ip", "route", "add", "blackhole", f"{GATEWAY}/32"]
    assert "--publish" not in helper and "-p" not in helper
    # it runs after the browser exists and before the runner is started
    assert docker.calls.index(helper) > docker.calls.index(browser)


async def test_a_failed_gateway_block_fails_closed_and_cleans_up() -> None:
    docker = Docker(rules=[("blackhole", 1)])
    spawner = Spawner()
    with pytest.raises(BrowserSessionError) as err:
        async with BrowserSession.open(**_opts(docker, spawner)):
            raise AssertionError("must not start")
    assert err.value.code == "gateway_block_failed"
    assert spawner.argv == []  # the runner was never started
    assert docker.sub("rm") and docker.sub("network", "rm")


# -- review fixes: image name, timeouts, bounded waits ----------------------------------------------


@pytest.mark.parametrize(
    "image", ["--privileged", "-v", "a b", "x,y", "", "UPPER/Case:1", "img;rm"]
)
async def test_an_image_that_docker_would_read_as_a_flag_is_refused_before_any_docker_call(
    image: str,
) -> None:
    docker = Docker()
    with pytest.raises(BrowserSessionError) as err:
        async with BrowserSession.open(**_opts(docker, Spawner(), image=image)):
            raise AssertionError("must not start")
    assert err.value.code == "invalid_image" and docker.calls == []


@pytest.mark.parametrize("timeout_ms", [10**9, 10**400, -5, True])
async def test_a_huge_or_odd_timeout_ms_never_stalls_or_crashes_the_session(
    monkeypatch: pytest.MonkeyPatch, timeout_ms: Any
) -> None:
    waits: list[float] = []
    real = asyncio.timeout

    def recording(delay: float | None) -> Any:
        waits.append(delay if delay is not None else -1)
        return real(delay)

    async with BrowserSession.open(**_opts(Docker(), Spawner())) as s:
        monkeypatch.setattr(asyncio, "timeout", recording)  # only the waits of this request
        assert (await s.request("ping", timeout_ms=timeout_ms))["cmd"] == "ping"
        monkeypatch.undo()
    # the runner clamps timeout_ms to MAX_TIMEOUT_MS; the worker never waits longer than that
    assert waits and max(waits) <= protocol.MAX_TIMEOUT_MS / 1000 + session._TIMEOUT_MARGIN + 1e-9
