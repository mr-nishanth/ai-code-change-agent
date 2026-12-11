"""Where a Jira issue of any type names its website: description, acceptance criteria and the
Environment field. The targets found are what the browser session is authorised for."""

from __future__ import annotations

import pytest

from ai_code_change_agent.agents.coding.configuration import StoryContext
from ai_code_change_agent.application.jira.story import story_of
from ai_code_change_agent.domain.browser.targets import Outcome, extract_targets
from ai_code_change_agent.integrations.jira.issues import BASE_FIELDS
from ai_code_change_agent.integrations.jira.mapper import map_issue
from ai_code_change_agent.orchestration.browser import browser_for_phase, with_browser_targets
from tests.unit.browser.test_workflow_browser import FakeProvider


def story(description: str | None, environment: str | None = None) -> StoryContext:
    return StoryContext(
        issue_key="KAN-1",
        summary="s",
        description=description,
        acceptance_criteria=(),
        repository_key="o/r",
        base_commit_sha="0" * 40,
        environment=environment,
    )


def urls(context: StoryContext) -> list[str]:
    return [t.url for t in with_browser_targets(context, FakeProvider()).browser_targets]


def test_the_environment_field_is_requested_from_jira() -> None:
    assert "environment" in BASE_FIELDS


@pytest.mark.parametrize("issue_type", ["Story", "Bug", "Task", "Epic", "Sub-task", "Spike"])
def test_every_issue_type_keeps_its_environment_field(issue_type: str) -> None:
    issue = map_issue(
        {
            "id": "1",
            "key": "KAN-1",
            "fields": {
                "summary": "s",
                "issuetype": {"name": issue_type},
                "environment": "http://10.0.0.25:8080",
            },
        },
        {},
    )
    assert story_of(issue).environment == "http://10.0.0.25:8080"


@pytest.mark.parametrize(
    "environment",
    [
        "http://10.0.0.25:8080",
        "Staging server: http://10.0.0.25:8080",
        "Chrome 156\nhttp://10.0.0.25:8080",
    ],
)
def test_a_url_in_the_environment_field_is_a_target(environment: str) -> None:
    assert urls(story("It crashes.", environment)) == ["http://10.0.0.25:8080/"]


def test_a_documentation_link_in_the_environment_field_is_not_a_target() -> None:
    assert urls(story(None, "Docs: https://docs.example.com/setup")) == []


def test_targets_of_both_fields_are_merged_and_deduplicated() -> None:
    found = urls(
        story(
            "Website: http://web.corp:3000\nAPI URL: http://api.corp:9000",
            "http://web.corp:3000/",
        )
    )
    assert found == ["http://web.corp:3000/", "http://api.corp:9000/"]


def test_an_invalid_environment_url_is_rejected() -> None:
    result = extract_targets(description=None, environment="ftp://files.corp/x")
    assert result.outcome is Outcome.REJECTED_ONLY


@pytest.mark.parametrize("host", ["fa\u00df.example", "\u03b2\u03c2.example", "a\u200db.example"])
def test_a_name_the_old_idna_rules_would_turn_into_another_domain_is_refused(host: str) -> None:
    result = extract_targets(description=f"Website: https://{host}/")
    assert result.outcome is Outcome.REJECTED_ONLY


def test_an_ordinary_international_name_is_still_accepted() -> None:
    result = extract_targets(description="Website: https://m\u00fcnchen.example/")
    assert [t.url.host for t in result.targets] == ["xn--mnchen-3ya.example"]


def test_ambiguous_description_urls_stay_unbrowsed() -> None:
    result = extract_targets(description="http://a.corp\nand\nhttp://b.corp")
    assert result.outcome is Outcome.AMBIGUOUS and not result.targets


async def test_the_session_is_opened_for_exactly_the_issues_targets() -> None:
    provider = FakeProvider()
    context = with_browser_targets(story("Website: http://web.corp:3000"), provider)
    async with browser_for_phase(provider, context):
        pass
    assert provider.targets == ["http://web.corp:3000/"]
