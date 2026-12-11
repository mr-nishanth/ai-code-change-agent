"""Case-exact file lookups for the Graphify build. Loaded by scripts/graphify.sh only.

Graphify resolves an import by asking whether a file exists. On macOS "Table.py" exists when only
"table.py" does, so a Mac records import edges that Linux does not, and the committed graph
differs from the one CI builds. Inside GRAPHIFY_EXACT_CASE_ROOT, a name whose letter case does
not match is reported as missing. On Linux this changes nothing.
"""

import errno
import os
from collections.abc import Callable
from typing import Any

_ROOT = os.environ.get("GRAPHIFY_EXACT_CASE_ROOT", "")
_names: dict[str, set[str]] = {}


def _has_exact_case(path: object) -> bool:
    if not isinstance(path, (str, os.PathLike)):
        return True  # a file descriptor or bytes: not something Graphify looks up by name
    full = os.path.abspath(os.fspath(path))
    if not isinstance(full, str) or not full.startswith(_ROOT + os.sep):
        return True
    parent = _ROOT
    for name in full[len(_ROOT) + 1 :].split(os.sep):
        if name not in _names.get(parent, ()):
            _names[parent] = set(os.listdir(parent))  # first visit, or created since
            if name not in _names[parent]:
                return False
        parent = os.path.join(parent, name)
    return True


def _exact(lookup: Callable[..., os.stat_result]) -> Callable[..., os.stat_result]:
    def wrapper(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
        result = lookup(path, *args, **kwargs)
        if kwargs.get("dir_fd") is None and not _has_exact_case(path):
            raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), os.fspath(path))
        return result

    return wrapper


if _ROOT:
    os.stat = _exact(os.stat)
    os.lstat = _exact(os.lstat)
