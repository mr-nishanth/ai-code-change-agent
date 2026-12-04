"""A dependency-bundle `site/` directory built from distributions installed in this environment:
the real package and its real dist-info (entry points included), without a package index."""

import shutil
from importlib import metadata
from pathlib import Path


def install(site: Path, distribution: str, package: str) -> Path:
    """Copy one installed distribution (`package` directory and dist-info) into `site`."""
    found = metadata.distribution(distribution)
    root = Path(str(found.locate_file("")))
    info = f"{distribution.replace('-', '_')}-{found.version}.dist-info"
    for name in (package, info):
        shutil.copytree(root / name, site / name, ignore=shutil.ignore_patterns("__pycache__"))
    return site
