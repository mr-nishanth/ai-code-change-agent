"""Operator guidance per unresolved-repository failure code, and the run-story preflight message."""

import pytest
from scripts import run_story

from ai_code_change_agent.application.git_providers.ports import RepositoryAccessError
from ai_code_change_agent.application.repositories.diagnostics import live_guidance
from ai_code_change_agent.cli.main import build_parser
from ai_code_change_agent.domain.repositories.resolution import ResolutionOutcome as O
from ai_code_change_agent.domain.repositories.resolution import ResolutionResult
from tests.unit.test_run_story import _Github, _raw, _settings, _stores


def test_the_suggested_verify_command_parses_with_the_real_cli() -> None:
    build_parser().parse_args(["github", "verify"])


@pytest.mark.parametrize(
    ("code", "fix"),
    [
        ("repository_selection_required", "Start the Story's Summary"),
        ("repository_declaration_missing", "Start the Story's Summary"),
        ("repository_declaration_malformed", "Close the bracket"),
        ("repository_declaration_ambiguous", "one bracket group"),
        ("repository_keyword_empty", "empty entry"),
        ("repository_keyword_invalid", "letters, digits"),
        ("repository_keyword_limit", "too many keywords"),
        ("repository_keyword_unknown", "mappings list"),
        ("repository_mapping_disabled", "disabled"),
        ("repository_mapping_invalid", "incomplete or invalid"),
        ("repository_reference_duplicate", "selected twice"),
        ("repository_selection_ambiguous", "declare fewer"),
        ("github_owner_not_configured", "GITHUB_PAT_TOKENS"),
        ("github_push_permission_missing", "write"),
        ("repository_reference_invalid", "exactly owner/repo"),
        ("github_credential_invalid", "GITHUB_PAT_TOKENS"),
        ("github_access_denied", "Only select repositories"),
        ("repository_not_accessible", "Only select repositories"),
        ("github_rate_limited", "run again"),
        ("github_unavailable", "run again"),
        ("repository_profile_unsupported", "Python"),
    ],
)
def test_live_guidance_names_the_pat_or_story_fix(code: str, fix: str) -> None:
    text = "\n".join(live_guidance(ResolutionResult(O.ACCESS_REFUSED, code, code=code)))
    assert fix in text
    assert "repositories register" not in text and "map-project" not in text


def test_live_guidance_for_an_unknown_code_uses_the_advice() -> None:
    result = ResolutionResult(O.ACCESS_REFUSED, "x", code="something_new", advice="Do this.")
    assert live_guidance(result) == ["Do this."]


async def test_run_story_preflight_prints_the_live_fix_without_registering() -> None:
    github = _Github(RepositoryAccessError("repository_not_accessible", advice="x"))
    with pytest.raises(run_story.StopRun) as raised:
        await run_story.preflight(_settings(), _stores(github=github), _raw())
    message = str(raised.value)
    assert "repository_not_accessible" in message and "Only select repositories" in message
    assert "repositories register" not in message
    assert raised.value.code == run_story.EXIT_REFUSED
