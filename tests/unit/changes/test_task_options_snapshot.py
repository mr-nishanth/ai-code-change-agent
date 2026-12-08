"""The attempt's task-option snapshot: recorded once, read by every later job, never re-read."""

import uuid
from dataclasses import replace
from typing import Any

import pytest

from ai_code_change_agent.domain.changes.errors import (
    ChangeValidationError,
    InvalidTransitionError,
)
from ai_code_change_agent.domain.changes.models import CodeChangeAttempt, TaskOption
from ai_code_change_agent.domain.changes.states import AttemptStatus as S
from ai_code_change_agent.persistence.dynamodb.change_store import (
    _attempt,
    _write_attempt_fields,
)
from ai_code_change_agent.persistence.dynamodb.errors import CorruptItemError
from ai_code_change_agent.persistence.dynamodb.transactions import VERSION
from tests.support.changes import MemoryChanges

T = TaskOption


def attempt(**kw: Any) -> CodeChangeAttempt:
    base = CodeChangeAttempt(uuid.uuid4(), uuid.uuid4(), 1, uuid.uuid4(), uuid.uuid4())
    return replace(base, **kw)


def test_a_new_attempt_has_no_snapshot_yet() -> None:
    assert attempt().task_options is None


def test_the_snapshot_is_recorded_once_in_a_fixed_order() -> None:
    a = attempt(status=S.PREPARING)
    recorded = a.record_task_options([T.NO_TEST_FILE_CHANGES, T.SKIP_VALIDATION, T.SKIP_VALIDATION])
    assert recorded.task_options == (T.SKIP_VALIDATION, T.NO_TEST_FILE_CHANGES)
    assert recorded.row_version == a.row_version + 1
    none = a.record_task_options(())
    assert none.task_options == ()  # recorded: no options (distinct from "not recorded")
    again = recorded.record_task_options([T.SKIP_VALIDATION, T.NO_TEST_FILE_CHANGES])
    assert again.task_options == recorded.task_options  # the same snapshot: idempotent
    with pytest.raises(ChangeValidationError, match="task_options_already_recorded"):
        recorded.record_task_options([T.SKIP_VALIDATION])  # a Jira edit never replaces it
    with pytest.raises(ChangeValidationError, match="task_options_already_recorded"):
        none.record_task_options([T.NO_NEW_TESTS])


def test_the_snapshot_refuses_unknown_values_and_terminal_attempts() -> None:
    with pytest.raises(ChangeValidationError, match="task_option_invalid"):
        attempt().record_task_options(["skip_everything"])  # type: ignore[list-item]
    with pytest.raises(InvalidTransitionError, match="attempt_immutable"):
        attempt(status=S.FAILED, failure_code="x").record_task_options(())


def item_of(a: CodeChangeAttempt) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": str(a.id),
        "request_id": str(a.request_id),
        "number": a.number,
        "repository_id": str(a.repository_id),
        "profile_version_id": str(a.profile_version_id),
        VERSION: a.row_version,
    }
    _write_attempt_fields(item, a)
    return item


def test_the_item_round_trips_and_an_old_item_reads_as_not_recorded() -> None:
    for options in (None, (), (T.SKIP_VALIDATION, T.NO_NEW_TESTS)):
        a = attempt(task_options=options)
        item = item_of(a)
        assert _attempt(item) == a
        if options is None:
            assert "task_options" not in item  # absent = not recorded (old items too)
        else:
            assert item["task_options"] == [o.value for o in options]
    old = item_of(attempt())
    old.pop("task_options", None)
    assert _attempt(old).task_options is None


@pytest.mark.parametrize("bad", ["skip_validation", ["skip_everything"], [1], {"a": 1}])
def test_a_damaged_snapshot_is_a_corrupt_item(bad: object) -> None:
    item = item_of(attempt())
    item["task_options"] = bad
    with pytest.raises(CorruptItemError):
        _attempt(item)


async def test_the_service_records_the_snapshot_once() -> None:
    changes = MemoryChanges()
    req = changes.add_request(repository_id=uuid.uuid4(), profile_version_id=uuid.uuid4())
    svc = changes.service()
    att = await svc.start_attempt(req.id)
    recorded = await svc.record_task_options(att.id, [T.NO_NEW_TEST_FILES])
    assert recorded.task_options == (T.NO_NEW_TEST_FILES,)
    assert (await svc.get_attempt(att.id)).task_options == (T.NO_NEW_TEST_FILES,)
    with pytest.raises(ChangeValidationError, match="task_options_already_recorded"):
        await svc.record_task_options(att.id, [])
