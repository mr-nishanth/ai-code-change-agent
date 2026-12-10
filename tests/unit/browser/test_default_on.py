"""The browser is on by default. It still starts only when an issue names a website, so an issue
without one is unaffected, even on a machine that has no browser image."""

from __future__ import annotations

from typing import Any

import pytest

from ai_code_change_agent import composition
from ai_code_change_agent.agents.coding.configuration import StoryContext
from ai_code_change_agent.composition import build_browser_provider, require_browser_image
from ai_code_change_agent.core.config import Settings
from ai_code_change_agent.orchestration.browser import browser_for_phase, with_browser_targets

STORY = StoryContext("SHOP-1", "Fix greet", "no website here", ("greet works",), "shop", "c" * 40)


def settings(**kw: Any) -> Settings:
    return Settings(_env_file=None, **kw)


def test_the_browser_is_on_by_default() -> None:
    assert settings().browser_enabled is True
    assert build_browser_provider(settings()) is not None
    assert build_browser_provider(settings(browser_enabled=False)) is None


async def test_an_issue_without_a_website_never_needs_the_browser_image(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = build_browser_provider(settings(browser_image="acca-not-built:0"))
    assert provider is not None

    def opened(*_a: object, **_kw: object) -> None:
        raise AssertionError("a browser was started for an issue without a website")

    monkeypatch.setattr(provider, "open", opened)
    story = with_browser_targets(STORY, provider)
    assert story == STORY  # exactly what the agent gets with the browser off
    async with browser_for_phase(provider, story) as (run_story, port):
        assert run_story == STORY and port is None


@pytest.mark.parametrize("env", ["staging", "production"])
def test_a_deployment_that_configured_no_browser_image_starts_without_a_browser(
    env: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only the reviewed image may run there, and none is configured: no browser, and the worker
    still starts. Asking for it (BROWSER_ENABLED=true) without the image is refused, as before."""

    def unread() -> None:
        raise AssertionError("the release manifest was read")

    monkeypatch.setattr(composition, "load_browser_release_manifest", unread)
    deployed = settings().model_copy(update={"app_env": env})
    require_browser_image(deployed)
    assert build_browser_provider(deployed) is None
