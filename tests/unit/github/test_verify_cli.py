"""`ai-code-change github verify`: read-only PAT checks against the fake GitHub (no network)."""

import argparse
import io
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from ai_code_change_agent.cli.github import run_github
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


def settings(token: str | None = FAKE_PAT, *, allow_classic: bool = True) -> Settings:
    owner = "acme" if token is not None else None
    return Settings(
        _env_file=None,
        github_pat_token=token,
        github_pat_token_owner=owner,
        github_allow_classic_tokens=allow_classic,
    )


def run(
    h: FakeGitHub,
    *,
    token: str | None = FAKE_PAT,
    transport: httpx.AsyncBaseTransport | None = None,
    args: argparse.Namespace = ARGS,
) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = run_github(
        args, out, err,
        load_settings=lambda _p: settings(token),
        verifier=lambda auth: GitHubAccessVerifier(auth=auth,
                                                   transport=transport or h.transport()),
    )  # fmt: skip
    assert FAKE_PAT not in out.getvalue() + err.getvalue()
    assert h.writes() == []  # GET only, always
    return code, out.getvalue(), err.getvalue()


def test_verify_reports_owner_expiry_and_every_repository(tmp_path: Path) -> None:
    h = hub(tmp_path)
    h.token_expiry = "2027-03-01 00:00:00 UTC"
    h.page_size = 1  # three pages: pagination is followed
    h.other_repositories = [
        {"full_name": "acme/public-lib", "private": False, "default_branch": "main",
         "permissions": {"admin": False, "push": False, "pull": True}},
        {"full_name": "acme/other", "private": True, "default_branch": "dev", "permissions": {}},
    ]  # fmt: skip
    code, out, err = run(h)
    assert code == 0, err
    assert "authenticated as: acme-bot" in out
    assert "token expiry: 2027-03-01 00:00:00 UTC" in out
    assert "repositories the token can access: 3" in out
    lines = out.splitlines()
    shop = next(ln for ln in lines if ln.startswith("acme/shop-service "))
    assert shop.split() == ["acme/shop-service", "private", "main", "admin,pull,push"]
    lib = next(ln for ln in lines if ln.startswith("acme/public-lib "))
    assert lib.split() == ["acme/public-lib", "public", "main", "pull"]
    other = next(ln for ln in lines if ln.startswith("acme/other "))
    assert other.split() == ["acme/other", "private", "dev", "-"]
    assert "reflects the user's role" in out
    assert [p for _m, p in h.calls].count("/user/repos") == 3
    for request in h.requests:
        assert request.method == "GET" and request.url.host == "api.github.com"
        assert request.headers["authorization"] == f"Bearer {FAKE_PAT}"
        assert FAKE_PAT not in str(request.url)


def test_no_expiry_still_succeeds(tmp_path: Path) -> None:
    code, out, _err = run(hub(tmp_path))
    assert code == 0
    assert "token expiry: no expiry reported" in out
    assert "registry" not in out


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
    assert code == 1 and err == "error: neither GITHUB_PAT_TOKENS nor GITHUB_PAT_TOKEN is set\n"

    classic = "ghp_" + "q" * 36
    out, err_io = io.StringIO(), io.StringIO()
    code = run_github(
        ARGS, out, err_io, load_settings=lambda _p: settings(classic, allow_classic=False)
    )
    assert code == 1 and classic not in err_io.getvalue()
    assert "fine-grained personal access token" in err_io.getvalue()


def test_the_command_is_wired_into_the_cli(tmp_path: Path) -> None:
    env = tmp_path / "x.env"
    args = build_parser().parse_args(["github", "verify", "--env-file", str(env)])
    assert (args.area, args.command, args.env_file) == ("github", "verify", env)


def test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback(tmp_path: Path) -> None:
    h = hub(tmp_path)
    real = h.handle

    def broken_link(request: httpx.Request) -> httpx.Response:
        response = real(request)
        if request.url.path == "/user/repos":
            response.headers["link"] = '<https://api.github.com:abc/user/repos>; rel="next"'
        return response

    code, _out, err = run(h, transport=httpx.MockTransport(broken_link))
    assert code == 1 and err == "error: provider_response_invalid\n"


def test_json_output_is_one_document_without_the_token(tmp_path: Path) -> None:
    h = hub(tmp_path)
    h.token_expiry = "2027-03-01 00:00:00 UTC"
    args = argparse.Namespace(env_file=None, json=True)
    code, out, err = run(h, args=args)
    assert code == 0 and err == ""
    doc = json.loads(out)
    assert doc["login"] == "acme-bot" and doc["expiry"] == "2027-03-01 00:00:00 UTC"
    assert doc["repositories"] == [
        {"full_name": "acme/shop-service", "visibility": "private", "default_branch": "main",
         "permissions": {"admin": True, "pull": True, "push": True}},
    ]  # fmt: skip
    assert "user's role" in doc["permissions_note"]
    assert set(doc) == {"login", "expiry", "repositories", "permissions_note"}
    assert "github_pat_" not in out and "authorization" not in out.lower()


def test_the_json_flag_is_parsed_and_strict_is_gone() -> None:
    assert build_parser().parse_args(["--json", "github", "verify"]).json is True
    with pytest.raises(SystemExit):
        build_parser().parse_args(["github", "verify", "--strict"])
