"""The Graphify pre-commit hook (scripts/graphify.sh) against throwaway Git repositories.

`uv` is replaced by a stub whose "graph" is a dump of the tree it was asked to index, so these
tests prove which snapshot is indexed and what gets staged, without Graphify or a network.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ("graphify-out/graph.json", "graphify-out/GRAPH_REPORT.md", "graphify-out/graph.html")

STUB_UV = """#!/bin/sh
case "$*" in *"graphify update ."*) ;; *) exit 0 ;; esac
pwd >> "$STUB_LOG"
[ -z "${STUB_FAIL:-}" ] || { echo "stub graphify exploded" >&2; exit 1; }
[ -z "${GIT_DIR:-}${GIT_INDEX_FILE:-}" ] || { echo "git environment leaked" >&2; exit 1; }
tree=$(find . -type f | LC_ALL=C sort | while read -r f; do echo "== $f"; cat "$f"; done)
mkdir -p graphify-out
printf '%s\\n' "$tree" > graphify-out/graph.json
printf '# Graph Report - %s  (today)\\nbody\\n' "$(basename "$PWD")" > graphify-out/GRAPH_REPORT.md
echo '<html></html>' > graphify-out/graph.html
echo state > graphify-out/manifest.json
"""


class Repo:
    def __init__(self, path: Path, env: dict[str, str]) -> None:
        self.path = path
        self.env = env

    def run(self, *args: str, **extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603
            args, cwd=self.path, env={**self.env, **extra}, capture_output=True, text=True
        )

    def git(self, *args: str, **extra: str) -> str:
        done = self.run("git", *args, **extra)
        assert done.returncode == 0, done.stderr
        return done.stdout

    def write(self, name: str, text: str) -> None:
        target = self.path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit(self, message: str = "change", **extra: str) -> subprocess.CompletedProcess[str]:
        return self.run("git", "commit", "-m", message, **extra)

    def graph(self, rev: str = "HEAD") -> str:
        return self.git("show", f"{rev}:graphify-out/graph.json")

    def committed(self) -> set[str]:
        return set(self.git("show", "--name-only", "--format=", "HEAD").split())


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    stubs = tmp_path / "bin"
    stubs.mkdir()
    (stubs / "uv").write_text(STUB_UV)
    (stubs / "uv").chmod(0o755)
    temp = tmp_path / "tmp"
    temp.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        PATH=f"{stubs}{os.pathsep}{env['PATH']}",
        HOME=str(tmp_path),
        TMPDIR=str(temp),
        STUB_LOG=str(tmp_path / "runs.log"),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_NAME="t",
        GIT_AUTHOR_EMAIL="t@example.invalid",
        GIT_COMMITTER_NAME="t",
        GIT_COMMITTER_EMAIL="t@example.invalid",
    )
    work = tmp_path / "work"
    work.mkdir()
    r = Repo(work, env)
    r.git("init", "-q", "-b", "main")
    for name in (
        "scripts/graphify.sh",
        "scripts/graphify_site/sitecustomize.py",
        ".githooks/pre-commit",
        ".gitignore",
        ".gitattributes",
    ):
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, work / name)
    r.write("app.py", "one\n")
    setup = r.run("sh", "scripts/graphify.sh", "setup")
    assert setup.returncode == 0, setup.stderr
    r.git("add", "-A")
    first = r.commit("initial")
    assert first.returncode == 0, first.stderr
    return r


def runs(repo: Repo) -> int:
    return len(Path(repo.env["STUB_LOG"]).read_text().splitlines())


def test_setup_enables_the_shared_hooks(repo: Repo) -> None:
    assert repo.git("config", "core.hooksPath").strip() == ".githooks"


def test_setup_refuses_to_replace_another_hooks_path(repo: Repo) -> None:
    repo.git("config", "core.hooksPath", ".husky")
    done = repo.run("sh", "scripts/graphify.sh", "setup")
    assert done.returncode != 0
    assert repo.git("config", "core.hooksPath").strip() == ".husky"


def test_setup_refuses_to_silence_hooks_already_installed(repo: Repo) -> None:
    repo.git("config", "--unset", "core.hooksPath")
    repo.write(".git/hooks/pre-push", "#!/bin/sh\n")

    done = repo.run("sh", "scripts/graphify.sh", "setup")

    assert done.returncode != 0
    assert "pre-push" in done.stderr
    assert repo.run("git", "config", "core.hooksPath").stdout == ""


def test_first_commit_contains_source_and_only_the_three_artifacts(repo: Repo) -> None:
    assert {"app.py", *ARTIFACTS} <= repo.committed()
    assert {p for p in repo.committed() if p.startswith("graphify-out/")} == set(ARTIFACTS)
    assert repo.git("status", "--porcelain") == ""


def test_report_title_does_not_depend_on_folder_or_date(repo: Repo) -> None:
    report = repo.git("show", "HEAD:graphify-out/GRAPH_REPORT.md")
    assert report == "# Graph Report - ai-code-change-agent\nbody\n"


def test_graph_describes_the_staged_version_not_the_working_tree(repo: Repo) -> None:
    repo.write("app.py", "staged\n")
    repo.git("add", "app.py")
    repo.write("app.py", "unstaged\n")
    repo.write("scratch.py", "untracked\n")

    assert repo.commit().returncode == 0

    assert "staged" in repo.graph() and "unstaged" not in repo.graph()
    assert "scratch.py" not in repo.graph()
    assert (repo.path / "app.py").read_text() == "unstaged\n"
    assert repo.git("status", "--porcelain").splitlines() == [" M app.py", "?? scratch.py"]


def test_intent_to_add_files_are_not_indexed(repo: Repo) -> None:
    repo.write("later.py", "not committed yet\n")
    repo.git("add", "-N", "later.py")
    repo.write("app.py", "two\n")
    repo.git("add", "app.py")

    assert repo.commit().returncode == 0

    assert "later.py" not in repo.graph()
    assert repo.git("status", "--porcelain").splitlines() == [" A later.py"]


def test_sparse_checkout_can_still_commit_and_indexes_every_tracked_file(repo: Repo) -> None:
    repo.write("far/away.py", "far\n")
    repo.git("add", "-A")
    assert repo.commit().returncode == 0
    repo.git("sparse-checkout", "set", "scripts", ".githooks", "graphify-out")

    repo.write("app.py", "sparse\n")
    repo.git("add", "app.py")
    done = repo.commit()

    assert done.returncode == 0, done.stderr
    assert "./far/away.py" in repo.graph()


def test_added_renamed_and_deleted_files_are_reflected(repo: Repo) -> None:
    repo.write("docs/new.md", "doc\n")
    repo.write("gone.py", "bye\n")
    repo.git("add", "-A")
    assert repo.commit().returncode == 0
    assert "./docs/new.md" in repo.graph() and "./gone.py" in repo.graph()

    repo.git("mv", "app.py", "renamed.py")
    repo.git("rm", "-q", "gone.py")
    assert repo.commit().returncode == 0
    graph = repo.graph()
    assert "./renamed.py" in graph
    assert "./app.py" not in graph and "./gone.py" not in graph


def test_commit_all_flag_includes_the_refreshed_graph(repo: Repo) -> None:
    repo.write("app.py", "via-dash-a\n")
    done = repo.run("git", "commit", "-a", "-m", "all")
    assert done.returncode == 0, done.stderr
    assert "via-dash-a" in repo.graph()
    assert repo.git("status", "--porcelain") == ""


def test_old_graph_is_never_fed_back_into_the_build(repo: Repo) -> None:
    repo.write("app.py", "two\n")
    repo.git("add", "app.py")
    assert repo.commit().returncode == 0
    assert "./graphify-out/" not in repo.graph()


def test_failure_aborts_the_commit_and_leaves_everything_alone(repo: Repo) -> None:
    head = repo.git("rev-parse", "HEAD")
    graph = (repo.path / "graphify-out/graph.json").read_text()
    repo.write("app.py", "staged\n")
    repo.git("add", "app.py")
    repo.write("app.py", "unstaged\n")
    status = repo.git("status", "--porcelain")

    done = repo.commit(STUB_FAIL="1")

    assert done.returncode != 0
    assert "stub graphify exploded" in done.stderr and "docs/GRAPHIFY.md" in done.stderr
    assert repo.git("rev-parse", "HEAD") == head
    assert repo.git("status", "--porcelain") == status
    assert repo.git("show", ":app.py") == "staged\n"
    assert (repo.path / "graphify-out/graph.json").read_text() == graph


@pytest.mark.parametrize("fail", ["", "1"])
def test_temporary_directories_are_removed(repo: Repo, fail: str) -> None:
    repo.write("app.py", "two\n")
    repo.git("add", "app.py")
    repo.commit(STUB_FAIL=fail)
    assert list(Path(repo.env["TMPDIR"]).iterdir()) == []


def test_partial_commit_is_refused(repo: Repo) -> None:
    repo.write("app.py", "two\n")
    head = repo.git("rev-parse", "HEAD")
    done = repo.run("git", "commit", "-m", "partial", "app.py")
    assert done.returncode != 0
    assert "git commit <paths>" in done.stderr
    assert repo.git("rev-parse", "HEAD") == head


def test_commit_without_source_changes_does_not_rebuild(repo: Repo) -> None:
    before = runs(repo)
    assert repo.run("git", "commit", "--allow-empty", "-m", "empty").returncode == 0
    assert runs(repo) == before


def test_refresh_is_idempotent(repo: Repo) -> None:
    for _ in range(2):
        assert repo.run("sh", "scripts/graphify.sh", "refresh").returncode == 0
    assert repo.git("status", "--porcelain") == ""


def test_check_passes_when_fresh_and_fails_when_stale(repo: Repo) -> None:
    assert repo.run("sh", "scripts/graphify.sh", "check").returncode == 0
    repo.write("app.py", "newer\n")
    repo.git("add", "app.py")
    assert repo.commit("bypass", STUB_FAIL="").returncode == 0
    repo.write("app.py", "sneaky\n")
    repo.git("add", "app.py")
    repo.git("commit", "--no-verify", "-m", "stale")
    head = repo.git("rev-parse", "HEAD")

    done = repo.run("sh", "scripts/graphify.sh", "check")

    assert done.returncode != 0
    assert "graphify-out/graph.json" in done.stderr
    assert repo.git("rev-parse", "HEAD") == head
    assert repo.git("status", "--porcelain") == ""


def test_check_fails_when_graphify_fails(repo: Repo) -> None:
    assert repo.run("sh", "scripts/graphify.sh", "check", STUB_FAIL="1").returncode != 0


def test_merge_conflict_in_the_graph_is_recovered_by_refresh(repo: Repo) -> None:
    repo.git("switch", "-q", "-c", "other")
    repo.write("other.py", "other\n")
    repo.git("add", "other.py")
    assert repo.commit().returncode == 0
    repo.git("switch", "-q", "main")
    repo.write("mine.py", "mine\n")
    repo.git("add", "mine.py")
    assert repo.commit().returncode == 0
    assert repo.run("git", "merge", "other").returncode != 0

    done = repo.run("sh", "scripts/graphify.sh", "refresh")
    assert done.returncode == 0, done.stderr
    assert repo.run("git", "commit", "--no-edit").returncode == 0

    assert "./mine.py" in repo.graph() and "./other.py" in repo.graph()
    assert repo.run("sh", "scripts/graphify.sh", "check").returncode == 0


def test_ci_is_opt_in_and_read_only() -> None:
    workflow = (ROOT / ".github/workflows/graphify-validation.yml").read_text()
    assert "if: vars.GRAPHIFY_CI_ENABLED == 'true'" in workflow
    assert "contents: read" in workflow and "write" not in workflow
    assert "scripts/graphify.sh check" in workflow
    assert "git commit" not in workflow and "git push" not in workflow
