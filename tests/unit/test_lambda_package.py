"""The reproducible webhook Lambda ZIP builder (scripts/build_lambda_package.py), without network:
the deterministic writer, the secret-name guard, the site-packages filter and the module closure."""

import hashlib
import importlib.util
import stat
import sys
import zipfile
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "build_lambda_package.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("build_lambda_package", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


pkg = _load()


def _sources(tmp_path: Path) -> dict[str, Path]:
    files = {
        "b/mod.py": b"print('b')\n",
        "a/__init__.py": b"",
        "a/z.py": b"Z = 1\n" * 100,
        "top.py": b"T = 2\n",
    }
    out: dict[str, Path] = {}
    for name, content in files.items():
        path = tmp_path / "src" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        path.chmod(0o755)  # host modes must not leak into the archive
        out[name] = path
    return out


def test_same_input_written_twice_gives_identical_bytes(tmp_path: Path) -> None:
    sources = _sources(tmp_path)
    first, second = tmp_path / "one.zip", tmp_path / "two.zip"
    pkg.write_deterministic_zip(first, sources)
    pkg.write_deterministic_zip(second, sources)
    assert first.read_bytes() == second.read_bytes()


def test_input_order_does_not_change_the_bytes(tmp_path: Path) -> None:
    sources = _sources(tmp_path)
    reversed_sources = dict(reversed(list(sources.items())))
    first, second = tmp_path / "one.zip", tmp_path / "two.zip"
    pkg.write_deterministic_zip(first, sources)
    pkg.write_deterministic_zip(second, reversed_sources)
    assert (
        hashlib.sha256(first.read_bytes()).digest() == hashlib.sha256(second.read_bytes()).digest()
    )


def test_entries_are_sorted_with_fixed_timestamp_mode_and_compression(tmp_path: Path) -> None:
    out = tmp_path / "pkg.zip"
    pkg.write_deterministic_zip(out, _sources(tmp_path))
    with zipfile.ZipFile(out) as archive:
        infos = archive.infolist()
        assert [i.filename for i in infos] == ["a/__init__.py", "a/z.py", "b/mod.py", "top.py"]
        for info in infos:
            assert info.date_time == (1980, 1, 1, 0, 0, 0)
            assert info.external_attr >> 16 == stat.S_IFREG | 0o644
            assert info.create_system == 3
            assert info.compress_type == zipfile.ZIP_DEFLATED
        assert archive.read("top.py") == b"T = 2\n"


@pytest.mark.parametrize(
    "name",
    [
        ".env",
        "pkg/.env",
        ".env.local",
        "deploy/server.pem",
        "tls/private.key",
        "id_rsa",
        "x/id_rsa.pub",
    ],
)
def test_secret_name_guard_refuses(name: str) -> None:
    with pytest.raises(pkg.PackageError, match="secret"):
        pkg.check_no_secret_names(["ok/module.py", name])


def test_secret_name_guard_allows_ordinary_files_and_the_public_ca_bundle() -> None:
    pkg.check_no_secret_names(
        ["ai_code_change_agent/__init__.py", "keys.py", "envs/settings.py", "botocore/cacert.pem"]
    )


def test_site_files_skip_bytecode_and_console_scripts(tmp_path: Path) -> None:
    site = tmp_path / "site"
    for name in [
        "yaml/__init__.py",
        "yaml/__pycache__/__init__.cpython-312.pyc",
        "stray.pyc",
        "bin/dotenv",
        "yaml-6.0.dist-info/RECORD",
    ]:
        path = site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
    assert sorted(pkg.collect_site_files(site)) == ["yaml-6.0.dist-info/RECORD", "yaml/__init__.py"]


def test_module_closure_is_the_intake_path_only() -> None:
    modules = pkg.module_closure(pkg.HANDLER_MODULE, ROOT / "src")
    for expected in [
        "ai_code_change_agent.ingress.lambda_handler",
        "ai_code_change_agent.application.webhooks.receive",
        "ai_code_change_agent.integrations.jira.webhook",
        "ai_code_change_agent.persistence.dynamodb.webhook_repository",
    ]:
        assert expected in modules
    forbidden = ("agents", "orchestration", "execution", "providers")
    leaked = [m for m in modules if m.split(".")[1:2] and m.split(".")[1] in forbidden]
    assert leaked == []
    assert all(
        m == "ai_code_change_agent" or m.startswith("ai_code_change_agent.") for m in modules
    )


def test_application_files_include_every_parent_package_init() -> None:
    files = pkg.application_files(
        ["ai_code_change_agent.persistence.dynamodb.webhook_repository"], ROOT / "src"
    )
    assert sorted(files) == [
        "ai_code_change_agent/__init__.py",
        "ai_code_change_agent/persistence/__init__.py",
        "ai_code_change_agent/persistence/dynamodb/__init__.py",
        "ai_code_change_agent/persistence/dynamodb/webhook_repository.py",
    ]
