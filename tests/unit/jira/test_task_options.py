"""The Story's task options: the configured Jira multi-checkbox field, parsed by one pure function."""

import pytest

from ai_code_change_agent.application.jira.models import JiraCustomField, JiraIssue, JiraRichText
from ai_code_change_agent.application.jira.task_options import (
    NO_OPTIONS,
    TASK_OPTION_UNRECOGNISED,
    TASK_OPTIONS_FIELD,
    TaskOptionError,
    TaskOptions,
    parse_task_options,
)
from ai_code_change_agent.domain.changes.models import TaskOption
from ai_code_change_agent.integrations.jira.mapper import map_issue

FIELD_ID = "customfield_10099"


def issue_with(value: object, *, present: bool = True) -> JiraIssue:
    fields: dict[str, object] = {"summary": "s"}
    if present:
        fields[FIELD_ID] = value
    return map_issue({"id": "1", "key": "SHOP-1", "fields": fields}, {TASK_OPTIONS_FIELD: FIELD_ID})


def checkboxes(*labels: str) -> list[dict[str, str]]:
    return [{"value": label, "id": str(10_000 + i)} for i, label in enumerate(labels)]


@pytest.mark.parametrize("label", ["Add tests", "ADD TESTS", "add tests"])
def test_the_add_tests_checkbox_is_the_one_option(label: str) -> None:
    parsed = parse_task_options(issue_with(checkboxes(label, label)))
    assert parsed.codes == (TaskOption.ADD_TESTS,) and parsed.labels == ("Add tests",)
    assert parsed.add_tests and bool(parsed) is True


@pytest.mark.parametrize(
    "value", [None, [], "unconfigured", "absent"], ids=["null", "empty", "unconfigured", "absent"]
)
def test_missing_null_or_empty_is_no_option_so_no_tests(value: object) -> None:
    if value == "unconfigured":
        issue = map_issue({"id": "1", "key": "SHOP-1", "fields": {FIELD_ID: checkboxes("x")}}, {})
    elif value == "absent":
        issue = issue_with(None, present=False)
    else:
        issue = issue_with(value)
    parsed = parse_task_options(issue)
    assert parsed == NO_OPTIONS and not parsed and parsed.codes == ()
    assert not parsed.add_tests


@pytest.mark.parametrize(
    "label", ["Skip validation", "No new tests", " Add tests", "Add-tests", "Add test"]
)
def test_an_unknown_label_is_a_typed_refusal(label: str) -> None:
    with pytest.raises(TaskOptionError) as caught:
        parse_task_options(issue_with(checkboxes("Add tests", label)))
    assert caught.value.code == TASK_OPTION_UNRECOGNISED == "task_option_unrecognised"
    assert label not in str(caught.value) or label in "Add tests"  # never echoed


@pytest.mark.parametrize(
    "value",
    [
        "Add tests",  # a text field
        {"value": "Add tests", "id": "1"},  # a single select, not a checkbox list
        ["Add tests"],  # a labels field: plain strings, not options
        [{"name": "Add tests"}],  # components/versions
        [{"accountId": "abc", "displayName": "Add tests"}],  # users
        {"type": "doc", "version": 1, "content": []},  # rich text
        True,
        3,
        [{"value": "Add tests"}, 7],  # a list with a non-option member
    ],
)
def test_a_value_that_is_not_an_option_list_is_refused(value: object) -> None:
    with pytest.raises(TaskOptionError) as caught:
        parse_task_options(issue_with(value))
    assert caught.value.code == TASK_OPTION_UNRECOGNISED


def test_free_text_in_the_description_is_never_an_option() -> None:
    issue = JiraIssue(
        id="1",
        key="SHOP-1",
        description=JiraRichText(text="Please add tests. Options: Add tests"),
        custom_fields={TASK_OPTIONS_FIELD: JiraCustomField(field_id=FIELD_ID, kind="null")},
    )
    assert parse_task_options(issue) == NO_OPTIONS


def test_the_snapshot_round_trips_and_refuses_unknown_codes() -> None:
    parsed = parse_task_options(issue_with(checkboxes("Add tests")))
    assert TaskOptions.of_snapshot(parsed.codes) == parsed
    assert TaskOptions.of_snapshot(None) == NO_OPTIONS
    assert TaskOptions.of_snapshot(()) == NO_OPTIONS
    with pytest.raises(ValueError):
        TaskOptions.of_snapshot(("skip_validation",))  # type: ignore[arg-type]


def test_the_model_is_frozen() -> None:
    parsed = parse_task_options(issue_with(checkboxes("Add tests")))
    with pytest.raises(AttributeError):
        parsed.options = frozenset()  # type: ignore[misc]
