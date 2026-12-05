# ADR-024: Platform-owned test result capture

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
   pytest and its plugin while the workspace is not on `sys.path`, then reproduces
   `python -m pytest` path semantics and calls `pytest.main` with the same arguments. It
   writes one frame (`ACCA-PYTEST-RESULT v1 <nonce> <length> <sha256>` + JSON) and exits with
   pytest's code through `os._exit`. Not a second runner, no new mount, no privilege, no
   supervisor; autoload stays off and the plugin allow-list, the sandbox hardening and the agent
   sandbox are unchanged. A command that is not pytest is BLOCKED
   `test_result_unsupported_runner`; an image without the launcher is BLOCKED (infrastructure,
   `execution_image_outdated`).
2. **Contract.** The worker keeps the head and a bounded tail ring of stdout, extracts exactly one
   frame of this execution (nonce, length, digest, protocol, strict schema) and stores a
   worker-built `ResultEvidence` on the existing `CommandRecord` inside the existing
   validation report (no new store): process facts, runner-reported counts, the worker's
   verification and stable reason, attestation `in_process`, and bindings (job, attempt,
   command, execution id, argv hash, changeset hash, start and end). Counts only, plus at most five
   redacted node ids of the change's tests that did not pass.
3. **Classification.** A test command PASSES only on exit 0 with complete, consistent,
   failure-free platform evidence of at least one passed test and, when the change created test
   files or introduced test ids, at least one of those passed. Anything else on exit 0 is BLOCKED
   (`test_result_missing`, `test_result_invalid`, `test_result_inconsistent`, `tests_interrupted`, `no_tests_executed`, `changeset_tests_not_executed`),
   never repaired. Non-zero exits keep the existing classifier; the frame never upgrades a result.
4. **The change's own tests.** When the change modifies or deletes existing test files, a platform
   collect-only run on the baseline tree (same sandbox, before the change is applied; the tree is
   rebuilt afterwards) lists their node ids; introduced ids are work ids not in that list plus every
   id under a created test file. Baseline collection that fails: at least one test in a changed test
   file must pass (attribution `unavailable`). Removed ids are counted, never blocking.
5. **Tamper-risk check.** Lines the change adds to `.py` files containing `os._exit`, `pytest.exit(`, `pluginmanager`, `pytest_runtest_makereport`, `pytest_runtest_logreport`, `acca_pytest` or `ACCA-PYTEST` make the mandatory `test_evidence_integrity` check BLOCKED `test_evidence_tamper_risk`. A bypassable bar-raiser with possible false positives.
6. **Delivery.** One eligibility function guards the manifest, the automatic FINAL policy and the
   publish step (revisions and multi-repository children included): decision PASSED and consistent
   with its checks, every mandatory check present and passed, at least one required test command,
   and every required test command with verified evidence bound to this attempt and changeset.
   Reports without evidence (`evidence_version` 0) stay readable and are never deliverable.
   Optional test commands alone never satisfy `required_tests`.

## Threat model and what stays open

Closed: accidental, configuration-driven, text-spoofing and early-exit false passes. Not closable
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
- Operators must build image 0.3.0 and point `WORKSPACE_IMAGE` at it; an older image ends
  validation BLOCKED (`validation_infrastructure_unavailable`), never PASSED.
- Attempts that reached the FINAL gate with an older worker's report fail at publish
  (`validation_evidence_missing`); file the Story again.
- Old workers cannot read reports written by a new worker (`extra="forbid"`): upgrade all
  workers together; roll back by draining.
- Cost if wrong: route test commands back to `python -m pytest` (drop the capture argument);
  stored evidence fields are optional and stay readable.
