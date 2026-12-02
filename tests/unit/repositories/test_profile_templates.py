"""The standard profile and the built-in default profile every repository runs with."""

import pytest

from ai_code_change_agent.domain.repositories.command_policy import CommandPolicy
from ai_code_change_agent.domain.repositories.profile import RepositoryProfile
from ai_code_change_agent.domain.repositories.templates import builtin_profile, standard_profile


@pytest.mark.parametrize("key", ["shop-api", "billing-api", "any-new-repo"])
def test_the_standard_profile_is_valid_and_has_a_test_command(key: str) -> None:
    profile = RepositoryProfile.model_validate(standard_profile(key))
    assert profile.repository_key == key
    tests = [c for c in profile.commands if c.kind.value == "test"]
    assert [tuple(c.argv) for c in tests] == [("python", "-m", "pytest", "-q")]


def test_the_test_command_can_be_overridden_and_unknown_toolchains_are_refused() -> None:
    doc = standard_profile("svc", test_argv=("python", "-m", "pytest", "-q", "tests"))
    assert RepositoryProfile.model_validate(doc).commands[0].argv[-1] == "tests"
    with pytest.raises(ValueError, match="toolchain"):
        standard_profile("svc", toolchain="cobol")


def test_every_builtin_profile_command_passes_the_platform_command_policy() -> None:
    policy = CommandPolicy()
    profile = builtin_profile()
    assert profile.commands
    for i, cmd in enumerate(profile.commands):
        findings = policy.check(
            field_path=f"commands.{i}",
            family=cmd.toolchain,
            kind=cmd.kind,
            argv=cmd.argv,
            cwd=cmd.cwd,
            timeout_seconds=cmd.timeout_seconds,
            env=cmd.env,
            network_requested=cmd.network == "package_registry",
        )
        assert findings == []
