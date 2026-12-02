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
        ("repository_selection_required", "Repository: owner/repo"),
        ("repository_selection_ambiguous", "exactly one"),
        ("repository_reference_invalid", "no URL"),
        ("github_authentication_failed", "GITHUB_PAT_TOKEN"),
        ("github_access_denied", "Only select repositories"),
        ("github_repository_inaccessible", "Only select repositories"),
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
    github = _Github(RepositoryAccessError("github_repository_inaccessible", advice="x"))
    with pytest.raises(run_story.StopRun) as raised:
        await run_story.preflight(_settings(), _stores(github=github), _raw())
    message = str(raised.value)
    assert "github_repository_inaccessible" in message and "Only select repositories" in message
    assert "repositories register" not in message
    assert raised.value.code == run_story.EXIT_REFUSED
