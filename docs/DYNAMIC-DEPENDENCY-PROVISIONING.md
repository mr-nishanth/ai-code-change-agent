# Dynamic dependency provisioning

Current behaviour of [ADR-010](decisions/ADR-010-dynamic-dependency-provisioning.md). Implementation detail and the container table: [architecture/LLD.md](architecture/LLD.md#75-dependency-provisioning-and-egress-proxy). The agent may request packages. Only the worker downloads, checks and installs them. The coding sandbox and the validation container stay `--network none`.

Sandbox network is `--network none` in code. The removed name `WORKSPACE_NETWORK_POLICY` is not a setting.

## When it runs

Only for an issue that ticked "Add tests" (`needs_packages` in `orchestration/steps.py`, the one place this is decided). Without it nothing runs the repository's code (changed files are only compiled; the browser opens an already running website), so no manifest is discovered, nothing is downloaded or mounted and no `repository_dependencies` or `dependency_lock` artifact is written. The plan's requirement strings are still validated. The profile gate in step 3 still applies.

## Packages that cannot be obtained

With "Add tests", three failures do not block, decided by the allow-list `unobtainable` (`domain/dependencies/policy.py`): `dependency_wheel_unavailable` for a source-only lock entry or a missing distribution the index confirms, `dependency_python_unsupported` and `dependency_platform_unsupported`. It applies at discovery (planning) and at preparation (implementation). The attempt records a `dependency_unavailable` artifact and from then on prepares nothing: the agent still writes the tests, validation runs the static checks and compiles the changed files, and the draft pull request and Jira comment say TESTS NOT RUN with the code and, when known, the package. Everything else blocks, including an unlisted code, an unexpected file in the download, and any failure after the attempt has already worked with a bundle. A `/revise` is a new attempt and tries again; if it cannot run its tests and the pull request's first attempt passed them, it is `BLOCKED` `revision_tests_not_runnable` and nothing is pushed (the body would still say they passed).

pip prints the same "No matching distribution" after an index 500, 502, 503, 429 or 401, so the worker then asks the index for that project's page (the metadata client). 200 means the project exists without a usable wheel; 404 means this index does not have it (a private package). Any other answer, an unreachable index or no package name in pip's output blocks. A 404 is tolerated only for a package the repository's manifests declare: one that only the plan asks for (invented or injected) blocks. An unsafe lock (source, registry or wheel URL) is refused before any tolerated reason, such as an unsupported Python.

## Flow

1. The plan's `dependencies` are requirement strings. `domain/dependencies/policy.py` refuses URLs, paths, VCS references, extras, markers, options, duplicates and counts over `DEPENDENCY_MAX_PACKAGES`. The automatic PLAN policy rejects an invalid request. There is no separate human approval of the package list. The PLAN approval is bound to the plan hash, so a changed list needs a new approval.
2. After PLAN approval, `DockerDependencyPreparer` (`execution/docker/dependencies.py`) runs in the worker:
   1. A resolver container, attached only to the `--internal` network `DEPENDENCY_RESOLVER_NETWORK` (default `aica-dep-resolver`), runs `pip download --only-binary=:all: --index-url <DEPENDENCY_INDEX_URL>`. The only index is that one URL (default `https://pypi.org/simple`). The name is `DEPENDENCY_INDEX_URL`, singular. The container has a read-only root, all capabilities dropped, no new privileges, a non-root user, no application environment and no workspace. Its only exit is the allow-list CONNECT proxy (index hosts, port 443, public addresses). The proxy itself is also on the default bridge so it can reach the index. The resolver is not.
   2. The worker accepts wheels only, enforces `DEPENDENCY_MAX_PACKAGES` and `DEPENDENCY_MAX_BYTES`, hashes every file, and cross-checks hashes against index metadata. A wheel whose index publishes no hash is refused unless `DEPENDENCY_ALLOW_UNVERIFIED_INDEX` is true. A hash mismatch always fails (`dependency_hash_mismatch`).
   3. An installer container with `--network none` runs `pip install --no-index --require-hashes --no-deps`.
   4. The bundle is made read-only and moved atomically to `ARTIFACT_ROOT/dependency-bundles/<key>`. The key includes the execution image id, the index and the requests. Reuse re-hashes every wheel. The lock is stored as a `dependency_lock` artifact. The `site` directory is mounted read-only at `/opt/deps`.
3. A repository profile that needs network or an INSTALL command inside the sandbox is `BLOCKED` (`dependency_preparation_requires_network`). A toolchain other than Python is `BLOCKED` (`no_execution_image_for_toolchain`). Network is never turned on to work around either.

## Container lifecycle

- Resolver and installer containers are labelled with the owner host and pid. `reap_orphans` removes `aica-resolver-*` and `aica-installer-*` containers on this host whose owner process is dead. It runs before a build and once at worker startup. Startup also reaps dead workers' egress proxies and removes `.tmp-*` build directories older than twice the container timeout.
- A container that times out or whose job is cancelled is removed by name. The preparation timeout is `DEPENDENCY_TIMEOUT_SECONDS` (default 600).
- A host `OSError` during preparation becomes `dependency_preparation_failed`. An unreadable cached bundle becomes `dependency_bundle_corrupted`, is quarantined, and is rebuilt.

## Workspace cleanup is a different mechanism

`destroy_attempt_workspaces` removes workspaces and sandbox containers that belong to the attempt currently opening a workspace. Workspaces of other attempts are handled by the workspace reaper (`DockerWorkspaceRuntime.reap_stale_workspaces`, worker start-up and every maintenance round), which decides from the job item's lease and the attempt's status, never from age alone. Dependency `reap_orphans` covers only resolver, installer and egress-proxy containers. See [OPERATIONS-RUNBOOK.md](OPERATIONS-RUNBOOK.md#6-workspace-limits-and-the-workspace-reaper).

## Failure codes

`DependencyFailureCode` in `domain/dependencies/policy.py`, plus the TLS and network codes from `execution/docker/dependencies.py`. The attempt fails closed. Nothing falls back to network inside the sandbox.

| Code | Meaning |
|---|---|
| `dependency_request_invalid` | The plan's requirement string is not an allowed pin |
| `dependency_conflict` | Requests disagree |
| `dependency_limit_exceeded` | Count or size cap |
| `dependency_wheel_unavailable` | No binary wheel |
| `dependency_python_unsupported` | Wheel does not match the image Python |
| `dependency_platform_unsupported` | Wheel platform does not match |
| `dependency_manifest_invalid` | Repository manifest could not be read as data, or only formats the platform cannot provision from |
| `dependency_manifest_conflict` | `uv.lock` and `poetry.lock` with `[tool.poetry]`: no safe choice of lockfile |
| `dependency_preparation_timeout` | Preparation exceeded `DEPENDENCY_TIMEOUT_SECONDS` |
| `dependency_preparation_failed` | Host error during preparation |
| `dependency_preparation_unavailable` | Preparer could not run |
| `dependency_install_failed` | Offline install failed |
| `dependency_image_unavailable` | Execution image missing |
| `dependency_bundle_corrupted` | Cached bundle failed verification |
| `dependency_bundle_changed` | Validation would not use the bundle the agent used |
| `dependency_dir_not_allowed` | Mount path outside the bundle root |
| `dependency_hash_mismatch` | Wheel hash is not the index hash |
| `dependency_metadata_unavailable` | Index metadata could not be checked |
| `dependency_tls_certificate_error` | The index certificate is not trusted, or `CORPORATE_CA_FILE` is invalid |
| `dependency_network_error` | The package index was not reachable |

## Supply chain

Manifests (`uv.lock`, then `pyproject.toml`, then requirements files; a `pyproject.toml` with missing or empty `[project].dependencies` leaves runtime dependencies to a runtime requirements file, never to dev-only ones, even past a `uv.lock` that locks none) are parsed as data. They are not executed. Exact rules, the repository inventory and its limits: [ADR-010, amendment on manifest discovery](decisions/ADR-010-dynamic-dependency-provisioning.md#amendment-manifest-discovery-2026-12-04). The resolver has no application credentials. The sandbox never receives the index URL as a network route. Bundles are content-addressed and re-hashed on reuse.

What this repository does not do: a per-attempt image digest pin beyond the cache key's image id, and an offline vulnerability audit. Those are not implemented. Do not describe them as running.
