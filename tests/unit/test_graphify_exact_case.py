"""The build's case-exact file lookup (scripts/graphify_site/sitecustomize.py).

macOS ignores letter case in file names and Linux does not, so without it the two build
different graphs from the same files.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PROBE = """
import os, sys
from pathlib import Path
root = Path(sys.argv[1])
for name in ("pkg/table.py", "pkg/Table.py", "PKG/table.py", "pkg/missing.py"):
    path = root / name
    print(name, path.exists(), path.is_file(), os.path.exists(path), os.path.isfile(path))
os.chdir(root)
print("relative", os.path.exists("pkg/table.py"), os.path.exists("pkg/Table.py"))
(root / "pkg" / "later.py").write_text("")
print("created", (root / "pkg" / "later.py").exists())
print("root", root.is_dir())
"""


def test_lookups_inside_the_build_match_the_exact_letter_case(tmp_path: Path) -> None:
    root = tmp_path.resolve() / "repo"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "table.py").write_text("")
    env = {
        **os.environ,
        "PYTHONPATH": str(ROOT / "scripts" / "graphify_site"),
        "GRAPHIFY_EXACT_CASE_ROOT": str(root),
    }

    done = subprocess.run(  # noqa: S603
        [sys.executable, "-c", PROBE, str(root)], env=env, capture_output=True, text=True
    )

    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines() == [
        "pkg/table.py True True True True",
        "pkg/Table.py False False False False",
        "PKG/table.py False False False False",
        "pkg/missing.py False False False False",
        "relative True False",
        "created True",
        "root True",
    ]
