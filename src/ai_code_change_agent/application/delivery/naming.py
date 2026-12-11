"""Deterministic commit messages derived from verified identifiers only (branch names:
domain/repositories/branch.py)."""


def commit_message(
    *,
    issue_key: str,
    attempt_number: int,
    base_commit_sha: str,
    plan_sha256: str,
    changeset_sha256: str,
    validation_report_sha256: str,
    revision_number: int | None = None,
    tests_run: bool = True,
) -> str:
    """No text written by a model or a Story: identifiers, hashes and fixed lines only. A commit
    made without running tests says so (a revision cannot rewrite its pull request's body)."""
    revision = f", review revision {revision_number}" if revision_number else ""
    untested = "" if tests_run else "Tests: not run\n"
    return (
        f"AI Code Change: {issue_key} (attempt {attempt_number}{revision})\n\n"
        f"Base-Commit: {base_commit_sha}\n"
        f"Plan-SHA256: {plan_sha256}\n"
        f"Changeset-SHA256: {changeset_sha256}\n"
        f"Validation-Report-SHA256: {validation_report_sha256}\n"
        f"{untested}"
    )
