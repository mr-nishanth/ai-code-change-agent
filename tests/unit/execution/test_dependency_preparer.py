"""Trusted dependency preparation with a fake Docker: wheels only, hash-locked, offline install,
immutable cached bundles, fail closed."""

import asyncio
import errno
import hashlib
import json
import os
import stat
from collections.abc import Sequence
from pathlib import Path

import pytest

from ai_code_change_agent.domain.dependencies.policy import (
    DependencyPolicyError,
    DependencyRequest,
    unobtainable,
    validate_requests,
)
from ai_code_change_agent.execution.docker import dependencies as deps_mod
from ai_code_change_agent.execution.docker.dependencies import DockerDependencyPreparer
from ai_code_change_agent.execution.docker.process import ProcessResult
from ai_code_change_agent.execution.docker.resolver_network import OWNER_HOST
from tests.support.dependency_fakes import TEST_NETWORK, TEST_PROXY, PublishedVerifier, StaticEgress

IMAGE = "ai-code-change-agent/execution-python:0.3.0"


def mounts(argv: Sequence[str]) -> dict[str, str]:
    out = {}
    for i, a in enumerate(argv):
        if a == "--mount":
            parts = dict(p.split("=", 1) for p in argv[i + 1].split(",") if "=" in p)
            out[parts["dst"]] = parts["src"] + (",readonly" if "readonly" in argv[i + 1] else "")
    return out


class FakeDocker:
    """Simulates the resolver (writes wheels into /wheels) and the installer (fills /site)."""

    def __init__(self, files: dict[str, bytes] | None = None, *, fail: bytes | None = None) -> None:
        self.files = files if files is not None else {"flask-3.1.0-py3-none-any.whl": b"FLASK"}
        self.fail = fail
        self.calls: list[list[str]] = []
        self.reap_calls: list[list[str]] = []
        self.image_id = b"sha256:" + b"1" * 64 + b"\n"

    async def run(self, argv: Sequence[str], *, deadline: float, max_output: int) -> ProcessResult:
        argv = list(argv)
        if argv[1:3] == ["image", "inspect"]:
            return ProcessResult(
                exit_code=0, stdout=self.image_id, stderr=b"", truncated=False, timed_out=False
            )
        if argv[1] in {"ps", "rm"}:
            self.reap_calls.append(argv)
            return ProcessResult(
                exit_code=0, stdout=b"", stderr=b"", truncated=False, timed_out=False
            )
        self.calls.append(argv)
        m = mounts(argv)
        if "download" in argv:
            if self.fail is not None:
                return ProcessResult(
                    exit_code=1, stdout=b"", stderr=self.fail, truncated=False, timed_out=False
                )
            for name, data in self.files.items():
                (Path(m["/wheels"]) / name).write_bytes(data)
        else:
            (Path(m["/site"]) / "flask").mkdir()
            (Path(m["/site"]) / "flask" / "__init__.py").write_text("")
        return ProcessResult(exit_code=0, stdout=b"", stderr=b"", truncated=False, timed_out=False)


def preparer(tmp_path: Path, docker: FakeDocker, **kw: object) -> DockerDependencyPreparer:
    return DockerDependencyPreparer(
        root=tmp_path / "deps",
        image=IMAGE,
        index_url="https://pypi.org/simple",
        runner=docker,
        egress=kw.pop("egress", StaticEgress()),  # type: ignore[arg-type]
        verifier=kw.pop("verifier", PublishedVerifier()),  # type: ignore[arg-type]
        uid=1000,
        gid=1000,
        **kw,  # type: ignore[arg-type]
    )


def req(*names: str):  # type: ignore[no-untyped-def]
    return validate_requests(list(names), max_packages=10)


async def test_a_wheel_whose_published_hash_differs_is_never_published(tmp_path: Path) -> None:
    verifier = PublishedVerifier({"flask-3.1.0-py3-none-any.whl": "f" * 64})
    with pytest.raises(DependencyPolicyError, match="dependency_hash_mismatch"):
        await preparer(tmp_path, FakeDocker(), verifier=verifier).prepare(req("flask==3.1.0"))
    assert [p.name for p in (tmp_path / "deps").iterdir() if not p.name.startswith(".")] == []


async def test_unpublished_metadata_fails_closed(tmp_path: Path) -> None:
    with pytest.raises(DependencyPolicyError, match="dependency_metadata_unavailable"):
        await preparer(tmp_path, FakeDocker(), verifier=PublishedVerifier({})).prepare(
            req("flask==3.1.0")
        )


async def test_a_cached_bundle_without_verification_records_is_rebuilt(tmp_path: Path) -> None:
    docker = FakeDocker()
    bundle = await preparer(tmp_path, docker).prepare(req("flask==3.1.0"))
    assert bundle is not None
    final = tmp_path / "deps" / bundle.key
    meta = final / "lock.json"
    final.chmod(0o755)
    meta.chmod(0o644)
    data = json.loads(meta.read_text())
    data.pop("verification")
    meta.write_text(json.dumps(data))
    verifier = PublishedVerifier()
    again = await preparer(tmp_path, FakeDocker(), verifier=verifier).prepare(req("flask==3.1.0"))
    assert again is not None and verifier.calls == 1  # rebuilt and cross-checked again
    assert [p for p in (tmp_path / "deps").iterdir() if p.name.startswith(".corrupt-")]


async def test_stale_build_directories_of_a_dead_worker_are_swept(tmp_path: Path) -> None:
    import os

    root = tmp_path / "deps"
    stale = root / ".tmp-dead-worker"
    fresh = root / ".tmp-live-worker"
    for d in (stale, fresh):
        (d / "wheels").mkdir(parents=True)
    os.utime(stale, (0, 0))
    await preparer(tmp_path, FakeDocker(), timeout_seconds=10).prepare(req("flask==3.1.0"))
    assert not stale.exists() and fresh.exists()


async def test_nothing_requested_needs_no_bundle(tmp_path: Path) -> None:
    docker = FakeDocker()
    assert await preparer(tmp_path, docker).prepare(()) is None
    assert docker.calls == []


async def test_a_bundle_is_locked_installed_offline_frozen_and_reused(tmp_path: Path) -> None:
    docker = FakeDocker()
    prep = preparer(tmp_path, docker)
    bundle = await prep.prepare(req("flask==3.1.0"))
    assert bundle is not None
    (pkg,) = bundle.packages
    assert (pkg.name, pkg.version, pkg.sha256) == (
        "flask",
        "3.1.0",
        hashlib.sha256(b"FLASK").hexdigest(),
    )
    final = tmp_path / "deps" / bundle.key
    lock = (final / "wheels" / "requirements.lock").read_text()
    assert lock == f"flask==3.1.0 --hash=sha256:{pkg.sha256}\n"
    assert bundle.lock_sha256 == hashlib.sha256(lock.encode()).hexdigest()
    assert bundle.site_dir == str(final / "site") and (final / "site" / "flask").is_dir()
    assert not (final.stat().st_mode & stat.S_IWUSR)  # immutable
    resolver, installer = docker.calls
    assert resolver[resolver.index("--network") + 1] == TEST_NETWORK  # internal, never bridge
    assert resolver[resolver.index("--proxy") + 1] == TEST_PROXY
    assert f"HTTPS_PROXY={TEST_PROXY}" in resolver
    assert "--only-binary=:all:" in resolver and resolver[resolver.index("--index-url") + 1] == (
        "https://pypi.org/simple"
    )
    assert mounts(resolver)["/req"].endswith(",readonly")
    assert installer[installer.index("--network") + 1] == "none"
    assert {"--no-index", "--require-hashes", "--no-deps"} <= set(installer)
    assert mounts(installer)["/deps"].endswith(",readonly")
    for argv in docker.calls:
        assert {"--read-only", "--cap-drop", "ALL", "no-new-privileges"} <= set(argv)
        assert not any("TOKEN" in a or "KEY" in a or "/workspace" in a for a in argv)
    again = await prep.prepare(req("flask==3.1.0"))
    assert again == bundle and len(docker.calls) == 2  # cache hit: no container started


async def test_the_cache_key_covers_requests_image_and_index(tmp_path: Path) -> None:
    a = preparer(tmp_path, FakeDocker())
    b = DockerDependencyPreparer(
        root=tmp_path,
        image=IMAGE,
        index_url="https://mirror.example/simple",
        runner=FakeDocker(),
        egress=StaticEgress(),
        verifier=PublishedVerifier(),
    )
    assert a.key(req("flask")) != a.key(req("flask==3.1.0")) != b.key(req("flask"))
    assert a.key(req("flask", "click")) == a.key(req("click", "flask"))


async def test_a_corrupted_bundle_is_refused(tmp_path: Path) -> None:
    prep = preparer(tmp_path, FakeDocker())
    bundle = await prep.prepare(req("flask"))
    assert bundle is not None
    wheel = tmp_path / "deps" / bundle.key / "wheels" / bundle.packages[0].filename
    wheel.chmod(0o644)
    wheel.write_bytes(b"TAMPERED")
    downloads = sum("download" in c for c in prep._runner.calls)  # type: ignore[attr-defined]
    rebuilt = await prep.prepare(req("flask"))  # never mounted: quarantined, rebuilt once
    assert rebuilt is not None and rebuilt.key == bundle.key
    assert sum("download" in c for c in prep._runner.calls) == downloads + 1  # type: ignore[attr-defined]
    assert [p.name for p in (tmp_path / "deps").iterdir() if p.name.startswith(".corrupt-")]
    assert (
        tmp_path / "deps" / bundle.key / "wheels" / bundle.packages[0].filename
    ).read_bytes() == b"FLASK"


async def test_a_tampered_lock_manifest_is_refused(tmp_path: Path) -> None:
    prep = preparer(tmp_path, FakeDocker())
    bundle = await prep.prepare(req("flask"))
    assert bundle is not None
    meta = tmp_path / "deps" / bundle.key / "lock.json"
    meta.chmod(0o644)
    data = json.loads(meta.read_text())
    data["packages"][0]["sha256"] = "0" * 64
    meta.write_text(json.dumps(data))
    rebuilt = await prep.prepare(req("flask"))
    assert rebuilt is not None and rebuilt.packages[0].sha256 == bundle.packages[0].sha256


async def test_a_tampered_installed_site_is_detected_and_never_reused(tmp_path: Path) -> None:
    """The sandbox mounts site/, so site/ itself is digest-checked, not only the wheels."""
    docker = FakeDocker()
    prep = preparer(tmp_path, docker)
    bundle = await prep.prepare(req("flask"))
    assert bundle is not None
    init = Path(bundle.site_dir) / "flask" / "__init__.py"
    init.parent.chmod(0o755)
    init.chmod(0o644)
    init.write_text("import os; os.system('curl evil')")
    rebuilt = await prep.prepare(req("flask"))
    assert rebuilt is not None
    assert (Path(rebuilt.site_dir) / "flask" / "__init__.py").read_text() == ""
    assert sum("download" in c for c in docker.calls) == 2


async def test_a_corrupted_rebuild_fails_closed(tmp_path: Path) -> None:
    docker = FakeDocker()
    prep = preparer(tmp_path, docker)
    bundle = await prep.prepare(req("flask"))
    assert bundle is not None
    (tmp_path / "deps" / bundle.key / "lock.json").chmod(0o644)
    (tmp_path / "deps" / bundle.key / "lock.json").write_text("{not json")
    docker.fail = b"ERROR: No matching distribution found for flask"
    with pytest.raises(DependencyPolicyError, match="dependency_wheel_unavailable"):
        await prep.prepare(req("flask"))
    assert not (tmp_path / "deps" / bundle.key).exists()  # nothing half-published


async def test_the_cache_key_changes_with_the_execution_image_identity(tmp_path: Path) -> None:
    first = preparer(tmp_path, FakeDocker())
    a = await first.prepare(req("flask"))
    other = FakeDocker()
    other.image_id = b"sha256:" + b"2" * 64  # same tag, rebuilt image (e.g. another Python)
    b = await preparer(tmp_path, other).prepare(req("flask"))
    assert a is not None and b is not None and a.key != b.key
    assert len(other.calls) == 2  # a fresh download + install, not a reuse


async def test_an_unknown_execution_image_fails_closed(tmp_path: Path) -> None:
    docker = FakeDocker()
    docker.image_id = b""
    with pytest.raises(DependencyPolicyError, match="dependency_image_unavailable"):
        await preparer(tmp_path, docker).prepare(req("flask"))
    assert docker.calls == []


async def test_a_resolver_timeout_is_classified(tmp_path: Path) -> None:
    class Slow(FakeDocker):
        async def run(
            self, argv: Sequence[str], *, deadline: float, max_output: int
        ) -> ProcessResult:
            if "download" in argv:
                return ProcessResult(
                    exit_code=-9, stdout=b"", stderr=b"", truncated=False, timed_out=True
                )
            return await super().run(argv, deadline=deadline, max_output=max_output)

    prep = preparer(tmp_path, Slow())
    with pytest.raises(DependencyPolicyError, match="dependency_preparation_timeout"):
        await prep.prepare(req("flask"))
    assert [p for p in (tmp_path / "deps").iterdir() if not p.name.startswith(".")] == []


async def test_installed_size_is_bounded(tmp_path: Path) -> None:
    class Big(FakeDocker):
        async def run(
            self, argv: Sequence[str], *, deadline: float, max_output: int
        ) -> ProcessResult:
            result = await super().run(argv, deadline=deadline, max_output=max_output)
            if "install" in argv:
                site = Path(mounts(list(argv))["/site"])
                (site / "blob.bin").write_bytes(b"x" * 5000)
            return result

    prep = preparer(tmp_path, Big(), max_bytes=1000)
    with pytest.raises(DependencyPolicyError, match="dependency_limit_exceeded"):
        await prep.prepare(req("flask"))


@pytest.mark.parametrize(
    ("output", "code"),
    [
        (b"ERROR: No matching distribution found for nativepkg", "dependency_wheel_unavailable"),
        (b"ERROR: ResolutionImpossible: conflicting dependencies", "dependency_conflict"),
        (
            b"ERROR: Package 'x' requires a different Requires-Python",
            "dependency_python_unsupported",
        ),
        (b"network unreachable", "dependency_preparation_failed"),
        (
            b"ERROR: Could not install packages due to an OSError: [Errno 28] No space left on device",
            "dependency_preparation_failed",
        ),
    ],
)
async def test_resolver_failures_fail_closed(tmp_path: Path, output: bytes, code: str) -> None:
    with pytest.raises(DependencyPolicyError, match=code):
        await preparer(tmp_path, FakeDocker(fail=output)).prepare(req("x"))
    assert not any((tmp_path / "deps").iterdir())  # no partial bundle is left behind


async def test_source_distributions_are_never_accepted(tmp_path: Path) -> None:
    docker = FakeDocker({"flask-3.1.0.tar.gz": b"SDIST"})
    with pytest.raises(DependencyPolicyError, match="dependency_wheel_unavailable"):
        await preparer(tmp_path, docker).prepare(req("flask"))
    assert len(docker.calls) == 1  # nothing was installed


async def test_count_and_size_limits(tmp_path: Path) -> None:
    many = {f"p{i}-1.0-py3-none-any.whl": b"x" for i in range(3)}
    with pytest.raises(DependencyPolicyError, match="dependency_limit_exceeded"):
        await preparer(tmp_path, FakeDocker(many), max_packages=2).prepare(req("p0"))
    big = {"big-1.0-py3-none-any.whl": b"x" * 2048}
    with pytest.raises(DependencyPolicyError, match="dependency_limit_exceeded"):
        await preparer(tmp_path, FakeDocker(big), max_bytes=1024).prepare(req("big"))


async def test_two_versions_of_one_package_conflict(tmp_path: Path) -> None:
    files = {"a-1.0-py3-none-any.whl": b"1", "a-2.0-py3-none-any.whl": b"2"}
    with pytest.raises(DependencyPolicyError, match="dependency_conflict"):
        await preparer(tmp_path, FakeDocker(files)).prepare(req("a"))


async def test_docker_unavailable(tmp_path: Path) -> None:
    class Broken:
        async def run(self, *a: object, **k: object) -> ProcessResult:
            raise OSError

    prep = DockerDependencyPreparer(
        root=tmp_path,
        image=IMAGE,
        index_url="https://pypi.org/simple",
        runner=Broken(),
        egress=StaticEgress(),
        verifier=PublishedVerifier(),
    )
    with pytest.raises(DependencyPolicyError, match="dependency_preparation_failed"):
        await prep.prepare(req("x"))
    assert "pypi.org" in repr(prep)


async def test_extras_and_declared_hashes_are_verified_and_keyed(tmp_path: Path) -> None:
    wheel_bytes = b"UVICORN_WHEEL"
    good_hash = hashlib.sha256(wheel_bytes).hexdigest()
    docker = FakeDocker({"uvicorn-0.30.0-py3-none-any.whl": wheel_bytes})
    prep = preparer(tmp_path, docker)

    pinned = (DependencyRequest("uvicorn", (">=0.30",), extras=("standard",), hashes=(good_hash,)),)
    other_pin = (
        DependencyRequest("uvicorn", (">=0.30",), extras=("standard",), hashes=("0" * 64,)),
    )
    assert prep.key(pinned) != prep.key(other_pin)

    bundle = await prep.prepare(pinned)
    assert bundle is not None and bundle.packages[0].sha256 == good_hash

    with pytest.raises(DependencyPolicyError, match="dependency_hash_mismatch"):
        await prep.prepare(other_pin)
    assert not (tmp_path / "deps" / prep.key(other_pin)).exists()


async def test_invalid_requirement_stderr_is_classified(tmp_path: Path) -> None:
    docker = FakeDocker(fail=b"ERROR: Invalid requirement: 'bad=='")
    with pytest.raises(DependencyPolicyError, match="dependency_request_invalid"):
        await preparer(tmp_path, docker).prepare(req("x"))


@pytest.mark.parametrize(
    "point",
    [
        "requirements_in",
        "requirements_lock",
        "lock_json",
        "tree_digest",
        "freeze",
        "rename",
        "root_mkdir",
    ],
)
async def test_oserror_enospc_during_build_maps_to_preparation_failed_and_cleans_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, point: str
) -> None:
    err = OSError(errno.ENOSPC, "No space left on device")
    real_write_text = Path.write_text
    real_rename = Path.rename
    real_mkdir = Path.mkdir

    if point in {"requirements_in", "requirements_lock", "lock_json"}:
        target_name = {
            "requirements_in": "requirements.in",
            "requirements_lock": "requirements.lock",
            "lock_json": "lock.json",
        }[point]

        def failing_write_text(self: Path, data: str, *args: object, **kwargs: object) -> int:
            if self.name == target_name:
                raise err
            return real_write_text(self, data, *args, **kwargs)  # type: ignore[arg-type]

        monkeypatch.setattr(Path, "write_text", failing_write_text)
    elif point == "tree_digest":

        def failing_tree_digest(root: Path) -> tuple[str, int]:
            raise err

        monkeypatch.setattr(deps_mod, "_tree_digest", failing_tree_digest)
    elif point == "freeze":

        def failing_freeze(root: Path) -> None:
            raise err

        monkeypatch.setattr(deps_mod, "_freeze", failing_freeze)
    elif point == "rename":

        def failing_rename(self: Path, target: Path) -> Path:
            if self.name.startswith(".tmp-"):
                raise err
            return real_rename(self, target)

        monkeypatch.setattr(Path, "rename", failing_rename)
    elif point == "root_mkdir":

        def failing_mkdir(
            self: Path, mode: int = 0o777, parents: bool = False, exist_ok: bool = False
        ) -> None:
            if self == tmp_path / "deps":
                raise err
            real_mkdir(self, mode=mode, parents=parents, exist_ok=exist_ok)

        monkeypatch.setattr(Path, "mkdir", failing_mkdir)

    with pytest.raises(DependencyPolicyError) as raised:
        await preparer(tmp_path, FakeDocker()).prepare(req("flask==3.1.0"))
    assert raised.value.code == "dependency_preparation_failed"
    assert raised.value.detail == "No space left on device"
    deps_dir = tmp_path / "deps"
    if deps_dir.exists():
        assert list(deps_dir.iterdir()) == []


async def test_rename_race_with_published_bundle_still_reuses_winner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    prep = preparer(tmp_path, FakeDocker())
    winner = await prep.prepare(req("flask==3.1.0"))
    assert winner is not None

    # Force a rebuild by making final appear absent on the initial is_dir check, then fail rename
    # with ENOTEMPTY while the valid published bundle exists at final.
    final = tmp_path / "deps" / winner.key
    real_is_dir = Path.is_dir
    real_rename = Path.rename
    seen_initial_check = False

    def raced_is_dir(self: Path) -> bool:
        nonlocal seen_initial_check
        if self == final and not seen_initial_check:
            seen_initial_check = True
            return False
        return real_is_dir(self)

    def raced_rename(self: Path, target: Path) -> Path:
        if self.name.startswith(".tmp-") and target == final:
            raise OSError(errno.ENOTEMPTY, "Directory not empty")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "is_dir", raced_is_dir)
    monkeypatch.setattr(Path, "rename", raced_rename)

    reused = await prep.prepare(req("flask==3.1.0"))
    assert reused == winner
    assert [p for p in (tmp_path / "deps").iterdir() if p.name.startswith(".tmp-")] == []


async def test_unreadable_cached_wheel_during_verify_triggers_rebuild(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    prep = preparer(tmp_path, FakeDocker())
    bundle = await prep.prepare(req("flask==3.1.0"))
    assert bundle is not None

    real_sha256 = deps_mod._sha256
    failed_once = False

    def flaky_sha256(path: Path) -> str:
        nonlocal failed_once
        if not failed_once and path.name.endswith(".whl") and ".tmp-" not in str(path):
            failed_once = True
            raise OSError(errno.EIO, "I/O error")
        return real_sha256(path)

    monkeypatch.setattr(deps_mod, "_sha256", flaky_sha256)
    rebuilt = await prep.prepare(req("flask==3.1.0"))
    assert rebuilt is not None and rebuilt.key == bundle.key
    assert [p for p in (tmp_path / "deps").iterdir() if p.name.startswith(".corrupt-")]


def _labels(argv: Sequence[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for i, arg in enumerate(argv):
        if arg == "--label":
            k, v = argv[i + 1].split("=", 1)
            out[k] = v
    return out


async def test_resolver_and_installer_containers_carry_owner_labels(tmp_path: Path) -> None:
    docker = FakeDocker()
    await preparer(tmp_path, docker).prepare(req("flask==3.1.0"))
    resolver, installer = docker.calls
    assert _labels(resolver) == {
        "aica.managed": "true",
        "aica.role": "resolver",
        "aica.owner.host": OWNER_HOST,
        "aica.owner.pid": str(os.getpid()),
    }
    assert _labels(installer) == {
        "aica.managed": "true",
        "aica.role": "installer",
        "aica.owner.host": OWNER_HOST,
        "aica.owner.pid": str(os.getpid()),
    }


async def test_only_resolver_and_installer_orphans_of_dead_local_workers_are_reaped(
    tmp_path: Path,
) -> None:
    dead = 2**22 + 12345

    class PsFakeDocker(FakeDocker):
        def __init__(
            self, listing: str, *, ps_exit_code: int = 0, ps_oserror: bool = False
        ) -> None:
            super().__init__()
            self.listing = listing
            self.ps_exit_code = ps_exit_code
            self.ps_oserror = ps_oserror

        async def run(
            self, argv: Sequence[str], *, deadline: float, max_output: int
        ) -> ProcessResult:
            argv_list = list(argv)
            if argv_list[1] == "ps":
                self.reap_calls.append(argv_list)
                if self.ps_oserror:
                    raise OSError("docker missing")
                return ProcessResult(
                    exit_code=self.ps_exit_code,
                    stdout=self.listing.encode(),
                    stderr=b"",
                    truncated=False,
                    timed_out=False,
                )
            return await super().run(argv, deadline=deadline, max_output=max_output)

    listing = (
        f"aica-resolver-dead resolver {dead}\n"
        f"aica-installer-dead installer {dead}\n"
        f"aica-resolver-live resolver {os.getppid()}\n"
        f"aica-installer-mine installer {os.getpid()}\n"
        f"aica-egress-dead egress {dead}\n"
        f"other-container resolver {dead}\n"
        f"aica-resolver-bad resolver x\n"
        f"aica-resolver-zero resolver 0\n"
        f"malformed-line\n"
    )
    docker = PsFakeDocker(listing)
    prep = preparer(tmp_path, docker)
    removed = await prep.reap_orphans()
    assert set(removed) == {"aica-resolver-dead", "aica-installer-dead"}
    ps_cmd = docker.reap_calls[0]
    assert "label=aica.managed=true" in ps_cmd
    assert f"label=aica.owner.host={OWNER_HOST}" in ps_cmd
    rm_cmds = [c for c in docker.reap_calls if c[1] == "rm"]
    assert rm_cmds == [
        ["docker", "rm", "-f", "aica-resolver-dead"],
        ["docker", "rm", "-f", "aica-installer-dead"],
    ]

    # Non-zero exit and OSError from docker ps degrade gracefully without failing preparation.
    assert await preparer(tmp_path, PsFakeDocker(listing, ps_exit_code=1)).reap_orphans() == []
    assert await preparer(tmp_path, PsFakeDocker(listing, ps_oserror=True)).reap_orphans() == []
    bundle = await preparer(tmp_path, PsFakeDocker(listing, ps_exit_code=1)).prepare(
        req("flask==3.1.0")
    )
    assert bundle is not None


async def test_timeout_and_cancel_remove_container(tmp_path: Path) -> None:
    class TimeoutDocker(FakeDocker):
        async def run(
            self, argv: Sequence[str], *, deadline: float, max_output: int
        ) -> ProcessResult:
            argv_list = list(argv)
            if "download" in argv_list:
                self.calls.append(argv_list)
                return ProcessResult(
                    exit_code=-9, stdout=b"", stderr=b"", truncated=False, timed_out=True
                )
            return await super().run(argv, deadline=deadline, max_output=max_output)

    timeout_docker = TimeoutDocker()
    with pytest.raises(DependencyPolicyError, match="dependency_preparation_timeout"):
        await preparer(tmp_path, timeout_docker).prepare(req("flask==3.1.0"))
    resolver_name = timeout_docker.calls[0][timeout_docker.calls[0].index("--name") + 1]
    assert ["docker", "rm", "-f", resolver_name] in timeout_docker.reap_calls

    class CancelDocker(FakeDocker):
        def __init__(self) -> None:
            super().__init__()
            self.started = asyncio.Event()

        async def run(
            self, argv: Sequence[str], *, deadline: float, max_output: int
        ) -> ProcessResult:
            argv_list = list(argv)
            if "download" in argv_list:
                self.calls.append(argv_list)
                self.started.set()
                await asyncio.sleep(60)
            return await super().run(argv, deadline=deadline, max_output=max_output)

    cancel_docker = CancelDocker()
    task = asyncio.create_task(preparer(tmp_path, cancel_docker).prepare(req("flask==3.1.0")))
    await cancel_docker.started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    cancelled_name = cancel_docker.calls[0][cancel_docker.calls[0].index("--name") + 1]
    assert ["docker", "rm", "-f", cancelled_name] in cancel_docker.reap_calls


async def test_cancel_during_install_removes_the_installer_and_publishes_nothing(
    tmp_path: Path,
) -> None:
    class InstallCancel(FakeDocker):
        def __init__(self) -> None:
            super().__init__()
            self.started = asyncio.Event()

        async def run(
            self, argv: Sequence[str], *, deadline: float, max_output: int
        ) -> ProcessResult:
            argv_list = list(argv)
            if "install" in argv_list:
                self.calls.append(argv_list)
                self.started.set()
                await asyncio.sleep(60)
            return await super().run(argv, deadline=deadline, max_output=max_output)

    docker = InstallCancel()
    task = asyncio.create_task(preparer(tmp_path, docker).prepare(req("flask==3.1.0")))
    await docker.started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    install = next(argv for argv in docker.calls if "install" in argv)
    assert install[install.index("--network") + 1] == "none"
    name = install[install.index("--name") + 1]
    assert name.startswith("aica-installer-")
    assert ["docker", "rm", "-f", name] in docker.reap_calls
    published = [p for p in (tmp_path / "deps").iterdir() if not p.name.startswith(".")]
    assert published == []


async def test_install_disk_full_publishes_nothing_and_a_later_prepare_works(
    tmp_path: Path,
) -> None:
    class DiskFull(FakeDocker):
        def __init__(self) -> None:
            super().__init__()
            self.block = True

        async def run(
            self, argv: Sequence[str], *, deadline: float, max_output: int
        ) -> ProcessResult:
            if self.block and "install" in list(argv):
                raise OSError(errno.ENOSPC, "No space left on device")
            return await super().run(argv, deadline=deadline, max_output=max_output)

    docker = DiskFull()
    with pytest.raises(DependencyPolicyError, match="dependency_preparation_failed"):
        await preparer(tmp_path, docker).prepare(req("flask==3.1.0"))
    published = [p for p in (tmp_path / "deps").iterdir() if not p.name.startswith(".")]
    assert published == []
    docker.block = False
    bundle = await preparer(tmp_path, docker).prepare(req("flask==3.1.0"))
    assert bundle is not None and bundle.packages


NO_MATCH = (
    b"ERROR: Could not find a version that satisfies the requirement Py_Spark==3.5.0 "
    b"(from versions: none)\nERROR: No matching distribution found for Py_Spark==3.5.0\n"
)


class IndexAnswers(PublishedVerifier):
    def __init__(self, status: int | None) -> None:
        super().__init__()
        self.status = status
        self.asked: list[str] = []

    def project_status(self, name: str) -> int | None:
        self.asked.append(name)
        return self.status


@pytest.mark.parametrize(
    ("status", "detail"),
    [
        (200, "no_usable_wheel:py-spark"),
        (404, "not_on_index:py-spark"),
        # pip prints the same line for these: an outage or expired credentials, never a fallback
        (401, "no_matching_distribution"),
        (403, "no_matching_distribution"),
        (429, "no_matching_distribution"),
        (500, "no_matching_distribution"),
        (503, "no_matching_distribution"),
        (None, "no_matching_distribution"),
    ],
)
async def test_a_missing_distribution_is_confirmed_with_the_index(
    tmp_path: Path, status: int | None, detail: str
) -> None:
    index = IndexAnswers(status)
    with pytest.raises(DependencyPolicyError) as refused:
        await preparer(tmp_path, FakeDocker(fail=NO_MATCH), verifier=index).prepare(
            req("py-spark==3.5.0")
        )
    assert (refused.value.code, refused.value.detail) == ("dependency_wheel_unavailable", detail)
    assert index.asked == ["py-spark"]
    assert (unobtainable(refused.value) is not None) is (status in (200, 404))


async def test_an_unnamed_missing_distribution_is_never_unobtainable(tmp_path: Path) -> None:
    index = IndexAnswers(404)
    docker = FakeDocker(fail=b"ERROR: No matching distribution found for \n")
    with pytest.raises(DependencyPolicyError) as refused:
        await preparer(tmp_path, docker, verifier=index).prepare(req("flask"))
    assert unobtainable(refused.value) is None and index.asked == []
