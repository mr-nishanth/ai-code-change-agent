"""The mandatory local gates. Selectors name tests that already exist."""

from __future__ import annotations

from ai_code_change_agent.acceptance.model import GateSpec

_RUFF = (
    ("uv", "run", "ruff", "check", "."),
    ("uv", "run", "ruff", "format", "--check", "."),
)
_MYPY = (("uv", "run", "mypy"),)
TERRAFORM_ROOTS = ("infra/terraform/local", "infra/terraform/webhook-ingress")


def _terraform(root: str) -> tuple[tuple[str, ...], ...]:
    """fmt -check, then validate. validate needs an initialised directory, so a fresh checkout
    runs `init -backend=false` first: no backend, no state, and `-lockfile=readonly` refuses any
    provider other than the committed lock file's. On an initialised directory it is a no-op."""
    chdir = f"-chdir={root}"
    return (
        ("terraform", chdir, "fmt", "-check"),
        ("terraform", chdir, "init", "-backend=false", "-input=false", "-lockfile=readonly"),
        ("terraform", chdir, "validate"),
    )


_TERRAFORM = tuple(command for root in TERRAFORM_ROOTS for command in _terraform(root))


def _junit(gate_id: str, name: str, selectors: tuple[str, ...]) -> GateSpec:
    return GateSpec(
        gate_id,
        name,
        True,
        "junit",
        "every selected test passed and none were skipped",
        selectors=selectors,
    )


CATALOG: tuple[GateSpec, ...] = (
    GateSpec(
        "G01",
        "Repository and environment safety",
        True,
        "safety",
        "worktree is not the primary checkout, tree is clean, Floci is loopback, delivery is off",
    ),
    _junit("G02", "Floci health", ("tests/integration/floci/test_floci_smoke.py",)),
    _junit(
        "G03",
        "DynamoDB",
        (
            "tests/integration/floci/test_dynamo_foundations.py",
            "tests/integration/floci/test_change_store_dynamo.py",
            "tests/integration/floci/test_floci_bootstrap_resources.py",
            "tests/integration/floci/test_registry_dynamo.py",
        ),
    ),
    _junit(
        "G04",
        "SQS and DLQ",
        (
            "tests/integration/floci/test_job_queue_dynamo.py",
            "tests/integration/floci/test_floci_core.py",
        ),
    ),
    _junit(
        "G05",
        "S3 and artifact integrity",
        (
            "tests/integration/floci/test_s3_artifacts.py",
            "tests/unit/execution/test_s3_artifact_errors.py",
        ),
    ),
    _junit(
        "G06",
        "STS local identity",
        ("tests/integration/floci/test_s2125_acceptance_smoke.py",),
    ),
    _junit(
        "G07",
        "Outbox and persistence",
        (
            "tests/unit/orchestration/test_intake_and_composition.py",
            "tests/integration/floci/test_webhook_dynamo.py",
            "tests/unit/jobs/test_queue_stubbed.py",
        ),
    ),
    _junit(
        "G08",
        "LangGraph checkpoint recovery",
        (
            "tests/unit/orchestration/test_checkpointer.py",
            "tests/unit/orchestration/test_checkpoint_expiry.py",
            "tests/integration/floci/test_checkpointer_dynamo.py",
        ),
    ),
    _junit(
        "G09",
        "Worker lifecycle",
        (
            "tests/unit/jobs/test_worker.py",
            "tests/integration/floci/test_worker_crash_dynamo.py",
            "tests/integration/test_crash_recovery.py",
        ),
    ),
    _junit(
        "G10",
        "Docker sandbox",
        (
            "tests/unit/execution/test_sandbox_unit.py",
            "tests/integration/test_sandbox_docker.py",
            "tests/integration/test_docker_workspace.py",
        ),
    ),
    _junit(
        "G11",
        "Dependency provisioning",
        (
            "tests/unit/execution/test_dependency_preparer.py",
            "tests/unit/execution/test_dependency_mounts.py",
            "tests/unit/test_dependency_manifests.py",
            "tests/unit/test_dependency_policy.py",
            "tests/integration/test_dependency_bundle_docker.py",
        ),
    ),
    _junit("G12", "Synthetic model provider", ("tests/unit/agents/test_coding_agent.py",)),
    _junit("G13", "Jira mock", ("tests/unit/jira/",)),
    _junit("G14", "GitHub mock", ("tests/unit/github/",)),
    _junit("G15", "Full synthetic end-to-end workflow", ("tests/e2e/test_pipeline_floci.py",)),
    _junit(
        "G16",
        "Failure recovery and idempotency",
        (
            "tests/unit/persistence_dynamodb/test_errors.py",
            "tests/unit/execution/test_s3_artifact_errors.py",
            "tests/unit/execution/test_docker_runtime_unit.py",
            "tests/unit/agents/test_coding_agent.py",
            "tests/unit/orchestration/test_transient_step_errors.py",
            "tests/unit/orchestration/test_dead_jobs.py",
            "tests/unit/orchestration/test_delivery_and_report_retry.py",
            "tests/unit/jira/test_edge_cases.py",
            "tests/unit/github/test_publisher_unit.py",
            "tests/e2e/test_pipeline_floci.py",
            "tests/integration/test_crash_recovery.py",
            "tests/integration/floci/test_worker_crash_dynamo.py",
        ),
    ),
    _junit(
        "G17",
        "Security invariants",
        (
            "tests/unit/test_architecture.py",
            "tests/unit/acceptance/test_owner_boundary.py",
            "tests/unit/execution/test_sandbox_unit.py",
        ),
    ),
    _junit(
        "G18",
        "Cost and model call accounting",
        (
            "tests/unit/costs/test_costs.py",
            "tests/integration/floci/test_usage_dynamo.py",
            "tests/unit/persistence_dynamodb/test_usage_items.py",
        ),
    ),
    GateSpec(
        "G19",
        "Ruff",
        True,
        "commands",
        "ruff check and ruff format --check exit 0",
        commands=_RUFF,
    ),
    GateSpec("G20", "Mypy", True, "commands", "mypy exits 0", commands=_MYPY),
    GateSpec(
        "G21",
        "Full pytest suite",
        True,
        "junit",
        "every collected test passed and none were skipped",
        entire_suite=True,
    ),
    GateSpec(
        "G22",
        "Coverage",
        True,
        "coverage",
        "line coverage is at least 90 percent",
    ),
    GateSpec(
        "G23",
        "Terraform validation",
        True,
        "commands",
        "terraform fmt -check, init -backend=false and validate exit 0; apply is not run",
        commands=_TERRAFORM,
    ),
)

COMMAND_TIMEOUT_S: dict[str, float] = {"G19": 180.0, "G20": 300.0, "G23": 180.0}
PYTEST_TIMEOUT_S = 1500.0
