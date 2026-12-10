"""Real-Docker check of the browser network boundary (S2138). Needs a running Docker daemon.

Builds the topology the browser runtime uses: a client on an --internal network whose only peer is
the policy proxy (attached to the default bridge as well), and a throwaway "internal app" on the
bridge. Then asserts that the client cannot connect anywhere directly, that the proxy forwards to a
private application, and that metadata, loopback, the Docker host gateway, Floci and Docker daemon
destinations are refused. Everything it creates is labelled aica.managed=true and removed again.

    uv run python scripts/check_browser_network.py [--image python:3.12-slim]

Exit code 0 only when every expectation holds. Not a unit test: pytest never runs it.
The proxy-only topology is checked here. The full session (policy proxy, hardened browser container
and the blackhole route for the network gateway) is covered by
tests/integration/test_browser_runtime_docker.py.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROXY = ROOT / "src/ai_code_change_agent/execution/docker/browser_proxy.py"
POLICY = ROOT / "src/ai_code_change_agent/domain/browser/destinations.py"

CLIENT = r"""
import json, socket
PROXY = ("PROXY_HOST", 3128)
def ask(request):
    s = socket.create_connection(PROXY, timeout=8); s.settimeout(8)
    s.sendall(request.encode()); data = b""
    try:
        while True:
            chunk = s.recv(65536)
            if not chunk or (data.startswith(b"HTTP/1.1 403") and b"\r\n\r\n" in data):
                data += chunk; break
            data += chunk
            if b"Connection established" in data: break
    except OSError:
        pass
    s.close()
    lines = data.decode("latin-1").split("\r\n")
    return lines[0] + " " + " ".join(l for l in lines if l.lower().startswith("x-acca-"))
def direct(host, port):
    try:
        socket.create_connection((host, port), timeout=3).close(); return "CONNECTED"
    except ConnectionRefusedError:
        return "reachable (refused: the address answered)"
    except OSError:
        return "blocked"
out = {}
for name, (h, p) in DIRECT.items(): out["direct " + name] = direct(h, p)
for name, request in VIA.items(): out["proxy " + name] = ask(request)
print(json.dumps(out))
"""


def docker(*args: str, check: bool = True) -> str:
    done = subprocess.run(  # noqa: S603 - fixed docker CLI, arguments built by this script (S607 too)
        ["docker", *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    if check and done.returncode != 0:
        raise SystemExit(f"docker {' '.join(args[:3])} failed: {done.stderr.strip()[:300]}")
    return done.stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="python:3.12-slim")
    image = parser.parse_args().image
    tag = uuid.uuid4().hex[:6]
    net, proxy, app = f"aica-btest-net-{tag}", f"aica-btest-proxy-{tag}", f"aica-btest-app-{tag}"
    work = Path(tempfile.mkdtemp(prefix="aica-btest-"))
    hardening = ["--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges"]
    try:
        shutil.copy(PROXY, work / PROXY.name)
        shutil.copy(POLICY, work / POLICY.name)
        docker(
            "network",
            "create",
            "--driver",
            "bridge",
            "--internal",
            "--label",
            "aica.managed=true",
            net,
        )
        docker(
            "run", "-d", "--rm", "--pull", "never", "--name", app, "--label", "aica.managed=true",
            image, "python", "-m", "http.server", "8080", "--directory", "/usr",
        )  # fmt: skip
        app_ip = docker("inspect", "-f", "{{.NetworkSettings.Networks.bridge.IPAddress}}", app)
        gateway_format = "{{(index .IPAM.Config 0).Gateway}}"
        internal_gateway = docker("network", "inspect", net, "-f", gateway_format)
        docker(
            "run", "-d", "--rm", "--pull", "never", "--name", proxy, "--label", "aica.managed=true",
            "--network", net, *hardening, "--pids-limit", "64", "--memory", "128m",
            "--user", "65534:65534", "--mount", f"type=bind,src={work},dst=/proxy,readonly",
            image, "python", "-B", f"/proxy/{PROXY.name}", "--lifetime", "300", "--idle", "5",
            "--connect-timeout", "5", "--deny-ip", internal_gateway,
            "--target", f"{app_ip}:8080",  # the job's issue names this application and no other
        )  # fmt: skip
        docker("network", "connect", "bridge", proxy)  # attached AFTER start, as the runtime does
        listening = "import socket; socket.create_connection(('127.0.0.1', 3128), 1)"
        for _ in range(50):
            ready = subprocess.run(  # noqa: S603
                ["docker", "exec", proxy, "python", "-c", listening],  # noqa: S607
                capture_output=True,
                check=False,
            )
            if ready.returncode == 0:
                break
            time.sleep(0.2)
        else:
            logs = docker("logs", proxy, check=False)
            raise SystemExit(f"the proxy did not start: {logs[-500:]}")
        gateway = docker("network", "inspect", "bridge", "-f", "{{(index .IPAM.Config 0).Gateway}}")
        direct = {
            "private app": (app_ip, 8080), "internet 1.1.1.1": ("1.1.1.1", 443),
            "docker host gateway": (gateway, 80), "metadata": ("169.254.169.254", 80),
        }  # fmt: skip
        head = "Host: x\r\n\r\n"
        via = {
            "private app (http)": f"GET http://{app_ip}:8080/ HTTP/1.1\r\n{head}",
            "private app (connect)": f"CONNECT {app_ip}:8080 HTTP/1.1\r\n{head}",
            "metadata": f"GET http://169.254.169.254/latest/meta-data HTTP/1.1\r\n{head}",
            "metadata (decimal)": "CONNECT 2852039166:80 HTTP/1.1\r\n\r\n",
            "metadata (ipv4-mapped)": "CONNECT [::ffff:169.254.169.254]:80 HTTP/1.1\r\n\r\n",
            "docker host gateway": f"CONNECT {gateway}:80 HTTP/1.1\r\n\r\n",
            "internal-network gateway": f"CONNECT {internal_gateway}:80 HTTP/1.1\r\n\r\n",
            "floci port on the gateway": f"CONNECT {gateway}:4566 HTTP/1.1\r\n\r\n",
            "docker daemon port": f"CONNECT {app_ip}:2375 HTTP/1.1\r\n\r\n",
            "private port not named": f"CONNECT {app_ip}:8081 HTTP/1.1\r\n\r\n",
            "loopback": "CONNECT 127.0.0.1:8080 HTTP/1.1\r\n\r\n",
            "localhost": "CONNECT localhost:8080 HTTP/1.1\r\n\r\n",
            "host.docker.internal": "CONNECT host.docker.internal:80 HTTP/1.1\r\n\r\n",
            "unresolvable name": "CONNECT does-not-exist.invalid:80 HTTP/1.1\r\n\r\n",
        }  # fmt: skip
        client = work / "client.py"
        client.write_text(
            f"DIRECT = {direct!r}\nVIA = {via!r}\n" + CLIENT.replace("PROXY_HOST", proxy)
        )
        raw = docker(
            "run", "--rm", "--pull", "never", "--label", "aica.managed=true", "--network", net,
            "--mount", f"type=bind,src={client},dst=/c.py,readonly", image, "python", "/c.py",
        )  # fmt: skip
        got: dict[str, str] = json.loads(raw.splitlines()[-1])
        expected = {k: "blocked" for k in got if k.startswith("direct ")}
        expected |= {
            "proxy private app (http)": "200 OK",
            "proxy private app (connect)": "200 Connection established",
            "proxy metadata": "metadata_address",
            "proxy metadata (decimal)": "metadata_address",
            "proxy metadata (ipv4-mapped)": "metadata_address",
            "proxy docker host gateway": "host_gateway_address",
            "proxy internal-network gateway": "host_gateway_address",
            "proxy floci port on the gateway": "403 Forbidden",  # gateway and port rules both apply
            "proxy docker daemon port": "denied_port",
            "proxy private port not named": "private_address",
            "proxy loopback": "loopback_address",
            "proxy localhost": "denied_host_name",
            "proxy host.docker.internal": "denied_host_name",
            "proxy unresolvable name": "dns_failed",
        }  # fmt: skip
        failures = [k for k, want in expected.items() if want not in got.get(k, "")]
        for key, value in got.items():
            print(("FAIL " if key in failures else "ok   ") + f"{key}: {value}")
        print("\nRESULT:", "FAILED " + str(failures) if failures else "all expectations hold")
        return 1 if failures else 0
    finally:
        docker("rm", "-f", proxy, app, check=False)
        docker("network", "rm", net, check=False)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
