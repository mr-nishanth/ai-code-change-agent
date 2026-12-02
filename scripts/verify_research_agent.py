"""Live check: does the real planning agent use search_docs and fetch_reference by itself?

Makes REAL model calls (cost: a few cents with claude-haiku-5-5) and needs Docker, the local Floci
emulator (DynamoDB, with the tables bootstrapped) and the execution image. It never writes to Jira
or GitHub. Usage:

    uv run python scripts/verify_research_agent.py <path-to-a-python-repo-checkout> \
        [--repository-key <owner/repo label shown to the agent>]

(trusted hosts come from config/reference_sources.yaml)

Prints the registered tools, the plan, and the session's cost-ledger rows; the worker log events
`agent_tool_call` show each tool invocation with its outcome, URLs and retrieval time.
"""

import argparse
import asyncio
import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from ai_code_change_agent.agents.coding.agent import CodingAgent
from ai_code_change_agent.agents.coding.configuration import CodingAgentConfig, StoryContext
from ai_code_change_agent.application.costs.usage import UsageTracker
from ai_code_change_agent.application.workspaces.models import WorkspaceHandle
from ai_code_change_agent.composition import (
    build_price_table,
    build_reference_tools,
    build_sandbox_manager,
    build_usage_store,
    require_worker_environment,
)
from ai_code_change_agent.core.config import get_settings
from ai_code_change_agent.integrations.aws import AwsClients
from ai_code_change_agent.providers.llm.factory import build_chat_model


async def main(work: str, repository_key: str) -> None:
    s = get_settings()
    require_worker_environment(s)  # the worker's provider rule (bedrock only when deployed)
    store = build_usage_store(s, AwsClients(s))
    attempt = uuid.uuid4()
    usage = UsageTracker(
        store,
        build_price_table(s),
        provider=s.llm_provider,
        model=s.llm_model or "-",
        phase_budget_usd=Decimal("1.00"),
    )
    tools = build_reference_tools(s, usage)
    probe = [t.name for t in tools("x")] if tools else []
    print(
        json.dumps(
            {
                "event": "registered_tools",
                "tools": probe,
                "domains": sorted(s.reference_allowed_hosts),
            }
        ),
        flush=True,
    )
    agent = CodingAgent(
        build_chat_model(s),
        CodingAgentConfig(max_model_calls=30, max_phase_cost_usd=1.0, run_timeout_seconds=900),
        tools,
        usage.handlers,
    )
    handle = WorkspaceHandle(
        id="research-e2e",
        request_id=uuid.uuid4(),
        attempt_id=attempt,
        repository_id=uuid.uuid4(),
        profile_version_id=uuid.uuid4(),
        base_commit_sha="0" * 40,
        baseline_tree_hash="0" * 40,
        created_at=datetime.now(UTC),
    )
    mgr = build_sandbox_manager(s)
    sandbox = await mgr.start(handle, Path(work), writable=False)
    story = StoryContext(
        issue_key="RESEARCH-1",
        summary="Add an application startup/shutdown hook to the FastAPI app",
        description=(
            "The service must open and close a shared httpx.AsyncClient when the app starts "
            "and stops. Use the mechanism the CURRENT official FastAPI documentation recommends "
            "for startup and shutdown (check whether @app.on_event is deprecated). Cite the "
            "official documentation page you relied on."
        ),
        acceptance_criteria=(
            "Uses the currently recommended FastAPI startup/shutdown API",
            "The plan cites the official FastAPI documentation URL and its retrieval date",
        ),
        repository_key=repository_key,  # a label only (from --repository-key)
        base_commit_sha="0" * 40,
    )
    thread = f"research-e2e:{uuid.uuid4().hex[:8]}"
    try:
        plan = await agent.plan(story, sandbox, thread_id=thread)
        print(
            json.dumps({"event": "plan", "plan": plan.model_dump(mode="json")})[:6000], flush=True
        )
    finally:
        await mgr.stop(sandbox)
    rows = await store.rows(session_id=usage.session_id)
    print(
        json.dumps(
            {
                "event": "ledger",
                "session": str(usage.session_id),
                "thread": thread,
                "rows": [
                    [
                        str(x)
                        for x in (
                            r.record.stage,
                            r.record.model,
                            r.record.succeeded,
                            r.record.cost_usd,
                            r.record.usage,
                        )
                    ]
                    for r in rows
                ],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("checkout", help="path to a local Python repository checkout (read-only)")
    parser.add_argument(
        "--repository-key",
        default=None,
        help="the repository label shown to the agent (default: the checkout's folder name)",
    )
    args = parser.parse_args()
    asyncio.run(main(args.checkout, args.repository_key or Path(args.checkout).resolve().name))
