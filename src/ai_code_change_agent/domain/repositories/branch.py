"""Delivery branch names: ACCA's default, or the team's GIT_BRANCH_FORMAT.

Only verified identifiers go into a name: the Jira issue key (matched against its strict pattern),
the attempt number and a short hex id. Whatever the format, every name ACCA generates keeps the
issue key and the id, so the publisher can refuse any other branch without knowing which format
was configured when the branch was created (a revision of an older pull request still works).
"""

import hashlib
import re
import uuid

from ai_code_change_agent.domain.repositories.target import valid_default_branch

# The name without GIT_BRANCH_FORMAT.
DEFAULT_BRANCH = re.compile(r"aica/[a-z0-9][a-z0-9_-]{0,60}-a[0-9]{1,4}-[0-9a-f]{12}")
MAX_BRANCH_LENGTH = 120  # of a name from GIT_BRANCH_FORMAT
_PLACEHOLDERS = ("key", "key_lower", "attempt", "id")
_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
_SAFE = re.compile(r"[A-Za-z0-9._/-]*")
_ISSUE_KEY = re.compile(r"[A-Z][A-Z0-9_]{0,63}-[0-9]{1,10}")
# The two parts of a custom name, each set apart from other letters and digits.
_KEY_PART = re.compile(rf"(?<![A-Za-z0-9]){_ISSUE_KEY.pattern}(?![A-Za-z0-9])")
_ID_PART = re.compile(r"(?<![A-Za-z0-9])[0-9a-f]{12}(?![A-Za-z0-9])")
_LONG_KEY = "A" * 32 + "-" + "9" * 10  # what a format is checked with at startup


def _fill(branch_format: str, key: str, attempt: int, short_id: str) -> str:
    values = {"key": key, "key_lower": key.lower(), "attempt": str(attempt), "id": short_id}
    return _PLACEHOLDER.sub(lambda m: values[m[1]], branch_format)


def _valid_ref(name: str) -> bool:
    return (
        _SAFE.fullmatch(name) is not None
        and valid_default_branch(name)
        and not name.startswith("refs/")
    )


def is_delivery_branch(name: str) -> bool:
    """Whether ACCA could have generated `name`: the default shape, or a safe ref of bounded length
    holding an issue key and a short id. The only branches the publisher ever writes."""
    return DEFAULT_BRANCH.fullmatch(name) is not None or (
        len(name) <= MAX_BRANCH_LENGTH
        and _valid_ref(name)
        and _KEY_PART.search(name) is not None
        and _ID_PART.search(name) is not None
    )


def checked_branch_format(value: str) -> str:
    """The format to use, with `-{id}` appended when it has no {id} (a name must be unique per
    attempt). ValueError says what is wrong."""
    names = _PLACEHOLDER.findall(value)
    allowed = ", ".join(f"{{{p}}}" for p in _PLACEHOLDERS)
    if unknown := [n for n in names if n not in _PLACEHOLDERS]:
        msg = f"unknown placeholder {{{unknown[0]}}}; allowed: {allowed}"
        raise ValueError(msg)
    if not _SAFE.fullmatch(_PLACEHOLDER.sub("", value)):
        msg = f"only letters, digits, '.', '_', '-' and '/' are allowed besides {allowed}"
        raise ValueError(msg)
    if "key" not in names:
        msg = "the placeholder {key} is required"
        raise ValueError(msg)
    full = value if "id" in names else f"{value}-{{id}}"
    sample = _fill(full, _LONG_KEY, 9999, "0" * 12)
    if len(sample) > MAX_BRANCH_LENGTH:
        msg = f"the branch name could be longer than {MAX_BRANCH_LENGTH} characters"
        raise ValueError(msg)
    # the appended id must not hide a format that is no branch name by itself ("feature/{key}/")
    if not (_valid_ref(_fill(value, _LONG_KEY, 9999, "0" * 12)) and _valid_ref(sample)):
        msg = "it is not a valid git branch name"
        raise ValueError(msg)
    if not is_delivery_branch(sample):
        msg = "separate {key} and {id} from other letters and digits with '/', '-', '_' or '.'"
        raise ValueError(msg)
    return full


def branch_name(
    issue_key: str,
    attempt_id: uuid.UUID,
    attempt_number: int,
    changeset_sha256: str,
    *,
    branch_format: str | None = None,
) -> str:
    """The same attempt and changeset always give the same name (a resumed delivery finds its
    branch); another attempt gives another one."""
    if branch_format is None:
        name = f"aica/{issue_key.lower()}-a{attempt_number}-{changeset_sha256[:12]}"
        valid = DEFAULT_BRANCH.fullmatch(name) is not None
    else:
        # the attempt id too: a format need not show the attempt number
        short_id = hashlib.sha256(f"{attempt_id}:{changeset_sha256}".encode()).hexdigest()[:12]
        name = _fill(checked_branch_format(branch_format), issue_key, attempt_number, short_id)
        valid = _ISSUE_KEY.fullmatch(issue_key) is not None and is_delivery_branch(name)
    if not valid:
        msg = "branch_name_invalid"
        raise ValueError(msg)
    return name
