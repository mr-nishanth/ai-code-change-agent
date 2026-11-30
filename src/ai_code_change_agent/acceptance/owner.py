"""Owner authorization is a fixed refusal. This module never writes a decision file."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Literal

OWNER_ITEMS: tuple[str, ...] = (
    "model_budget",
    "paid_anthropic",
    "bedrock_execution",
    "real_jira_story",
    "real_jira_comment",
    "real_github_write",
    "h2_design_acceptance",
    "security_risk_acceptance",
    "sandbox_repository",
    "sandbox_story",
    "production_aws",
    "terraform_apply",
    "production_deployment",
    "production_delivery",
)

DECISION_DOCUMENTS: tuple[str, ...] = (
    ".work/s2126-model-budget-decision.md",
    ".work/s2126-h2-authorization-review.md",
    ".work/s2126-sandbox-integration-plan.md",
    ".work/s2126-production-aws-readiness.md",
)

_MARKED = re.compile(r"- \[[xX]\]")
OwnerState = Literal["UNAUTHORIZED"]
H2State = Literal["OPEN"]
Checkbox = Literal["unchecked", "marked", "absent"]


def owner_authorization() -> dict[str, OwnerState]:
    """Every operational item stays unauthorized. There is no approved value to return."""
    state: OwnerState = "UNAUTHORIZED"
    return dict.fromkeys(OWNER_ITEMS, state)


def h2_status() -> H2State:
    """H2 stays open. A technical report does not close it."""
    return "OPEN"


def document_hashes(root: Path) -> dict[str, str | None]:
    found: dict[str, str | None] = {}
    for relative in DECISION_DOCUMENTS:
        path = root / relative
        if not path.is_file():
            found[relative] = None
            continue
        found[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def checkbox_state(root: Path) -> dict[str, Checkbox]:
    found: dict[str, Checkbox] = {}
    for relative in DECISION_DOCUMENTS:
        path = root / relative
        if not path.is_file():
            found[relative] = "absent"
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        found[relative] = "marked" if _MARKED.search(text) else "unchecked"
    return found
