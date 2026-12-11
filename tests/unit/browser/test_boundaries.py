"""Slice-1 contracts: browser code stays out of the sandbox, the webhook and the agent package, the
pure modules are standard-library only, the proxy starts standalone, and Story text flows in."""

import ast
import shutil
import subprocess
import sys
from pathlib import Path

from ai_code_change_agent.application.jira.models import JiraIssue, JiraRichText
from ai_code_change_agent.application.jira.story import story_of
from ai_code_change_agent.domain.browser.targets import Outcome, UrlSource, extract_targets

SRC = Path(__file__).resolve().parents[3] / "src" / "ai_code_change_agent"
BROWSER_MODULES = (
    "ai_code_change_agent.domain.browser",
    "ai_code_change_agent.execution.docker.browser_proxy",
)


def imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
    return found


def uses_browser(path: Path) -> bool:
    return any(i.startswith(BROWSER_MODULES) for i in imports(path))


def test_the_code_sandbox_and_the_dependency_proxy_do_not_know_about_the_browser() -> None:
    for name in (
        "runtime.py", "sandbox.py", "dependencies.py", "resolver_network.py",
        "egress_proxy.py", "process.py", "metadata_verifier.py", "dependency_mount.py",
    ):  # fmt: skip
        assert not uses_browser(SRC / "execution" / "docker" / name), name
    assert "browser" not in (SRC / "execution" / "docker" / "egress_proxy.py").read_text().lower()


def test_the_webhook_path_and_the_agent_package_do_not_import_browser_code() -> None:
    for folder in ("ingress", "application/webhooks", "domain/webhooks", "persistence"):
        for path in (SRC / folder).rglob("*.py"):
            assert not uses_browser(path), path


def test_the_agent_package_sees_the_browser_only_through_the_port_and_the_url_rules() -> None:
    """S2138 slice 3: agents/ may use the pure URL validation (domain.browser.targets) and the
    application port; never the runtime, the session, Docker or the proxy."""
    allowed = {"ai_code_change_agent.domain.browser.targets"}
    banned = (
        *BROWSER_MODULES,
        "ai_code_change_agent.execution.browser",
        "ai_code_change_agent.composition",
    )
    for path in (SRC / "agents").rglob("*.py"):
        for name in imports(path) - allowed:
            assert not name.startswith(banned), (path, name)
    assert not any(
        i.startswith("ai_code_change_agent.domain.browser.destinations")
        for p in (SRC / "agents").rglob("*.py")
        for i in imports(p)
    )


def test_the_pure_modules_use_only_the_standard_library() -> None:
    stdlib = set(sys.stdlib_module_names)
    for name in ("destinations.py", "targets.py"):
        for module in imports(SRC / "domain" / "browser" / name):
            assert module.split(".")[0] in stdlib | {"ai_code_change_agent"}, (name, module)
    for module in imports(SRC / "domain" / "browser" / "destinations.py"):
        assert module.split(".")[0] in stdlib, module  # mounted alone into the proxy container


def test_the_proxy_script_starts_with_only_the_two_mounted_files(tmp_path: Path) -> None:
    docker_dir = SRC / "execution" / "docker"
    shutil.copy(docker_dir / "browser_proxy.py", tmp_path)
    shutil.copy(SRC / "domain" / "browser" / "destinations.py", tmp_path)
    # -S: no site-packages, so the package is NOT importable and the standalone import is used
    done = subprocess.run(  # noqa: S603 - the test interpreter, a copied script
        [sys.executable, "-S", "-B", str(tmp_path / "browser_proxy.py"), "--help"],
        capture_output=True, text=True, check=False, cwd=tmp_path, timeout=30,
    )  # fmt: skip
    assert done.returncode == 0 and "--deny-port" in done.stdout, done.stderr


def story(description: str | None) -> JiraIssue:
    text = None if description is None else JiraRichText(text=description)
    return JiraIssue(id="1", key="KAN-45", summary="Fix dashboard navigation", description=text)


def test_a_story_without_a_url_is_unchanged() -> None:
    parsed = story_of(
        story("The menu does not open when clicked.\nAcceptance criteria:\n- It opens")
    )
    result = extract_targets(
        description=parsed.description, acceptance_criteria=parsed.acceptance_criteria
    )
    assert result.outcome is Outcome.NONE and not result.targets and not result.rejected


def test_the_story_description_and_acceptance_criteria_feed_extraction() -> None:
    parsed = story_of(
        story(
            "Website: https://internal-dashboard.example.com\n"
            "Docs: https://wiki.example.com/dashboard\n"
            "Acceptance criteria:\n- Open https://internal-dashboard.example.com and click Menu\n"
        )
    )
    result = extract_targets(
        description=parsed.description, acceptance_criteria=parsed.acceptance_criteria
    )
    assert [t.url.url for t in result.targets] == ["https://internal-dashboard.example.com/"]
    assert set(result.targets[0].sources) == {UrlSource.DESCRIPTION, UrlSource.ACCEPTANCE_CRITERIA}
    assert [t.url.host for t in result.references] == ["wiki.example.com"]


BROWSER = SRC / "execution" / "browser"
DOCKER_DIR = SRC.parents[1] / "docker" / "browser"


def test_the_shipped_seccomp_profile_matches_the_pinned_hash() -> None:
    import hashlib

    from ai_code_change_agent.execution.browser import protocol

    assert hashlib.sha256((BROWSER / "seccomp_profile.json").read_bytes()).hexdigest() == (
        protocol.SECCOMP_SHA256
    )


def test_image_tag_playwright_pin_and_protocol_constants_agree() -> None:
    from ai_code_change_agent.execution.browser import protocol

    dockerfile = (DOCKER_DIR / "Dockerfile").read_text()
    from_line = next(line for line in dockerfile.splitlines() if line.startswith("FROM "))
    assert f":v{protocol.PLAYWRIGHT_VERSION}-" in from_line and "@sha256:" in from_line
    assert (
        f"playwright=={protocol.PLAYWRIGHT_VERSION}" in (DOCKER_DIR / "requirements.in").read_text()
    )
    assert (
        f"playwright=={protocol.PLAYWRIGHT_VERSION} "
        in (DOCKER_DIR / "requirements.txt").read_text()
    )
    assert protocol.DEFAULT_IMAGE in dockerfile  # the build command in the header names the tag
    assert "--require-hashes" in dockerfile and "latest" not in from_line


def test_the_runner_starts_with_only_the_two_mounted_files(tmp_path: Path) -> None:
    shutil.copy(BROWSER / "runner.py", tmp_path)
    shutil.copy(BROWSER / "protocol.py", tmp_path)
    done = subprocess.run(  # noqa: S603 - the test interpreter, a copied script
        [sys.executable, "-S", "-B", str(tmp_path / "runner.py"), "--help"],
        capture_output=True, text=True, check=False, cwd=tmp_path, timeout=30,
    )  # fmt: skip
    assert done.returncode == 0 and "--proxy" in done.stdout, done.stderr


def test_the_browser_package_is_confined_to_the_worker_and_the_container() -> None:
    for folder in ("agents", "ingress", "persistence", "application", "domain"):
        for path in (SRC / folder).rglob("*.py"):
            assert not any(
                i.startswith("ai_code_change_agent.execution.browser") for i in imports(path)
            ), path
