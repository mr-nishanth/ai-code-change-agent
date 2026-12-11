"""The Story's task options: the configured Jira multi-checkbox field (JIRA_OPTIONS_FIELD).

There is one option, "Add tests". Without it (the default) no test is written, changed or run: the
change is only compiled and statically checked, and delivered marked as not tested. With it tests
are written and the change is validated by running them.

The field's checked option values are the only source; free text (the description, comments,
labels) is never parsed as an option. Labels are exact, compared case-insensitively. A field that
is unconfigured, absent, null or empty is no option; an unknown label or a value that is not a
list of select options is refused with `task_option_unrecognised` (the workflow BLOCKs before any
agent run). The parsed value is snapshotted on the attempt
(`CodeChangeAttempt.record_task_options`); later jobs rebuild it with `TaskOptions.of_snapshot`
and never read Jira again.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from ai_code_change_agent.application.jira.models import JiraIssue
from ai_code_change_agent.domain.changes.models import TaskOption

TASK_OPTIONS_FIELD = "task_options"  # logical name of the configured field in the Jira field map
TASK_OPTION_UNRECOGNISED = "task_option_unrecognised"

LABELS: dict[TaskOption, str] = {TaskOption.ADD_TESTS: "Add tests"}
_BY_LABEL = {label.casefold(): option for option, label in LABELS.items()}


class TaskOptionError(Exception):
    """The options field holds something that is not a known option. `detail` is a fixed token,
    never the untrusted value."""

    def __init__(self, detail: str) -> None:
        super().__init__(f"{TASK_OPTION_UNRECOGNISED}: {detail}")
        self.code = TASK_OPTION_UNRECOGNISED
        self.detail = detail


@dataclass(frozen=True)
class TaskOptions:
    options: frozenset[TaskOption] = frozenset()

    def __bool__(self) -> bool:
        return bool(self.options)

    @property
    def codes(self) -> tuple[TaskOption, ...]:
        """The options in their canonical order: the attempt snapshot's form."""
        return tuple(o for o in TaskOption if o in self.options)

    @property
    def labels(self) -> tuple[str, ...]:
        return tuple(LABELS[o] for o in self.codes)

    @property
    def add_tests(self) -> bool:
        """The Story asked for tests: they are written, and the change is validated by them."""
        return TaskOption.ADD_TESTS in self.options

    @classmethod
    def of_snapshot(cls, snapshot: Iterable[TaskOption] | None) -> "TaskOptions":
        """The options recorded on an attempt (None = not recorded = no option). Raises
        ValueError for a value that is not a TaskOption."""
        return cls(frozenset(TaskOption(o) for o in snapshot or ()))


NO_OPTIONS = TaskOptions()


def parse_task_options(issue: JiraIssue, field: str = TASK_OPTIONS_FIELD) -> TaskOptions:
    """The Story's task options from the configured field (see the module docstring). Raises
    TaskOptionError (code `task_option_unrecognised`) for an unknown label or a wrong type."""
    value = issue.custom_fields.get(field)
    if value is None or value.kind == "null" or (value.kind == "options" and not value.values):
        return NO_OPTIONS
    if value.kind != "options" or not value.select_options:
        raise TaskOptionError("not_an_option_list")
    chosen: set[TaskOption] = set()
    for label in value.values:
        option = _BY_LABEL.get(label.casefold())
        if option is None:
            raise TaskOptionError("unknown_option")
        chosen.add(option)
    return TaskOptions(frozenset(chosen))
