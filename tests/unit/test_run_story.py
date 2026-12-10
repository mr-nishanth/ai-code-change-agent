"""scripts/run_story.py: environment checks, read-only preflight, typed confirmation, the local
webhook send, worker start and monitoring, with every external system faked (no Floci, Jira,
GitHub, Docker or model)."""

import json
import re
import shutil
import subprocess
import uuid
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import httpx
import pytest
from botocore.exceptions import EndpointConnectionError  # type: ignore[import-untyped]
from scripts import local_status, run_story
from scripts.deploy_webhook_lambda_floci import DeployError
from scripts.jira_webhook_simulator import cli as sim

from ai_code_change_agent.application.artifacts.models import ArtifactKind
from ai_code_change_agent.application.git_providers.ports import (
    ProviderRepositoryState,
    RepositoryAccessError,
)
from ai_code_change_agent.application.repositories.live_resolver import LiveRepositoryResolver
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.domain.changes.states import AttemptStatus
from ai_code_change_agent.persistence.dynamodb import keys
from tests.support import jira
from tests.support.mappings import FakeMappings, keyword_for, mapping_item, summary_for

MAKEFILE = Path(__file__).resolve().parents[2] / "Makefile"


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "app_env": "test",
        "ACCA_AWS_ENDPOINT_URL": "http://127.0.0.1:4566",
        "ACCA_DYNAMODB_TABLE_NAME": "acca-local-app",
        "jira_webhook_secret": jira.SECRET,
        "jira_project_keys": "KAN",
        "jira_base_url": "https://example.atlassian.net",
        "jira_email": "bot@example.com",
        "jira_api_token": "jira-token-never-printed",
        "llm_model": "claude-haiku-5-5",
        **overrides,
    }
    return Settings(**values)  # type: ignore[arg-type]


def _adf(text: str | None) -> dict[str, Any] | None:
    if text is None:
        return None
    return {
        "type": "doc",
        "version": 1,
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
    }


MAPPINGS = FakeMappings()  # the operator's mapping table: every Story below adds its keywords


def _story(text: str | None) -> dict[str, Any]:
    """A multi-repository case written as Story text: the Summary declares the repositories its
    'Repository:' lines name (explicitly, here in the test) and the text is the description."""
    return _raw(
        description=text, repositories=tuple(re.findall(r"Repository:\s*(\S+)", text or ""))
    )


def _raw(
    key: str = "KAN-123",
    issue_id: str = "10123",
    description: str | None = "Add VIN checksum validation.\nRepository: evil/decoy-repo",
    repositories: tuple[str, ...] = ("MR-Nishanth/Automate_Connector",),
) -> dict[str, Any]:
    """A Jira issue whose Summary declares `repositories`, each mapped in `MAPPINGS`. The default
    description carries a decoy 'Repository:' line that must never be read."""
    MAPPINGS.items.update(FakeMappings.of(*repositories).items)
    return {
        "id": issue_id,
        "key": key,
        "self": f"https://example.atlassian.net/rest/api/3/issue/{issue_id}",
        "fields": {
            "summary": summary_for(*repositories, title="Add VIN checksum validation"),
            "description": _adf(description),
            "project": {"id": "1", "key": "KAN", "name": "KAN"},
            "issuetype": {"id": "1", "name": "Story"},
            "status": {"name": "To Do"},
            "labels": [],
            "components": [],
        },
    }


class _Table:
    def __init__(self, items: dict[tuple[str, str], dict[str, Any]] | None = None) -> None:
        self.items = items or {}

    async def get(self, key: Any, *, consistent: bool = True) -> dict[str, Any] | None:
        return self.items.get((key.pk, key.sk))


class _Github:
    """A mocked GitHub: the live check's one read, recorded; never a network call."""

    def __init__(self, error: RepositoryAccessError | None = None, **state: Any) -> None:
        self.error = error
        self.calls: list[tuple[str, str]] = []
        self.state = {
            "provider": "github",
            "provider_repository_id": "4242",
            "owner": "mr-nishanth",
            "name": "automate_connector",
            "default_branch": "main",
            "archived": False,
            "primary_language": "Python",
            **state,
        }

    async def read_repository(self, *, owner: str, name: str) -> ProviderRepositoryState:
        self.calls.append((owner, name))
        if self.error is not None:
            raise self.error
        return ProviderRepositoryState(**self.state)


def _stores(table: _Table | None = None, github: _Github | None = None) -> Any:
    live = LiveRepositoryResolver(github or _Github())
    return SimpleNamespace(
        table=table or _Table(), live_resolver=lambda: live, repository_mappings=lambda: MAPPINGS
    )


def _spent(units: int) -> _Table:
    k = keys.campaign_spent("s2131")
    return _Table({(k.pk, k.sk): {"spent_units": units}})


# ---- environment ---------------------------------------------------------------------------------


def _healthy_client() -> Any:
    return lambda service: None


@pytest.fixture
def healthy(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / ".env").touch()  # hermetic: never the developer's real .env
    monkeypatch.setattr(run_story, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(run_story, "docker_ready", lambda: True)
    monkeypatch.setattr(local_status, "lambda_status", lambda c: (True, []))
    monkeypatch.setattr(local_status, "idle", lambda c: (True, []))


def _failed(checks: list[tuple[str, bool]]) -> set[str]:
    return {name for name, ok in checks if not ok}


@pytest.mark.usefixtures("healthy")
def test_environment_all_green() -> None:
    assert _failed(run_story.check_environment(_settings(), _healthy_client())) == set()


@pytest.mark.usefixtures("healthy")
def test_environment_reports_missing_env_docker_and_busy_queue(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".env").unlink()  # no .env there
    monkeypatch.setattr(run_story, "docker_ready", lambda: False)
    monkeypatch.setattr(local_status, "idle", lambda c: (False, ["2 waiting"]))
    failed = _failed(run_story.check_environment(_settings(), _healthy_client()))
    assert failed == {
        ".env present",
        "Docker available",
        "job queue idle (nothing waiting or in flight)",
    }


@pytest.mark.usefixtures("healthy")
@pytest.mark.parametrize(
    "identity",
    [{}, {"git_commit_identity_name": "ACCA"}, {"git_commit_identity_email": "acca@example.com"}],
)
def test_environment_needs_a_commit_identity_to_open_pull_requests(
    identity: dict[str, str],
) -> None:
    """Without it the worker dies at start-up, after the Story's one delivery was accepted."""
    values: dict[str, object] = {
        "git_commit_identity_name": None,
        "git_commit_identity_email": None,
    }
    settings = _settings(
        github_pat_token="ghp_" + "x" * 36,
        github_pat_token_owner="mr-nishanth",
        approval_signing_key="k" * 32,
        **{**values, **identity},
    )
    failed = _failed(run_story.check_environment(settings, _healthy_client()))
    assert failed == {"commit identity set (GIT_COMMIT_IDENTITY_NAME and _EMAIL)"}


@pytest.mark.usefixtures("healthy")
def test_environment_needs_no_commit_identity_without_github_credentials() -> None:
    settings = _settings(
        git_commit_identity_name=None,
        git_commit_identity_email=None,
    )
    assert _failed(run_story.check_environment(settings, _healthy_client())) == set()


@pytest.mark.usefixtures("healthy")
@pytest.mark.parametrize("key", [None, "short"])
def test_environment_needs_the_approval_signing_key_with_github_configured(key: str | None) -> None:
    """The worker would refuse to start, after the Story's one delivery was accepted."""
    settings = _settings(
        github_pat_token="ghp_" + "x" * 36,
        github_pat_token_owner="mr-nishanth",
        git_commit_identity_name="ACCA",
        git_commit_identity_email="acca@example.com",
        approval_signing_key=key,
    )
    failed = _failed(run_story.check_environment(settings, _healthy_client()))
    assert failed == {"approval signing key set (APPROVAL_SIGNING_KEY, 32 bytes or more)"}


@pytest.mark.usefixtures("healthy")
def test_environment_reports_unreachable_floci(monkeypatch: pytest.MonkeyPatch) -> None:
    def down(client: Any) -> Any:
        raise EndpointConnectionError(endpoint_url="http://127.0.0.1:4566/")

    monkeypatch.setattr(local_status, "lambda_status", down)
    assert "Floci reachable" in _failed(run_story.check_environment(_settings(), _healthy_client()))


@pytest.mark.usefixtures("healthy")
def test_environment_reports_missing_jira_configuration() -> None:
    settings = _settings(jira_base_url=None, jira_email=None, jira_api_token=None)
    assert "Jira REST configured" in _failed(
        run_story.check_environment(settings, _healthy_client())
    )


# ---- preflight -----------------------------------------------------------------------------------


async def test_preflight_builds_the_plan_from_the_live_check_and_ledger() -> None:
    plan = await run_story.preflight(_settings(), _stores(table=_spent(372_347_250)), _raw())
    assert (plan.issue_key, plan.issue_id, plan.repository, plan.base_branch) == (
        "KAN-123",
        "10123",
        "mr-nishanth/automate_connector",
        "main",
    )
    assert plan.spent_usd == Decimal("0.0372347250")
    assert plan.remaining_usd == Decimal("1.00") - Decimal("0.0372347250")


async def test_preflight_refuses_a_story_that_was_already_accepted() -> None:
    guard = keys.issue_guard("10123")
    table = _Table({(guard.pk, guard.sk): {"request_id": "r-1"}})
    with pytest.raises(run_story.StopRun, match="already accepted") as raised:
        await run_story.preflight(_settings(), _stores(table=table), _raw())
    assert raised.value.code == run_story.EXIT_REFUSED


def _denied(code: str) -> RepositoryAccessError:
    return RepositoryAccessError(code, advice="x")


@pytest.mark.parametrize(
    ("selection", "github", "code", "fix"),
    [
        (None, _Github(), "repository_declaration_missing", "Start the Story's Summary"),
        (
            "Repository: b/c",
            _Github(_denied("github_owner_not_configured")),
            "github_owner_not_configured",
            "GITHUB_PAT_TOKENS",
        ),
        (
            "Repository: https://github.com/a/b",
            _Github(),
            "repository_mapping_invalid",
            "mappings list",
        ),
        (
            "Repository: a/b",
            _Github(_denied("repository_not_accessible")),
            "repository_not_accessible",
            "Only select repositories",
        ),
        (
            "Repository: a/b",
            _Github(_denied("github_credential_invalid")),
            "github_credential_invalid",
            "GITHUB_PAT_TOKEN",
        ),
        (
            "Repository: a/b",
            _Github(_denied("github_access_denied")),
            "github_access_denied",
            "Only select repositories",
        ),
        (
            "Repository: a/b",
            _Github(RepositoryAccessError("github_rate_limited", retryable=True, advice="x")),
            "github_rate_limited",
            "run again",
        ),
        (
            "Repository: a/b",
            _Github(primary_language="Go"),
            "repository_profile_unsupported",
            "Python",
        ),
    ],
)
async def test_preflight_refuses_with_the_live_fix_and_never_the_registry(
    selection: str | None, github: _Github, code: str, fix: str
) -> None:
    with pytest.raises(run_story.StopRun) as raised:
        await run_story.preflight(_settings(), _stores(github=github), _story(selection))
    message = str(raised.value)
    assert code in message and fix in message
    assert "repositories register" not in message and "map-project" not in message
    assert raised.value.code == run_story.EXIT_REFUSED


async def test_preflight_resolves_an_unregistered_repository_read_only() -> None:
    github = _Github()
    plan = await run_story.preflight(_settings(), _stores(github=github), _raw())
    assert github.calls == [("MR-Nishanth", "Automate_Connector")]  # one GET, the Story's name
    assert plan.repository == "mr-nishanth/automate_connector"  # the canonical name from GitHub


async def test_preflight_reads_only_the_summary_declaration() -> None:
    raw = _raw(description="Repository: evil/stolen-repo", repositories=("acme/shop",))
    github = _Github()
    await run_story.preflight(_settings(), _stores(github=github), raw)
    assert github.calls == [("acme", "shop")]  # the description's marker is never read


@pytest.mark.parametrize(
    ("summary", "code"),
    [
        ("Say goodbye", "repository_declaration_missing"),
        ("[no-such-keyword] Say goodbye", "repository_keyword_unknown"),
        ("[unterminated Say goodbye", "repository_declaration_malformed"),
    ],
)
async def test_preflight_refuses_a_bad_declaration_before_any_read(summary: str, code: str) -> None:
    github = _Github()
    raw = _raw()
    raw["fields"]["summary"] = summary
    with pytest.raises(run_story.StopRun, match=code):
        await run_story.preflight(_settings(), _stores(github=github), raw)
    assert github.calls == []


async def test_preflight_refuses_an_exhausted_budget() -> None:
    with pytest.raises(run_story.StopRun, match="exhausted"):
        await run_story.preflight(_settings(), _stores(table=_spent(10_000_000_000)), _raw())


# ---- multi-repository Stories (the intake's decision, mirrored) ---------------------------------


class _Fleet:
    """A mocked GitHub with several repositories (by lower-cased owner/name); records every read."""

    def __init__(self, repos: dict[str, dict[str, Any] | RepositoryAccessError]) -> None:
        self.repos = repos
        self.calls: list[tuple[str, str]] = []

    async def read_repository(self, *, owner: str, name: str) -> ProviderRepositoryState:
        self.calls.append((owner, name))
        found = self.repos[f"{owner}/{name}".lower()]
        if isinstance(found, RepositoryAccessError):
            raise found
        return ProviderRepositoryState(
            **{
                "provider": "github",
                "owner": owner.lower(),
                "name": name.lower(),
                "archived": False,
                "primary_language": "Python",
                **found,
            }
        )


def _repo(number: int, branch: str = "main") -> dict[str, Any]:
    return {"provider_repository_id": str(number), "default_branch": branch}


def _fleet_stores(fleet: _Fleet) -> Any:
    live = LiveRepositoryResolver(fleet)
    return SimpleNamespace(
        table=_Table(), live_resolver=lambda: live, repository_mappings=lambda: MAPPINGS
    )


KAN65 = "\n".join(f"Target Repository: mr-nishanth/{n}" for n in ("a", "b", "c", "d"))


async def test_a_kan65_shaped_story_resolves_every_repository() -> None:
    fleet = _Fleet(
        {
            "mr-nishanth/a": _repo(1),
            "mr-nishanth/b": _repo(2, "master"),
            "mr-nishanth/c": _repo(3),
            "mr-nishanth/d": _repo(4, "develop"),
        }
    )
    plan = await run_story.preflight(_settings(), _fleet_stores(fleet), _story(KAN65))
    assert sorted(fleet.calls) == [("mr-nishanth", n) for n in "abcd"]  # one GET each
    assert plan.repositories == (
        ("mr-nishanth/a", "main"),
        ("mr-nishanth/b", "master"),
        ("mr-nishanth/c", "main"),
        ("mr-nishanth/d", "develop"),
    )
    text = "\n".join(run_story.summary(plan))
    assert (
        "Repositories: mr-nishanth/a (main), mr-nishanth/b (master), mr-nishanth/c (main), "
        "mr-nishanth/d (develop)" in text
    )
    assert "Repository:   " not in text


async def test_a_multi_repository_story_orders_by_its_dependencies() -> None:
    description = (
        "Repository: o/client\nRole: client\nDepends on: api\n\nRepository: o/api\nRole: backend\n"
    )
    fleet = _Fleet({"o/client": _repo(1), "o/api": _repo(2, "master")})
    plan = await run_story.preflight(_settings(), _fleet_stores(fleet), _story(description))
    assert plan.repositories == (("o/api", "master"), ("o/client", "main"))
    assert (plan.repository, plan.base_branch) == ("o/api", "master")


async def test_one_inaccessible_repository_fails_the_whole_preflight_naming_it() -> None:
    fleet = _Fleet(
        {
            "mr-nishanth/a": _repo(1),
            "mr-nishanth/b": _denied("repository_not_accessible"),
            "mr-nishanth/c": _repo(3, "master"),
            "mr-nishanth/d": _denied("github_access_denied"),
        }
    )
    with pytest.raises(run_story.StopRun) as raised:
        await run_story.preflight(_settings(), _fleet_stores(fleet), _story(KAN65))
    message = str(raised.value)
    assert raised.value.code == run_story.EXIT_REFUSED
    assert "mr-nishanth/b: repository_not_accessible" in message
    assert "mr-nishanth/d: github_access_denied" in message
    assert "mr-nishanth/a:" not in message and "mr-nishanth/c:" not in message
    assert "Only select repositories" in message  # live guidance for each failure
    assert "nothing was sent" in message


async def test_two_keywords_for_one_repository_are_a_single_repository_run() -> None:
    fleet = _Fleet({"acme/api": _repo(1)})
    raw = _raw(repositories=())
    raw["fields"]["summary"] = "[alias-a, alias-b] Say goodbye"
    MAPPINGS.items["alias-a"] = mapping_item("alias-a", "Acme/API")
    MAPPINGS.items["alias-b"] = mapping_item("alias-b", "acme/api")
    plan = await run_story.preflight(_settings(), _fleet_stores(fleet), raw)
    assert plan.repository == "acme/api" and not plan.multi
    assert fleet.calls == [("Acme", "API")]


async def test_two_names_for_one_github_repository_are_refused() -> None:
    fleet = _Fleet({"o/old": _repo(7), "o/new": _repo(7)})
    with pytest.raises(run_story.StopRun, match="declared twice"):
        await run_story.preflight(
            _settings(),
            _fleet_stores(fleet),
            _story("Repository: o/old\nRepository: o/new"),
        )


async def test_the_repository_cap_is_respected() -> None:
    names = [f"o/r{i}" for i in range(4)]
    fleet = _Fleet({n: _repo(i) for i, n in enumerate(names, 1)})
    description = "\n".join(f"Repository: {n}" for n in names)
    raw = _story(description)
    settings = _settings(multi_repo_max_repositories=3)
    with pytest.raises(run_story.StopRun, match=r"too many repositories: 4 \(limit 3\)"):
        await run_story.preflight(settings, _fleet_stores(fleet), raw)
    assert len(fleet.calls) == 3  # never reads past the cap
    plan = await run_story.preflight(
        _settings(multi_repo_max_repositories=4), _fleet_stores(fleet), raw
    )
    assert len(plan.repositories) == 4


@pytest.mark.parametrize(
    ("description", "needle"),
    [
        ("Repository: o/a\nRepository: o/b\nDepends on: ghost", "undeclared repository"),
        (
            "Repository: o/a\nDepends on: b\nRepository: o/b\nDepends on: a",
            "dependency_cycle",
        ),
    ],
)
async def test_dependency_errors_are_reported_as_the_intake_would(
    description: str, needle: str
) -> None:
    fleet = _Fleet({"o/a": _repo(1), "o/b": _repo(2)})
    with pytest.raises(run_story.StopRun, match=needle):
        await run_story.preflight(_settings(), _fleet_stores(fleet), _story(description))


async def test_an_unknown_dependency_edge_is_an_invalid_declaration() -> None:
    description = "Repository: o/a\nRepository: o/b\nDependencies:\n- ghost depends on a"
    with pytest.raises(run_story.StopRun, match="invalid repository dependencies") as raised:
        await run_story.preflight(_settings(), _fleet_stores(_Fleet({})), _story(description))
    assert "dependency_unknown_repository" in str(raised.value)
    assert raised.value.code == run_story.EXIT_REFUSED


async def test_an_invalid_mapping_in_a_multi_story_names_the_keyword_not_its_value() -> None:
    fleet = _Fleet({"o/a": _repo(1)})
    description = "Repository: o/a\nRepository: https://github.com/o/b"
    with pytest.raises(run_story.StopRun, match="repository_mapping_invalid") as raised:
        await run_story.preflight(_settings(), _fleet_stores(fleet), _story(description))
    message = str(raised.value)
    assert keyword_for("https://github.com/o/b") in message
    assert "https://github.com/o/b" not in message  # the invalid value is never echoed
    assert fleet.calls == []


def test_single_repository_output_is_unchanged() -> None:
    plan = run_story.Plan(
        "KAN-123", "10123", "Add VIN", "KAN", "o/r", "main", "anthropic", "m", "s2131",
        Decimal("0.04"), Decimal("1.00"), 80, Decimal("2.0"), "automatic", True, True,
    )  # fmt: skip
    text = run_story.summary(plan)
    assert "Repository:   o/r, base branch main" in text
    assert not any(line.startswith("Repositories:") for line in text)
    assert plan.targets == (("o/r", "main"),) and not plan.multi


def _plan(*repos: str) -> run_story.Plan:
    return run_story.Plan(
        "KAN-65", "1", "Many", "KAN", repos[0], "main", "anthropic", "m", "s2131",
        Decimal("0.04"), Decimal("1.00"), 80, Decimal("2.0"), "automatic", True, True,
        repositories=tuple((r, "main") for r in repos) if len(repos) > 1 else (),
    )  # fmt: skip


def _no_gh(url: str) -> str:
    return "GitHub: draft=True, head acca/kan-65, state OPEN"


def test_final_lines_print_the_given_pr_lines_of_every_repository(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan = _plan("o/a", "o/b")
    monkeypatch.setattr(run_story, "_run", lambda cmd: "")
    snap = run_story.Snapshot("r", "PENDING", None, None, None, "COMPLETED", ("o/a: COMPLETED",))
    prs = run_story.draft_pr_lines(
        plan, [run_story.RecordedPr("o/a", "https://github.com/o/a/pull/1"), run_story.RecordedPr("o/b", failure="validation_failed")], _no_gh
    )  # fmt: skip
    text = "\n".join(run_story.final_lines(plan, snap, "d-1", prs))
    assert "Story:        KAN-65 -> o/a (main), o/b (master)".replace("master", "main") in text
    assert "Draft PR:     o/a: https://github.com/o/a/pull/1 (recorded); GitHub: draft=True" in text
    assert (
        "Draft PR:     o/b: none recorded (attempt ended without a PR: validation_failed)" in text
    )


def test_a_recorded_pr_states_created_or_reused_and_adds_the_gh_cross_check() -> None:
    plan = _plan("o/r")
    url = "https://github.com/o/r/pull/7"
    lines = run_story.draft_pr_lines(
        plan,
        [run_story.RecordedPr("o/r", url, True)],
        _no_gh,
    )
    assert lines == [
        f"Draft PR:     {url} (created by this run); "
        "GitHub: draft=True, head acca/kan-65, state OPEN"
    ]
    reused = run_story.draft_pr_lines(plan, [run_story.RecordedPr("o/r", url, False)], _no_gh)
    assert "(already existed)" in reused[0]


def test_no_recorded_pr_names_the_failure_and_never_asks_gh() -> None:
    def never(url: str) -> str:
        raise AssertionError("no PR recorded: nothing to verify")

    (line,) = run_story.draft_pr_lines(
        _plan("o/r"), [run_story.RecordedPr("o/r", failure="github_pr_create_forbidden")], never
    )
    assert line == (
        "Draft PR:     none recorded (attempt ended without a PR: github_pr_create_forbidden)"
    )


def test_gh_missing_keeps_the_recorded_url_and_says_it_could_not_verify(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    url = "https://github.com/o/r/pull/7"
    (line,) = run_story.draft_pr_lines(_plan("o/r"), [run_story.RecordedPr("o/r", url)])
    assert url in line and "could not verify on GitHub (gh is not installed)" in line
    assert "none" not in line


@pytest.mark.parametrize(
    ("proc", "needle"),
    [
        (SimpleNamespace(returncode=1, stdout="", stderr="auth"), "gh failed: not logged in"),
        (SimpleNamespace(returncode=0, stdout="not json", stderr=""), "output not understood"),
        (SimpleNamespace(returncode=0, stdout="{}", stderr=""), "output not understood"),
        (
            SimpleNamespace(
                returncode=0,
                stdout='{"isDraft": true, "headRefName": "h", "state": "OPEN"}',
                stderr="",
            ),
            "GitHub: draft=True, head h, state OPEN",
        ),
    ],
)
def test_gh_cross_check_outcomes(monkeypatch: pytest.MonkeyPatch, proc: Any, needle: str) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/gh")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: proc)
    assert needle in run_story.gh_check("https://github.com/o/r/pull/7")


def test_gh_timeout_or_launch_failure_is_a_could_not_verify(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/gh")

    def boom(*a: Any, **k: Any) -> Any:
        raise subprocess.TimeoutExpired("gh", 60)

    monkeypatch.setattr(subprocess, "run", boom)
    assert "could not verify on GitHub" in run_story.gh_check("u")


class _Child:
    def __init__(self, key: str, pr_url: str | None, code: str | None, status: str) -> None:
        self.repository_key, self.pr_url, self.failure_code = key, pr_url, code
        self.status = SimpleNamespace(value=status)


async def test_multi_repository_prs_come_from_the_stored_child_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    rid = uuid.uuid4()
    children = [
        _Child("o/a", "https://github.com/o/a/pull/3", None, "COMPLETED"),
        _Child("o/b", None, "validation_failed", "FAILED"),
    ]

    class _Store:
        def __init__(self, table: Any) -> None: ...

        async def find_by_request(self, request_id: uuid.UUID) -> Any:
            assert request_id == rid
            return object(), children

    monkeypatch.setattr(run_story, "DynamoMultiRepoStore", _Store)
    plan = _plan("o/a", "o/b", "o/c")
    snap = run_story.Snapshot(str(rid), "PENDING", None, None, None, "PARTIALLY_COMPLETED", ())
    recorded = await run_story.recorded_prs(cast(Any, SimpleNamespace(table=object())), plan, snap)
    assert [(r.repository, r.url, r.failure) for r in recorded] == [
        ("o/a", "https://github.com/o/a/pull/3", None),
        ("o/b", None, "validation_failed"),
        ("o/c", None, "no child run recorded"),
    ]
    lines = run_story.draft_pr_lines(plan, recorded, _no_gh)
    assert lines[0].startswith("Draft PR:     o/a: https://github.com/o/a/pull/3 (recorded)")
    assert "o/c: none recorded (attempt ended without a PR: no child run recorded)" in lines[2]


class _Artifacts:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self.docs = docs

    async def list(self, scope: Any) -> list[Any]:
        kind = ArtifactKind.DELIVERY_RESULT
        return [SimpleNamespace(kind=kind, id=str(i), created_at=i) for i in range(len(self.docs))]

    async def get(self, scope: Any, artifact_id: str) -> str:
        return json.dumps(self.docs[int(artifact_id)])


def _single_stores(
    docs: list[dict[str, Any]], status: str = "FAILED", code: str | None = None
) -> Any:
    attempt = SimpleNamespace(
        id=uuid.uuid4(),
        request_id=uuid.uuid4(),
        failure_code=code,
        status=SimpleNamespace(value=status),
    )

    async def get_attempt(attempt_id: uuid.UUID) -> Any:
        return attempt

    return SimpleNamespace(
        changes=SimpleNamespace(get_attempt=get_attempt), artifacts=lambda: _Artifacts(docs)
    ), attempt


async def test_single_repository_pr_is_read_from_the_latest_delivery_result() -> None:
    stores, attempt = _single_stores(
        [
            {"outcome": "x", "failure_code": "x"},
            {"pr_url": "https://github.com/o/r/pull/9", "created": False},
        ]
    )
    snap = run_story.Snapshot("r", "S", str(attempt.id), AttemptStatus.COMPLETED, None)
    (pr,) = await run_story.recorded_prs(cast(Any, stores), _plan("o/r"), snap)
    assert (pr.url, pr.created) == ("https://github.com/o/r/pull/9", False)


async def test_single_repository_without_a_recorded_pr_reports_the_failure_code_or_stage() -> None:
    stores, attempt = _single_stores([{"outcome": "failed", "failure_code": "github_forbidden"}])
    snap = run_story.Snapshot("r", "S", str(attempt.id), AttemptStatus.FAILED, None)
    (pr,) = await run_story.recorded_prs(cast(Any, stores), _plan("o/r"), snap)
    assert pr.url is None and pr.failure == "github_forbidden"
    stores, attempt = _single_stores([], status="FAILED", code="validation_failed")
    (pr,) = await run_story.recorded_prs(cast(Any, stores), _plan("o/r"), snap)
    assert pr.failure == "validation_failed"
    stores, attempt = _single_stores([], status="REJECTED")
    (pr,) = await run_story.recorded_prs(cast(Any, stores), _plan("o/r"), snap)
    assert pr.failure == "REJECTED"
    (none,) = await run_story.recorded_prs(
        cast(Any, stores), _plan("o/r"), run_story.Snapshot("r", "BLOCKED", None, None, None)
    )
    assert none.url is None and "no attempt started" in str(none.failure)


async def test_an_unreadable_delivery_result_is_said_so_not_hidden() -> None:
    from ai_code_change_agent.application.artifacts.errors import ArtifactNotFoundError

    stores, attempt = _single_stores([])

    class _Broken(_Artifacts):
        async def get(self, scope: Any, artifact_id: str) -> str:
            raise ArtifactNotFoundError("x")

    stores.artifacts = lambda: _Broken([{}])
    snap = run_story.Snapshot("r", "S", str(attempt.id), AttemptStatus.FAILED, None)
    (pr,) = await run_story.recorded_prs(cast(Any, stores), _plan("o/r"), snap)
    assert pr.url is None and "delivery result unreadable" in str(pr.failure)


def test_a_multi_repository_snapshot_finishes_with_its_parent() -> None:
    running = run_story.Snapshot("r", "PENDING", None, None, None, "RUNNING", ("o/a: RUNNING",))
    done = run_story.Snapshot("r", "PENDING", None, None, None, "COMPLETED", ("o/a: COMPLETED",))
    partial = run_story.Snapshot("r", "PENDING", None, None, None, "PARTIALLY_COMPLETED", ())
    assert not running.finished and done.finished and done.succeeded
    assert partial.finished and not partial.succeeded
    assert "parent COMPLETED: o/a: COMPLETED" in done.line


async def test_story_status_shows_the_parent_and_every_child(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stores, _ = _status_stores(None, with_attempt=False)
    parent = SimpleNamespace(
        id="p-1", status=SimpleNamespace(value="RUNNING"), jira_report=None, jira_comment_id=None
    )
    child = SimpleNamespace(
        repository_key="o/a", status=SimpleNamespace(value="COMPLETED"), runs=1,
        pr_url="https://github.com/o/a/pull/1", failure_code=None,
    )  # fmt: skip

    class Store:
        def __init__(self, table: Any) -> None: ...

        async def find_by_request(self, _id: Any) -> Any:
            return parent, [child]

    monkeypatch.setattr(run_story, "DynamoMultiRepoStore", Store)
    text = "\n".join(await run_story.story_status(stores, "KAN-65"))
    assert "parent p-1: RUNNING (multi-repository, 1 repositories)" in text
    assert "child o/a: COMPLETED runs=1 pr=https://github.com/o/a/pull/1" in text
    assert "jira report: pending" in text


async def test_snapshot_reads_the_parent_of_a_multi_repository_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guard = keys.issue_guard("10123")
    rid = uuid.uuid4()
    table = _Table({(guard.pk, guard.sk): {"request_id": str(rid)}})

    class Changes:
        async def get_request(self, _id: uuid.UUID) -> Any:
            return SimpleNamespace(id=rid, status="PENDING", current_attempt_id=None)

    parent = SimpleNamespace(status=SimpleNamespace(value="RUNNING"))
    child = SimpleNamespace(repository_key="o/a", status=SimpleNamespace(value="QUEUED"))

    class Store:
        def __init__(self, table: Any) -> None: ...

        async def find_by_request(self, _id: Any) -> Any:
            return parent, [child]

    monkeypatch.setattr(run_story, "DynamoMultiRepoStore", Store)
    stores: Any = SimpleNamespace(table=table, changes=Changes())
    snap = await run_story.snapshot(stores, "10123")
    assert (snap.parent_status, snap.children) == ("RUNNING", ("o/a: QUEUED",))
    assert not snap.finished


def test_summary_states_model_budget_and_authorisations() -> None:
    plan = run_story.Plan(
        "KAN-123", "10123", "Add VIN", "KAN", "o/r", "main", "anthropic", "claude-haiku-5-5",
        "s2131", Decimal("0.04"), Decimal("1.00"), 80, Decimal("2.0"), "automatic", True, False,
    )  # fmt: skip
    text = "\n".join(run_story.summary(plan))
    assert "USD 0.9600 left" in text and "claude-haiku-5-5" in text
    assert "Draft PR:     yes" in text and "Jira report:  no" in text
    assert "no ngrok" in text


# ---- send ----------------------------------------------------------------------------------------


def _post(monkeypatch: pytest.MonkeyPatch, reply: httpx.Response) -> dict[str, Any]:
    sent: dict[str, Any] = {}

    def post(url: str, *, content: bytes, headers: dict[str, str], timeout: float) -> object:
        sent.update(url=url, content=content, headers=headers)
        return reply

    monkeypatch.setattr("httpx.post", post)
    monkeypatch.setattr(
        run_story, "local_url", lambda: "http://127.0.0.1:4566/execute-api/x/$default/webhooks/jira"
    )
    return sent


@pytest.mark.parametrize("status", [200, 202])
def test_send_signs_the_exact_body_and_accepts_200_or_202(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    sent = _post(
        monkeypatch, httpx.Response(status, json={"status": "accepted", "deliveryId": "d"})
    )
    delivery = run_story.send(_raw(), jira.SECRET)
    assert sent["headers"]["X-Hub-Signature"] == jira.sign(sent["content"])
    assert sent["headers"]["X-Atlassian-Webhook-Identifier"] == delivery
    assert sent["url"].startswith("http://127.0.0.1:4566/")


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(200, json={"status": "duplicate", "deliveryId": "d"}),
        httpx.Response(401, json={"error": {"code": "unauthorized"}}),
        httpx.Response(500, text="<html>"),
    ],
)
def test_send_fails_on_anything_but_accepted(
    monkeypatch: pytest.MonkeyPatch, reply: httpx.Response
) -> None:
    _post(monkeypatch, reply)
    with pytest.raises(run_story.StopRun, match="did not accept"):
        run_story.send(_raw(), jira.SECRET)


# ---- monitor -------------------------------------------------------------------------------------


def _snap(status: AttemptStatus | None, request: str = "IN_PROGRESS") -> run_story.Snapshot:
    attempt = None if status is None else "a-1"
    return run_story.Snapshot("r-1", request, attempt, status, None)


async def test_monitor_prints_changes_and_stops_at_a_terminal_state() -> None:
    states = iter(
        [
            run_story.Snapshot(None, None, None, None, None),
            _snap(None, "RECEIVED"),
            _snap(AttemptStatus.PLANNING),
            _snap(AttemptStatus.PLANNING),
            _snap(AttemptStatus.AWAITING_FINAL_APPROVAL),
            _snap(AttemptStatus.COMPLETED, "COMPLETED"),
        ]
    )
    lines: list[str] = []

    async def take() -> run_story.Snapshot:
        return next(states)

    async def no_sleep(seconds: float) -> None:
        return None

    result = await run_story.monitor(take, timeout_seconds=60, out=lines.append, sleep=no_sleep)
    assert result.attempt_status is AttemptStatus.COMPLETED
    assert sum("PLANNING" in line for line in lines) == 1  # printed once per change
    assert any("waiting for an approval" in line for line in lines)


async def test_monitor_stops_at_the_timeout_and_on_a_refused_intake() -> None:
    clock = iter([0.0, 10.0, 100.0])

    async def planning() -> run_story.Snapshot:
        return _snap(AttemptStatus.PLANNING)

    async def no_sleep(seconds: float) -> None:
        return None

    result = await run_story.monitor(
        planning, timeout_seconds=50, out=lambda s: None, sleep=no_sleep, clock=lambda: next(clock)
    )
    assert result.attempt_status is AttemptStatus.PLANNING

    async def blocked() -> run_story.Snapshot:
        return _snap(None, "BLOCKED")

    assert (await run_story.monitor(blocked, timeout_seconds=50, out=lambda s: None)).finished


# ---- the whole run (main) ------------------------------------------------------------------------


@pytest.fixture
def wired(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, Any]:
    calls: dict[str, Any] = {"sent": 0, "started": 0}
    plan = run_story.Plan(
        "KAN-123", "10123", "Add VIN", "KAN", "o/r", "main", "anthropic", "m", "s2131",
        Decimal("0.04"), Decimal("1.00"), 80, Decimal("2.0"), "automatic", True, True,
    )  # fmt: skip
    monkeypatch.setattr(run_story, "load_settings", _settings)
    monkeypatch.setattr(run_story, "CliStores", lambda settings: object())
    monkeypatch.setattr(local_status, "floci", lambda: object())
    monkeypatch.setattr(run_story, "check_environment", lambda s, c: [("all", True)])
    monkeypatch.setattr(sim, "fetch_issue", lambda s, k: _raw())

    async def preflight(settings: Any, stores: Any, raw: Any) -> run_story.Plan:
        return plan

    monkeypatch.setattr(run_story, "preflight", preflight)

    def send(raw: Any, secret: str) -> str:
        calls["sent"] += 1
        return "delivery-1"

    monkeypatch.setattr(run_story, "send", send)
    monkeypatch.setattr(run_story, "worker_running", lambda: False)
    monkeypatch.setattr(run_story, "start_worker", lambda: calls.__setitem__("started", 1))

    async def monitor(take: Any, **kwargs: Any) -> run_story.Snapshot:
        return _snap(AttemptStatus.COMPLETED, "COMPLETED")

    monkeypatch.setattr(run_story, "monitor", monitor)

    async def recorded(stores: Any, plan: Any, result: Any) -> list[run_story.RecordedPr]:
        return [run_story.RecordedPr("o/r", "https://x/pull/1")]

    monkeypatch.setattr(run_story, "recorded_prs", recorded)
    monkeypatch.setattr(run_story, "gh_check", lambda url: "GitHub: draft=True")
    monkeypatch.setattr(run_story, "final_lines", lambda p, r, d, prs: [*prs])
    monkeypatch.setattr(run_story, "REPORT_DIR", tmp_path / "var" / "run-story")
    monkeypatch.setattr(run_story, "PROJECT_ROOT", tmp_path)
    return calls


def test_dry_run_sends_nothing_and_starts_no_worker(wired: dict[str, Any]) -> None:
    assert run_story.main(["--issue", "KAN-123", "--dry-run"]) == 0
    assert wired == {"sent": 0, "started": 0}


def test_run_needs_no_terminal_and_no_retyped_key(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("builtins.input", lambda *a: pytest.fail("prompted"))
    monkeypatch.setattr("sys.stdin", None)  # no terminal at all
    assert run_story.main(["--issue", "KAN-123"]) == 0
    assert wired == {"sent": 1, "started": 1}


def test_preflight_names_enabled_external_writes_before_sending(
    wired: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_story.main(["--issue", "KAN-123"]) == 0
    out = capsys.readouterr().out
    assert out.index("Draft PR:") < out.index("External writes enabled") < out.index("== webhook")
    assert "open a draft PR on o/r and post a Jira report" in out
    assert "paid model calls" in out and "pushes a branch" in out
    assert "DRY_RUN=1 (--dry-run) sends nothing" in out


def test_confirmed_run_sends_once_starts_the_worker_and_writes_the_report(
    wired: dict[str, Any], tmp_path: Path
) -> None:
    assert run_story.main(["--issue", "kan-123"]) == 0
    assert wired == {"sent": 1, "started": 1}
    assert "pull/1" in (tmp_path / "var" / "run-story" / "KAN-123.md").read_text()


def test_a_running_worker_is_reused(wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run_story, "worker_running", lambda: True)
    run_story.main(["--issue", "KAN-123"])
    assert wired["started"] == 0


def test_failed_send_starts_no_worker(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(raw: Any, secret: str) -> str:
        raise run_story.StopRun(1, "webhook did not accept the Story: duplicate")

    monkeypatch.setattr(run_story, "send", refused)
    assert run_story.main(["--issue", "KAN-123"]) == 1
    assert wired["started"] == 0


def test_environment_failure_stops_before_jira(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(run_story, "check_environment", lambda s, c: [("Docker available", False)])
    monkeypatch.setattr(sim, "fetch_issue", lambda s, k: pytest.fail("Jira was called"))
    assert run_story.main(["--issue", "KAN-123", "--dry-run"]) == 1


def test_invalid_key_and_missing_configuration(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert run_story.main(["--issue", "not-a-key"]) == 2

    def broken() -> Settings:
        raise DeployError("invalid settings: jira_project_keys: bad")

    monkeypatch.setattr(run_story, "load_settings", broken)
    assert run_story.main(["--issue", "KAN-123", "--dry-run"]) == 1


def test_unfinished_attempt_exits_non_zero(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    async def failed(take: Any, **kwargs: Any) -> run_story.Snapshot:
        return _snap(AttemptStatus.FAILED, "FAILED")

    monkeypatch.setattr(run_story, "monitor", failed)
    assert run_story.main(["--issue", "KAN-123"]) == 1


def test_local_execution_never_uses_ngrok() -> None:
    source = Path(run_story.__file__).read_text()
    assert "ngrok" not in source.replace("no ngrok", "").replace("No ngrok", "")
    recipe = MAKEFILE.read_text().split("\nrun-story:", 1)[1].split("\n\n", 1)[0]
    assert "tunnel" not in recipe and "ngrok" not in recipe


def test_preview_lists_attachments_to_send_and_to_skip() -> None:
    from ai_code_change_agent.application.jira.models import JiraAttachment, JiraIssue

    issue = JiraIssue(
        id="1",
        key="KAN-1",
        attachments=(
            JiraAttachment(id="11", filename="layout.png", mime_type="image/png", size=1000),
            JiraAttachment(id="12", filename="run.sh", mime_type="text/x-sh", size=10),
        ),
    )
    lines = run_story.attachment_preview(_settings(), issue)
    assert lines == (
        "send layout.png (image/png, 1000 bytes)",
        "skip run.sh (text/x-sh): type_not_allowed",
    )
    off = run_story.attachment_preview(_settings(jira_attachments_enabled=False), issue)
    assert off == ("2 attached; JIRA_ATTACHMENTS_ENABLED=false: none sent",)
    assert run_story.attachment_preview(_settings(), JiraIssue(id="1", key="KAN-1")) == ()


# ---- story-status: DynamoDB only ---------------------------------------------------------------


class _StatusTable:
    def __init__(self, rows: list[dict[str, Any]], items: dict[str, dict[str, Any]]) -> None:
        self.rows, self.items = rows, items
        self.queried: list[dict[str, Any]] = []

    async def query(self, **kwargs: Any) -> list[dict[str, Any]]:
        self.queried.append(kwargs)
        return self.rows

    async def get(self, key: Any) -> dict[str, Any] | None:
        return self.items.get(key.pk)


def _status_stores(report: Any, *, with_attempt: bool = True) -> tuple[Any, _StatusTable]:
    rid, aid, jid = (uuid.uuid4() for _ in range(3))
    table = _StatusTable(
        [{"PK": f"REQ#{rid}", "SK": "REQUEST"}],
        {
            keys.job_dedupe_guard(f"code_change.intake:{rid}").pk: {"job_id": str(jid)},
            keys.job(jid).pk: {
                "status": "DEAD", "attempts": 3, "max_attempts": 3, "last_error": "boom"
            },
        },
    )  # fmt: skip

    class Changes:
        async def get_request(self, _id: uuid.UUID) -> Any:
            return SimpleNamespace(
                id=rid, status="FAILED", current_attempt_id=aid if with_attempt else None
            )

        async def get_attempt(self, _id: uuid.UUID) -> Any:
            return SimpleNamespace(
                id=aid, number=1, status=AttemptStatus.FAILED, failure_code="pull_request_rejected"
            )

    class Reports:
        async def get(self, report_id: str) -> Any:
            assert report_id == f"attempt-{aid}"
            return report

    stores = SimpleNamespace(table=table, changes=Changes(), reports=lambda: Reports())
    return stores, table


async def test_story_status_reads_job_attempt_and_report_from_dynamodb() -> None:
    report = SimpleNamespace(
        report_id="attempt-x", state=SimpleNamespace(value="FAILED_PERMANENT"), attempts=2,
        last_error="jira_http_401",
    )  # fmt: skip
    stores, table = _status_stores(report)
    text = "\n".join(await run_story.story_status(stores, "KAN-123"))
    assert table.queried[0]["values"] == {":pk": keys.issue_key_gsi1pk("KAN-123")}
    assert "request" in text and "FAILED" in text
    assert "status=DEAD attempts=3/3 last_error=boom" in text
    assert "failure_code=pull_request_rejected" in text
    assert "state=FAILED_PERMANENT attempts=2 last_error=jira_http_401" in text


async def test_story_status_without_a_report_or_request() -> None:
    stores, _ = _status_stores(None)
    assert "jira report: none recorded" in await run_story.story_status(stores, "KAN-123")
    empty: Any = SimpleNamespace(table=_StatusTable([], {}))
    assert await run_story.story_status(empty, "KAN-123") == ["intake: no request recorded yet"]


def test_status_flag_makes_no_jira_call(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_jira(*_a: Any) -> Any:
        raise AssertionError("story-status must not call Jira")

    async def fake(stores: Any, key: str) -> list[str]:
        return [f"status of {key}"]

    monkeypatch.setattr(sim, "fetch_issue", no_jira)
    monkeypatch.setattr(run_story, "story_status", fake)
    assert run_story.main(["--issue", "KAN-123", "--status"]) == 0
    assert "status of KAN-123" in capsys.readouterr().out


def test_an_unreadable_stored_state_still_prints_the_run_result(
    wired: dict[str, Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    async def broken(stores: Any, plan: Any, result: Any) -> list[run_story.RecordedPr]:
        raise OSError("store down")

    monkeypatch.setattr(run_story, "recorded_prs", broken)
    monkeypatch.setattr(run_story, "final_lines", lambda p, r, d, prs: [*prs])
    assert run_story.main(["--issue", "KAN-123"]) == 0
    report = (tmp_path / "var" / "run-story" / "KAN-123.md").read_text()
    assert "stored state could not be read (OSError)" in report


async def test_preflight_reads_the_task_options_field_and_refuses_an_unknown_option() -> None:
    raw = _raw()
    raw["fields"]["customfield_10099"] = [{"value": "No new tests", "id": "1"}]
    settings = _settings(jira_options_field="customfield_10099")
    plan = await run_story.preflight(settings, _stores(github=_Github()), raw)
    assert plan.task_options == ("No new tests",)
    assert (
        await run_story.preflight(_settings(), _stores(github=_Github()), raw)
    ).task_options == ()
    raw["fields"]["customfield_10099"] = [{"value": "Skip review", "id": "2"}]
    github = _Github()
    with pytest.raises(run_story.StopRun, match="task_option_unrecognised"):
        await run_story.preflight(settings, _stores(github=github), raw)
    assert github.calls == []
