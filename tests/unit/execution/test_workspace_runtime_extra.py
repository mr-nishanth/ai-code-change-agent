"""Crash recovery: a re-run of the same attempt replaces the workspace its dead run left."""

import uuid
from pathlib import Path

import pytest

from ai_code_change_agent.application.workspaces.errors import WorkspaceExistsError
from tests.unit.execution.fakes import ListBaseline, make_runtime, spec


async def test_a_rerun_of_the_same_attempt_destroys_the_stale_workspace(tmp_path: Path) -> None:
    runtime, _ = make_runtime(tmp_path)
    attempt = uuid.uuid4()
    first = await runtime.create(spec(attempt), ListBaseline({"a.txt": b"a"}))
    with pytest.raises(WorkspaceExistsError):
        await runtime.create(spec(attempt), ListBaseline({"a.txt": b"a"}))
    assert await runtime.destroy_attempt_workspaces(uuid.uuid4()) == 0  # another attempt: untouched
    assert await runtime.destroy_attempt_workspaces(attempt) == 1
    second = await runtime.create(spec(attempt), ListBaseline({"a.txt": b"a"}))
    assert second.id != first.id


def _owner(runtime_dir: Path, **fields: object) -> None:
    import json

    metas = list(runtime_dir.glob("*/ws_*/meta.json"))
    assert len(metas) == 1
    data = json.loads(metas[0].read_text())
    data.update(fields)
    metas[0].write_text(json.dumps(data))


def _dead_pid() -> int:
    import subprocess
    import sys

    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    proc.wait()
    return proc.pid


async def test_startup_reaper_removes_only_workspaces_of_dead_owners(tmp_path: Path) -> None:
    import os
    import socket

    runtime, fake = make_runtime(tmp_path)
    live = await runtime.create(spec(uuid.uuid4()), ListBaseline({"a.txt": b"a"}))
    stray = tmp_path / "not-an-attempt"  # something else under the same directory: never touched
    stray.mkdir()
    (stray / "keep.txt").write_text("x")
    assert await runtime.reap_stale_workspaces() == 0  # this process owns it: alive
    assert runtime.tree_path(live).is_dir()

    dead = await runtime.create(spec(uuid.uuid4()), ListBaseline({"b.txt": b"b"}))
    dead_dir = runtime.tree_path(dead).parent
    meta = dead_dir / "meta.json"
    import json

    data = json.loads(meta.read_text())
    data.update(owner_host=socket.gethostname(), owner_pid=_dead_pid())
    meta.write_text(json.dumps(data))
    fake.containers = ["abcdef123456"]
    assert await runtime.reap_stale_workspaces() == 1
    assert not dead_dir.exists() and runtime.tree_path(live).is_dir()
    assert (stray / "keep.txt").exists()
    assert fake.removals(), "the sandbox containers of the dead owner are removed with it"
    assert (
        os.getpid()
        == json.loads((runtime.tree_path(live).parent / "meta.json").read_text())["owner_pid"]
    )


async def test_reaper_ignores_a_meta_json_whose_ids_differ_from_its_directory(
    tmp_path: Path,
) -> None:
    import json
    import shutil

    runtime, _ = make_runtime(tmp_path)
    a = await runtime.create(spec(uuid.uuid4()), ListBaseline({"a.txt": b"a"}))
    base = runtime.tree_path(a).parent
    # a copy of the live workspace: same meta.json (id and attempt id), different directory names
    copy = tmp_path / str(uuid.uuid4()) / ("ws_" + uuid.uuid4().hex)
    copy.parent.mkdir()
    shutil.copytree(base, copy)
    data = json.loads((copy / "meta.json").read_text())
    data.update(owner_host="some-other-host", owner_pid=1)
    (copy / "meta.json").write_text(json.dumps(data))
    assert await runtime.reap_stale_workspaces(max_age_seconds=-1) == 0
    assert base.is_dir() and copy.is_dir()  # nothing destroyed, neither the copy nor the original


async def test_reaper_keeps_an_old_workspace_whose_owner_is_alive_here(tmp_path: Path) -> None:
    runtime, _ = make_runtime(tmp_path)
    handle = await runtime.create(spec(uuid.uuid4()), ListBaseline({"a.txt": b"a"}))
    base = runtime.tree_path(handle).parent
    assert await runtime.reap_stale_workspaces(max_age_seconds=-1) == 0  # this pid is alive
    assert base.is_dir()
    import json
    import socket

    meta = base / "meta.json"
    data = json.loads(meta.read_text())
    data.update(owner_host=socket.gethostname(), owner_pid=_dead_pid())
    meta.write_text(json.dumps(data))
    assert await runtime.reap_stale_workspaces(max_age_seconds=10**9) == 1  # dead owner: reaped
    assert not base.exists()


async def test_startup_reaper_leaves_other_hosts_until_they_are_too_old(tmp_path: Path) -> None:
    runtime, _ = make_runtime(tmp_path)
    handle = await runtime.create(spec(uuid.uuid4()), ListBaseline({"a.txt": b"a"}))
    base = runtime.tree_path(handle).parent
    import json

    meta = base / "meta.json"
    data = json.loads(meta.read_text())
    data.update(owner_host="some-other-host", owner_pid=1)
    meta.write_text(json.dumps(data))
    assert await runtime.reap_stale_workspaces() == 0
    assert base.is_dir()
    assert await runtime.reap_stale_workspaces(max_age_seconds=-1) == 1  # older than the limit
    assert not base.exists()
