"""Profile validation findings. Messages are fixed codes; never include secrets or raw input."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Finding:
    """One validation problem. `field` is a path such as `commands.0.argv`."""

    field: str
    code: str
    message: str
