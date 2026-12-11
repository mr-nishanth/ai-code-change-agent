#!/bin/sh
# Keeps the committed Graphify knowledge graph in step with the source. See docs/GRAPHIFY.md.
#
#   setup    download the pinned Graphify and enable .githooks (once per clone)
#   fetch    download the pinned Graphify only (CI)
#   hook     what .githooks/pre-commit runs
#   refresh  rebuild from the Git index and stage the result
#   check    fail if the graph in the Git index is stale; changes nothing
set -eu

VERSION=0.9.129
# Dependencies are resolved as of this instant, so every machine installs the same set.
# Move it together with VERSION, then run `refresh` and commit the result.
RESOLVED_BEFORE=2026-12-10T00:00:00Z
OUT=graphify-out
ARTIFACTS="graph.json GRAPH_REPORT.md graph.html"
TITLE="# Graph Report - ai-code-change-agent"

die() {
  echo "graphify: $*" >&2
  echo "graphify: see docs/GRAPHIFY.md" >&2
  exit 1
}

graphify() {
  uv tool run --python 3.12 --exclude-newer "$RESOLVED_BEFORE" "$@"
}

fetch() {
  command -v uv >/dev/null 2>&1 || die "uv is not installed"
  GRAPHIFY_NO_AUTO_REFRESH=1 graphify --from "graphifyy[terraform]==$VERSION" graphify --version ||
    die "could not download Graphify $VERSION"
}

# Builds the graph of the Git index (not of the working tree) into $work/repo/$OUT.
build() {
  [ -z "$(git ls-files -u -- . ":(exclude)$OUT")" ] || die "resolve the source merge conflicts first"
  work=$(mktemp -d "${TMPDIR:-/tmp}/graphify.XXXXXX")
  trap 'rm -rf "$work"' EXIT
  trap 'exit 130' INT TERM
  work=$(cd "$work" && pwd -P) # macOS: /var is a symlink; the exact-case root must be real
  site="$PWD/scripts/graphify_site"
  mkdir "$work/repo"
  # The old graph is left out, so every build starts clean: deletes and renames need no care.
  git ls-files -z -- . ":(exclude)$OUT" |
    git checkout-index -z --stdin --ignore-skip-worktree-bits --prefix="$work/repo/"
  # `git add -N` entries are listed (as empty files) but are not part of the commit.
  git diff -z --name-only --no-renames --diff-filter=A | (cd "$work/repo" && xargs -0 rm -f --)
  (
    # shellcheck disable=SC2046
    unset $(git rev-parse --local-env-vars) $(env | sed -n 's/^\(GRAPHIFY_[A-Z_]*\)=.*/\1/p')
    cd "$work/repo"
    # See graphify_site/sitecustomize.py: makes macOS resolve file names the way Linux does.
    PYTHONPATH="$site" GRAPHIFY_EXACT_CASE_ROOT="$work/repo" \
      GRAPHIFY_BACKEND=none GRAPHIFY_NO_AUTO_REFRESH=1 GRAPHIFY_NO_TIPS=1 PYTHONHASHSEED=0 \
      graphify --offline --from "graphifyy[terraform]==$VERSION" graphify update .
  ) >"$work/log" 2>&1 || {
    cat "$work/log" >&2
    die "build failed (if Graphify $VERSION is not downloaded yet, run: make graphify-setup)"
  }
  for name in $ARTIFACTS; do
    [ -s "$work/repo/$OUT/$name" ] || die "build produced no $name"
  done
  # The generated title holds the folder name and today's date: the only unstable bytes.
  report="$work/repo/$OUT/GRAPH_REPORT.md"
  { echo "$TITLE" && tail -n +2 "$report"; } >"$report.new"
  mv "$report.new" "$report"
}

refresh() {
  build
  mkdir -p "$OUT"
  for name in $ARTIFACTS; do
    cp "$work/repo/$OUT/$name" "$OUT/$name"
    git add -f -- "$OUT/$name"
  done
}

cd "$(git rev-parse --show-toplevel)"

case "${1:-}" in
setup)
  current=$(git config --get core.hooksPath || true)
  case "$current" in
  .githooks) ;;
  "")
    # Setting core.hooksPath silences everything in .git/hooks.
    for existing in "$(git rev-parse --git-common-dir)"/hooks/*; do
      case "$existing" in
      *.sample | *"/hooks/*") ;;
      *) die "this clone already has $existing, which would stop running; move it first" ;;
      esac
    done
    ;;
  *) die "core.hooksPath is already '$current'; not replacing it" ;;
  esac
  fetch
  git config core.hooksPath .githooks
  echo "graphify: pre-commit hook enabled"
  ;;
fetch)
  fetch
  ;;
hook)
  git diff --cached --quiet -- . ":(exclude)$OUT" && exit 0
  # `git commit <paths>` commits a throwaway index; staging there would corrupt the real one.
  case "${GIT_INDEX_FILE:-}" in
  */next-index-*) die "\`git commit <paths>\` is not supported; use \`git add\`, then \`git commit\`" ;;
  esac
  echo "graphify: refreshing $OUT/ from the staged files" >&2
  refresh
  ;;
refresh)
  refresh
  ;;
check)
  build
  stale=""
  for name in $ARTIFACTS; do
    git show ":$OUT/$name" 2>/dev/null | cmp -s - "$work/repo/$OUT/$name" || stale="$stale $OUT/$name"
  done
  [ -z "$stale" ] || die "stale:$stale (fix: make graphify-refresh, then commit)"
  echo "graphify: the graph is current"
  ;;
*)
  die "usage: scripts/graphify.sh setup|fetch|hook|refresh|check"
  ;;
esac
