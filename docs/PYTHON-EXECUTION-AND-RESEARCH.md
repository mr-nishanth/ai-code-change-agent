# Python execution and documentation research

Repository execution is **Python only**. The coding agent and the independent validation engine run every repository command in one Python execution image. Repositories in other languages (Node.js, React/Next.js, Android, Kotlin/Java, Flutter, iOS/Swift) are out of scope: a profile that names any toolchain other than `python` is BLOCKED (`no_execution_image_for_toolchain`) before any work.

## Execution image

| Item | Value |
|---|---|
| Image | `ai-code-change-agent/execution-python:0.3.0` (`WORKSPACE_IMAGE`) |
| Local image id | `sha256:da4b7d657e0edad2f9f061e25e13083d8f610b1b1e552f9475a4a7f274f87aa4` (a local build id, not a registry digest) |
| Built from | `docker/execution/Dockerfile` |
| Base | `python:3.12-slim@sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b` |
| Tools | Python 3.12.16, pytest 9.2.0, ruff 0.17.6, mypy 2.4.1 |
| Packages | pinned with `--require-hashes` from `docker/execution/requirements.txt` |

Build it once: `docker build -t ai-code-change-agent/execution-python:0.3.0 docker/execution`.

## Allowed commands

The command policy has one toolchain family, `python`. Profile commands must be one of:
- `pytest` or `python -m pytest`;
- `ruff check`, `ruff format --check`;
- `mypy`.

Anything else (unknown toolchain, executable, flag or shape) fails closed. Every repository runs with the built-in standard Python profile (test command `python -m pytest -q`; `domain/repositories/templates.py`).

## Sandbox

The coding sandbox and the validation container use the same hardening:
- `--network none`, read-only root filesystem, all capabilities dropped, `no-new-privileges`, default seccomp profile, non-root user, no credentials;
- limits: `WORKSPACE_CPU_LIMIT=1.0`, `WORKSPACE_MEMORY_LIMIT_MB=2048`, `WORKSPACE_PIDS_LIMIT=256`, `WORKSPACE_DISK_LIMIT_MB=1024` (monitored total), `WORKSPACE_MAX_ENTRIES=100000`, `WORKSPACE_MAX_FILE_MB=256` (kernel `fsize`), `WORKSPACE_MIN_FREE_MB=1024`, `WORKSPACE_TIMEOUT_SECONDS=7200`, `DEEP_AGENT_EXECUTE_TIMEOUT_SECONDS=300` per agent command.

## Pytest plugins and validation outcomes

Pytest runs with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` in the sandbox and in validation (one function, `execution/docker/pytest_env.py`), so a wheel in the bundle never registers a plugin just by being installed. A profile cannot pass `-p`. The platform adds `--color=no --tb=short` and loads an allow-list itself, in this order (`-p asyncio` for pytest-asyncio, `-p anyio`, `-p pytest_cov` for pytest-cov with `COVERAGE_FILE=/tmp/.coverage`; with pytest-asyncio also `-o asyncio_default_fixture_loop_scope=function` unless the repository sets that option), only when the repository's verified dependency bundle declares that entry point, and skips one the repository already loads by module name in its root `pytest.toml`, `.pytest.toml`, `pytest.ini`, `.pytest.ini`, `pyproject.toml`, `tox.ini`, `setup.cfg`, `conftest.py` or `tests/conftest.py`. Limits: the sandbox's environment is fixed when it starts; a module-form load anywhere else (a nested `conftest.py`, `pytest_plugins` in a test module) still registers the plugin twice and validation ends `BLOCKED` `pytest_plugin_conflict`; pytest-cov is not exercised in the real image.

Tests run only when the issue ticked "Add tests"; by default validation only compiles the changed `.py` files ([LLD 7.4.7](architecture/LLD.md#747-tests-are-opt-in)). When tests run, validation classifies every command deterministically as `PASSED`, `FAILED` (repairable), `BLOCKED` (could not prove anything) or `SKIPPED`: for example a missing pytest is `test_runner_missing`, a missing plugin `pytest_plugin_unavailable`, a missing third-party module `missing_python_module`, nothing collected (exit 5) `no_tests_found` or `tests_present_not_collected` (but `FAILED` `changeset_tests_not_collected` when the change touched tests), every test skipped `no_tests_executed`. A `BLOCKED` report ends the attempt `BLOCKED` without a repair cycle. Full table: [LLD 7.4.2](architecture/LLD.md#742-outcomes-and-aggregation).

## Dependency preparation (ADR-010)

Packages are prepared only for an issue that ticked "Add tests". The sandbox never gets network. The agent may only *request* Python packages in its plan: a PEP 508 name with optional version specifiers. URLs, file paths, VCS references, extras and environment markers are refused, as are duplicates after name normalisation. Trusted worker code then resolves and downloads **wheels only** from `DEPENDENCY_INDEX_URL` (default `https://pypi.org/simple`), hash-locks them and mounts the bundle read-only into the sandbox and validation. Limits: `DEPENDENCY_MAX_PACKAGES=60`, `DEPENDENCY_MAX_BYTES=314572800`, `DEPENDENCY_TIMEOUT_SECONDS=600`. Anything else fails closed. Details: [DYNAMIC-DEPENDENCY-PROVISIONING.md](DYNAMIC-DEPENDENCY-PROVISIONING.md), [ADR-010](decisions/ADR-010-dynamic-dependency-provisioning.md).

Repository manifests: only the root `uv.lock`, `pyproject.toml` and requirements files are provisioned. Everything else (nested projects, other lockfiles and formats, Python version declarations, test configuration) is inventoried for the record, which is not execution support. The Python version is always the image's: an incompatible `requires-python` blocks, an incompatible `.python-version` only warns. Test configuration found by the inventory changes neither plugin loading nor the test command. Not supported yet: a uv workspace whose root has an empty dependency list gets no member dependencies installed. Rules, limits and limitations: [ADR-010, amendment on manifest discovery](decisions/ADR-010-dynamic-dependency-provisioning.md#amendment-manifest-discovery-2026-12-04).

## Documentation research (harness side)


The coding sandbox stays offline. Two research tools run in the worker:
- **`search_docs(query)`:**
  - one Anthropic web search (`web_search_20250305`, verified with claude-haiku-5-5) restricted to the hosts in `config/reference_sources.yaml`;
  - results are filtered again by exact host (a hit on an unlisted subdomain is dropped), with official documentation ranked before the `secondary_hosts` listed in `config/reference_sources.yaml` (package registries and raw source hosts; exact host match, ranking only);
  - it returns at most `REFERENCE_SEARCH_MAX_HITS` (default 8) titles, URLs and a retrieval timestamp;
  - a query that looks like it contains a secret is refused;
  - limited to `REFERENCE_MAX_SEARCHES` per phase;
  - each search is recorded in the cost ledger as stage `research` (tokens plus $0.01 per search).
- **`fetch_reference(url)`:**
  - https only on the default port, no credentials in the URL, exact hosts from `config/reference_sources.yaml` (any path on a listed host, including `.md`, `.txt` and `llms.txt`; subdomains are not implied; a missing file means no research tools), at most `REFERENCE_MAX_FETCHES` per phase;
  - the agent's URL may not carry a query string (`reference_query_not_allowed`), exceed `REFERENCE_MAX_URL_CHARS` (default 300) characters (`reference_url_too_long`) or contain a secret (`reference_url_contains_secret`); fragments are dropped; server redirects may carry a query;
  - GET only, no cookies, authorization headers or environment proxies;
  - DNS is resolved and private, loopback and link-local addresses are refused;
  - redirects are followed manually, at most `REFERENCE_MAX_REDIRECTS` (default 3), and every hop is re-checked;
  - text-like content types only, with a byte cap, a character cap and a timeout (truncation is reported);
  - HTML is reduced to text, and the result (URL, sanitised content type, truncation flag and text) is returned inside an `UNTRUSTED DATA <id> BEGINS` / `UNTRUSTED DATA <id> ENDS` frame whose id is random for every result; search results use the same frame, one line per hit. The system prompt tells the agent that everything up to the ENDS line with the same id is data. See [SECURITY.md](SECURITY.md).

The agent is told to cite the URLs and retrieval dates it relied on in its report's `references`.

Web search runs only when `LLM_PROVIDER=anthropic` and `REFERENCE_SEARCH_ENABLED=true`. On Bedrock only `fetch_reference` is available. The search provider sits behind the `ReferenceSearcher` port, so it can be replaced without changing the agent.
See also [ADR-011](decisions/ADR-011-harness-side-reference-fetching.md).

## TODO: other languages

Only the Python adapter exists, so only Python repositories are accepted (the list comes from `ADAPTER_LANGUAGES` in `execution_adapters.py`; there is no setting). A repository in another language is refused with `repository_profile_unsupported`. Not built yet:

- **JavaScript / TypeScript adapter:** execution image, dependency discovery and offline install, test, lint and type-check commands and their result parsing.
- **Java adapter:** the same parts for Maven or Gradle.

Each needs its own `ExecutionAdapter`, profile template and `ADAPTER_LANGUAGES` entry.
