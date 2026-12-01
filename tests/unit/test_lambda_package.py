"""The reproducible webhook Lambda ZIP builder (scripts/build_lambda_package.py), without network:
the deterministic writer, RECORD clean-up, the secret-name guard, the site-packages filter, the
module closure and build_package/main over a fake dependency install."""

import hashlib
import json
import stat
import subprocess
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from scripts import build_lambda_package as pkg

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"


def _contents() -> dict[str, bytes]:
    return {
        "b/mod.py": b"print('b')\n",
        "a/__init__.py": b"",
        "a/z.py": b"Z = 1\n" * 100,
        "top.py": b"T = 2\n",
    }


def _tree(root: Path, files: dict[str, bytes]) -> Path:
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return root


# ---- deterministic writer ----------------------------------------------------------------------
def test_same_input_written_twice_gives_identical_bytes(tmp_path: Path) -> None:
    first, second = tmp_path / "one.zip", tmp_path / "two.zip"
    pkg.write_deterministic_zip(first, _contents())
    pkg.write_deterministic_zip(second, _contents())
    assert first.read_bytes() == second.read_bytes()


def test_input_order_does_not_change_the_bytes(tmp_path: Path) -> None:
    first, second = tmp_path / "one.zip", tmp_path / "two.zip"
    pkg.write_deterministic_zip(first, _contents())
    pkg.write_deterministic_zip(second, dict(reversed(list(_contents().items()))))
    assert first.read_bytes() == second.read_bytes()


def test_entries_are_sorted_with_fixed_timestamp_mode_and_compression(tmp_path: Path) -> None:
    out = tmp_path / "pkg.zip"
    pkg.write_deterministic_zip(out, _contents())
    with zipfile.ZipFile(out) as archive:
        infos = archive.infolist()
        assert [i.filename for i in infos] == ["a/__init__.py", "a/z.py", "b/mod.py", "top.py"]
        for info in infos:
            assert info.date_time == (1980, 1, 1, 0, 0, 0)
            assert info.external_attr >> 16 == stat.S_IFREG | 0o644
            assert info.create_system == 3
            assert info.compress_type == zipfile.ZIP_DEFLATED
        assert archive.read("top.py") == b"T = 2\n"


def test_archive_contents_ignore_host_file_modes(tmp_path: Path) -> None:
    site = _tree(tmp_path / "site", {"x.py": b"X = 1\n"})
    (site / "x.py").chmod(0o755)
    first, second = tmp_path / "one.zip", tmp_path / "two.zip"
    pkg.write_deterministic_zip(first, pkg.archive_contents({"x.py": site / "x.py"}))
    (site / "x.py").chmod(0o600)
    pkg.write_deterministic_zip(second, pkg.archive_contents({"x.py": site / "x.py"}))
    assert first.read_bytes() == second.read_bytes()


# ---- RECORD rows of console scripts ------------------------------------------------------------
RECORD = (
    b"../../bin/jp.py,sha256=aaa,1750\r\n"
    b"jmespath/__init__.py,sha256=bbb,281\r\n"
    b"bin/dotenv,sha256=ccc,350\n"
    b"jmespath-1.1.0.dist-info/RECORD,,\n"
)


def test_console_script_rows_are_dropped_and_the_rest_kept_byte_for_byte() -> None:
    assert pkg.strip_console_script_records(RECORD) == (
        b"jmespath/__init__.py,sha256=bbb,281\r\njmespath-1.1.0.dist-info/RECORD,,\n"
    )


def test_only_dist_info_records_are_rewritten(tmp_path: Path) -> None:
    site = _tree(
        tmp_path / "site",
        {"jmespath-1.1.0.dist-info/RECORD": RECORD, "notes/RECORD": RECORD},
    )
    contents = pkg.archive_contents(
        {name: site / name for name in ["jmespath-1.1.0.dist-info/RECORD", "notes/RECORD"]}
    )
    assert b"bin/" not in contents["jmespath-1.1.0.dist-info/RECORD"]
    assert contents["notes/RECORD"] == RECORD


# ---- secret-name guard and site filter ---------------------------------------------------------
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
    site = _tree(
        tmp_path / "site",
        dict.fromkeys(
            [
                "yaml/__init__.py",
                "yaml/__pycache__/__init__.cpython-312.pyc",
                "stray.pyc",
                "bin/dotenv",
                "yaml-6.0.dist-info/RECORD",
            ],
            b"x",
        ),
    )
    assert sorted(pkg.collect_site_files(site)) == ["yaml-6.0.dist-info/RECORD", "yaml/__init__.py"]


# ---- application module closure ----------------------------------------------------------------
FORBIDDEN = ("agents", "orchestration", "execution", "providers")


def test_module_closure_is_the_intake_path_only() -> None:
    modules = pkg.module_closure(pkg.HANDLER_MODULE, SRC)
    for expected in [
        "ai_code_change_agent.ingress.lambda_handler",
        "ai_code_change_agent.application.webhooks.receive",
        "ai_code_change_agent.integrations.jira.webhook",
        "ai_code_change_agent.persistence.dynamodb.webhook_repository",
    ]:
        assert expected in modules
    assert [m for m in modules if m.split(".")[1:2] and m.split(".")[1] in FORBIDDEN] == []
    assert all(
        m == "ai_code_change_agent" or m.startswith("ai_code_change_agent.") for m in modules
    )


# Imports the handler, wires the real intake service (its AWS clients are built, never called) over
# an in-memory repository, sends accepted, duplicate, ignored and rejected requests, and prints
# every application module loaded by then. Imports nothing from composition or the test modules.
INVOKE_PROBE = """
import json, sys
sys.path[:0] = [sys.argv[1], sys.argv[2]]
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.ingress.intake import build_webhook_service
from ai_code_change_agent.ingress.lambda_handler import WebhookHandler
from ai_code_change_agent.integrations.aws import AwsClients
from tests.support.apigw import http_api_event as event
from tests.support.jira import EVENT, ISSUE_TYPE, PROJECT, SECRET, body_bytes, headers
from tests.support.memory_repo import InMemoryWebhookRepository

s = Settings.model_validate({
    "app_env": "test",
    "jira_webhook_secret": SECRET,
    "jira_project_keys": PROJECT,
    "jira_story_issue_types": ISSUE_TYPE,
    "jira_webhook_event": EVENT,
})
service = build_webhook_service(s, AwsClients(s))
service._repository = InMemoryWebhookRepository()
handler = WebhookHandler(service, s)
statuses = []
for body, kw in [
    (body_bytes(), {}),
    (body_bytes(), {}),
    (body_bytes(project="ZZZ"), {"delivery_id": "d-2"}),
    (body_bytes(), {"signature": "sha256=" + "0" * 64}),
    (b"not json", {"delivery_id": "d-3"}),
]:
    statuses.append(handler(event(body, headers(body, **kw)), None)["statusCode"])
handler.close()
assert statuses == [200, 200, 200, 401, 400], statuses
print(json.dumps(sorted(m for m in sys.modules if m.startswith("ai_code_change_agent"))))
"""


def test_handling_requests_loads_no_module_outside_the_closure() -> None:
    completed = subprocess.run(  # noqa: S603 - this interpreter, fixed probe
        [sys.executable, "-c", INVOKE_PROBE, str(SRC), str(ROOT)],
        capture_output=True,
        check=True,
        text=True,
    )
    after_requests = set(json.loads(completed.stdout.splitlines()[-1]))
    assert "ai_code_change_agent.ingress.lambda_handler" in after_requests
    assert after_requests - set(pkg.module_closure(pkg.HANDLER_MODULE, SRC)) == set()


def test_application_files_include_every_parent_package_init() -> None:
    files = pkg.application_files(
        ["ai_code_change_agent.persistence.dynamodb.webhook_repository"], SRC
    )
    assert sorted(files) == [
        "ai_code_change_agent/__init__.py",
        "ai_code_change_agent/persistence/__init__.py",
        "ai_code_change_agent/persistence/dynamodb/__init__.py",
        "ai_code_change_agent/persistence/dynamodb/webhook_repository.py",
    ]


# ---- build_package and main over a fake dependency install -------------------------------------
SITE = {
    "yaml/__init__.py": b"Y = 1\n",
    "yaml/__pycache__/__init__.cpython-312.pyc": b"pyc",
    "bin/dotenv": b"#!/some/local/.venv/bin/python3\n",
    "dotenv-1.0.dist-info/RECORD": b"bin/dotenv,sha256=x,1\ndotenv/__init__.py,sha256=y,2\n",
}


@dataclass
class FakeInstall:
    """The site tree the fake dependency install writes, and the platforms it was asked for."""

    files: dict[str, bytes] = field(default_factory=lambda: dict(SITE))
    platforms: list[str] = field(default_factory=list)


@pytest.fixture
def fake_site(monkeypatch: pytest.MonkeyPatch) -> FakeInstall:
    fake = FakeInstall()

    def install(project_root: Path, platform: str, work: Path) -> Path:
        assert project_root == ROOT
        fake.platforms.append(platform)
        return _tree(work / "site", fake.files)

    monkeypatch.setattr(pkg, "_install_dependencies", install)
    return fake


def test_build_package_writes_the_merged_archive(fake_site: FakeInstall, tmp_path: Path) -> None:
    out = tmp_path / "out" / "webhook.zip"
    result = pkg.build_package(out, "x86_64")
    data = out.read_bytes()
    assert (result.path, result.size, result.sha256) == (
        out,
        len(data),
        hashlib.sha256(data).hexdigest(),
    )
    assert fake_site.platforms == ["x86_64-manylinux2014"]
    with zipfile.ZipFile(out) as archive:
        names = archive.namelist()
        assert result.file_count == len(names)
        assert "yaml/__init__.py" in names
        assert "ai_code_change_agent/ingress/lambda_handler.py" in names
        assert not any(n.startswith("bin/") or n.endswith(".pyc") for n in names)
        assert archive.read("dotenv-1.0.dist-info/RECORD") == b"dotenv/__init__.py,sha256=y,2\n"


def test_unsupported_architecture_is_refused(tmp_path: Path) -> None:
    with pytest.raises(pkg.PackageError, match="unsupported architecture"):
        pkg.build_package(tmp_path / "x.zip", "riscv64")


def test_dependency_shadowing_an_application_file_is_refused(
    fake_site: FakeInstall, tmp_path: Path
) -> None:
    fake_site.files["ai_code_change_agent/__init__.py"] = b""
    with pytest.raises(pkg.PackageError, match="collide"):
        pkg.build_package(tmp_path / "x.zip")
    assert not (tmp_path / "x.zip").exists()


def test_secret_guard_runs_on_the_merged_file_set(fake_site: FakeInstall, tmp_path: Path) -> None:
    fake_site.files["somepkg/.env"] = b"TOKEN=x\n"
    with pytest.raises(pkg.PackageError, match=r"somepkg/\.env"):
        pkg.build_package(tmp_path / "x.zip")
    assert not (tmp_path / "x.zip").exists()


def test_main_prints_the_result(
    fake_site: FakeInstall, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "webhook.zip"
    assert pkg.main(["--output", str(out)]) == 0
    printed = capsys.readouterr().out
    assert f"path: {out}" in printed
    assert f"sha256: {hashlib.sha256(out.read_bytes()).hexdigest()}" in printed
    assert fake_site.platforms == ["aarch64-manylinux2014"]


def test_main_reports_a_failed_build(
    fake_site: FakeInstall, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_site.files["id_rsa"] = b"key"
    assert pkg.main(["--output", str(tmp_path / "x.zip")]) == 1
    assert "build failed: refusing to package a secret-like file: id_rsa" in capsys.readouterr().err
