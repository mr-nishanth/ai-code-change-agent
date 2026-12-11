"""Build the reproducible deployment ZIP for the Jira webhook Lambda (stdlib only).

    uv run python scripts/build_lambda_package.py --output dist/webhook-lambda.zip \\
        [--architecture arm64|x86_64]

The ZIP holds two roots and nothing else:

* the `webhook-lambda` dependency group, exported hash-locked from uv.lock and installed as
  manylinux2014 CPython 3.12 wheels for the target architecture (no sdists, no resolution);
* the `ai_code_change_agent` modules that `import ai_code_change_agent.ingress.lambda_handler`
  actually loads (plus every parent package `__init__.py`), copied from src/.

Bytecode, `__pycache__` and console scripts (`bin/`, whose shebangs name the local venv) are left
out, and so are their rows in each dist-info RECORD, so the bytes do not depend on the checkout
path. Any file name that looks like a secret (`.env`, `.env.*`, `*.pem`, `*.key`, `id_rsa*`) makes
the build fail; the only exception is botocore's public CA bundle, which botocore needs at runtime.
Entries are sorted, with a fixed 1980-01-01 timestamp, mode 0644 and a fixed compression level, so
the same lock file and sources give the same bytes. Prints the path, size, file count and SHA-256.
"""

import argparse
import fnmatch
import hashlib
import json
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

PROJECT_ROOT = Path(__file__).resolve().parents[1]
APP_PACKAGE = "ai_code_change_agent"
HANDLER_MODULE = f"{APP_PACKAGE}.ingress.lambda_handler"
DEPENDENCY_GROUP = "webhook-lambda"
PYTHON_VERSION = "3.12"
PLATFORMS = {"arm64": "aarch64-manylinux2014", "x86_64": "x86_64-manylinux2014"}

FIXED_DATE_TIME = (1980, 1, 1, 0, 0, 0)
FILE_MODE = stat.S_IFREG | 0o644
COMPRESS_LEVEL = 9
UNIX = 3  # ZipInfo.create_system: the mode bits in external_attr are Unix bits

SECRET_NAME_PATTERNS = (".env", ".env.*", "*.pem", "*.key", "id_rsa*")
PUBLIC_CA_BUNDLES = frozenset({"botocore/cacert.pem"})
EXCLUDED_DIRS = frozenset({"__pycache__"})
EXCLUDED_TOP_LEVEL = frozenset({"bin"})
CONSOLE_SCRIPT_RECORD_PREFIXES = (b"bin/", b"../../bin/")


class PackageError(Exception):
    """The package cannot be built safely; nothing usable was written."""


@dataclass(frozen=True)
class PackageResult:
    path: Path
    size: int
    sha256: str
    file_count: int


def check_no_secret_names(names: Iterable[str]) -> None:
    """Refuse any archive path whose file name looks like a secret."""
    for name in names:
        if name in PUBLIC_CA_BUNDLES:
            continue
        base = PurePosixPath(name).name
        if any(fnmatch.fnmatchcase(base, pattern) for pattern in SECRET_NAME_PATTERNS):
            msg = f"refusing to package a secret-like file: {name}"
            raise PackageError(msg)


def collect_site_files(site: Path) -> dict[str, Path]:
    """Archive path -> file for an installed --target tree, without bytecode or console scripts."""
    files: dict[str, Path] = {}
    for path in site.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(site)
        parts = relative.parts
        if parts[0] in EXCLUDED_TOP_LEVEL or EXCLUDED_DIRS.intersection(parts):
            continue
        if path.suffix == ".pyc":
            continue
        files[relative.as_posix()] = path
    return files


def strip_console_script_records(record: bytes) -> bytes:
    """A dist-info RECORD without the rows of the console scripts left out of the archive (their
    hashes cover a shebang naming the local venv); every other row is kept byte for byte."""
    lines = record.splitlines(keepends=True)
    return b"".join(line for line in lines if not line.startswith(CONSOLE_SCRIPT_RECORD_PREFIXES))


def archive_contents(files: Mapping[str, Path]) -> dict[str, bytes]:
    """Archive path -> bytes, with console-script rows removed from every dist-info RECORD."""
    contents: dict[str, bytes] = {}
    for name, path in files.items():
        data = path.read_bytes()
        if name.endswith(".dist-info/RECORD"):
            data = strip_console_script_records(data)
        contents[name] = data
    return contents


def module_closure(entry_module: str, src_root: Path) -> list[str]:
    """The application modules (under APP_PACKAGE) that importing entry_module loads, measured in a
    fresh subprocess of this interpreter with src_root first on sys.path.

    Only import-time imports are seen: a module the handler imported lazily, inside a function,
    would be missing from the ZIP. tests/unit/test_lambda_package.py invokes the handler and checks
    that a request loads nothing beyond this closure."""
    probe = (
        "import importlib, json, sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "importlib.import_module(sys.argv[2])\n"
        "print(json.dumps(sorted(sys.modules)))\n"
    )
    completed = subprocess.run(  # noqa: S603 - this interpreter, fixed probe, our module name
        [sys.executable, "-c", probe, str(src_root), entry_module],
        capture_output=True,
        check=True,
        text=True,
    )
    loaded: list[str] = json.loads(completed.stdout)
    return [m for m in loaded if m == APP_PACKAGE or m.startswith(f"{APP_PACKAGE}.")]


def application_files(modules: Iterable[str], src_root: Path) -> dict[str, Path]:
    """Archive path -> source file for each module and every parent package `__init__.py`."""
    files: dict[str, Path] = {}
    for module in modules:
        parts = module.split(".")
        for depth in range(1, len(parts)):
            init = PurePosixPath(*parts[:depth], "__init__.py")
            files[init.as_posix()] = src_root / init
        package_init = PurePosixPath(*parts, "__init__.py")
        if (src_root / package_init).is_file():
            files[package_init.as_posix()] = src_root / package_init
        else:
            source = PurePosixPath(*parts[:-1], f"{parts[-1]}.py")
            files[source.as_posix()] = src_root / source
    missing = sorted(name for name, path in files.items() if not path.is_file())
    if missing:
        msg = f"application sources not found under {src_root}: {', '.join(missing)}"
        raise PackageError(msg)
    return files


def write_deterministic_zip(output: Path, contents: Mapping[str, bytes]) -> None:
    """Write contents (archive path -> bytes) sorted by path, with fixed metadata."""
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=COMPRESS_LEVEL) as zf:
        for name in sorted(contents):
            info = zipfile.ZipInfo(name, date_time=FIXED_DATE_TIME)
            info.create_system = UNIX
            info.external_attr = FILE_MODE << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, contents[name], compresslevel=COMPRESS_LEVEL)


def _uv() -> str:
    uv = shutil.which("uv")
    if uv is None:
        msg = "uv is not on PATH"
        raise PackageError(msg)
    return uv


def _install_dependencies(project_root: Path, platform: str, work: Path) -> Path:
    uv = _uv()
    requirements = work / "requirements.txt"
    site = work / "site"
    subprocess.run(  # noqa: S603 - fixed uv argv
        [
            uv, "export", "--frozen", "--only-group", DEPENDENCY_GROUP, "--no-emit-project",
            "--format", "requirements-txt", "--no-header", "--quiet",
            "--output-file", str(requirements),
        ],
        cwd=project_root,
        check=True,
    )  # fmt: skip
    subprocess.run(  # noqa: S603 - fixed uv argv
        [
            uv, "pip", "install", "--quiet", "--target", str(site),
            "--python-version", PYTHON_VERSION, "--python-platform", platform,
            "--only-binary", ":all:", "--require-hashes", "--no-deps",
            "-r", str(requirements),
        ],
        cwd=project_root,
        check=True,
    )  # fmt: skip
    return site


def build_package(
    output: Path, architecture: str = "arm64", *, project_root: Path = PROJECT_ROOT
) -> PackageResult:
    """Build the webhook Lambda ZIP at output for architecture (arm64 or x86_64)."""
    platform = PLATFORMS.get(architecture)
    if platform is None:
        msg = f"unsupported architecture {architecture!r}; expected one of {sorted(PLATFORMS)}"
        raise PackageError(msg)
    src_root = project_root / "src"
    with tempfile.TemporaryDirectory(prefix="webhook-lambda-") as tmp:
        files = collect_site_files(_install_dependencies(project_root, platform, Path(tmp)))
        app = application_files(module_closure(HANDLER_MODULE, src_root), src_root)
        clash = sorted(files.keys() & app.keys())
        if clash:
            msg = f"application files collide with dependencies: {', '.join(clash)}"
            raise PackageError(msg)
        files.update(app)
        check_no_secret_names(files)
        write_deterministic_zip(output, archive_contents(files))
    data = output.read_bytes()
    return PackageResult(
        path=output,
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        file_count=len(files),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the webhook Lambda deployment ZIP.")
    parser.add_argument("--output", type=Path, required=True, help="ZIP path to write")
    parser.add_argument("--architecture", choices=sorted(PLATFORMS), default="arm64")
    args = parser.parse_args(argv)
    try:
        result = build_package(args.output, args.architecture)
    except (PackageError, subprocess.CalledProcessError) as exc:
        print(f"build failed: {exc}", file=sys.stderr)
        return 1
    print(f"path: {result.path}")
    print(f"size: {result.size} bytes")
    print(f"files: {result.file_count}")
    print(f"sha256: {result.sha256}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
