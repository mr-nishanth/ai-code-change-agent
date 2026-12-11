#!/bin/sh
# Optional helper: install uv on macOS after explicit consent. Nothing runs without a "y" answer.
# Non-interactive use is refused unless --yes is given. Prefers Homebrew; otherwise prints the
# official installer URL (it does not pipe a downloaded script into a shell).
set -eu

assume_yes=0
[ "${1:-}" = "--yes" ] && assume_yes=1

if command -v uv >/dev/null 2>&1; then echo "uv already installed: $(command -v uv)"; exit 0; fi
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew not found. Install uv with the official instructions (verify checksums):"
  echo "  https://docs.astral.sh/uv/getting-started/installation/"
  exit 1
fi
if [ "$assume_yes" -ne 1 ]; then
  if [ ! -t 0 ]; then echo "refusing: no terminal to ask for consent; re-run with --yes" >&2; exit 2; fi
  printf 'Run "brew install uv"? [y/N] '
  read -r answer
  case "$answer" in y|Y) ;; *) echo "aborted"; exit 1 ;; esac
fi
exec brew install uv
