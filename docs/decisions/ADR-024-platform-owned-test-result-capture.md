# ADR-024: Platform-owned test result capture

> Superseded in part 2026-12-11: tests are opt-in. This capture applies only when the issue ticks "Add tests"; by default no test runs and delivery is marked as not tested ([LLD 7.4.7](../architecture/LLD.md#747-tests-are-opt-in)).

Status: accepted (2026-12-05). Extends ADR-023 (validation outcomes, recorded in ARCHITECTURE-DECISIONS.md).

## Context

Validation decided a pytest command from its exit code and the printed summary. Exit 0 with no
readable summary was PASSED. Reproduced false passes (all through the real engine and image):
a common repository setting (`addopts = -q` plus the profile's `-q` prints no summary
over an all-skipped run), output beyond the 256 KiB capture, a fabricated summary printed after the
session, `os._exit(0)` (also from changed product code), `pytest.exit(returncode=0)`, a
conftest that forces exit status 0 over failures, and changes whose own tests were skipped,
deselected or not collected while other tests passed.

## Decision

1. **Capture.** The execution image (tag 0.3.0) ships a root-owned, read-only launcher
   (`/opt/acca/acca_pytest_launcher.py`). Validation test commands run as
   `/usr/local/bin/python3 -P -s /opt/acca/acca_pytest_launcher.py <the approved pytest arguments>`.
   The launcher reads a per-execution 128-bit nonce from stdin (`docker run --interactive`)
   before anything from the workspace is importable, keeps a close-on-exec copy of stdout, imports
   pytest and its plugin while the workspace is not on `sys.path`, then reproduces the command's
   path semantics (`python -m pytest`: the working directory first; the console script `pytest`:
   not) and calls `pytest.main` with the same arguments. It
   writes one frame (`ACCA-PYTEST-RESULT v4 <nonce> <length> <sha256>` + JSON) and exits with
   pytest's code through `os._exit`. Not a second runner, no new mount, no privilege, no
   supervisor; autoload stays off and the plugin allow-list, the sandbox hardening and the agent
   sandbox are unchanged. A command that is not pytest is BLOCKED
   `test_result_unsupported_runner`; an image without the launcher is BLOCKED
   `execution_image_outdated`, and the worker refuses to start on an image whose
   `ai-code-change-agent.test-result-protocol` label is not the current protocol (`v4`).
2. **Contract.** The worker keeps the head and a bounded tail ring of stdout, extracts exactly one
   frame of this execution (nonce, length, digest, protocol, strict schema) and stores a
   worker-built `ResultEvidence` on the existing `CommandRecord` inside the existing
   validation report (no new store): process facts, runner-reported counts, the worker's
   verification and stable reason, attestation `in_process`, and bindings (job, attempt,
   command, execution id, argv hash, changeset hash, start and end). Counts only, plus at most five
   redacted node ids of the change's tests that did not pass. The frame lists the change's node ids
   as fixed-size hashes and every collected file's counts, so no number or length of ids makes
   it invalid; past its bounds it drops the lists, never the run.
3. **Classification.** A test command PASSES only on exit 0 with complete, consistent,
   failure-free platform evidence of at least one passed test and, when the change created test
   files (that define a test) or introduced test ids, at least one of those passed in some required
   test command (judged once over all of them). Anything else on exit 0 is BLOCKED
   (`test_result_missing`, `test_result_invalid`, `test_result_inconsistent`, `tests_interrupted`, `no_tests_executed`, `changeset_tests_not_executed`, `test_selection_changed`),
   never repaired. Non-zero exits keep the existing classifier; the frame never upgrades a result.
4. **The change's own tests.** When the change modifies or deletes existing test files, or touches
   pytest configuration, every test command runs a platform collect-only on the baseline tree (same
   sandbox and argv, before the change is applied; the tree is rebuilt afterwards); introduced ids
   are a command's work ids not in its own baseline plus every id under a created test file. A
   baseline collection that pytest interrupted only because of collection errors keeps the files
   that collected (the failed ones must collect after the change, never disappear); one that
   completed without another usable frame: at least one test in a changed test
   file must pass (attribution `unavailable`); one that could not complete (timeout,
   infrastructure, a limit) is BLOCKED `baseline_collection_failed`. Removed ids are counted,
   never blocking.
5. **Tamper-risk check.** Lines the change adds to `.py` files containing `os._exit`, `pytest.exit(`, `.pluginmanager.register`/`.unregister`/`.set_blocked`, `pytest_runtest_makereport`, `pytest_runtest_logreport`, `pytest_runtest_call`, `pytest_runtest_setup`, `pytest_runtest_protocol`, `pytest_pyfunc_call`, `pytest_collection_modifyitems`, `pytest_ignore_collect`, `pytest_sessionfinish`, `force_result`, `force_exception`, `collect_ignore`, `.runtest =`, `setattr(<x>, "runtest"`, `_getframe`, `f_locals`, `gc.get_objects`, `acca_pytest` or `ACCA-PYTEST` make the mandatory `test_evidence_integrity` check BLOCKED `test_evidence_tamper_risk`, which ends the attempt before any repair cycle even when a test also failed. A bypassable bar-raiser with possible false positives (a change adding an ordinary `pytest_collection_modifyitems` marker hook, a custom skip marker in `pytest_runtest_setup` or a cleanup `pytest_sessionfinish` is blocked for review).
6. **Configuration-driven hiding.** When the change touches a configuration file pytest 9.2
   discovers (`pytest.toml`, `.pytest.toml`, `pytest.ini`, `.pytest.ini`, `pyproject.toml`,
   `tox.ini`, `setup.cfg`), any `conftest.py`, `setup.py`, a module a baseline conftest loads
   through `pytest_plugins`, or adds a pytest hook or plugin list to any module, or when the run's
   frame says configuration may have changed (an unknown config file name, a config file or
   rootdir other than the baseline's, a changed plugin file), each test command's run is compared
   with its baseline collection: an unchanged file that collects fewer items, a modified test file
   that still defines tests but collects none, an existing test or unchanged file with more
   deselected items (the change's own new tests excluded), a file that failed to collect at
   baseline and does not collect after the change, or a comparison that cannot be made is BLOCKED
   `test_selection_changed`, never repaired. A new test file whose every test is deselected ends
   `changeset_tests_not_executed`.
7. **Delivery.** One eligibility function guards the manifest, the automatic FINAL policy and the
   publish step (revisions and multi-repository children included): decision PASSED and consistent
   with its checks, every mandatory check present and passed, at least one required test command,
   and every required test command with verified, self-consistent evidence bound to this attempt,
   changeset, job (where it is current) and the profile's test commands and argv.
   Reports without evidence (`evidence_version` 0) stay readable and are never deliverable.
   Optional test commands alone never satisfy `required_tests` and are not held to the required
   rules.

## Threat model and what stays open

Closed: accidental, text-spoofing and early-exit false passes, and the configuration routes that
drop collected tests or deselect more of them (`--ignore`, `-k`, `--deselect`, `testpaths`,
`norecursedirs`, `python_files`, `collect_ignore`), checked against the baseline collection when
the change touches pytest configuration. Still open without in-process code: a skip or xfail
marker added to an existing test in a test file the change modifies, a configuration change that
leaves collection unchanged (`filterwarnings`, `xfail_strict`, `--import-mode`), and fewer
parametrized cases from data the change edited when no configuration file is touched. Accepted
and failing closed: a process a test leaves running can flood stdout past the frame
(`test_result_missing`), and a passing test printing the frame label under `-s` makes a
duplicate (`test_result_invalid`). Not closable
with in-process capture: code running inside pytest can read the nonce and the private descriptor
from memory and forge a frame, rewrite reports through hooks, or assert nothing. A verified frame is
therefore recorded as attestation `in_process`: evidence of an honest run, not proof against a
hostile change. The authoritative controls for deliberate forgery stay the static rules (including
the tamper-risk check), the hash-bound FINAL gate (manual for staging/production delivery) and
draft-PR review. Both known forgeries are pinned by tests
(`tests/integration/test_result_capture_docker.py`, `tests/unit/validation/test_launcher_runs.py`).

## Consequences

- Repositories that passed only by exit status (no tests executed, quiet configurations over
  skipped suites, the change's tests skipped) are now BLOCKED with a fixed hint.
- Operators must build image 0.3.0 (result protocol label `v4`; `make image-build` rebuilds an
  existing tag whose label is older) and point `WORKSPACE_IMAGE` at it; the worker refuses to
  start on an older image, and one that slips through ends validation BLOCKED
  `execution_image_outdated` with fix-first advice, never PASSED.
- Attempts that reached the FINAL gate with an older worker's report fail at publish
  (`validation_evidence_missing`, with the hint, operator advice and the manifest's branch name,
  since an earlier worker may have pushed it); let DELIVERING attempts finish before upgrading,
  and file the Story again.
- Fix wave 3 (result protocol `v4`): the selection check compares which tests every unchanged
  file selects (rootdir-independent 16-hex id hashes per file, bounded by the 2 MiB frame, with
  per-file digests as a fail-closed fallback), not only how many. Unstable node ids (ids computed
  from edited code or data, an added autouse parametrized fixture) are an accepted false BLOCK
  (`test_ids_dropped`) for review.
- Multi-repository summaries still offer `retry-child` for every BLOCKED child, including
  tamper-risk and refusal codes whose hint says a person must review first (accepted wording gap).
- Old workers cannot read reports written by a new worker (`extra="forbid"`): upgrade all
  workers together; roll back by draining.
- Cost if wrong: route test commands back to `python -m pytest` (drop the capture argument);
  stored evidence fields are optional and stay readable.
