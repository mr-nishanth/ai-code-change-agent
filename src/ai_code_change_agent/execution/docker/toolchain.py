"""What a container needs from a toolchain (execution adapter foundation, docs/architecture/LLD.md).

The runtime and the sandbox own the container: its hardening, mounts, limits and lifecycle are
fixed in code and never come from a toolchain. A toolchain only supplies the environment its tools
need and, for a test command, the argv that runs it through the image's result launcher.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol


class ContainerToolchain(Protocol):
    def sandbox_env(self, work: Path, dependency_dir: str | None) -> dict[str, str]:
        """The agent sandbox's fixed environment over the host tree `work` (read at start)."""
        ...

    def command_env(
        self,
        argv: Sequence[str],
        env: Mapping[str, str],
        work: Path,
        dependency_dir: str | None,
    ) -> dict[str, str]:
        """A validation container's environment for the approved `argv` and profile `env`."""
        ...

    def capture_argv(self, argv: Sequence[str]) -> list[str] | None:
        """The approved test command run through the image's result launcher; None when this
        command cannot be captured."""
        ...
