"""The Story's task options in the agent's prompts: platform instructions outside every untrusted
frame, for planning, implementation, repair, review revisions and multi-repository children; under
any no-test option nothing asks the agent for tests."""

from dataclasses import replace

from ai_code_change_agent.agents.coding.configuration import MultiRepoBrief
from ai_code_change_agent.agents.coding.prompts import (
    IMPLEMENTATION_SYSTEM,
    PLANNING_SYSTEM,
    implementation_system,
    implementation_task,
    planning_system,
    planning_task,
)
from ai_code_change_agent.domain.changes.models import TaskOption
from tests.support.workflow import PLAN
from tests.unit.agents.test_coding_agent import STORY, frames, outside

NO_TESTS = (TaskOption.NO_NEW_TESTS, TaskOption.NO_NEW_TEST_FILES, TaskOption.NO_TEST_FILE_CHANGES)
HEADER = "TASK OPTIONS (platform instructions"


def test_without_options_the_prompts_are_unchanged() -> None:
    assert implementation_system(()) == IMPLEMENTATION_SYSTEM
    assert planning_system(()) == PLANNING_SYSTEM
    assert HEADER not in planning_task(STORY)
    assert HEADER not in implementation_task(STORY, PLAN)


def test_options_are_platform_instructions_in_every_phase() -> None:
    story = replace(
        STORY,
        task_options=(TaskOption.NO_TEST_FILE_CHANGES,),
        review_feedback="please rename it",
        revision_number=1,
        multi_repo=MultiRepoBrief(
            role="api", responsibility=None, downstream=(), sibling_parts=(("web", None, None),)
        ),
    )
    for task in (
        planning_task(story),
        implementation_task(story, PLAN),
        implementation_task(story, PLAN, feedback="task_options: No test file changes"),
    ):
        rest = outside(task)
        assert HEADER in rest
        assert "Do not create, modify or delete any test file" in rest
        assert all(HEADER not in body for body in frames(task).values())


def test_no_test_options_never_ask_for_tests() -> None:
    for option in NO_TESTS:
        system = implementation_system((option,))
        assert "new behaviour has tests" not in system
        assert "is imported (directly or through other modules) by a test file" not in system
        assert "never add" in system.lower()
        plan_system = planning_system((option,))
        assert "the tests you will add or update" not in plan_system
    only_new_tests = outside(implementation_task(replace(STORY, task_options=(NO_TESTS[0],)), PLAN))
    assert "Do not add any new test function" in only_new_tests


def test_skip_validation_is_stated_to_the_agent() -> None:
    story = replace(STORY, task_options=(TaskOption.SKIP_VALIDATION,))
    text = outside(implementation_task(story, PLAN))
    assert "SKIP VALIDATION" in text and "NOT VALIDATED" in text
    # the static checks still apply: the scope and protected-path rules are not lifted
    assert "static checks still apply" in text


def test_an_unvalidated_upstream_contract_is_marked() -> None:
    story = replace(
        STORY,
        multi_repo=MultiRepoBrief(
            role="web",
            responsibility=None,
            sibling_parts=(("api", None, None),),
            downstream=(),
            upstream_contracts=(("api", "a" * 64, "GET /x"),),
            unvalidated_upstreams=("api",),
        ),
    )
    text = outside(planning_task(story))
    assert "was NOT VALIDATED" in text and "produced by a validated run" not in text
