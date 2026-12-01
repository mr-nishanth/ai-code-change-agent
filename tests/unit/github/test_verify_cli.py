"""`ai-code-change github verify`: read-only PAT checks against the fake GitHub (no network)."""

import argparse
import io
from pathlib import Path
from typing import Any

import httpx
import pytest

from ai_code_change_agent.cli.github import RegistryEntry, run_github
from ai_code_change_agent.cli.main import build_parser
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.integrations.github.verify import GitHubAccessVerifier
from tests.support.fake_github import FAKE_PAT, FakeGitHub, Fault
from tests.support.github_repos import FILES, commit

ARGS = argparse.Namespace(env_file=None)


def hub(tmp_path: Path) -> FakeGitHub:
    bare = tmp_path / "remote.git"
    commit(bare, FILES)
    return FakeGitHub(bare)


def settings(token: str | None = FAKE_PAT) -> Settings:
    return Settings(_env_file=None, github_pat_token=token)


def run(
    h: FakeGitHub,
    registry: list[RegistryEntry] | Exception | None = None,
    *,
    token: str | None = FAKE_PAT,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[int, str, str]:
    async def load_registry(_s: Settings) -> list[RegistryEntry]:
        if isinstance(registry, Exception):
            raise registry
        return registry or []

    out, err = io.StringIO(), io.StringIO()
    code = run_github(
        ARGS, out, err,
        load_settings=lambda _p: settings(token),
        load_registry=load_registry,
        verifier=lambda auth: GitHubAccessVerifier(auth=auth,
                                                   transport=transport or h.transport()),
    )  # fmt: skip
    assert FAKE_PAT not in out.getvalue() + err.getvalue()
    assert h.writes() == []  # GET only, always
    return code, out.getvalue(), err.getvalue()


def test_verify_reports_owner_expiry_every_repository_and_registry_access(
    tmp_path: Path,
) -> None:
    h = hub(tmp_path)
    h.token_expiry = "2027-03-01 00:00:00 UTC"
    h.page_size = 1  # three pages: pagination is followed
    h.other_repositories = [
        {"full_name": "acme/public-lib", "private": False, "default_branch": "main",
         "permissions": {"admin": False, "push": False, "pull": True}},
        {"full_name": "acme/other", "private": True, "default_branch": "dev", "permissions": {}},
    ]  # fmt: skip
    registry = [
        RegistryEntry("shop-service", "acme", "shop-service", "ACTIVE"),
        RegistryEntry("gone", "acme", "gone", "DISABLED"),
    ]
    code, out, err = run(h, registry)
    assert code == 0, err
    assert "authenticated as: acme-bot" in out
    assert "token expiry: 2027-03-01 00:00:00 UTC" in out
    assert "repositories the token can access: 3" in out
    assert "acme/shop-service" in out and "private" in out and "admin,pull,push" in out
    assert "acme/public-lib" in out and "public" in out
    assert "reflects the user's role" in out
    lines = out.splitlines()
    assert any(" ACTIVE " in ln and ln.endswith("yes (200)") for ln in lines)
    assert any(" DISABLED " in ln and ln.endswith("no (404)") for ln in lines)
    assert [p for _m, p in h.calls].count("/user/repos") == 3
    for request in h.requests:
        assert request.method == "GET" and request.url.host == "api.github.com"
        assert request.headers["authorization"] == f"Bearer {FAKE_PAT}"
        assert FAKE_PAT not in str(request.url)


def test_no_expiry_and_an_unreachable_registry_still_succeed(tmp_path: Path) -> None:
    code, out, _err = run(hub(tmp_path), RuntimeError("EndpointConnectionError"))
    assert code == 0
    assert "token expiry: no expiry reported" in out
    assert "registry: skipped, not reachable (RuntimeError)" in out


def test_an_empty_registry_is_reported(tmp_path: Path) -> None:
    code, out, _err = run(hub(tmp_path), [])
    assert code == 0 and "no GitHub repositories registered" in out


@pytest.mark.parametrize(
    ("setup", "message"),
    [
        (lambda h: setattr(h, "token_valid", False), "github_token_invalid"),
        (lambda h: h.faults.append(Fault("GET", "^/user$", status=403)), "github_access_forbidden"),
        (lambda h: h.faults.append(Fault("GET", "^/user/repos$", status=403)),
         "github_access_forbidden"),
        (lambda h: h.faults.append(Fault("GET", "^/user$", status=429)), "provider_rate_limited"),
        (lambda h: h.faults.append(Fault("GET", "^/user$", status=502)), "provider_unavailable"),
        (lambda h: h.faults.append(Fault("GET", "^/user$", timeout=True)), "provider_timeout"),
        (lambda h: h.faults.append(Fault("GET", "^/user$", status=200, body={"x": 1})),
         "provider_response_invalid"),
    ],
)  # fmt: skip
def test_token_and_network_failures_exit_non_zero_with_a_fixed_code(
    tmp_path: Path, setup: Any, message: str
) -> None:
    h = hub(tmp_path)
    setup(h)
    code, _out, err = run(h)
    assert code == 1 and err == f"error: {message}\n"


def test_a_transport_failure_is_sanitised(tmp_path: Path) -> None:
    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"cannot reach {request.url}", request=request)

    code, _out, err = run(hub(tmp_path), transport=httpx.MockTransport(broken))
    assert code == 1 and err == "error: provider_unavailable\n"


def test_a_next_page_on_another_host_is_refused(tmp_path: Path) -> None:
    h = hub(tmp_path)
    real = h.handle

    def evil(request: httpx.Request) -> httpx.Response:
        response = real(request)
        if request.url.path == "/user/repos":
            response.headers["link"] = '<https://evil.example/user/repos?page=2>; rel="next"'
        return response

    code, _out, err = run(h, transport=httpx.MockTransport(evil))
    assert code == 1 and err == "error: provider_response_invalid\n"
    assert all(r.url.host == "api.github.com" for r in h.requests)


def test_a_missing_or_invalid_pat_fails_without_echoing_it(tmp_path: Path) -> None:
    code, _out, err = run(hub(tmp_path), token=None)
    assert code == 1 and err == "error: GITHUB_PAT_TOKEN is not set\n"

    classic = "ghp_" + "q" * 36
    out, err_io = io.StringIO(), io.StringIO()
    code = run_github(ARGS, out, err_io, load_settings=lambda _p: settings(classic))
    assert code == 1 and classic not in err_io.getvalue()
    assert "fine-grained personal access token" in err_io.getvalue()


def test_the_command_is_wired_into_the_cli(tmp_path: Path) -> None:
    env = tmp_path / "x.env"
    args = build_parser().parse_args(["github", "verify", "--env-file", str(env)])
    assert (args.area, args.command, args.env_file) == ("github", "verify", env)
