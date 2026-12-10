# ruff: noqa: S607 - the helpers drive the docker CLI
"""Shared helpers of the browser tests against real Docker (S2138 slices 2 to 5).

The local test website (tests/support/browser_app.py) runs in a throwaway container on the default
bridge; disposable browser sessions are found by their labels; credentials files are temporary,
mode 0600 in a private directory, and hold unique test-only passwords. Nothing here calls a real
model, Jira, GitHub or AWS.
"""

import asyncio
import base64
import json
import os
import secrets
import shutil
import struct
import subprocess
import uuid
import zlib
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from langchain_core.callbacks import AsyncCallbackHandler

from ai_code_change_agent.agents.coding.browser_tools import build_browser_tools
from ai_code_change_agent.application.artifacts.models import (
    ArtifactKind,
    ArtifactMeta,
    ArtifactScope,
)
from ai_code_change_agent.application.artifacts.service import ArtifactService
from ai_code_change_agent.application.browser.credentials import CredentialStore, load_credentials
from ai_code_change_agent.application.browser.ports import BrowserPort
from ai_code_change_agent.domain.browser.destinations import DestinationPolicy
from ai_code_change_agent.execution.browser import protocol
from ai_code_change_agent.execution.browser.adapter import DockerBrowserProvider
from ai_code_change_agent.execution.browser.session import BrowserLimits, BrowserSession
from ai_code_change_agent.execution.docker.process import SubprocessRunner
from tests.support.local_artifact_store import LocalFilesystemArtifactStore

# BROWSER_IMAGE selects the image under test (the acceptance run sets it to the exact digest)
IMAGE = os.environ.get("BROWSER_IMAGE") or protocol.DEFAULT_IMAGE
APP_SCRIPT = Path(__file__).resolve().parent / "browser_app.py"
APP_PORT = 8080
OTHER_PORT = 8090  # the second origin of the test website (/to-other)
BROWSER_ROLES = ("browser", "browser-proxy", "browser-net", "browser-netfix")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def docker(*args: str, check: bool = True) -> str:
    done = subprocess.run(  # noqa: S603
        ["docker", *args], capture_output=True, text=True, check=False, timeout=120
    )  # fmt: skip
    if check and done.returncode != 0:
        raise AssertionError(f"docker {' '.join(args[:3])}: {done.stderr.strip()[:300]}")
    return (done.stdout + done.stderr).strip()


def record_acceptance(key: str, value: dict[str, Any]) -> None:
    """Add one record to the acceptance harness's evidence file (ACCA_ACCEPTANCE_EVIDENCE)."""
    path = Path(os.environ["ACCA_ACCEPTANCE_EVIDENCE"])
    data = json.loads(path.read_text()) if path.exists() else {}
    data[key] = value
    path.write_text(json.dumps(data, indent=2, sort_keys=True))


def ok(*args: str) -> bool:
    return subprocess.run(["docker", *args], capture_output=True, check=False).returncode == 0  # noqa: S603


def require_browser_runtime() -> None:
    """Skip (with the reason) when Docker or the browser image is missing."""
    if shutil.which("docker") is None or not ok("info"):
        pytest.skip("docker daemon not reachable")
    if not ok("image", "inspect", IMAGE):
        pytest.skip(f"browser image '{IMAGE}' is not built: docker build -t {IMAGE} docker/browser")


@dataclass(frozen=True)
class Site:
    """The test website: a private application on the default bridge (not the browser's net)."""

    ip: str
    container: str

    @property
    def base(self) -> str:
        return f"http://{self.ip}:{APP_PORT}"

    @property
    def other(self) -> str:
        return f"http://{self.ip}:{OTHER_PORT}"

    def _get(self, path: str) -> list[str]:
        script = (
            "import urllib.request as u\n"
            f"print(u.urlopen('http://127.0.0.1:{APP_PORT}{path}', timeout=10).read().decode())"
        )
        out = docker("exec", self.container, "python3", "-c", script)
        return [] if out == "none" else out.splitlines()

    def requests(self) -> list[str]:
        """Every request that reached the website ("METHOD path"), read from outside the browser."""
        return self._get("/requests")

    def hits(self) -> list[str]:
        return self._get("/hits")


@asynccontextmanager
async def site(password: str | None = None) -> AsyncIterator[Site]:
    """The test website in a fresh container, also served on OTHER_PORT; removed on exit."""
    name = f"aica-btest-app-{uuid.uuid4().hex[:8]}"
    env = ["-e", f"ACCA_OTHER_PORT={OTHER_PORT}"]
    if password is not None:
        env += ["-e", f"ACCA_TEST_PASSWORD={password}"]
    docker(
        "run", "-d", "--rm", "--pull", "never", "--name", name, "--label", "aica.managed=true",
        *env, "--mount", f"type=bind,src={APP_SCRIPT},dst=/app/browser_app.py,readonly",
        IMAGE, "python3", "/app/browser_app.py", str(APP_PORT),
    )  # fmt: skip
    try:
        ip = docker("inspect", "-f", "{{.NetworkSettings.Networks.bridge.IPAddress}}", name)
        probe = f"import socket; socket.create_connection(('127.0.0.1',{APP_PORT}),1)"
        for _ in range(50):
            if ok("exec", name, "python3", "-c", probe):
                break
            await asyncio.sleep(0.2)
        yield Site(ip, name)
    finally:
        docker("rm", "-f", name, check=False)


@asynccontextmanager
async def app() -> AsyncIterator[str]:
    """The test website's address (the slice 2 and 4 runtime tests)."""
    async with site() as s:
        yield s.ip


def reach(ip: str) -> list[str]:
    """Every origin of the test website, as job targets: the tests that prove nothing leaks to the
    second origin must be able to reach it over the network."""
    return [f"http://{ip}:{port}/" for port in (APP_PORT, 8081, OTHER_PORT)]


def left_over(session: BrowserSession | str) -> list[str]:
    """Containers and networks still labelled with this session id."""
    session_id = session if isinstance(session, str) else session.id
    label = f"label=aica.session={session_id}"
    containers = docker("ps", "-a", "--filter", label, "--format", "{{.Names}}")
    networks = docker("network", "ls", "--filter", label, "--format", "{{.Name}}")
    return [*containers.split(), *networks.split()]


def owned_browser_resources() -> list[str]:
    """Browser containers and networks THIS test process created and did not remove (another
    process may run Docker sessions at the same time; they carry another owner pid)."""
    owner = f"label=aica.owner.pid={os.getpid()}"
    found: list[str] = []
    for role in BROWSER_ROLES:
        role_label = f"label=aica.role={role}"
        found += docker(
            "ps", "-a", "--filter", owner, "--filter", role_label, "--format", "{{.Names}}"
        ).split()
        found += docker(
            "network", "ls", "--filter", owner, "--filter", role_label, "--format", "{{.Name}}"
        ).split()
    return found


def live_session_ids() -> set[str]:
    """Session ids of this process's running browser containers."""
    out = docker(
        "ps", "--filter", f"label=aica.owner.pid={os.getpid()}", "--filter",
        "label=aica.role=browser", "--format", '{{.Label "aica.session"}}',
    )  # fmt: skip
    return set(out.split())


# ---- credentials, artifacts, provider ---------------------------------------------------------


def unique_password() -> str:
    """A test-only password, different in every test (never a real credential)."""
    return f"e2e-only-{secrets.token_hex(10)}"


def credentials_file(tmp_path: Path, entries: dict[str, dict[str, Any]]) -> Path:
    """A credentials file as the worker requires it: mode 0600 in a directory only we can use."""
    folder = tmp_path / f"creds-{uuid.uuid4().hex[:6]}"
    folder.mkdir(mode=0o700)
    folder.chmod(0o700)
    path = folder / "browser-credentials.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as handle:
        json.dump({"credentials": entries}, handle)
    path.chmod(0o600)
    return path


def credential_store(
    tmp_path: Path, ref: str, *, host: str, password: str, port: int = APP_PORT
) -> CredentialStore:
    """One reference bound to host:port (plain http allowed: the test site has no TLS). The file
    is read through the real strict loader and deleted right after."""
    entry = {
        "username": "alice", "password": password, "hosts": [host], "ports": [port],
        "allow_http": True,
    }  # fmt: skip
    path = credentials_file(tmp_path, {ref: entry})
    try:
        return load_credentials(path)
    finally:
        path.unlink()


def artifact_service(root: Path) -> ArtifactService:
    return ArtifactService(LocalFilesystemArtifactStore(root, max_artifact_bytes=5_000_000))


class FailingArtifacts:
    """An artifact store that cannot store anything (S3 down, quota, permissions)."""

    def __init__(self) -> None:
        self.puts = 0

    async def put(self, scope: ArtifactScope, kind: ArtifactKind, content: bytes) -> ArtifactMeta:
        self.puts += 1
        raise OSError("artifact store unavailable")

    async def list(self, scope: ArtifactScope) -> list[ArtifactMeta]:
        return []

    async def get(self, scope: ArtifactScope, artifact_id: str) -> bytes:
        raise OSError("artifact store unavailable")

    async def meta(self, scope: ArtifactScope, artifact_id: str) -> ArtifactMeta:
        raise OSError("artifact store unavailable")

    async def exists(self, scope: ArtifactScope, artifact_id: str) -> bool:
        return False

    async def verify(self, scope: ArtifactScope, artifact_id: str) -> ArtifactMeta:
        raise OSError("artifact store unavailable")


def provider(
    *,
    credentials: CredentialStore | None = None,
    artifacts: Any = None,
    max_screenshots: int = 10,
) -> DockerBrowserProvider:
    """The production provider with the default platform policy (no extra denials)."""
    return DockerBrowserProvider(
        runner=SubprocessRunner(),
        image=IMAGE,
        limits=BrowserLimits(),
        policy=DestinationPolicy(),
        credentials=credentials,
        artifacts=artifacts,
        max_screenshots=max_screenshots,
    )


def browser_tools(
    port: BrowserPort,
    targets: Iterable[str],
    *,
    credentials: Iterable[str] = (),
    max_screenshots: int = 10,
) -> dict[str, Any]:
    """The agent's real browser tools for one phase run, by name."""
    tools = build_browser_tools(
        port,
        target_urls=list(targets),
        max_calls=60,
        navigation_timeout_ms=protocol.DEFAULT_NAVIGATION_TIMEOUT_MS,
        action_timeout_ms=protocol.DEFAULT_ACTION_TIMEOUT_MS,
        credentials=tuple(credentials),
        max_screenshots=max_screenshots,
    )
    return {t.name: t for t in tools}


async def use(tools: dict[str, Any], name: str, /, **args: Any) -> Any:
    return await tools[name].ainvoke(args)


def files_under(root: Path) -> list[Path]:
    return [p for p in root.rglob("*") if p.is_file()]


def bytes_under(root: Path) -> bytes:
    """Every byte stored under root (artifact blobs and metadata)."""
    out = b""
    for path in files_under(root):
        out += path.read_bytes()
    return out


class TraceRecorder(AsyncCallbackHandler):
    """Records everything a tracing backend would receive from a phase run: every model input
    and every tool input and output."""

    def __init__(self) -> None:
        self.events: list[str] = []

    async def on_chat_model_start(self, serialized: Any, messages: Any, **kwargs: Any) -> None:
        self.events.append(repr(messages))

    async def on_tool_start(self, serialized: Any, input_str: str, **kwargs: Any) -> None:
        self.events.append(input_str + repr(kwargs.get("inputs")))

    async def on_tool_end(self, output: Any, **kwargs: Any) -> None:
        self.events.append(repr(output))

    async def on_llm_end(self, response: Any, **kwargs: Any) -> None:
        self.events.append(repr(response))

    def text(self) -> str:
        return "\n".join(self.events)


# ---- a minimal PNG reader (no imaging library in the environment) --------------------------


def png_colours(png: bytes, *, rows: int = 400, step: int = 7) -> set[tuple[int, ...]]:
    """Distinct colours sampled from the first rows of an 8-bit RGB or RGBA, non-interlaced PNG."""
    assert png.startswith(PNG_SIGNATURE)
    pos, idat = 8, b""
    width = height = bpp = 0
    while pos < len(png):
        (length,) = struct.unpack(">I", png[pos : pos + 4])
        kind, body = png[pos + 4 : pos + 8], png[pos + 8 : pos + 8 + length]
        if kind == b"IHDR":
            width, height = struct.unpack(">II", body[:8])
            depth, colour, interlace = body[8], body[9], body[12]
            assert depth == 8 and colour in (2, 6) and interlace == 0, (depth, colour, interlace)
            bpp = 3 if colour == 2 else 4
        elif kind == b"IDAT":
            idat += body
        pos += 12 + length
    raw = zlib.decompress(idat)
    stride = width * bpp
    previous = bytearray(stride)
    colours: set[tuple[int, ...]] = set()
    for y in range(min(rows, height)):
        start = y * (stride + 1)
        filt, line = raw[start], bytearray(raw[start + 1 : start + 1 + stride])
        for x in range(stride):
            left = line[x - bpp] if x >= bpp else 0
            up = previous[x]
            corner = previous[x - bpp] if x >= bpp else 0
            if filt == 1:
                line[x] = (line[x] + left) & 0xFF
            elif filt == 2:
                line[x] = (line[x] + up) & 0xFF
            elif filt == 3:
                line[x] = (line[x] + (left + up) // 2) & 0xFF
            elif filt == 4:
                p = left + up - corner
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - corner)
                pred = left if pa <= pb and pa <= pc else up if pb <= pc else corner
                line[x] = (line[x] + pred) & 0xFF
        previous = line
        for x in range(0, width, step):
            colours.add(tuple(line[x * bpp : x * bpp + 3]))
    return colours


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")
