"""The index's answer for one project page, used to confirm a missing distribution."""

import httpx
import pytest

from ai_code_change_agent.execution.docker.metadata_verifier import MetadataVerifier


@pytest.mark.parametrize("status", [200, 404, 503])
def test_project_status_is_the_index_answer(status: int) -> None:
    asked: list[str] = []

    def fetch(url: str) -> tuple[int, str, bytes]:
        asked.append(url)
        return status, "text/html", b""

    verifier = MetadataVerifier("https://pypi.org/simple", fetch=fetch)
    assert verifier.project_status("Py_Spark") == status
    assert asked == ["https://pypi.org/simple/py-spark/"]


def test_project_status_is_unknown_when_the_index_cannot_be_asked() -> None:
    def fetch(url: str) -> tuple[int, str, bytes]:
        raise httpx.ConnectError("down")

    assert MetadataVerifier("https://pypi.org/simple", fetch=fetch).project_status("x") is None
