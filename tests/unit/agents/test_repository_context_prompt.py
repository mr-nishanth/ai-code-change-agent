from ai_code_change_agent.agents.coding import prompts
from ai_code_change_agent.agents.coding.configuration import MultiRepoBrief, StoryContext


def story(**over: object) -> StoryContext:
    values: dict[str, object] = {
        "issue_key": "SHOP-1",
        "summary": "[automation] Migrate the scheduler",
        "description": None,
        "acceptance_criteria": (),
        "repository_key": "acme/automation",
        "base_commit_sha": "a" * 40,
        **over,
    }
    return StoryContext(**values)  # type: ignore[arg-type]


def test_a_single_repository_run_is_told_what_its_repository_is_for() -> None:
    text = prompts._multi_repo_block(
        story(repository_role="Automation backend", repository_description="Runs scheduled jobs.")
    )
    assert "Role: Automation backend" in text
    assert "Description: Runs scheduled jobs." in text


def test_nothing_is_added_without_a_mapping() -> None:
    assert prompts._multi_repo_block(story()) == ""


def test_a_multi_repository_run_is_told_what_the_other_repositories_are_for() -> None:
    brief = MultiRepoBrief(
        role="Automation backend",
        responsibility="Runs scheduled jobs.",
        siblings=("acme/billing",),
        downstream=(),
        sibling_parts=(("acme/billing", "Billing backend", "Handles subscriptions."),),
    )
    text = prompts._multi_repo_block(story(multi_repo=brief))
    assert "You work ONLY in this repository (acme/automation)" in text
    assert "acme/billing: Billing backend; Handles subscriptions." in text
    assert "their changes are not yours" in text
