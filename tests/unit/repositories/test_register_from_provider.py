"""Gate D.2: operator registration helper reading the identity from GitHub with the PAT
(read-only)."""

import asyncio
import io
from pathlib import Path

import pytest

from ai_code_change_agent.application.git_providers.ports import GitProviderRegistry
from ai_code_change_agent.application.repositories.resolver import RepositoryResolver
from ai_code_change_agent.cli.main import main
from ai_code_change_agent.domain.repositories.errors import ProviderMismatchError
from ai_code_change_agent.domain.repositories.models import RepositoryStatus
from ai_code_change_agent.integrations.github.authentication import ACCESS_REFERENCE
from ai_code_change_agent.integrations.github.repositories import GitHubRepositoryClient
from tests.support.fake_github import FAKE_PAT, FakeGitHub, Fault, pat_auth
from tests.support.github_repos import FILES, commit
from tests.support.registry_memory import InMemoryRegistry

REF = ACCESS_REFERENCE


def rig(tmp_path: Path) -> tuple[FakeGitHub, GitHubRepositoryClient]:
    bare = tmp_path / "remote.git"
    commit(bare, FILES)
    hub = FakeGitHub(bare, owner="acme", name="shop_service", repo_id=1468634307)
    return hub, GitHubRepositoryClient(auth=pat_auth(), transport=hub.transport())


async def test_the_client_reads_the_canonical_identity(tmp_path: Path) -> None:
    hub, client = rig(tmp_path)
    info = await client.describe_repository(owner="Acme", name="shop_service", access_reference=REF)
    assert (info.provider_repository_id, info.owner, info.name, info.default_branch) == (
        "1468634307", "acme", "shop_service", "main")  # fmt: skip
    assert hub.writes() == []  # one GET, nothing written
    (request,) = hub.requests
    assert request.headers["authorization"] == f"Bearer {FAKE_PAT}"


@pytest.mark.parametrize(
    ("setup", "kw", "code"),
    [
        (lambda h: None, {"access_reference": "app-installation:99"},
         "access_reference_not_this_credential"),  # the retired App reference: no fallback
        (lambda h: None, {"access_reference": "secret:other"},
         "access_reference_not_this_credential"),
        (lambda h: None, {"name": "billing_service"}, "repository_inaccessible"),
        (lambda h: setattr(h, "accessible", set()), {}, "repository_inaccessible"),
        (lambda h: setattr(h, "token_valid", False), {}, "github_token_invalid"),
        (lambda h: h.faults.append(Fault("GET", ".", status=429)), {}, "provider_rate_limited"),
        (lambda h: h.faults.append(Fault("GET", ".", status=502)), {}, "provider_unavailable"),
        (lambda h: h.faults.append(Fault("GET", ".", timeout=True)), {}, "provider_timeout"),
        (lambda h: h.faults.append(Fault("GET", ".", status=200, body={"id": 1})), {},
         "provider_response_invalid"),
        (lambda h: None, {"owner": "someone-else"}, "repository_inaccessible"),
        (lambda h: setattr(h, "full_name", "someone-else/shop_service"), {},
         "provider_identity_mismatch"),  # transferred or renamed behind a redirect
        (lambda h: setattr(h, "archived", True), {}, "repository_archived"),
        (lambda h: None, {"owner": "a/b"}, "provider_identity_mismatch"),
    ],
)  # fmt: skip
async def test_the_client_refuses_anything_the_token_cannot_reach(
    tmp_path: Path, setup: object, kw: dict[str, str], code: str
) -> None:
    hub, client = rig(tmp_path)
    setup(hub)  # type: ignore[operator]
    args = {"owner": "acme", "name": "shop_service", "access_reference": REF} | kw
    with pytest.raises(ProviderMismatchError) as err:
        await client.describe_repository(**args)
    assert str(err.value) == code
    assert FAKE_PAT not in repr(err.value)


def cli(reg: InMemoryRegistry, client: object, *argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    providers = GitProviderRegistry({"github": client}) if client else None  # type: ignore[dict-item]
    code = main(
        list(argv),
        service_factory=lambda: (reg.service(providers=providers), RepositoryResolver(reg.uow)),
        out=out, err_out=err,
    )  # fmt: skip
    return code, out.getvalue(), err.getvalue()


BASE = ["repositories", "register", "--key", "shop-service", "--display-name", "Acme",
        "--access-ref", REF, "--no-profile"]  # fmt: skip


def test_register_from_provider_stores_a_disabled_repository_only(tmp_path: Path) -> None:
    _hub, client = rig(tmp_path)
    reg = InMemoryRegistry()
    code, out, err = cli(reg, client, *BASE, "--from-provider", "acme/shop_service")
    assert code == 0, err
    assert "status DISABLED" in out and "--enable" in out

    async def check() -> None:
        async with reg.uow() as uow:
            (repo,) = await uow.store.list_repositories()
            assert (
                repo.status is RepositoryStatus.DISABLED and repo.active_profile_version_id is None
            )
            assert (repo.provider_repository_id, repo.default_branch) == ("1468634307", "main")
            assert repo.canonical_locator == "github:acme/shop_service"
            assert await uow.store.list_mappings(repository_id=repo.id) == []

    asyncio.run(check())


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (["--from-provider", "acme/shop_service", "--provider-id", "1"],
         "arguments_conflict"),
        (["--from-provider", "not-a-pair"], "reference_invalid"),
        (["--from-provider", "a/b/c"], "reference_invalid"),
        (["--provider", "github"], "arguments_missing"),
    ],
)  # fmt: skip
def test_register_argument_errors(tmp_path: Path, extra: list[str], message: str) -> None:
    _hub, client = rig(tmp_path)
    reg = InMemoryRegistry()
    code, _out, err = cli(reg, client, *BASE, *extra)
    assert code == 1 and message in err


def test_register_from_provider_without_a_github_token_fails(tmp_path: Path) -> None:
    reg = InMemoryRegistry()
    code, _out, err = cli(reg, None, *BASE, "--from-provider", "acme/shop_service")
    assert code == 1 and "provider_client_unavailable" in err


def test_one_command_onboarding_derives_the_key_and_creates_the_standard_profile(
    tmp_path: Path,
) -> None:
    _hub, client = rig(tmp_path)
    reg = InMemoryRegistry()
    code, out, err = cli(
        reg, client, "repositories", "register", "--from-provider", "acme/shop_service",
        "--access-ref", REF, "--project", "shop", "--enable",
    )  # fmt: skip
    assert code == 0, err
    assert "registered shop-service" in out and "profile v1 published" in out
    assert "mapped to SHOP" in out and "ACTIVE" in out


def test_the_default_access_reference_names_the_pat_never_the_token(tmp_path: Path) -> None:
    _hub, client = rig(tmp_path)
    reg = InMemoryRegistry()
    code, out, err = cli(
        reg, client, "repositories", "register", "--from-provider", "acme/shop_service",
        "--no-profile",
    )  # fmt: skip
    assert code == 0, err
    assert FAKE_PAT not in out + err

    async def check() -> None:
        async with reg.uow() as uow:
            (repo,) = await uow.store.list_repositories()
            assert repo.access_reference == "secret:github-pat"

    asyncio.run(check())
