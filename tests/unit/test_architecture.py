"""Architecture guards for the 1 workflow + 1 Deep Agent + 1 validation engine design."""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "ai_code_change_agent"
ROOT = SRC.parents[1]


def imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
    return found


def files(*parts: str) -> list[Path]:
    return sorted(p for p in SRC.joinpath(*parts).rglob("*.py"))


def where(root_module: str) -> set[str]:
    return {
        str(p.relative_to(SRC))
        for p in files()
        if any(i == root_module or i.startswith(root_module + ".") for i in imports(p))
    }


def test_sdk_imports_are_confined() -> None:
    assert where("deepagents") <= {"agents/coding/agent.py", "execution/docker/sandbox.py"}
    assert where("langchain_anthropic") == {"providers/llm/factory.py"}
    assert where("langchain_aws") <= {"providers/llm/factory.py"}
    for sdk in ("boto3", "botocore"):
        outside = {
            p
            for p in where(sdk)
            if not p.startswith(("integrations/aws/", "persistence/dynamodb/"))
        }
        assert outside <= {"providers/llm/factory.py"}, sdk
    assert where("langgraph_checkpoint_aws") <= {"orchestration/langgraph/checkpointer.py"}
    assert {p for p in where("langgraph") if not p.startswith("orchestration/")} <= {
        "agents/coding/agent.py"
    }
    # GitHub authenticates with a fine-grained PAT: no App JWT, no private key, no crypto SDK.
    assert where("jwt") | where("cryptography") == set()


def test_nothing_imports_a_sql_driver_orm_or_migration_tool() -> None:
    """DynamoDB is the only application database: no path to PostgreSQL in src or scripts."""
    banned = (
        "sqlalchemy",
        "psycopg",
        "psycopg2",
        "asyncpg",
        "alembic",
        "langgraph.checkpoint.postgres",
    )
    sources = [*files(), *(ROOT / "scripts").glob("*.py")]
    assert len(sources) > 50 and any(p.parent.name == "scripts" for p in sources)
    for p in sources:
        for name in imports(p):
            assert not any(name == b or name.startswith(b + ".") for b in banned), (p, name)


def test_there_is_exactly_one_agent_and_it_holds_no_credentials() -> None:
    agent_files = files("agents")
    assert {p.parent.name for p in agent_files if p.name == "agent.py"} == {"coding"}
    for p in agent_files:
        for name in imports(p):
            assert not name.startswith(
                (
                    "ai_code_change_agent.integrations",
                    "ai_code_change_agent.persistence",
                    "ai_code_change_agent.core.config",
                    "ai_code_change_agent.composition",
                    "httpx",
                )
            ), (p, name)
    text = (SRC / "agents" / "coding" / "agent.py").read_text()
    # only the SDK's sandbox-backed tools plus the injected harness-side factory (ADR-011)
    # (S2138: the browser tools are added to the same agent, never a second one)
    assert "tools=[*(self._tools(thread_id) if self._tools else ()), *browser_tools]" in text
    assert text.count("create_deep_agent(") == 1
    for p in files("agents"):
        assert not any(i.startswith(("httpx", "socket", "requests", "urllib")) for i in imports(p))


def test_the_reference_fetcher_is_the_only_web_client_outside_known_integrations() -> None:
    assert where("ai_code_change_agent.integrations.web") <= {
        "composition.py",
        "integrations/web/fetcher.py",
    }


def test_validation_is_independent_of_any_model() -> None:
    for p in files("validation"):
        for name in imports(p):
            assert not name.startswith(
                (
                    "langchain",
                    "deepagents",
                    "langgraph",
                    "anthropic",
                    "ai_code_change_agent.providers",
                    "ai_code_change_agent.agents.coding.agent",
                )
            ), (p, name)


def test_webhook_intake_never_runs_agents_sandboxes_or_workflows() -> None:
    for p in files("ingress"):
        for name in imports(p):
            assert not name.startswith(
                (
                    "ai_code_change_agent.agents",
                    "ai_code_change_agent.orchestration",
                    "ai_code_change_agent.execution",
                    "ai_code_change_agent.validation",
                    "ai_code_change_agent.providers",
                )
            ), (p, name)


def test_no_redis_no_static_allowlist_and_no_legacy_names() -> None:
    env = (ROOT / ".env.example").read_text()
    for banned in (
        "REDIS",
        "ALLOWLIST",
        "APP_DATABASE_URL",
        "APP_GITHUB_APP",
        "GITHUB_PAT",
        "OUTBOX",
        "MIGRATION_",
        "GRAPHIFY",
        "JIRA_FIELD_DMS",
    ):
        assert banned not in env, banned
    for p in files():
        text = p.read_text().lower()
        assert "redis" not in text and "allowlist" not in text, p


def test_the_repository_registry_is_gone() -> None:
    """ADR-020: no registry code, store or CLI; a Story's repository is checked live."""
    for name in (
        "RegistryUnitOfWork",
        "registry_store",
        "ProjectMapping",
        "RepositoryRegistryService",
        "RegistryBaselineProvider",
    ):
        for p in files():
            assert name not in p.read_text(), (p, name)


def test_github_adapters_use_rest_only_and_keep_the_token_out_of_urls_and_processes() -> None:
    """No git CLI, no subprocess and no token in a URL: every GitHub call is HTTPS REST to the
    fixed api.github.com host with the PAT in the Authorization header only."""
    for path in files("integrations", "github"):
        found = imports(path)
        assert not found & {"subprocess", "asyncio.subprocess", "git", "github", "pygit2"}, path
        text = path.read_text()
        assert "x-access-token" not in text and "@github.com" not in text, path
        assert "os.environ" not in text and "getenv" not in text, path  # Settings only


def test_github_writes_never_merge_force_or_touch_other_verbs() -> None:
    """No merge, no PUT/DELETE, never a force. The single ref update (ADR-022, a same-PR review
    revision) is one PATCH, guarded to a platform branch ref with `force: false`."""
    text = (SRC / "integrations" / "github" / "publisher.py").read_text()
    for banned in ('"PUT"', '"DELETE"', "/merge", '"force": True', "force=True", "force: true"):
        assert banned not in text, banned
    assert text.count('"PATCH"') == 2  # the _Api guard and the one fast-forward call
    assert '"force": False' in text and 'json["force"] is False' in text


def test_only_two_processes_have_entry_points() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert 'ai-code-change = "ai_code_change_agent.cli.main:main"' in pyproject
    assert not (ROOT / "docker" / "worker").exists()  # the worker runs on the host (decision C7)


def test_only_the_anthropic_and_bedrock_providers_exist() -> None:
    for sdk in ("langchain_ollama", "langchain_nvidia_ai_endpoints", "langchain_openai"):
        assert where(sdk) == set(), sdk
