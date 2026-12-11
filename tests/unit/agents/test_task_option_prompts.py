"""The "Add tests" task option in the agent's prompts: without it (the default) nothing asks the
agent to write or run tests, in planning, implementation, repair, review revisions and
multi-repository children."""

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
from tests.unit.agents.test_coding_agent import STORY, outside


def test_by_default_no_prompt_asks_for_tests() -> None:
    system = implementation_system(())
    assert system == IMPLEMENTATION_SYSTEM and planning_system(()) == PLANNING_SYSTEM
    assert "new behaviour has tests" not in system
    assert "is imported (directly or through other modules)" not in system
    assert "build, test and diagnose" not in system
    assert "never create, modify or delete a test file" in system
    assert "do not run the\n   test suite" in system
    assert "py_compile" in system
    plan_system = planning_system(())
    assert "the tests you will add or update" not in plan_system
    assert "EMPTY `tests` list" in plan_system


def test_the_default_task_never_names_the_test_command() -> None:
    story = replace(STORY, validation_commands=("python -m pytest -q",))
    for task in (planning_task(story), implementation_task(story, PLAN, feedback="syntax: x")):
        assert "python -m pytest" not in task
        assert "runs no tests for this Story" in outside(task)


def test_add_tests_asks_for_tests_and_names_the_commands() -> None:
    options = (TaskOption.ADD_TESTS,)
    assert "new behaviour has tests" in implementation_system(options)
    assert "is imported (directly or through other modules)" in implementation_system(options)
    assert "the tests you will add or update" in planning_system(options)
    story = replace(STORY, task_options=options, validation_commands=("python -m pytest -q",))
    assert "python -m pytest -q" in outside(planning_task(story))


def test_by_default_no_prompt_claims_packages_are_installed() -> None:
    plan_system = planning_system(())
    assert "discovers and provisions" not in plan_system
    assert "Leave `dependencies` EMPTY" in plan_system
    system = implementation_system(())
    assert "already importable" not in system
    assert "are NOT installed" in system
    with_tests = (TaskOption.ADD_TESTS,)
    assert "discovers and provisions" in planning_system(with_tests)
    assert "already importable (read-only, under /opt/deps)" in implementation_system(with_tests)


def test_an_untested_upstream_contract_is_marked() -> None:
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
    assert "ran NO TESTS" in text and "produced by a validated run" not in text
