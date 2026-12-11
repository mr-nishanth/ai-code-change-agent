"""A bounded field of a Jira comment is never cut mid-word: it ends at a sentence or a word and
says so with an ellipsis, inside the same limit."""

import pytest

from ai_code_change_agent.application.jira.comment_lines import WITHHELD, safe_prose


def test_a_text_that_fits_is_unchanged_apart_from_its_whitespace() -> None:
    assert safe_prose("One.\nTwo  three.", 600) == "One. Two three."
    assert safe_prose("x" * 20, 20) == "x" * 20


def test_a_long_text_ends_after_its_last_whole_sentence() -> None:
    first = "The greeting now says Bye (a deliberate change required by the Story)."
    text = f"{first} Also note that the old function was removed and its callers updated."
    assert safe_prose(text, 90) == f"{first} ..."


@pytest.mark.parametrize("mark", ["!", "?"])
def test_other_sentence_ends_count(mark: str) -> None:
    text = f"Is this the whole first sentence{mark} Then a second one that does not fit at all."
    assert safe_prose(text, 50) == f"Is this the whole first sentence{mark} ..."


def test_without_a_late_enough_sentence_end_it_ends_after_a_whole_word() -> None:
    text = "Short. " + "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda " * 3
    got = safe_prose(text, 60)
    assert got == "Short. alpha beta gamma delta epsilon zeta eta theta iota..."


def test_a_dot_inside_a_name_is_not_a_sentence_end() -> None:
    got = safe_prose("Changed the handler in the file app/greeting.py so that it greets", 50)
    assert got == "Changed the handler in the file app/greeting.py..."


@pytest.mark.parametrize("limit", [4, 10, 33, 64, 300, 600])
def test_the_limit_is_never_exceeded(limit: int) -> None:
    for text in ("x" * 1000, "word " * 300, "A sentence. " * 100):
        got = safe_prose(text, limit)
        assert len(got) <= limit and got.endswith("...")


def test_one_unbroken_token_is_cut_where_it_must_be() -> None:
    assert safe_prose("x" * 100, 20) == "x" * 17 + "..."


def test_a_secret_beyond_the_cut_still_withholds_the_whole_text() -> None:
    assert safe_prose("word " * 50 + "ghp_" + "a1B2" * 9, 40) == WITHHELD
