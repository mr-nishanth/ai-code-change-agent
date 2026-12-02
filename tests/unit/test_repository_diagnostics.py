"""Operator guidance per unresolved-repository outcome, and the run-story preflight message."""

import pytest
from scripts import run_story

from ai_code_change_agent.application.repositories.diagnostics import registration_guidance
from ai_code_change_agent.cli.main import build_parser
from ai_code_change_agent.domain.repositories.resolution import ResolutionOutcome as O
from ai_code_change_agent.domain.repositories.resolution import ResolutionResult
from tests.unit.test_run_story import _raw, _settings, _stores

REGISTER = (
    "uv run ai-code-change repositories register --from-provider OWNER/NAME --project KAN --enable"
)


def _text(outcome: O, detail: str, project: str | None = "KAN") -> str:
    return "\n".join(registration_guidance(ResolutionResult(outcome, detail), project))


@pytest.mark.parametrize(
    ("outcome", "detail", "command"),
    [
        (O.UNKNOWN_REPOSITORY, "reference_not_registered", REGISTER),
        (O.UNKNOWN_REPOSITORY, "mapped_repository_missing", REGISTER),
        (O.DISABLED_REPOSITORY, "repository_disabled", "repositories enable KEY"),
        (O.PROJECT_NOT_AUTHORISED, "no_active_project_mapping", "repositories map-project KAN KEY"),
        (O.PROFILE_MISSING, "no_active_profile_version", "repositories init-profile KEY"),
        (O.MISSING_REFERENCE, "no_reference_and_no_project_mapping", "map-project KAN KEY"),
    ],
)
def test_each_outcome_names_its_existing_command(outcome: O, detail: str, command: str) -> None:
    text = _text(outcome, detail)
    assert command in text and "repositories list" in text and "repositories resolve" in text


def test_unknown_repository_mentions_provider_authorization_failures() -> None:
    assert "authorization error" in _text(O.UNKNOWN_REPOSITORY, "reference_not_registered")


def test_project_key_is_never_taken_from_unvalidated_text() -> None:
    assert "map-project PROJECT KEY" in _text(
        O.PROJECT_NOT_AUTHORISED, "no_active_project_mapping", "KAN; rm -rf /"
    )


def test_every_suggested_command_parses_with_the_real_cli() -> None:
    parser = build_parser()
    args = parser.parse_args(REGISTER.removeprefix("uv run ai-code-change ").split())
    assert (args.command, args.from_provider, args.project, args.enable) == (
        "register", "OWNER/NAME", ["KAN"], True,
    )  # fmt: skip
    for argv in (
        ["repositories", "enable", "KEY"],
        ["repositories", "map-project", "KAN", "KEY"],
        ["repositories", "init-profile", "KEY"],
        ["repositories", "list"],
        ["repositories", "show", "KEY"],
        ["repositories", "resolve", "--project", "KAN", "--reference", "OWNER/NAME"],
        ["github", "verify"],
    ):
        parser.parse_args(argv)


async def test_run_story_preflight_prints_the_fix_without_registering() -> None:
    stores = _stores(result=ResolutionResult(O.UNKNOWN_REPOSITORY, "reference_not_registered"))
    with pytest.raises(run_story.StopRun) as raised:
        await run_story.preflight(_settings(), stores, _raw())
    message = str(raised.value)
    assert "UNKNOWN_REPOSITORY (reference_not_registered)" in message and REGISTER in message
    assert "ai-code-change github verify" in message
    assert raised.value.code == run_story.EXIT_REFUSED
