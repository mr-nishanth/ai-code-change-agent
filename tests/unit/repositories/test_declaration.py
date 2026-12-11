import pytest

from ai_code_change_agent.domain.repositories.declaration import (
    MAX_KEYWORDS,
    parse_declaration,
)
from ai_code_change_agent.domain.repositories.selection import RepositorySelectionError


@pytest.mark.parametrize(
    ("summary", "keywords"),
    [
        ("[automation] Migrate legacy scheduler", ("automation",)),
        ("[automation,billing] Migrate payment workflow", ("automation", "billing")),
        ("[automation, billing] Migrate payment workflow", ("automation", "billing")),
        ("  [ frontend , backend,database ] Upgrade", ("frontend", "backend", "database")),
        ("[Automation, billing, AUTOMATION] Update", ("automation", "billing")),
        ("[payments-api,legacy_ui,v2] x", ("payments-api", "legacy_ui", "v2")),
        ("[automation]", ("automation",)),
        ("[automation] Fix the [urgent] banner", ("automation",)),
        ("[automation] Handle a ] in names", ("automation",)),
    ],
)
def test_the_leading_declaration_names_the_repositories(
    summary: str, keywords: tuple[str, ...]
) -> None:
    assert parse_declaration(summary) == keywords


@pytest.mark.parametrize(
    ("summary", "code"),
    [
        ("", "repository_declaration_missing"),
        ("Migrate legacy scheduler", "repository_declaration_missing"),
        ("automation] Migrate", "repository_declaration_missing"),
        ("Migrate [automation] scheduler", "repository_declaration_missing"),
        ("[automation Migrate", "repository_declaration_malformed"),
        ("[[automation]] Migrate", "repository_declaration_malformed"),
        ("[automation]] Migrate", "repository_declaration_malformed"),
        ("[automation] [billing Migrate", "repository_declaration_malformed"),
        ("[] Migrate", "repository_keyword_empty"),
        ("[  ] Migrate", "repository_keyword_empty"),
        ("[automation,] Migrate", "repository_keyword_empty"),
        ("[automation,,billing] Migrate", "repository_keyword_empty"),
        ("[,automation] Migrate", "repository_keyword_empty"),
        ("[auto mation] Migrate", "repository_keyword_invalid"),
        ("[repos:automation] Migrate", "repository_keyword_invalid"),
        ("[acme/shop] Migrate", "repository_keyword_invalid"),
        ("[-automation] Migrate", "repository_keyword_invalid"),
        ("[\u212aafka] Migrate", "repository_keyword_invalid"),
        (f"[{'a' * 65}] Migrate", "repository_keyword_invalid"),
        ("[automation][billing] Migrate", "repository_declaration_ambiguous"),
        ("[automation] [billing] Migrate", "repository_declaration_ambiguous"),
        (
            "[" + ",".join(f"k{i}" for i in range(MAX_KEYWORDS + 1)) + "] x",
            "repository_keyword_limit",
        ),
    ],
)
def test_an_unusable_declaration_is_refused(summary: str, code: str) -> None:
    with pytest.raises(RepositorySelectionError) as caught:
        parse_declaration(summary)
    assert caught.value.code == code


def test_the_error_never_echoes_story_text() -> None:
    with pytest.raises(RepositorySelectionError) as caught:
        parse_declaration("[https://evil.example] x")
    assert "evil" not in caught.value.detail
