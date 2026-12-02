"""The task prompt names the Story's credential references (names only) for browser_login."""

import json
from dataclasses import replace

from ai_code_change_agent.agents.coding.configuration import StoryBrowserTarget
from ai_code_change_agent.agents.coding.prompts import planning_task
from tests.unit.agents.test_coding_agent import STORY

WITH_SITE = replace(STORY, browser_targets=(StoryBrowserTarget("http://intranet.corp:8080/app"),))


def test_no_references_means_login_is_unavailable_and_no_names_appear() -> None:
    text = planning_task(WITH_SITE)
    assert "browser_login is unavailable" in text
    assert "credential references" not in text


def test_references_are_listed_as_a_quoted_json_list() -> None:
    refs = ("intranet-admin", 'odd"\nname')
    text = planning_task(replace(WITH_SITE, browser_credentials=refs))
    assert f"names): {json.dumps(list(refs))}" in text
    assert "\nname" not in text.replace(json.dumps(list(refs)), "")  # no raw newline injection
    assert "unavailable" not in text


def test_no_browser_targets_means_no_credential_text() -> None:
    text = planning_task(replace(STORY, browser_credentials=("intranet-admin",)))
    assert "intranet-admin" not in text
