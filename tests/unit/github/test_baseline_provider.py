"""Gate D.2: target-backed baselines, the pinned codebase view and model-content safety."""

import uuid
from dataclasses import replace
from pathlib import Path

import pytest

from ai_code_change_agent.application.git_providers.baseline import (
    BaselineReaders,
    ProviderRepository,
    VerifiedBaseline,
)
from ai_code_change_agent.application.workspaces.errors import BaselineError
from ai_code_change_agent.application.workspaces.models import BaselineFile
from ai_code_change_agent.application.workspaces.target_baseline import TargetBaselineProvider
from tests.support.github_repos import FILES, reader_rig
from tests.support.workflow import TARGET

SHA = "a" * 40
RID = TARGET.repository_id
PVID = uuid.uuid4()  # the provider never reads profiles: any id is passed through


class StubReader:
    def __init__(self, files: tuple[BaselineFile, ...] = (), commit: str | None = None) -> None:
        self.files = files
        self.commit = commit
        self.pins: list[ProviderRepository] = []
        self.reads: list[tuple[ProviderRepository, str]] = []

    async def pin(self, repository: ProviderRepository) -> str:
        self.pins.append(repository)
        return SHA

    async def read(self, repository: ProviderRepository, commit_sha: str) -> VerifiedBaseline:
        self.reads.append((repository, commit_sha))
        return VerifiedBaseline(self.commit or commit_sha, self.files)


def provider(reader: object, key: str = "github") -> TargetBaselineProvider:
    return TargetBaselineProvider(BaselineReaders({key: reader}))  # type: ignore[dict-item]


async def test_the_stored_target_is_read_at_the_given_commit() -> None:
    reader = StubReader((BaselineFile("a.txt", b"a"),))
    p = provider(reader)
    source = await p.baseline_for(
        repository_id=RID, profile_version_id=PVID, base_commit_sha=SHA, target=TARGET
    )
    assert [f.path async for f in source.files()] == ["a.txt"]
    ((target, sha),) = reader.reads
    assert sha == SHA and target == ProviderRepository(
        "github", "424242", "acme", "shop-service", "main"
    )
    assert await p.pin(repository_id=RID, profile_version_id=PVID, target=TARGET) == SHA


async def test_an_attempt_without_a_stored_target_fails_closed() -> None:
    reader = StubReader()
    with pytest.raises(BaselineError) as err:
        await provider(reader).pin(repository_id=RID, profile_version_id=PVID)
    assert err.value.code == "repository_target_missing" and reader.pins == []


async def test_a_target_that_is_not_the_attempts_repository_is_refused() -> None:
    reader = StubReader()
    with pytest.raises(BaselineError) as err:
        await provider(reader).pin(
            repository_id=uuid.uuid4(), profile_version_id=PVID, target=TARGET
        )
    assert err.value.code == "target_identity_invalid" and reader.pins == []


async def test_there_is_no_fallback_to_another_provider() -> None:
    with pytest.raises(BaselineError) as err:
        await provider(StubReader(), key="gitlab").pin(
            repository_id=RID, profile_version_id=PVID, target=TARGET
        )
    assert err.value.code == "baseline_provider_unavailable"
    other = replace(TARGET, provider="gitlab")
    with pytest.raises(BaselineError) as err:
        await provider(StubReader()).pin(
            repository_id=other.repository_id, profile_version_id=PVID, target=other
        )
    assert err.value.code == "baseline_provider_unavailable"


async def test_a_reader_returning_another_commit_is_refused() -> None:
    with pytest.raises(BaselineError) as err:
        await provider(StubReader(commit="b" * 40)).read(
            repository_id=RID, profile_version_id=PVID, base_commit_sha=SHA, target=TARGET
        )
    assert err.value.code == "baseline_mismatch"


async def test_the_real_reader_behind_the_stored_target(tmp_path: Path) -> None:
    rig = reader_rig(tmp_path)
    p = provider(rig.reader)
    sha = await p.pin(repository_id=RID, profile_version_id=PVID, target=TARGET)
    baseline = await p.read(
        repository_id=RID, profile_version_id=PVID, base_commit_sha=sha, target=TARGET
    )
    assert sha == rig.sha and {f.path for f in baseline.files} == set(FILES)
