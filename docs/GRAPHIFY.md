# Code graph (Graphify)

[Graphify](https://github.com/Graphify-Labs/graphify) turns the repository into a knowledge graph. The graph is committed, so everyone who clones the repository gets it. This is developer tooling only: the application does not use it.

| File | Content |
|---|---|
| `graphify-out/graph.json` | the queryable graph (about 21 MB) |
| `graphify-out/GRAPH_REPORT.md` | architecture summary |
| `graphify-out/graph.html` | visual overview; open in a browser |

Everything else under `graphify-out/` is ignored by Git. The files are generated: never edit them by hand.

## Setup (once per clone)

Needs [`uv`](https://docs.astral.sh/uv/).

```bash
make graphify-setup
```

This downloads the pinned Graphify version into uv's cache and runs `git config core.hooksPath .githooks`. Git never enables repository hooks by itself, so without this step your commits will carry a stale graph. It does not touch a globally installed `graphify`.

To query the graph you need a `graphify` command (`uv tool install graphifyy`):

```bash
graphify query "how does webhook intake create a job?"
```

Do not run `graphify hook install`: its hooks rebuild after the commit, in the background, and conflict with this one.

## Normal use

`git add`, then `git commit`. The hook rebuilds the graph from the **staged** files (not your working tree), writes the three files and adds them to the same commit. A rebuild takes a few seconds. No LLM or API key is used; code, Markdown and configuration are parsed locally.

- If the build fails, the commit is aborted and your staged and unstaged changes are left as they were.
- `git commit <paths>` is refused. Use `git add`, then `git commit`.
- `git commit --no-verify` skips the hook and leaves the graph stale.

## Commands

```bash
make graphify-refresh   # rebuild from the staged files and stage the result
make graphify-check     # fail if the staged graph is stale; changes nothing
```

## What is indexed

The hook indexes tracked files only. `.gitignore` applies, and [`.graphifyignore`](../.graphifyignore) (same syntax) leaves out files that Git should track but the graph should not. See [ignoring files](https://docs.graphify.com/open-source/configuration/ignoring-files).

There is no [`.graphifyrc`](https://docs.graphify.com/open-source/configuration/graphifyrc): it only sets language overrides and the HTML size limit, and the defaults fit this repository. The hosted [Graphify platform](https://docs.graphify.com/platform/overview) is not used.

## Merge conflicts

`graph.json` is one long line, so two branches that both change code conflict on it. Do not merge it by hand:

1. Resolve the conflicts in the source files and `git add` them.
2. `make graphify-refresh` (rebuilds from the resolved files and stages the three artifacts).
3. `git commit` (during a rebase: `git rebase --continue`).

GitHub's web merge button cannot do this: merge the target branch into yours locally, then push.

A merge or rebase **without** conflicts does not run the pre-commit hook. Run `make graphify-refresh` afterwards and commit if anything changed.

## CI validation (opt-in)

`.github/workflows/graphify-validation.yml` rebuilds the graph on Ubuntu and compares it byte for byte with the committed one. It runs on every branch push and on pull requests to `main`. It has read-only access and never commits or pushes.

It is **off by default**. To turn it on, set a repository variable (Settings, Secrets and variables, Actions, Variables):

| `GRAPHIFY_CI_ENABLED` | Validation |
|---|---|
| not set | off |
| `true` (any letter case) | on |
| anything else | off |

```bash
gh variable set GRAPHIFY_CI_ENABLED --body true
```

The variable does not affect the local hook.

### Required check (administrators)

To block merging a stale graph, add `graphify-validation` as a required status check on `main` (Settings, Branches). While the variable is off the job is skipped, GitHub reports a skipped job as successful, and **the required check then passes without validating anything**. CI cannot reject a direct push; only branch protection can restrict who pushes.

## Changing the Graphify version

Edit `VERSION` and `RESOLVED_BEFORE` in `scripts/graphify.sh` (the only place; hook and CI both use it), run `make graphify-setup graphify-refresh`, and commit.

`RESOLVED_BEFORE` freezes the versions of Graphify's own dependencies.

Then confirm that macOS and Linux still agree: push the branch with CI validation on. A new version can introduce a new platform difference, and only a Linux build of a Mac-made graph shows it.

## Why macOS and Linux agree

macOS ignores letter case in file names and Linux does not. Graphify resolves imports by asking whether a file exists, so on a Mac `from x import Table` also matched `table.py`, producing wrong edges and a graph CI could not reproduce. `scripts/graphify_site/sitecustomize.py` makes lookups inside the build case-exact. It applies to the build only, not to your own `graphify` commands.

## Limits

- Each commit that changes code adds roughly 300 KB to Git history.
- The graph is built from code structure only. Semantic extraction of documents (which needs a model) is not run.

## Troubleshooting

| Message | Fix |
|---|---|
| `build failed (if Graphify ... is not downloaded yet` | `make graphify-setup` |
| `resolve the source merge conflicts first` | follow [Merge conflicts](#merge-conflicts) |
| `this clone already has .git/hooks/...` | that hook would stop running; move it away, or call it and `sh scripts/graphify.sh hook` from your own hook setup |
| `core.hooksPath is already ...` | you use another hook manager; call `sh scripts/graphify.sh hook` from its pre-commit hook |
| CI says `stale` | `make graphify-refresh`, commit, push |

To remove the hook: `git config --unset core.hooksPath`.
