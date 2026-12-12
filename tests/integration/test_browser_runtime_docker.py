# ruff: noqa: S607 - the test drives the docker CLI
"""Real Docker: the disposable browser session and its network boundary (S2138 slice 2).

A session is an internal Docker network, a policy proxy and a hardened Chromium container driven by
the JSON-lines runner. These tests browse a local test application (a throwaway container on the
default bridge, standing in for a private internal website) and then try to get out: to cloud
metadata, loopback, the Docker host gateway, Floci and Docker daemon ports, and around the proxy.
The proxy's log is the evidence of what was refused; direct socket attempts from inside the browser
container show that there is no route except the proxy.

Skipped with a reason when Docker or the browser image (docker/browser) is missing.
"""

import asyncio
import json
import os
import re
import subprocess
import time
import uuid

import pytest

from ai_code_change_agent.execution.browser import protocol
from ai_code_change_agent.execution.browser.session import (
    BrowserCommandError,
    BrowserLimits,
    BrowserSession,
    BrowserSessionError,
    reap_orphans,
)
from ai_code_change_agent.execution.docker.process import SubprocessRunner
from ai_code_change_agent.execution.docker.resolver_network import OWNER_HOST, pid_alive
from tests.support.browser_e2e import (
    IMAGE,
    app,
    docker,
    left_over,
    ok,
    reach,
    record_acceptance,
    require_browser_runtime,
)

pytestmark = pytest.mark.docker
RUNNER = SubprocessRunner()


@pytest.fixture(scope="module", autouse=True)
def _requirements() -> None:
    require_browser_runtime()


def proxy_log(session: BrowserSession) -> str:
    return docker("logs", session.proxy_container)


def exec_in(session: BrowserSession, *argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        ["docker", "exec", session.container, *argv], capture_output=True, text=True, check=False,
        timeout=60,
    )  # fmt: skip


async def test_the_browser_works_a_private_application_through_the_proxy_and_cleans_up() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        opened = await s.request("open", url=f"{base}/")
        assert opened["title"] == "ACCA test app" and opened["status"] == 200
        assert (await s.request("info"))["url"] == f"{base}/"
        snap = (await s.request("snapshot"))["text"]
        assert 'heading "Dashboard"' in snap and 'button "Open menu"' in snap
        assert 'link "Reports"' not in snap  # the nav is still hidden
        await s.request("click", role="button", name="Open menu")
        assert 'link "Reports"' in (await s.request("snapshot"))["text"]
        await s.request("fill", label="Email", text="user@example.test")
        await s.request("select", label="Plan", value="pro")
        await s.request("click", role="button", name="Save")
        assert "saved" in (await s.request("snapshot"))["text"]
        await s.request("scroll", direction="bottom")
        await s.request("scroll", direction="top")
        shot = await s.request("screenshot")
        assert (
            shot["mime_type"] == "image/png" and 0 < shot["bytes"] <= protocol.MAX_SCREENSHOT_BYTES
        )
        import base64

        assert base64.b64decode(shot["base64"])[:8] == b"\x89PNG\r\n\x1a\n"
        console = await s.request("console")
        assert any("boom from the test app" in m["text"] for m in console["messages"])
        assert (await s.request("console"))["messages"] == []  # collected since the last call
        await s.request("open", url=f"{base}/error")
        await asyncio.sleep(0.5)
        assert any("page-error-marker" in e for e in (await s.request("console"))["page_errors"])
        # a missing element and a bad scheme are structured errors; the session stays usable
        with pytest.raises(BrowserCommandError) as missing:
            await s.request("click", role="button", name="Nope", timeout_ms=1000)
        assert missing.value.code == "element_not_found"
        with pytest.raises(BrowserCommandError) as scheme:
            await s.request("open", url="file:///etc/passwd")
        assert scheme.value.code == "scheme_not_allowed"
        assert await s.request("ping") == {}
        log = proxy_log(s)
        assert f"browser-proxy allow {app_ip}:8080" in log
    assert left_over(s) == []  # containers and network are gone


async def test_navigation_timeout_and_a_redirect_to_metadata_fail_cleanly() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        with pytest.raises(BrowserCommandError) as slow:
            await s.request("open", url=f"{base}/slow", timeout_ms=1000)
        assert slow.value.code == "timeout"
        with pytest.raises(BrowserCommandError) as redirect:
            await s.request("open", url=f"{base}/to-metadata")
        assert redirect.value.code == "destination_denied"
        assert "metadata_address" in redirect.value.message
        assert "deny metadata_address 169.254.169.254:80" in proxy_log(s)
        assert (await s.request("open", url=f"{base}/"))["title"] == "ACCA test app"


async def test_javascript_cannot_reach_infrastructure_or_loopback_around_the_proxy() -> None:
    server = (
        "import http.server\n"
        "class H(http.server.BaseHTTPRequestHandler):\n"
        "    def do_GET(self):\n"
        "        open('/tmp/loopback-hits','a').write(self.path+'\\n')\n"
        "        self.send_response(200); self.end_headers()\n"
        "    def log_message(self,*a): pass\n"
        "http.server.HTTPServer(('127.0.0.1',8099),H).serve_forever()\n"
    )
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        docker("exec", "-d", s.container, "python3", "-c", server)  # loopback listener INSIDE it
        for _ in range(50):
            if (
                exec_in(
                    s,
                    "python3",
                    "-c",
                    "import urllib.request as u; u.urlopen('http://127.0.0.1:8099/control')",
                ).returncode
                == 0
            ):
                break
            await asyncio.sleep(0.2)
        await s.request("open", url=f"http://{app_ip}:8080/probe")
        for _ in range(100):
            if (await s.request("info"))["title"] == "probe-done":
                break
            await asyncio.sleep(0.3)
        else:
            raise AssertionError("the probe page never finished")
        hits = exec_in(s, "sh", "-c", "cat /tmp/loopback-hits").stdout
        assert "/control" in hits  # the listener works...
        assert "from=" not in hits  # ...and the page never reached it (no implicit loopback bypass)
        log = proxy_log(s)
        for expected in (
            "deny loopback_address 127.0.0.1:8099",
            "deny denied_host_name localhost:8099",
            "deny loopback_address ::1:8099",
            "deny metadata_address 169.254.169.254:80",
            "deny metadata_address 169.254.170.2:80",
            "deny metadata_address fd00:ec2::254:80",
            "deny denied_host_name metadata.google.internal:80",
            "deny denied_host_name host.docker.internal:4566",
        ):
            assert expected in log, expected


async def test_popups_and_downloads_are_blocked_and_the_session_keeps_working() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        await s.request("open", url=f"{base}/popup")
        await s.request("click", role="button", name="Open popup")
        await asyncio.sleep(1.0)
        assert "popup-attempted" in (await s.request("snapshot"))["text"]  # the script ran...
        assert (await s.request("info"))["url"] == f"{base}/popup"  # ...and the page is still ours
        with pytest.raises(BrowserCommandError) as download:
            await s.request("open", url=f"{base}/download")
        assert download.value.code == "navigation_failed"
        assert (
            exec_in(s, "sh", "-c", "ls /tmp /home/pwuser | grep -c 'x.txt' || true").stdout.strip()
            == "0"
        )
        assert (await s.request("open", url=f"{base}/"))["title"] == "ACCA test app"


async def test_the_proxy_refuses_both_gateways_floci_and_docker_ports() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        bridge_gw = docker(
            "network", "inspect", "bridge", "-f", "{{(index .IPAM.Config 0).Gateway}}"
        )
        net_gw = docker("network", "inspect", s.network, "-f", "{{(index .IPAM.Config 0).Gateway}}")
        for url, code in (
            (f"http://{bridge_gw}:8080/", "host_gateway_address"),
            (f"http://{net_gw}:8080/", "host_gateway_address"),
            (f"http://{app_ip}:4566/", "denied_port"),
            (f"http://{app_ip}:7003/", "denied_port"),
            (f"http://{app_ip}:2375/", "denied_port"),
            (f"http://{app_ip}:2376/", "denied_port"),
        ):
            with pytest.raises(BrowserCommandError) as err:
                await s.request("open", url=url, timeout_ms=5000)
            assert err.value.code == "destination_denied", url
            assert code in err.value.message, url
            host_port = re.sub(r"^http://|/$", "", url)
            assert f"deny {code} {host_port}" in proxy_log(s), url


async def test_there_is_no_direct_route_out_of_the_browser_container() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        bridge_gw = docker(
            "network", "inspect", "bridge", "-f", "{{(index .IPAM.Config 0).Gateway}}"
        )
        probe = (
            "import socket,sys\n"
            "h,p=sys.argv[1],int(sys.argv[2])\n"
            "try:\n"
            "    socket.create_connection((h,p),timeout=3).close(); print('CONNECTED')\n"
            "except ConnectionRefusedError: print('REFUSED')\n"
            "except OSError: print('BLOCKED')\n"
        )
        net_gw = docker("network", "inspect", s.network, "-f", "{{(index .IPAM.Config 0).Gateway}}")
        for host, port in (
            (
                net_gw,
                80,
            ),  # Docker leaves this reachable on an internal network: the session blackholes it
            (net_gw, 4566),
            (app_ip, 8080),  # the private application itself: only reachable through the proxy
            ("1.1.1.1", 443),
            ("169.254.169.254", 80),
            (bridge_gw, 80),
            (bridge_gw, 4566),
            (bridge_gw, 2375),
        ):
            out = exec_in(s, "python3", "-c", probe, host, str(port)).stdout.strip()
            assert out == "BLOCKED", (host, port, out)


async def test_no_udp_datagram_gets_an_answer_from_the_browser_container() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        probe = (
            "import socket,sys\n"
            "c=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); c.settimeout(3)\n"
            "try:\n"
            "    c.sendto(b'\\x12\\x34\\x01\\x00\\x00\\x01\\x00\\x00\\x00\\x00\\x00\\x00',"
            "(sys.argv[1],53)); c.recv(512); print('ANSWERED')\n"
            "except OSError: print('BLOCKED')\n"
        )
        for host in (
            "1.1.1.1",
            docker("network", "inspect", s.network, "-f", "{{(index .IPAM.Config 0).Gateway}}"),
        ):
            out = exec_in(s, "python3", "-c", probe, host).stdout.strip()
            assert out == "BLOCKED", (host, out)


async def test_container_hardening_is_actually_applied() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        await s.request("open", url=f"http://{app_ip}:8080/")
        host = json.loads(docker("inspect", s.container, "--format", "{{json .HostConfig}}"))
        assert host["ReadonlyRootfs"] is True and host["Privileged"] is False
        assert host["CapDrop"] == ["ALL"] and [c.removeprefix("CAP_") for c in host["CapAdd"]] == [
            "SYS_CHROOT"
        ]
        opts = host["SecurityOpt"]
        assert any(o.startswith("no-new-privileges") for o in opts)
        assert any(o.startswith("seccomp=") for o in opts)
        limits = BrowserLimits()
        assert host["PidsLimit"] == limits.pids
        assert host["Memory"] == host["MemorySwap"] == limits.memory_mb * 1024 * 1024
        assert host["NanoCpus"] == int(limits.cpus * 1e9)
        assert host["ShmSize"] == limits.shm_mb * 1024 * 1024
        assert (
            host["Init"] is True and not host["PortBindings"] and host["NetworkMode"] == s.network
        )
        assert host["IpcMode"] != "host"
        mounts = json.loads(docker("inspect", s.container, "--format", "{{json .Mounts}}"))
        assert sorted(m["Destination"] for m in mounts) == [
            "/runner/protocol.py",
            "/runner/runner.py",
        ]
        assert all(m["RW"] is False for m in mounts)
        assert docker("inspect", s.container, "--format", "{{.Config.User}}") == "pwuser"
        assert docker("network", "inspect", s.network, "--format", "{{.Internal}}") == "true"
        assert sorted(
            json.loads(
                docker(
                    "inspect", s.proxy_container, "--format", "{{json .NetworkSettings.Networks}}"
                )
            )
        ) == sorted([s.network, "bridge"])
        proxy = json.loads(docker("inspect", s.proxy_container, "--format", "{{json .HostConfig}}"))
        assert (
            proxy["ReadonlyRootfs"] is True and proxy["CapDrop"] == ["ALL"] and not proxy["CapAdd"]
        )
        assert docker("inspect", s.proxy_container, "--format", "{{.Config.User}}") == "65534:65534"
        assert proxy["LogConfig"]["Config"] == {"max-size": "10m", "max-file": "2"}  # no disk fill
        # inside the container: not root, nothing writable, no Docker socket, a sandboxed renderer
        assert exec_in(s, "id", "-u").stdout.strip() == "1001"
        assert exec_in(s, "sh", "-c", "touch /etc/should-not-work").returncode != 0
        assert exec_in(s, "ls", "/var/run/docker.sock").returncode != 0
        scan = (
            "import glob, os\n"
            "for p in glob.glob('/proc/[0-9]*/cmdline'):\n"
            "    if p.split('/')[2] == str(os.getpid()): continue  # this scan names the flag itself\n"
            "    try: c = open(p,'rb').read()\n"
            "    except OSError: continue\n"
            "    if b'--type=renderer' in c:\n"
            "        for l in open(p.replace('cmdline','status')).read().splitlines():\n"
            "            if l.startswith('Seccomp_filters'): print(l.split()[1])\n"
        )
        # Docker's filter is on everything; a renderer (untrusted page content) also carries
        # Chromium's own seccomp-bpf sandbox filter. A renderer caught just after fork may not have
        # applied it yet, so wait briefly for all of them.
        filters: list[int] = []
        for _ in range(25):
            filters = [int(x) for x in exec_in(s, "python3", "-c", scan).stdout.split()]
            if filters and all(n >= 2 for n in filters):
                break
            await asyncio.sleep(0.2)
        assert filters and all(n >= 2 for n in filters), filters
        if os.environ.get("ACCEPTANCE_EVIDENCE"):
            status = {
                k: v.strip()
                for k, v in (
                    line.split(":", 1)
                    for line in exec_in(s, "cat", "/proc/self/status").stdout.splitlines()
                    if line.split(":", 1)[0] in ("CapBnd", "CapEff", "NoNewPrivs", "Seccomp")
                )
            }
            record_acceptance(
                "browser",
                {
                    **status,
                    "uid": exec_in(s, "id", "-u").stdout.strip(),
                    "image_id": docker("inspect", s.container, "--format", "{{.Image}}"),
                    "readonly_rootfs": host["ReadonlyRootfs"],
                    "privileged": host["Privileged"],
                    "security_opt": [o.split("=")[0] for o in opts],
                    "pids_limit": host["PidsLimit"],
                    "memory": host["Memory"],
                    "nano_cpus": host["NanoCpus"],
                    "mounts_rw": [m["Destination"] for m in mounts if m["RW"]],
                    "network_internal": docker(
                        "network", "inspect", s.network, "--format", "{{.Internal}}"
                    ),
                    "renderer_seccomp_filters": filters,
                },
            )


async def test_a_failed_start_leaves_nothing_behind() -> None:
    before = set(
        docker("ps", "-a", "--filter", "label=aica.managed=true", "--format", "{{.Names}}").split()
    )
    with pytest.raises(BrowserSessionError):
        async with BrowserSession.open(runner=RUNNER, image="aica/does-not-exist:0"):
            pass
    after = set(
        docker("ps", "-a", "--filter", "label=aica.managed=true", "--format", "{{.Names}}").split()
    )
    assert after == before
    assert not docker(
        "network",
        "ls",
        "--filter",
        f"label=aica.owner.pid={os.getpid()}",
        "--filter",
        "label=aica.role=browser-net",
        "--format",
        "{{.Name}}",
    )


async def test_cancelling_during_startup_still_cleans_up() -> None:
    async def run() -> None:
        async with BrowserSession.open(image=IMAGE, runner=RUNNER):
            await asyncio.sleep(60)

    task = asyncio.ensure_future(run())
    await asyncio.sleep(2.5)  # network, proxy and browser are being created
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not docker(
        "ps",
        "-a",
        "--filter",
        f"label=aica.owner.pid={os.getpid()}",
        "--filter",
        "label=aica.role=browser",
        "--format",
        "{{.Names}}",
    )
    assert not docker(
        "ps",
        "-a",
        "--filter",
        f"label=aica.owner.pid={os.getpid()}",
        "--filter",
        "label=aica.role=browser-proxy",
        "--format",
        "{{.Names}}",
    )
    assert not docker(
        "network",
        "ls",
        "--filter",
        f"label=aica.owner.pid={os.getpid()}",
        "--filter",
        "label=aica.role=browser-net",
        "--format",
        "{{.Name}}",
    )


async def test_a_browser_crash_is_reported_and_cleaned_up() -> None:
    kill = (
        "import glob, os, signal\n"
        "for p in glob.glob('/proc/[0-9]*/cmdline'):\n"
        "    try: c = open(p,'rb').read()\n"
        "    except OSError: continue\n"
        "    if b'chrom' in c and b'--type=' not in c:\n"
        "        os.kill(int(p.split('/')[2]), signal.SIGKILL)\n"
    )
    async with BrowserSession.open(image=IMAGE, runner=RUNNER) as s:
        assert await s.request("ping") == {}
        exec_in(s, "python3", "-c", kill)
        with pytest.raises(BrowserSessionError) as err:
            for _ in range(20):
                await s.request("info")
                await asyncio.sleep(0.3)
        assert err.value.code in {"browser_crashed", "runner_exited"}
    assert left_over(s) == []


async def test_a_request_timeout_breaks_the_session_and_cleans_up() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(
            image=IMAGE,
            runner=RUNNER,
            limits=BrowserLimits(request_timeout_seconds=2.0),
            targets=reach(app_ip),
        ) as s,
    ):
        with pytest.raises(BrowserSessionError):
            await s.request("open", url=f"http://{app_ip}:8080/slow")  # 6 s > 2 s
        with pytest.raises(BrowserSessionError) as again:
            await s.request("ping")
        assert again.value.code == "session_broken"
    assert left_over(s) == []


async def test_orphans_of_a_dead_worker_are_reaped_and_live_ones_are_kept() -> None:
    dead_pid = next(p for p in range(900_000, 900_100) if not pid_alive(p))
    tag = uuid.uuid4().hex[:6]
    made: list[tuple[str, str]] = []

    def create(name: str, pid: int, role: str) -> None:
        labels = [
            "--label", "aica.managed=true", "--label", f"aica.role={role}",
            "--label", f"aica.session={tag}", "--label", f"aica.owner.host={OWNER_HOST}",
            "--label", f"aica.owner.pid={pid}", "--label", f"aica.created={int(time.time())}",
        ]  # fmt: skip
        if role == "browser-net":
            docker("network", "create", "--internal", *labels, name)
        else:
            docker(
                "run",
                "-d",
                "--rm",
                "--pull",
                "never",
                "--name",
                name,
                *labels,
                IMAGE,
                "sleep",
                "120",
            )
        made.append((role, name))

    names = {
        "dead_c": f"aica-browser-dead{tag}", "dead_p": f"aica-browser-proxy-dead{tag}",
        "dead_n": f"aica-browser-net-dead{tag}", "live_c": f"aica-browser-live{tag}",
    }  # fmt: skip
    try:
        create(names["dead_c"], dead_pid, "browser")
        create(names["dead_p"], dead_pid, "browser-proxy")
        create(names["dead_n"], dead_pid, "browser-net")
        create(
            names["live_c"], os.getppid(), "browser"
        )  # alive and not this process: pid_alive decides
        removed = await reap_orphans(RUNNER)
        assert {names["dead_c"], names["dead_p"], names["dead_n"]} <= set(removed)
        assert names["live_c"] not in removed and ok("container", "inspect", names["live_c"])
        assert not ok("container", "inspect", names["dead_c"]) and not ok(
            "network", "inspect", names["dead_n"]
        )
    finally:
        for role, name in made:
            docker(
                *(("network", "rm") if role == "browser-net" else ("rm", "-f")), name, check=False
            )


_VIA_PROXY = (
    "import socket,sys\n"
    "s=socket.create_connection((sys.argv[1],3128),timeout=10)\n"
    "s.sendall(('CONNECT %s:%s HTTP/1.1\\r\\nHost: x\\r\\n\\r\\n'%(sys.argv[2],sys.argv[3])).encode())\n"
    "print(s.recv(300).decode('latin-1').split('\\r\\n')[0:3])\n"
)


def connect_via_proxy(s: BrowserSession, host: str, port: int) -> str:
    return exec_in(s, "python3", "-c", _VIA_PROXY, s.proxy_container, host, str(port)).stdout


async def test_the_browser_container_cannot_resolve_names_itself() -> None:
    async with BrowserSession.open(image=IMAGE, runner=RUNNER) as s:
        probe = (
            "import socket\n"
            "try:\n"
            "    socket.getaddrinfo('example.com', 80); print('RESOLVED')\n"
            "except OSError: print('NORESOLVE')\n"
        )
        assert exec_in(s, "python3", "-c", probe).stdout.strip() == "NORESOLVE"


async def test_every_docker_network_gateway_and_the_host_address_are_denied_by_the_proxy() -> None:
    extra = f"aica-btest-net-{uuid.uuid4().hex[:8]}"
    docker("network", "create", "--label", "aica.managed=true", extra)
    try:
        extra_gw = docker("network", "inspect", extra, "-f", "{{(index .IPAM.Config 0).Gateway}}")
        host_ip = docker(
            "run", "--rm", "--pull", "never", IMAGE, "python3", "-c",
            "import socket\ntry: print(socket.gethostbyname('host.docker.internal'))\n"
            "except OSError: print('')",
        ).strip()  # fmt: skip
        async with BrowserSession.open(image=IMAGE, runner=RUNNER) as s:
            out = connect_via_proxy(s, extra_gw, 80)  # another network's gateway = the host
            assert "403" in out and "X-ACCA-Deny" in out, out
            if host_ip:  # Docker Desktop forwards this address to the machine's own localhost
                out = connect_via_proxy(s, host_ip, 80)
                assert "403" in out and "X-ACCA-Deny" in out, (host_ip, out)
    finally:
        docker("network", "rm", extra, check=False)


async def test_browsing_is_read_only_posts_puts_beacons_and_websockets_never_arrive() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        await s.request("open", url=f"{base}/write")
        for _ in range(40):  # the page sets its title once all attempts settled
            if (await s.request("info"))["title"] == "write-done":
                break
            await asyncio.sleep(0.25)
        await s.request("open", url=f"{base}/hits")
        seen = (await s.request("snapshot"))["text"]
        assert "get-control" in seen  # reads work
        for blocked in ("POST", "PUT", "DELETE", "from=post", "from=put", "from=beacon", "/ws"):
            assert blocked not in seen, (blocked, seen)


# ---- login: the one narrow exception to read-only browsing (S2138 slice 4) ------------------

USER, SECRET = "alice", "S3cret-Test-Pass!"  # sentinels of tests/support/browser_app.py


async def _login(s: BrowserSession, bound_host: str, **over: object) -> dict[str, object]:
    args: dict[str, object] = {
        "host": bound_host, "port": 8080, "username": USER, "password": SECRET, "allow_http": True, "timeout_ms": 8000,
    }  # fmt: skip
    return await s.request("login", **{**args, **over})


async def _hits(s: BrowserSession, base: str) -> str:
    await s.request("open", url=f"{base}/hits")
    return str((await s.request("snapshot"))["text"])


async def test_login_signs_in_with_exactly_one_post_and_then_browsing_is_read_only_again() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        await s.request("open", url=f"{base}/login")
        result = await _login(s, app_ip)
        assert result == {"logged_in": True, "host_ok": True}
        assert (await s.request("info"))["title"] == "Home (authenticated)"  # the cookie works
        await s.request("open", url=f"{base}/write")  # the page tries POST/PUT/DELETE/beacon/ws
        for _ in range(40):
            if (await s.request("info"))["title"] == "write-done":
                break
            await asyncio.sleep(0.25)
        seen = await _hits(s, base)
        assert seen.count("POST /session") == 1  # the login itself, once
        for blocked in ("PUT", "DELETE", "from=post", "from=put", "from=beacon", "/ws"):
            assert blocked not in seen, (blocked, seen)


async def test_a_wrong_password_is_a_failed_login_and_leaves_no_typed_password_behind() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        await s.request("open", url=f"{base}/login")
        result = await _login(s, app_ip, password="not-the-password")
        assert result["logged_in"] is False
        # a failed login leaves nothing behind: no typed value, no script that saw one
        assert (await s.request("info"))["url"] == "about:blank"
        assert "not-the-password" not in str(await s.request("snapshot"))


@pytest.mark.parametrize(
    ("page", "over", "code"),
    [
        ("/login", {"host": "other.corp"}, "login_host_mismatch"),
        ("/login", {"allow_http": False}, "login_insecure"),
        ("/login-evil", {}, "login_form_untrusted"),  # posts to another host
        ("/login-get", {}, "login_form_untrusted"),  # a GET would put the password in the URL
        ("/login-two", {}, "login_form_not_found"),  # not exactly one password field
        ("/login", {"port": 9090}, "login_host_mismatch"),  # a credential is bound to a port too
        ("/login-formaction", {}, "login_form_untrusted"),  # a button's own formaction wins
        ("/login-image", {}, "login_form_untrusted"),  # an image button's formaction too
        ("/login-formattr", {}, "login_form_untrusted"),  # the password input's form= owner
        ("/login-acct", {}, "login_form_untrusted"),  # not a login form: an account action
        ("/", {}, "login_form_not_found"),
    ],
)
async def test_login_refuses_wrong_hosts_insecure_pages_and_hostile_forms_before_typing(
    page: str, over: dict[str, object], code: str
) -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        await s.request("open", url=f"{base}{page}")
        with pytest.raises(BrowserCommandError) as exc:
            await _login(s, app_ip, **over)
        assert exc.value.code == code
        assert SECRET not in str(exc.value) and USER not in exc.value.message
        assert "POST" not in await _hits(s, base)  # nothing was ever submitted


async def test_a_login_that_works_through_a_script_fetch_is_not_allowed_to_post() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        await s.request("open", url=f"{base}/login-js")
        with pytest.raises(BrowserCommandError) as exc:  # no navigation: it times out, safely
            await _login(s, app_ip, timeout_ms=3000)
        assert exc.value.code == "timeout"
        assert "POST" not in await _hits(s, base)


async def test_page_script_cannot_ride_the_login_exception() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        await s.request("open", url=f"{base}/login-race")  # fires fetch POSTs every 40 ms
        await _login(s, app_ip)
        seen = await _hits(s, base)
        assert seen.count("POST /session") == 1  # only the form submit; every fetch was aborted


async def test_credentials_never_come_back_in_any_output_even_when_the_page_echoes_them() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        await s.request("open", url=f"{base}/login-leaky")  # logs the typed password, sets title
        await _login(s, app_ip)
        outputs = [
            json.dumps(await s.request("console")),
            json.dumps(await s.request("snapshot")),
            json.dumps(await s.request("info")),
        ]
        assert all(SECRET not in o for o in outputs), outputs


async def test_login_and_screenshot_do_not_leak_a_credential_in_the_image_or_the_session() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        await s.request("open", url=f"{base}/login")
        await _login(s, app_ip)
        shot = await s.request("screenshot")
        assert shot["mime_type"] == "image/png" and shot["bytes"] > 0
        assert (
            docker("inspect", "-f", "{{.Config.Env}} {{.Config.Cmd}}", s.container).count(SECRET)
            == 0
        )


async def test_nothing_typed_during_login_can_leave_the_bound_origin() -> None:
    """A script that reads the password on input and tries to send it, or to navigate, elsewhere."""
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        # the control: an ordinary page CAN send a GET to another port of the host
        await s.request("open", url=f"{base}/exfil")
        await asyncio.sleep(1.5)
        assert f"{app_ip}:8081" in docker("logs", s.proxy_container)
        before = docker("logs", s.proxy_container).count(f"{app_ip}:8081")
        await s.request("open", url=f"{base}/login-sniff")
        try:  # the script's navigation may break the form: the login can fail, never leak
            outcome = json.dumps(await _login(s, app_ip, timeout_ms=4000))
        except BrowserCommandError as exc:
            outcome = exc.code
        await asyncio.sleep(1.0)
        logs = docker("logs", s.proxy_container)
        assert logs.count(f"{app_ip}:8081") == before  # the sniffing script reached nothing new
        assert SECRET not in logs and SECRET not in outcome


@pytest.mark.parametrize("path", ["/logout", "/users/1/delete"])
async def test_a_navigation_to_a_state_changing_path_never_reaches_the_server(path: str) -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        with pytest.raises(BrowserCommandError):
            await s.request("open", url=f"{base}{path}")
        for attempt in range(4):  # the aborted navigation leaves an error page for a moment
            await asyncio.sleep(0.5)
            try:
                seen = await _hits(s, base)
                break
            except BrowserCommandError:
                if attempt == 3:
                    raise
        assert path not in seen


async def test_a_failed_login_discards_what_a_script_stored_while_it_saw_the_password() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        base = f"http://{app_ip}:8080"
        await s.request("open", url=f"{base}/login-store")
        assert (await s.request("info"))["title"] == "stored=null"
        result = await _login(s, app_ip, password="wrong-password")  # fails: the script stored it
        assert result["logged_in"] is False
        await s.request("open", url=f"{base}/login-store")  # a fresh context: nothing survived
        assert (await s.request("info"))["title"] == "stored=null"


async def test_preconnect_and_dns_prefetch_hints_cannot_carry_the_password_out() -> None:
    async with (
        app() as app_ip,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=reach(app_ip)) as s,
    ):
        await s.request("open", url=f"http://{app_ip}:8080/login-preconnect")
        await _login(s, app_ip)
        await asyncio.sleep(1.5)
        logs = docker("logs", s.proxy_container)
        assert "leak.example" not in logs  # neither the static nor the typed-value hints appear


async def test_a_job_cannot_reach_a_private_application_its_issue_does_not_name() -> None:
    async with (
        app() as named,
        app() as unrelated,
        BrowserSession.open(image=IMAGE, runner=RUNNER, targets=[f"http://{named}:8080/"]) as s,
    ):
        assert (await s.request("open", url=f"http://{named}:8080/"))["status"] == 200
        for url in (f"http://{unrelated}:8080/", f"http://{named}:8090/"):
            with pytest.raises(BrowserCommandError, match="private_address"):
                await s.request("open", url=url)
        log = proxy_log(s)
        assert f"browser-proxy allow {unrelated}" not in log
    assert left_over(s) == []
