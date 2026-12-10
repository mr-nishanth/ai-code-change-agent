"""Browser support of the workflow steps (S2138): Story targets and the per-phase session.

The worker owns the session. A Story without a website target never starts a browser; a session
is opened for ONE agent phase run (so a retry or a repair always gets a fresh one) and removed on
every exit path (success, error, timeout, cancellation) by the provider's context manager.
"""

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import replace

from ai_code_change_agent.agents.coding.configuration import StoryBrowserTarget, StoryContext
from ai_code_change_agent.application.browser.evidence import BrowserEvidenceContext
from ai_code_change_agent.application.browser.ports import BrowserPort, BrowserProvider
from ai_code_change_agent.core.logging import get_logger
from ai_code_change_agent.domain.browser.targets import Outcome, extract_targets

_log = get_logger("browser_workflow")


def with_browser_targets(story: StoryContext, provider: BrowserProvider | None) -> StoryContext:
    """The Story with its browser targets and notes. Unchanged without a provider (browser
    disabled) and for a Story that names no website."""
    if provider is None:
        return story
    found = extract_targets(
        description=story.description,
        acceptance_criteria=story.acceptance_criteria,
        environment=story.environment,
        ignore_hosts=provider.ignore_hosts,
        policy=provider.policy,
    )
    notes: list[str] = []
    if found.outcome is Outcome.AMBIGUOUS:
        notes.append(
            "The Story contains several URLs and none is labelled as the application, so the "
            "browser is not used. If the website matters, the Story author must say which one."
        )
    elif found.outcome is Outcome.REJECTED_ONLY:
        notes.append(f"{len(found.rejected)} URL(s) in the Story were refused; no browser is used.")
    elif found.outcome is Outcome.SELECTED and found.rejected:
        notes.append(f"{len(found.rejected)} other URL(s) in the Story were refused.")
    targets = tuple(StoryBrowserTarget(t.url.url, t.label) for t in found.targets)
    refs = provider.credential_refs(t.url.host for t in found.targets) if found.targets else ()
    return replace(
        story, browser_targets=targets, browser_notes=tuple(notes), browser_credentials=refs
    )


@asynccontextmanager
async def browser_for_phase(
    provider: BrowserProvider | None,
    story: StoryContext,
    evidence: BrowserEvidenceContext | None = None,
) -> AsyncIterator[tuple[StoryContext, BrowserPort | None]]:
    """(story, port) for one agent run. No provider or no target: (story, None), nothing started.
    A session that cannot start does not fail the attempt: the agent continues without a browser
    and is told so (a fixed note; the real code is logged). The session is removed on every exit
    path; a failure while removing it AFTER the agent finished is logged, never loses the result."""
    if provider is None or not story.browser_targets:
        yield story, None
        return
    finished = False
    try:
        async with AsyncExitStack() as stack:
            port: BrowserPort | None = None
            try:
                port = await stack.enter_async_context(
                    provider.open(evidence, targets=tuple(t.url for t in story.browser_targets))
                )
            except Exception as exc:  # Docker or the image unavailable: carry on without a browser
                _log.warning(
                    "browser_session_unavailable",
                    code=str(getattr(exc, "code", type(exc).__name__))[:64],
                )
            if port is None:
                note = (
                    "The browser could not be started (browser_unavailable); "
                    "no website was inspected."
                )
                run_story = replace(
                    story,
                    browser_targets=(),
                    browser_credentials=(),
                    browser_notes=(*story.browser_notes, note),
                )
            else:
                run_story = story
            yield run_story, port
            finished = True
    except Exception as exc:
        if not finished:
            raise  # the agent's own failure (or a cancellation): propagate unchanged
        _log.warning("browser_session_cleanup_failed", code=type(exc).__name__[:64])
