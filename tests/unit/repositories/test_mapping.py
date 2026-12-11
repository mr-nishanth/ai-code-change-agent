from typing import Any

import pytest

from ai_code_change_agent.domain.repositories.mapping import (
    RepositoryResolution,
    map_keywords,
)
from ai_code_change_agent.domain.repositories.selection import RepositorySelectionError


def item(keyword: str, repository: str = "acme/automation", **over: Any) -> dict[str, Any]:
    return {
        "keyword": keyword,
        "repository": repository,
        "description": f"{keyword} service",
        "role": f"{keyword} backend",
        "enabled": True,
        **over,
    }


def test_repositories_follow_the_declared_order_not_the_stored_order() -> None:
    items = {"billing": item("billing", "acme/billing"), "automation": item("automation")}
    found = map_keywords(("automation", "billing"), items)
    assert [r.repository for r in found] == ["acme/automation", "acme/billing"]
    assert found[1].role == "billing backend"


def test_two_keywords_of_one_repository_make_one_repository() -> None:
    items = {
        "automation": item("automation", "acme/platform"),
        "workflow": item("workflow", "Acme/Platform"),
    }
    (only,) = map_keywords(("automation", "workflow"), items)
    assert (only.repository, only.keywords) == ("acme/platform", ("automation", "workflow"))
    assert only.description == "automation service"


@pytest.mark.parametrize(
    ("override", "code"),
    [
        ({"enabled": False}, "repository_mapping_disabled"),
        ({"enabled": "true"}, "repository_mapping_invalid"),
        ({"enabled": None}, "repository_mapping_invalid"),
        ({"repository": None}, "repository_mapping_invalid"),
        ({"repository": "https://github.com/acme/x"}, "repository_mapping_invalid"),
        ({"repository": "acme/x/y"}, "repository_mapping_invalid"),
        ({"repository": "acme"}, "repository_mapping_invalid"),
        ({"description": " "}, "repository_mapping_invalid"),
        ({"role": None}, "repository_mapping_invalid"),
        ({"role": "a\nb"}, "repository_mapping_invalid"),
    ],
)
def test_one_unusable_mapping_refuses_the_whole_story(override: dict[str, Any], code: str) -> None:
    items = {"automation": item("automation"), "billing": item("billing", **override)}
    with pytest.raises(RepositorySelectionError) as caught:
        map_keywords(("automation", "billing"), items)
    assert (caught.value.code, caught.value.detail) == (code, "billing")


def test_an_unknown_keyword_refuses_the_whole_story() -> None:
    with pytest.raises(RepositorySelectionError) as caught:
        map_keywords(("automation", "unknown-service"), {"automation": item("automation")})
    assert caught.value.code == "repository_keyword_unknown"
    assert caught.value.detail == "unknown-service"


def test_the_snapshot_round_trips() -> None:
    repositories = map_keywords(("automation",), {"automation": item("automation")})
    snapshot = RepositoryResolution(
        "[automation] Migrate", ("automation",), repositories, "2026-12-10T10:30:00Z"
    )
    document = snapshot.as_document()
    assert document["status"] == "RESOLVED"
    assert RepositoryResolution.from_document(document) == snapshot
