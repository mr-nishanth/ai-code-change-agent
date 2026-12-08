"""The Story's task options: the configured Jira multi-checkbox field, parsed by one pure function."""

import pytest

from ai_code_change_agent.application.jira.models import JiraCustomField, JiraIssue, JiraRichText
from ai_code_change_agent.application.jira.task_options import (
    LABELS,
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


@pytest.mark.parametrize(
    ("label", "option"),
    [
        ("Skip validation", TaskOption.SKIP_VALIDATION),
        ("No new tests", TaskOption.NO_NEW_TESTS),
        ("No new test files", TaskOption.NO_NEW_TEST_FILES),
        ("No test file changes", TaskOption.NO_TEST_FILE_CHANGES),
    ],
)
def test_each_label_is_one_option(label: str, option: TaskOption) -> None:
    parsed = parse_task_options(issue_with(checkboxes(label)))
    assert parsed.options == frozenset({option})
    assert parsed.codes == (option,) and parsed.labels == (LABELS[option],)
    # exact labels, compared case-insensitively
    assert parse_task_options(issue_with(checkboxes(label.upper()))) == parsed
    assert parse_task_options(issue_with(checkboxes(label.lower()))) == parsed


def test_several_options_are_kept_in_a_fixed_order_and_flags_read_them() -> None:
    parsed = parse_task_options(
        issue_with(checkboxes("No test file changes", "Skip validation", "skip validation"))
    )
    assert parsed.codes == (TaskOption.SKIP_VALIDATION, TaskOption.NO_TEST_FILE_CHANGES)
    assert parsed.skip_validation and parsed.no_test_file_changes and parsed.forbids_new_tests
    assert not parsed.no_new_tests and not parsed.no_new_test_files
    assert bool(parsed) is True


@pytest.mark.parametrize(
    "value", [None, [], "unconfigured", "absent"], ids=["null", "empty", "unconfigured", "absent"]
)
def test_missing_null_or_empty_is_no_option(value: object) -> None:
    if value == "unconfigured":
        issue = map_issue({"id": "1", "key": "SHOP-1", "fields": {FIELD_ID: checkboxes("x")}}, {})
    elif value == "absent":
        issue = issue_with(None, present=False)
    else:
        issue = issue_with(value)
    parsed = parse_task_options(issue)
    assert parsed == NO_OPTIONS and not parsed and parsed.codes == ()
    assert not parsed.skip_validation and not parsed.forbids_new_tests


def test_an_unknown_label_is_a_typed_refusal() -> None:
    with pytest.raises(TaskOptionError) as caught:
        parse_task_options(issue_with(checkboxes("Skip validation", "Skip review")))
    assert caught.value.code == TASK_OPTION_UNRECOGNISED == "task_option_unrecognised"
    assert "Skip review" not in str(caught.value)  # the untrusted label is never echoed
    with pytest.raises(TaskOptionError):  # near misses are not labels
        parse_task_options(issue_with(checkboxes(" Skip validation")))
    with pytest.raises(TaskOptionError):
        parse_task_options(issue_with(checkboxes("Skip-validation")))


@pytest.mark.parametrize(
    "value",
    [
        "Skip validation",  # a text field
        {"value": "Skip validation", "id": "1"},  # a single select, not a checkbox list
        ["Skip validation"],  # a labels field: plain strings, not options
        [{"name": "Skip validation"}],  # components/versions
        [{"accountId": "abc", "displayName": "Skip validation"}],  # users
        {"type": "doc", "version": 1, "content": []},  # rich text
        True,
        3,
        [{"value": "Skip validation"}, 7],  # a list with a non-option member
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
        description=JiraRichText(text="Options: Skip validation, No new tests"),
        custom_fields={TASK_OPTIONS_FIELD: JiraCustomField(field_id=FIELD_ID, kind="null")},
    )
    assert parse_task_options(issue) == NO_OPTIONS


def test_the_snapshot_round_trips_and_refuses_unknown_codes() -> None:
    parsed = parse_task_options(issue_with(checkboxes("No new tests", "Skip validation")))
    assert TaskOptions.of_snapshot(parsed.codes) == parsed
    assert TaskOptions.of_snapshot(None) == NO_OPTIONS
    assert TaskOptions.of_snapshot(()) == NO_OPTIONS
    with pytest.raises(ValueError):
        TaskOptions.of_snapshot(("skip_everything",))  # type: ignore[arg-type]


def test_the_model_is_frozen() -> None:
    parsed = parse_task_options(issue_with(checkboxes("No new tests")))
    with pytest.raises(AttributeError):
        parsed.options = frozenset()  # type: ignore[misc]
