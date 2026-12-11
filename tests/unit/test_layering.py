"""Layering and boundary rules of the product code (generic, not tied to one feature)."""

import ast
import re
from pathlib import Path

from ai_code_change_agent.application.git_providers.ports import RepositoryAccess

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "ai_code_change_agent"


def imports(path: Path) -> set[str]:
    out: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            out.add(node.module)
    return out


def test_domain_and_application_are_framework_and_orm_free() -> None:
    banned = {
        "sqlalchemy",
        "fastapi",
        "starlette",
        "httpx",
        "psycopg",
        "alembic",
        "boto3",
        "langchain",
        "langgraph",
    }
    for layer in ("domain", "application"):
        for f in (SRC / layer).rglob("*.py"):
            assert not {i.split(".")[0] for i in imports(f)} & banned, f


def test_application_never_imports_adapters_or_cli() -> None:
    for f in (SRC / "application").rglob("*.py"):
        for name in imports(f):
            assert not name.startswith(
                (
                    "ai_code_change_agent.persistence",
                    "ai_code_change_agent.integrations",
                    "ai_code_change_agent.ingress",
                    "ai_code_change_agent.cli",
                )
            ), (f, name)


def test_no_git_host_sdks_and_no_provider_names_in_shared_code() -> None:
    sdk = re.compile(r"^(github|gitlab|bitbucket|pygithub|dulwich|git|pygit2)(\.|$)", re.IGNORECASE)
    for f in SRC.rglob("*.py"):
        assert not [i for i in imports(f) if sdk.match(i)], f
    for layer in ("domain", "application"):
        for f in (SRC / layer).rglob("*.py"):
            for node in ast.walk(ast.parse(f.read_text())):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    assert not re.search(
                        r"\b(github|gitlab|bitbucket)\b", node.value, re.IGNORECASE
                    ), (
                        f,
                        node.value,
                    )


def test_git_provider_contract_is_minimal() -> None:
    members = {m for m in dir(RepositoryAccess) if not m.startswith("_")}
    assert members == {"read_repository"}
    banned = ("clone", "checkout", "branch", "commit", "push", "pull", "merge", "fetch")
    assert not [m for m in members if any(b in m for b in banned)]


def test_no_process_execution_or_shell_in_product_code() -> None:
    for f in SRC.rglob("*.py"):
        if "migrations" in f.parts:
            continue
        names = imports(f)
        if f.parent.name == "docker" and f.parent.parent.name == "execution":
            continue  # the controlled execution boundary: fixed docker argv only (own tests)
        if "acceptance" in f.parts:
            # Operator gate runner: catalog argv only. shell is still banned.
            text = f.read_text()
            assert (
                "os.system" not in text and "shell=True" not in text and "os.popen" not in text
            ), f
            continue
        assert not names & {"subprocess", "pty", "multiprocessing"}, f
        text = f.read_text()
        assert "os.system" not in text and "shell=True" not in text and "os.popen" not in text, f


def test_no_admin_http_routes_exist() -> None:
    """The only HTTP ingress is the webhook Lambda handler: no web app package, and the webhook
    handler never resolves repositories (the worker does, after intake)."""
    assert not (SRC / "api").exists() and not (SRC / "main.py").exists()
    for f in (SRC / "ingress").rglob("*.py"):
        assert not [i for i in imports(f) if "application.repositories" in i], f


def test_no_vendor_centric_names_in_repository_code() -> None:
    pattern = re.compile(r"vendor", re.IGNORECASE)
    for sub in (
        "domain/repositories",
        "application/repositories",
        "application/git_providers",
        "cli",
    ):
        target = SRC / sub
        files = [target] if target.is_file() else list(target.rglob("*.py"))
        for f in files:
            assert not pattern.search(f.read_text()), f


def test_secrets_are_not_modelled_as_item_attributes() -> None:
    """No attribute the stores that persist a repository target (attempts, multi-repository
    children) write or read is named like a secret: the target is stored, the token never is."""
    banned = re.compile(r"token|password|secret|credential|private_key|api_key", re.IGNORECASE)
    names = {
        node.value
        for store in ("change_store.py", "multirepo_store.py")
        for node in ast.walk(ast.parse((SRC / "persistence" / "dynamodb" / store).read_text()))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    assert "repository_target" in names  # the stores do write attribute names as literals
    assert not {n for n in names if banned.search(n)}
