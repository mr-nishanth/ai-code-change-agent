# Graph Report - ai-code-change-agent

## Corpus Check
- 678 files · ~643,927 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 17 file(s) not represented in the graph (top: (none) 10, .in 2, .fixture 2)

## Summary
- 14352 nodes · 48565 edges · 379 communities (295 shown, 84 thin omitted)
- Extraction: 84% EXTRACTED · 16% INFERRED · 0% AMBIGUOUS · INFERRED: 7992 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- RepositorySelectionError
- DependencyPolicyError
- dynamodb/__init__.py
- CodeChangeAttempt
- typing
- CheckRecord
- test_slice5_security_fixes.py
- delivered
- test_coding_agent.py
- test_multirepo.py
- CheckStatus
- test_proxy.py
- Coordinator
- DockerWorkspaceRuntime
- agent.py
- FileChange
- steps.py
- test_browser_e2e_local.py
- revision.py
- change_store.py
- test_workspace_limits.py
- Table
- json
- test_agent_tools.py
- CodeChangeService
- attachments.py
- httpx
- inventory.py
- DynamoUnitOfWork
- changes/models.py
- runtime.py
- test_run_story.py
- os
- ImplementationPlan
- DestinationPolicy
- BaselineError
- test_session.py
- workflow.py
- publisher.py
- ProcessResult
- JobFailedError
- test_login_adapter.py
- sandbox.py
- deploy_webhook_lambda_floci.py
- receive.py
- unique_name
- test_checkpointer_dynamo.py
- test_lambda_handler.py
- re
- test_outcome_classification.py
- worker_app
- test_linux_sandbox_acceptance_script.py
- test_dependency_inventory.py
- test_dependency_preparer.py
- workspaces/errors.py
- MemoryChanges
- Job
- S3ArtifactStore
- Outcome
- test_credentials.py
- DynamoSqsJobQueue
- ReferenceRefusedError
- make_rig
- ArtifactKind
- test_operations.py
- BrowserSession
- test_baseline_reader.py
- keys.py
- ParentStatus
- created
- Decision
- Worker
- test_workspace_reaper.py
- run_story.py
- release_manifest.py
- Settings
- test_lambda_package.py
- publish_rig
- MetadataVerifier
- repositories.py
- test_browser_e2e_offline.py
- operations.py
- jira/errors.py
- ArtifactScope
- pathlib
- AI Code Change Agent: Low-Level Design
- test_pytest_env.py
- ConfigurationError
- fake_github.py
- browser/test_evidence.py
- ArtifactMeta
- test_story_and_reporting.py
- pydantic
- cli.py
- JiraIssue
- AwsClients
- CredentialStore
- targets.py
- DockerDependencyPreparer
- costs/report.py
- make_client
- test_llm_provider.py
- test_review_fixes.py
- argparse
- test_the_whole_pipeline_survives_a_crash_a_lost_message_and_a_large_checkpoint
- validation/test_evidence.py
- test_reference_search.py
- PriceTable
- test_queue_stubbed.py
- test_collector_hardening.py
- shutil
- cli/mappings.py
- PlaywrightDriver
- mapper.py
- test_dependency_selection.py
- uuid
- test_result_capture_fix_wave2.py
- test_result_capture.py
- test_intake_resolution.py
- test_portable_paths.py
- run_launcher
- FakeDriver
- test_transient_step_errors.py
- source_coverage.py
- test_revision_dynamo.py
- test_change_store_dynamo.py
- test_linux_sandbox_acceptance.py
- graph.py
- result_frames.py
- test_execution_adapters.py
- test_floci_containers.py
- browser_tools.py
- aws_lambda_function.webhook
- CheckKind
- build_reference_tool
- pytest
- ArtifactStore
- discover_repository_dependencies
- test_pipeline_floci.py
- Any
- FakeGitHub
- test_resolver_tls_docker.py
- test_delivery_and_report_retry.py
- test_cli_dynamo.py
- campaign_store.py
- test_task_options_rules.py
- json_response
- subprocess
- CommandPolicy
- test_resolver_tls.py
- test_execution_image.py
- AttachmentGuard
- task_options_rules.py
- score.py
- attachment_files.py
- Rig
- fetcher
- environment
- safety.py
- artifacts/models.py
- usage.py
- test_costs.py
- DurableJiraReporter
- RepositoryProfile
- test_pipeline.py
- local_status.py
- CommentJira
- test_slice4_config.py
- test_delivery_eligibility.py
- test_graphify_hook.py
- build_github_credentials
- test_release_enforcement.py
- test_workflow_browser.py
- test_browser_release.py
- test_launcher_v2.py
- Architecture decisions (owner-approved 2026-11-25)
- test_execution_release_candidate.py
- test_jira_attachments.py
- test_revision_webhook.py
- test_delivery_evidence.py
- test_settings.py
- execution_references.py
- graphify-validation.yml
- test_local_status.py
- test_paths_fs_policy.py
- test_stored_target.py
- _env.sh
- to_rich_text
- test_errors.py
- test_env_scripts.py
- MemoryReportStore
- classification.py
- test_live_repository_check.py
- RejectionCode
- browser-image-release.yml
- execution-image-release.yml
- .run_once
- test_workspace_limits_docker.py
- AttemptStatus
- s3_artifacts.py
- test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job
- ast
- test_webhook_items.py
- _SafeRepoReader
- test_repair_cycles.py
- GateStatus
- test_change_retry.py
- lambda_handler.py
- ResolverEgress
- test_verify_cli.py
- test_safety.py
- test_teardown_shield.py
- body_bytes
- pipeline.py
- test_report_attachment_section.py
- ChangeStore
- doctor.py
- costs/test_campaign_budget.py
- test_architecture.py
- test_execution_references.py
- BudgetGuard
- DynamoDB data model, job model and checkpointer
- Page
- test_bedrock_proxy.py
- test_login_runner.py
- logged_in_driver
- test_issue_targets.py
- test_doctor.py
- test_checkpointer.py
- check_execution_image.py
- test_workspace_reaper_dynamo.py
- Any
- Operations runbook: local commands and troubleshooting
- Result
- acceptance/report.py
- parse_task_options
- test_webhook_ingress_policy.py
- test_workflow.py
- test_settings_docs.py
- with
- with
- floci
- test_e2e_support.py
- AI Code Change Agent: High-Level Design
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- S2138: dynamic browser access (architecture)
- linux-sandbox-acceptance.yml
- local/main.tf
- main
- test_checkpoint_expiry.py
- steps
- story_status
- test_crash_recovery.py
- test_dependency_bundle_docker.py
- test_boundaries.py
- JobRetryableError
- JiraReportStore
- capacity.py
- test_a_multi_repository_story_in_manual_mode_completes_its_parent_once
- test_plan_test_paths.py
- Getting started: setup and run
- Code graph (Graphify)
- Multi-repository Stories
- test_jira_report_dynamo.py
- test_tracing.py
- test_a_failing_on_dead_hook_never_escapes
- socket
- build_parser
- Docker debugging
- Duplex
- _ProcessDuplex
- test_resolver_network.py
- Automated Jira-to-draft-PR pipeline
- GitHub setup (personal access tokens)
- scripts/__init__.py
- build_attachment_collector
- Local end-to-end run: one real Jira Story, one command
- ScreenshotInvalidError
- docker/__init__.py
- Architecture
- Jira webhook setup
- require_trace_privacy
- MultiHub
- _Port
- AGENTS.md
- How the project works (end to end)
- Python execution and documentation research
- AI Code Change Agent
- tests/conftest.py
- Handler
- ADR-015: DynamoDB, SQS and S3 as the application's persistence
- sitecustomize.py
- complete_plan_scope
- .handle
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-017: Jira Story attachments as multimodal agent input
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- ADR-024: Platform-owned test result capture
- inventory_summary
- retry_delay_seconds
- docker_ready
- reference_sources.yaml
- Architecture documentation
- ADR-013-multi-repository-fan-out.md
- ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence
- ADR-019: Live PAT repository resolution
- ADR-020: Repository registry removed
- ADR-022: Same-PR review revisions triggered by a Jira comment
- S2114 deployment readiness report
- SubprocessSpawner
- _DuplicateKeyError
- FakeReporter
- local/.terraform.lock.hcl
- webhook-ingress/.terraform.lock.hcl
- install-uv-macos.sh
- seccomp_profile.NOTICE.md
- sample_service/README.md
- test_a_cancelled_browser_call_is_never_turned_into_a_tool_result
- ai-code-change-agent

## God Nodes (most connected - your core abstractions)
1. `Table` - 262 edges
2. `Settings` - 253 edges
3. `ArtifactScope` - 182 edges
4. `FileChange` - 163 edges
5. `DependencyPolicyError` - 156 edges
6. `CodeChangeAttempt` - 150 edges
7. `CodeChangeSteps` - 143 edges
8. `make_rig()` - 141 edges
9. `Job` - 131 edges
10. `ArtifactKind` - 126 edges

## Surprising Connections (you probably didn't know these)
- `Decision` --references--> `CodingAgent`  [INFERRED]
  docs/decisions/ADR-012-llm-usage-and-cost-ledger.md → src/ai_code_change_agent/agents/coding/agent.py
- `8. Security architecture` --references--> `search_docs()`  [INFERRED]
  docs/architecture/HLD.md → src/ai_code_change_agent/agents/coding/tools.py
- `12.1 Fields` --references--> `search_docs()`  [INFERRED]
  docs/architecture/LLD.md → src/ai_code_change_agent/agents/coding/tools.py
- `9. Evidence and redaction` --references--> `ArtifactService`  [INFERRED]
  docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md → src/ai_code_change_agent/application/artifacts/service.py
- `7.4.4 Jira wording` --references--> `evidence_summary()`  [INFERRED]
  docs/architecture/LLD.md → src/ai_code_change_agent/application/jira/comment_lines.py

## Import Cycles
- None detected.

## Communities (379 total, 84 thin omitted)

### Community 0 - "RepositorySelectionError"
Cohesion: 0.02
Nodes (85): 3.3 Intake job (`code_change.intake`), 3.4 Repository resolution (live, PAT-authorised; no model), resolve_declared(), RepositoryAccess, named_reference(), plan_dependencies(), Preflight, preflight_repositories() (+77 more)

### Community 1 - "DependencyPolicyError"
Cohesion: 0.04
Nodes (74): Execution adapters (2026-12-09), DependencyBundle, DependencyPreparer, PythonDependencyToolchain, DependencyToolchain, _agreeing(), _apply_constraints(), CategorizedDependencies (+66 more)

### Community 2 - "dynamodb/__init__.py"
Cohesion: 0.03
Nodes (54): ReportRecord, Clock, SystemClock, decode_decimal(), decode_enum(), decode_int(), decode_json(), decode_timestamp() (+46 more)

### Community 3 - "CodeChangeAttempt"
Cohesion: 0.04
Nodes (33): 6.2 Steps (`orchestration/steps.py`), load_verified(), sha256_hex(), store_model(), BaselineEntry, CodeChangeAttempt, browser_for_phase(), GateState (+25 more)

### Community 4 - "typing"
Cohesion: 0.03
Nodes (38): StoryBrowserTarget, find_secrets(), SecretFinding, _one_line(), safe_title(), _utc_now(), BrowserProvider, _LeaseLost (+30 more)

### Community 5 - "CheckRecord"
Cohesion: 0.04
Nodes (60): 7.4.3 Repair eligibility and routing, 7.4.4 Jira wording, 7.4.6 Source coverage, 7.4 Validation, 7.8 Execution adapters, 2. Failure: `validation_failed` with `plan_scope: outside the approved plan: <test file>`, WorkspaceError, TreeManifest (+52 more)

### Community 6 - "test_slice5_security_fixes.py"
Cohesion: 0.03
Nodes (68): 14. Slice 2: the browser runtime (implemented and verified on real Docker), secret_variants(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), driver(), _PlaywrightError, Route, test_a_page_cannot_flood_the_model_with_a_giant_title_or_url(), test_a_popup_is_closed_but_the_main_page_is_not() (+60 more)

### Community 7 - "delivered"
Cohesion: 0.04
Nodes (89): FakePullRequests, RecordingReporter, Ctx, delivered(), paused_at_final(), test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused(), test_a_comment_whose_author_differs_from_the_signed_event_is_refused() (+81 more)

### Community 8 - "test_coding_agent.py"
Cohesion: 0.05
Nodes (72): main(), AgentRunError, CodingAgent, CodingAgentConfig, StoryAttachment, _transient(), transient_cause(), is_transient_model_error() (+64 more)

### Community 9 - "test_multirepo.py"
Cohesion: 0.05
Nodes (94): 11.5 Multi-repository parent and child, MultiRepoBlockedError, report_marker(), ChildStatus, ReportState, CommentResult, declare(), artifact_service() (+86 more)

### Community 10 - "CheckStatus"
Cohesion: 0.04
Nodes (74): 7.4.2 Outcomes and aggregation, 7.4.7 Jira task options and unvalidated delivery, Decision, TaskOptions, TreeEntry, _check_detail(), error_head(), _failed_commands() (+66 more)

### Community 11 - "test_proxy.py"
Cohesion: 0.04
Nodes (64): BrowserProxy, _close(), close_response_head(), default_gateways(), _Flow, forward_head(), host_name_addresses(), HostAddresses (+56 more)

### Community 12 - "Coordinator"
Cohesion: 0.03
Nodes (23): 8.5 Dead jobs: every DEAD path runs the job kind's hook, _blocked_report(), ChildContext, Coordinator, parent_report_id(), ReportRetryableError, ResolutionRetryableError, UpstreamContract (+15 more)

### Community 13 - "DockerWorkspaceRuntime"
Cohesion: 0.05
Nodes (35): WorkspaceRuntimeError, WorkspaceHandle, OwnershipReader, ReapPolicy, DockerWorkspaceRuntime, kill(), kill(), _empty_directory() (+27 more)

### Community 14 - "agent.py"
Cohesion: 0.03
Nodes (44): _is_bad_request(), _is_request_too_large(), _part_size(), request_bytes(), request_size(), task_message(), tool(), count_tokens() (+36 more)

### Community 15 - "FileChange"
Cohesion: 0.06
Nodes (80): Platform test result capture (ADR-024), ChangeOp, FileChange, changeset(), touches_test_config(), _docker(), docker_ready(), _left() (+72 more)

### Community 16 - "steps.py"
Cohesion: 0.03
Nodes (38): StoredArtifact, DeliveryManifest, branch_name(), commit_message(), build_pull_request(), not_validated_line(), _option_labels(), pull_request_title() (+30 more)

### Community 17 - "test_browser_e2e_local.py"
Cohesion: 0.06
Nodes (58): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), _requirements(), rig_with(), run_agent() (+50 more)

### Community 18 - "revision.py"
Cohesion: 0.04
Nodes (19): CommentReader, PullRequestReader, RevisionConflictError, RevisionStore, can_transition(), newest_delivered(), predecessors(), Revision (+11 more)

### Community 19 - "change_store.py"
Cohesion: 0.04
Nodes (39): 5.1 Unit of work, Decision, AttemptListing, ChangeConflictError, ConcurrentModificationError, CodeChangeRequest, RepositoryTarget, _approval() (+31 more)

### Community 20 - "test_workspace_limits.py"
Cohesion: 0.04
Nodes (50): evaluate(), LimitBreach, measure(), WorkspaceMonitor, WorkspaceQuota, TreeUsage, _open_fds(), _sandbox() (+42 more)

### Community 21 - "Table"
Cohesion: 0.06
Nodes (66): JobStatus, _system_random(), Table, calls(), count_calls(), item(), test_100_items_commit_and_the_101st_is_refused_before_any_call(), test_a_token_replay_applies_once() (+58 more)

### Community 22 - "json"
Cohesion: 0.04
Nodes (44): _document(), _load_settings(), run_github(), _text(), _verify(), _verify_owners(), redact_sensitive(), _scrub() (+36 more)

### Community 23 - "test_agent_tools.py"
Cohesion: 0.05
Nodes (78): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+70 more)

### Community 24 - "CodeChangeService"
Cohesion: 0.05
Nodes (27): ChangeUnitOfWork, CodeChangeService, retry_concurrent(), actor_allowed(), _approval_payload(), ApprovalAuthority, format_timestamp(), _mac() (+19 more)

### Community 25 - "attachments.py"
Cohesion: 0.05
Nodes (67): media_tokens(), Budget, Candidate, check_content(), check_metadata(), context_budget_reason(), _dictionary_top_level(), estimated_tokens() (+59 more)

### Community 26 - "httpx"
Cohesion: 0.05
Nodes (50): _Budget, classify(), gate_key(), GitHubRateLimitedError, GitHubRequestBudgetError, GitHubRequestPolicy, http_date_epoch(), _int_header() (+42 more)

### Community 27 - "inventory.py"
Cohesion: 0.05
Nodes (31): canonical_json(), compact_inventory(), head(), ExcludedPath, _Facts, failed_inventory(), InventoryNotice, InventoryReader (+23 more)

### Community 28 - "DynamoUnitOfWork"
Cohesion: 0.04
Nodes (24): 4.1 Tables, 4.2 Index usage, 4.4 Conditional writes, `row_version` and transactions, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, resolve_failure() (+16 more)

### Community 29 - "changes/models.py"
Cohesion: 0.05
Nodes (40): wrapper(), retry_delay(), RetryingService, ActiveAttemptError, ApprovalRequiredError, ChangeError, ChangeValidationError, InvalidTransitionError (+32 more)

### Community 30 - "runtime.py"
Cohesion: 0.04
Nodes (40): 7.6 Cleanup, storable_text(), current_claim(), CommandBlockedError, ApprovedCommand, ChangeLimits, CleanupResult, CommandResult (+32 more)

### Community 31 - "test_run_story.py"
Cohesion: 0.07
Nodes (61): attachment_preview(), main(), preflight(), test_run_story_preflight_prints_the_live_fix_without_registering(), _adf(), _Artifacts, _denied(), _failed() (+53 more)

### Community 32 - "os"
Cohesion: 0.04
Nodes (36): encode_frame(), _fail(), id_hash(), id_key(), ids_digest(), _inside(), main(), node_hash() (+28 more)

### Community 33 - "ImplementationPlan"
Cohesion: 0.04
Nodes (37): 4.7 Checkpoints and S3 offload, 6.4 The Deep Agent, 9.4 Configuration (approved), Compatibility test, AgentRunUsage, _as_list(), ImplementationPlan, ImplementationReport (+29 more)

### Community 34 - "DestinationPolicy"
Cohesion: 0.05
Nodes (52): _host(), _browser_policy(), canonical_host(), DestinationPolicy, _embedded_ipv4(), endpoint_denials(), is_private(), parse_ip() (+44 more)

### Community 35 - "BaselineError"
Cohesion: 0.06
Nodes (26): BaselineReaders, ProviderRepository, RepositoryBaselineReader, VerifiedBaseline, BaselineError, BaselineFile, TargetBaselineProvider, VerifiedBaselineSource (+18 more)

### Community 36 - "test_session.py"
Cohesion: 0.06
Nodes (64): words(), BrowserSessionError, test_a_network_listing_failure_fails_the_session_closed(), test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash(), test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy(), test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails(), test_session_ids_are_96_bits_and_tmpfs_is_nodev(), test_the_session_passes_only_this_jobs_targets_to_the_proxy_container() (+56 more)

### Community 37 - "workflow.py"
Cohesion: 0.04
Nodes (45): _without(), MultiRepoBrief, StoryAttachmentNote, StoryContext, _attachments_text(), _browser_block(), _forbids_tests(), implementation_system() (+37 more)

### Community 38 - "publisher.py"
Cohesion: 0.07
Nodes (27): 8. GitHub integration, DeliveryError, DeliveryPublisher, DeliveryPublishers, DeliveryReceipt, DeliveryRequest, DeliveryStep, PullRequestState (+19 more)

### Community 39 - "ProcessResult"
Cohesion: 0.07
Nodes (63): ProcessResult, answer(), honest_response(), _launcher(), launcher_module(), payload(), fill(), stubborn() (+55 more)

### Community 40 - "JobFailedError"
Cohesion: 0.07
Nodes (36): JobFailedError, IntakeHandler, _not_started(), test_a_refused_intake_leaves_the_request_item_blocked(), live_resolver(), RepositoryJira, FakeMappings, test_the_service_records_the_snapshot_once() (+28 more)

### Community 41 - "test_login_adapter.py"
Cohesion: 0.08
Nodes (67): BrowserEvidenceContext, BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession, new_scope(), opened() (+59 more)

### Community 42 - "sandbox.py"
Cohesion: 0.04
Nodes (21): dependency_args(), DockerSandbox, _run_capped(), sandbox_run_argv(), SandboxLimits, SandboxManager, ContainerToolchain, box() (+13 more)

### Community 43 - "deploy_webhook_lambda_floci.py"
Cohesion: 0.06
Nodes (45): _code(), delete(), deploy(), DeployError, _ensure_api(), _ensure_function(), _ensure_role(), find_api_ids() (+37 more)

### Community 44 - "receive.py"
Cohesion: 0.06
Nodes (48): 3.1 Webhook verification (Lambda), adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor, CommentEvent, _CommentEvent (+40 more)

### Community 45 - "unique_name"
Cohesion: 0.05
Nodes (38): _empty_bucket(), pytest_collection_modifyitems(), resources(), Resources, pytest_collection_modifyitems(), _count(), handler(), _items() (+30 more)

### Community 46 - "test_checkpointer_dynamo.py"
Cohesion: 0.05
Nodes (32): 6.1 LangGraph workflow graph, 8.3 Outbox evaluated, 8.4 Duplicate safety, 8.6 Jira reports (durable reporting), 8. Job model: DynamoDB state, SQS delivery, transactional outbox, build_graph(), checked_thread_id(), CheckpointExpiredError (+24 more)

### Community 47 - "test_lambda_handler.py"
Cohesion: 0.09
Nodes (59): WebhookHandler, http_api_event(), headers(), InMemoryWebhookRepository, call(), error_code(), _Exploding, handler() (+51 more)

### Community 48 - "re"
Cohesion: 0.04
Nodes (43): _bundled_plugins(), _pytest11(), _release(), test_compose_pins_the_console_to_loopback(), _index_keys(), projections(), schema(), test_both_tables_are_on_demand_standard_class() (+35 more)

### Community 49 - "test_outcome_classification.py"
Cohesion: 0.07
Nodes (68): _artifacts(), classify_captured(), classify_run(), _input(), baseline(), _old_report(), _pytest_result(), _records() (+60 more)

### Community 50 - "worker_app"
Cohesion: 0.04
Nodes (40): 15. Known code findings, Bedrock through Floci (local only): provider `bedrock-floci`, build_artifact_service(), build_cost_reporter(), build_delivery_publishers(), build_github_policy(), build_jira_reader(), build_sandbox_manager() (+32 more)

### Community 51 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (52): _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options(), Profile (+44 more)

### Community 52 - "test_dependency_inventory.py"
Cohesion: 0.07
Nodes (65): LockfileRecord, ManifestRecord, inventory_repository_tree(), toml_keys_too_deep(), _bytes(), _codes(), _config(), _dump() (+57 more)

### Community 53 - "test_dependency_preparer.py"
Cohesion: 0.08
Nodes (53): PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), value_after(), FakeDocker (+45 more)

### Community 54 - "workspaces/errors.py"
Cohesion: 0.05
Nodes (35): 7.7 Workspace limits, meta.json and the reaper, InvalidChangeError, ProtectedPathError, UnsafePathError, UnsupportedEntryError, WorkspaceDiskSpaceLowError, WorkspaceExistsError, WorkspaceFileCountError (+27 more)

### Community 55 - "MemoryChanges"
Cohesion: 0.07
Nodes (38): 5.6 Job kinds, AttemptRecovery, _uuid(), intake_report_id(), MemoryChanges, UnregisteredRepositoryJira, test_an_expired_checkpoint_fails_the_attempt_and_releases_the_active_guard(), expired() (+30 more)

### Community 56 - "Job"
Cohesion: 0.06
Nodes (43): Job, _dead(), FlakyQueue, job(), MemoryQueue, _ok(), _retry(), _RetryAfter (+35 more)

### Community 57 - "S3ArtifactStore"
Cohesion: 0.05
Nodes (28): S3ArtifactStore, S3StorageError, aws(), backdoor(), bucket(), _keys(), _prefix(), store() (+20 more)

### Community 58 - "Outcome"
Cohesion: 0.08
Nodes (37): 3.2 Dedupe and enqueue (one transaction), DeliveryIdReused, Outcome, PersistenceError, ReceivedDelivery, _comment_taken(), _CommentTaken, _delivery_exists() (+29 more)

### Community 59 - "test_credentials.py"
Cohesion: 0.10
Nodes (59): CredentialError, load_credentials(), _parse(), _ports(), _text(), code_of(), doc(), entry() (+51 more)

### Community 60 - "DynamoSqsJobQueue"
Cohesion: 0.07
Nodes (19): encode_timestamp(), _code(), _Duplicate, DynamoSqsJobQueue, _ids(), _job_id(), _owned_by(), _seconds_until() (+11 more)

### Community 61 - "ReferenceRefusedError"
Cohesion: 0.05
Nodes (41): ReferenceRefusedError, _hosts(), load_reference_sources(), ReferenceSources, address_is_public(), HttpReferenceFetcher, _resolve(), _Text (+33 more)

### Community 62 - "make_rig"
Cohesion: 0.08
Nodes (48): make_rig(), _container(), answer(), durable(), FakePreparer, kinds(), _patch_baseline_files(), plan_with() (+40 more)

### Community 63 - "ArtifactKind"
Cohesion: 0.08
Nodes (41): ArtifactKind, ArtifactService, artifacts(), _att(), _Broken, _collector(), _issue(), _Reader (+33 more)

### Community 64 - "test_operations.py"
Cohesion: 0.06
Nodes (33): _ExecutorCostQuery, FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue() (+25 more)

### Community 65 - "BrowserSession"
Cohesion: 0.09
Nodes (44): BrowserCommandError, BrowserSession, _finish(), _ro_mount(), connect_via_proxy(), exec_in(), _hits(), _login() (+36 more)

### Community 66 - "test_baseline_reader.py"
Cohesion: 0.08
Nodes (56): blob_bytes(), git(), reader_rig(), ReaderRig, add_member(), run(), copy_all(), run() (+48 more)

### Community 67 - "keys.py"
Cohesion: 0.09
Nodes (54): 4.3 Entities and key patterns, encode_uuid(), active_attempt_guard(), agent_thread(), approval(), approval_prefix(), approval_revocation(), approval_revocation_pk() (+46 more)

### Community 68 - "ParentStatus"
Cohesion: 0.09
Nodes (32): ParentStatus, _child(), _child_values(), DynamoMultiRepoStore, _in(), _opt_str(), _Refused, _str() (+24 more)

### Community 69 - "created"
Cohesion: 0.06
Nodes (47): WorkspaceStatus, SubprocessRunner, created(), FakeRunner, change(), test_a_command_that_fills_the_disk_is_reported(), test_a_container_that_dies_unexpectedly_is_a_failed_command_never_a_pass(), test_a_full_disk_during_create_is_cleaned_and_a_later_create_works() (+39 more)

### Community 70 - "Decision"
Cohesion: 0.10
Nodes (50): Decision, runs_tests(), on_run(), run(), run_cli(), answer(), coverage(), delete() (+42 more)

### Community 71 - "Worker"
Cohesion: 0.05
Nodes (11): 8.1 State machine, JobQueue, _cancelled_by(), _code(), _correlation_ids(), _lost(), Worker, test_a_job_claimed_after_stop_is_given_back_with_its_attempt() (+3 more)

### Community 72 - "test_workspace_reaper.py"
Cohesion: 0.08
Nodes (40): JobLease, decide(), Evidence, LeaseState, OwnerState, quarantine_removable(), ReapDecision, StoreOwnershipReader (+32 more)

### Community 73 - "run_story.py"
Cohesion: 0.06
Nodes (40): draft_pr_lines(), final_lines(), monitor(), Plan, recorded_prs(), RecordedPr, run(), _run() (+32 more)

### Community 74 - "release_manifest.py"
Cohesion: 0.06
Nodes (37): _browser_image(), _browser_manifest(), _release_enforced(), require_browser_image(), _require_browser_reference(), docker_client_env(), BrowserReleaseManifest, image_label() (+29 more)

### Community 75 - "Settings"
Cohesion: 0.05
Nodes (22): Agent loop semantics, Budgets and limits, Common (all processes), Configuration (environment contract), GitHub, Jira REST, Lambda webhook intake, LangSmith tracing (worker only) (+14 more)

### Community 76 - "test_lambda_package.py"
Cohesion: 0.06
Nodes (38): application_files(), archive_contents(), build_package(), check_no_secret_names(), collect_site_files(), _install_dependencies(), main(), module_closure() (+30 more)

### Community 77 - "publish_rig"
Cohesion: 0.09
Nodes (47): DeliveryTarget, PullRequestSpec, Fault, publish_rig(), base_request(), NoNetwork, posts(), publisher() (+39 more)

### Community 78 - "MetadataVerifier"
Cohesion: 0.06
Nodes (32): LockedPackage, attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier, published_hashes(), trust_context(), WheelVerification (+24 more)

### Community 79 - "repositories.py"
Cohesion: 0.05
Nodes (21): ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope), ProviderRepositoryState, RepositoryAccessError, _NoToken (+13 more)

### Community 80 - "test_browser_e2e_offline.py"
Cohesion: 0.08
Nodes (36): anthropic_over_fake_http(), image_sha(), passwords(), scope_of(), status(), store(), test_a_cancellation_mid_phase_closes_the_session(), test_a_model_failure_mid_phase_closes_the_session_and_fails_the_attempt() (+28 more)

### Community 81 - "operations.py"
Cohesion: 0.06
Nodes (24): 6.3 Approvals, _actor(), add_parsers(), _approver(), ApproverIdentityError, _changes(), _costs(), _hard_exit() (+16 more)

### Community 82 - "jira/errors.py"
Cohesion: 0.07
Nodes (19): run(), JiraAuthenticationError, JiraIntegrationError, JiraInvalidIssueReferenceError, JiraIssueNotFoundError, JiraPermissionError, JiraRateLimitError, JiraResponseError (+11 more)

### Community 83 - "ArtifactScope"
Cohesion: 0.07
Nodes (21): ArtifactScope, ScopedArtifacts, AttachmentBundle, AttachmentCollector, AttachmentInput, _note(), _records(), JiraAttachmentReader (+13 more)

### Community 84 - "pathlib"
Cohesion: 0.08
Nodes (31): test_a_bundled_plugin_runs_async_tests_in_validation_and_the_sandbox(), ListBaseline, make_runtime(), spec(), test_a_bundle_under_the_root_is_mounted_read_only_for_validation(), test_other_directories_are_refused(), test_the_agent_sandbox_mounts_the_bundle_read_only_and_stays_offline(), test_without_a_configured_root_no_bundle_can_be_mounted() (+23 more)

### Community 85 - "AI Code Change Agent: Low-Level Design"
Cohesion: 0.05
Nodes (47): 10. Artifact storage, 11.1 Request lifecycle, 11.2 Job lifecycle (`JobStatus`), 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11. State machines, 12.1 Fields, 12.2 Cross-field rules (`core/config.py:343-453`) (+39 more)

### Community 86 - "test_pytest_env.py"
Cohesion: 0.09
Nodes (36): 7.4.1 Pytest plugins, pytest_env(), _repository_mentions(), container_env(), launcher_argv(), PythonContainerToolchain, runs_pytest(), install() (+28 more)

### Community 87 - "ConfigurationError"
Cohesion: 0.06
Nodes (34): 7.8.1 Sandbox acceptance and execution image identity, build_dependency_preparer(), dependency_root(), _image(), _release_manifest(), require_execution_image(), _require_image_identity(), _require_release_identity() (+26 more)

### Community 88 - "fake_github.py"
Cohesion: 0.08
Nodes (30): DeliveryOutcome, commit_identity(), CommitIdentity, later_policy(), _no_sleep(), PublishRig, commits(), settings() (+22 more)

### Community 89 - "browser/test_evidence.py"
Cohesion: 0.09
Nodes (42): EvidenceStoreError, safe_page_url(), StoredEvidence, validate_screenshot_b64(), ValidatedScreenshot, artifacts(), b64(), chunk() (+34 more)

### Community 90 - "ArtifactMeta"
Cohesion: 0.09
Nodes (21): ArtifactStorageError, ArtifactMeta, encode_meta(), S3Backdoor, LocalFilesystemArtifactStore, _private_dir(), _write_new(), artifacts() (+13 more)

### Community 91 - "test_story_and_reporting.py"
Cohesion: 0.07
Nodes (25): build_jira_reporter(), _jira_authenticator(), _adf(), _adf_text(), _classify(), CommentStatus, JiraOutcomeReporter, ReportOutcome (+17 more)

### Community 92 - "pydantic"
Cohesion: 0.05
Nodes (21): 6.2.1 Review revision job (`code_change.revise`, ADR-022), 6.5 Model providers, 6.7 Tracing, 6. Agent orchestration, Revision slots (2026-12-08), Review revisions (ADR-022), _single_agent_profile(), AgentPhase (+13 more)

### Community 93 - "cli.py"
Cohesion: 0.08
Nodes (27): build_event(), check_story(), describe_response(), fetch_issue(), main(), printable(), RefusedError, require_loopback() (+19 more)

### Community 94 - "JiraIssue"
Cohesion: 0.08
Nodes (20): JiraAttachment, JiraComment, JiraCommentList, JiraCustomField, JiraIssue, JiraProject, JiraRichText, JiraUser (+12 more)

### Community 95 - "AwsClients"
Cohesion: 0.08
Nodes (21): Components, 8.2 Flows, AWS services (DynamoDB, SQS, S3), build_campaign_ledger(), build_job_queue(), build_usage_store(), app_table(), build_webhook_service() (+13 more)

### Community 96 - "CredentialStore"
Cohesion: 0.07
Nodes (15): 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), Credential, CredentialStore, BrowserEvidenceSink, DockerBrowserProvider, LoginAttempts, _origin(), SessionPort (+7 more)

### Community 97 - "targets.py"
Cohesion: 0.10
Nodes (43): BrowserTarget, extract_targets(), _label_before(), normalize_url(), NormalizedUrl, Outcome, _rank(), _redacted() (+35 more)

### Community 98 - "DockerDependencyPreparer"
Cohesion: 0.07
Nodes (14): Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Supply chain, Workspace cleanup is a different mechanism, DockerDependencyPreparer, _freeze() (+6 more)

### Community 99 - "costs/report.py"
Cohesion: 0.07
Nodes (23): CostQuery, CostRow, _line(), session_summary(), task_report(), Totals, totals(), CostReporter (+15 more)

### Community 100 - "make_client"
Cohesion: 0.08
Nodes (31): jira_reader(), make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected() (+23 more)

### Community 101 - "test_llm_provider.py"
Cohesion: 0.09
Nodes (33): require_worker_environment(), _build(), build_chat_model(), _floci_bedrock(), bedrock(), floci_bedrock(), s(), test_an_empty_bedrock_endpoint_means_real_bedrock() (+25 more)

### Community 102 - "test_review_fixes.py"
Cohesion: 0.08
Nodes (32): _body_length(), parse_request(), artifacts(), chunk(), crafted_png(), png_code(), post(), start_upstream() (+24 more)

### Community 103 - "argparse"
Cohesion: 0.09
Nodes (21): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+13 more)

### Community 104 - "test_the_whole_pipeline_survives_a_crash_a_lost_message_and_a_large_checkpoint"
Cohesion: 0.08
Nodes (26): build_change_service(), all_s3_objects(), assert_token_never_stored(), change_items(), deliver_twice(), depth(), refused_at_intake(), Rig (+18 more)

### Community 105 - "validation/test_evidence.py"
Cohesion: 0.06
Nodes (21): ChangesetTests, attribute(), baseline_tests(), BaselineTests, changed_paths(), paths(), created_files_status(), defines_tests() (+13 more)

### Community 106 - "test_reference_search.py"
Cohesion: 0.09
Nodes (27): Multi-repository, research and cost guards (2026-11-26), build_search_tool(), ReferenceSearcher, SearchHit, SearchResult, AnthropicDocumentSearch, _secondary(), FakeMessages (+19 more)

### Community 107 - "PriceTable"
Cohesion: 0.08
Nodes (19): 2.2 Worker (`worker_app`, `composition.py:517-664`), maximum_call_usd(), bedrock_base_model(), CallCost, _from_doc(), ModelPricing, PriceTable, Rates (+11 more)

### Community 108 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 109 - "test_collector_hardening.py"
Cohesion: 0.14
Nodes (32): artifacts(), att(), collector(), issue(), limits(), manifest(), Reader, reasons() (+24 more)

### Community 110 - "shutil"
Cohesion: 0.09
Nodes (27): _delete_bucket(), _delete_queues(), _delete_tables(), _describe(), _queue_attributes(), _run(), _script_env(), _snapshot() (+19 more)

### Community 111 - "cli/mappings.py"
Cohesion: 0.12
Nodes (23): _default_store(), _run(), run_mappings(), build_repository_mappings(), RepositoryMapping, DynamoRepositoryMappingStore, MappingExistsError, _MappingKey (+15 more)

### Community 112 - "PlaywrightDriver"
Cohesion: 0.08
Nodes (7): redact(), _cookie_domain_matches(), _LoginGrant, PlaywrightDriver, RunnerError, test_a_header_value_is_reduced_to_a_plain_code(), test_the_proxy_refusal_headers_become_clear_errors()

### Community 113 - "mapper.py"
Cohesion: 0.10
Nodes (35): _full_jitter(), _custom_field(), _internal_note(), _is_option(), map_attachments(), map_comment(), map_issue(), map_project() (+27 more)

### Community 114 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (40): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+32 more)

### Community 115 - "uuid"
Cohesion: 0.10
Nodes (24): declarations_for(), safe_detail(), Hub, repo(), test_an_attempt_needs_a_stored_repository_target(), test_the_live_check_uses_each_owners_own_token_and_refuses_an_unknown_owner(), Changes, coordinator() (+16 more)

### Community 116 - "test_result_capture_fix_wave2.py"
Cohesion: 0.12
Nodes (36): id_hashes(), _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check() (+28 more)

### Community 117 - "test_result_capture.py"
Cohesion: 0.12
Nodes (39): extract_frame(), node_hash(), _base(), _focus(), _node(), _raw(), _run_with(), test_a_change_without_test_files_has_no_requirement() (+31 more)

### Community 118 - "test_intake_resolution.py"
Cohesion: 0.11
Nodes (25): repo_state(), ScriptedAccess, mapping_item(), live_coordinator(), test_children_follow_dependencies_then_the_declared_order(), test_every_child_carries_the_target_the_live_check_authorised(), test_more_repositories_than_the_limit_are_refused_without_extra_requests(), test_the_child_job_stores_the_childs_target_on_its_attempt() (+17 more)

### Community 119 - "test_portable_paths.py"
Cohesion: 0.11
Nodes (32): find_repository_root(), ensure_private_root(), _refuse(), storage_root_diagnostic(), checkout(), make_checkout(), notes(), settings() (+24 more)

### Community 120 - "run_launcher"
Cohesion: 0.15
Nodes (37): LauncherRun, run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away(), test_a_test_error_is_recorded_as_error() (+29 more)

### Community 121 - "FakeDriver"
Cohesion: 0.14
Nodes (26): FakeDriver, one(), req(), run(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered(), test_driver_errors_keep_their_code() (+18 more)

### Community 122 - "test_transient_step_errors.py"
Cohesion: 0.10
Nodes (29): agent_error(), anthropic_status(), at_implement_model(), at_implement_store(), at_plan_jira(), at_plan_model(), at_prepare(), at_validate_dynamodb() (+21 more)

### Community 123 - "source_coverage.py"
Cohesion: 0.08
Nodes (23): _ancestors(), _beside(), classify(), _computed_import(), evaluate(), Evidence, import_targets(), _imports() (+15 more)

### Community 124 - "test_revision_dynamo.py"
Cohesion: 0.12
Nodes (26): revision_id_for(), DynamoRevisionStore, _SlotRefused, by_entity(), items(), record(), repo(), revision_delivery() (+18 more)

### Community 125 - "test_change_store_dynamo.py"
Cohesion: 0.11
Nodes (27): AttemptPointers, attempt_at_plan_approval(), calls(), collection(), seed_request(), service(), StepClock, test_a_base_commit_change_is_refused() (+19 more)

### Community 126 - "test_linux_sandbox_acceptance.py"
Cohesion: 0.13
Nodes (28): ContainerLimits, inspect(), mounts(), networks(), test_the_python_and_browser_runtimes_share_nothing(), Box, box(), _dependency_argv() (+20 more)

### Community 127 - "graph.py"
Cohesion: 0.12
Nodes (6): Nodes, _out(), WorkflowSteps, after(), after_validate(), WorkflowState

### Community 128 - "result_frames.py"
Cohesion: 0.12
Nodes (27): _baseline_tests(), ChangeFocus, verify_run(), focus(), frame(), _baseline(), _extract(), test_1001_created_tests_and_a_600_character_id_pass() (+19 more)

### Community 129 - "test_execution_adapters.py"
Cohesion: 0.14
Nodes (25): bound_tests(), check(), Counting, engine_run(), FakeChecks, FakeDependencies, passed_test(), profile() (+17 more)

### Community 130 - "test_floci_containers.py"
Cohesion: 0.08
Nodes (27): 1. What is proven locally, 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary), _assert_hello(), _client_error_code() (+19 more)

### Community 131 - "browser_tools.py"
Cohesion: 0.10
Nodes (31): Optional: investigate a website the Story names, 15. Slice 3: agent tools, Story targets and worker wiring (implemented), 20. Combined Python + browser boundary review (policy changes), 7. Agent tools (smallest surface), Browser destinations (S2138, in progress), Browser tools in the agent (S2138 slice 3, security close-out), allowed_origins(), build_browser_tools() (+23 more)

### Community 132 - "aws_lambda_function.webhook"
Cohesion: 0.10
Nodes (38): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role.webhook, aws_lambda_function.webhook (+30 more)

### Community 133 - "CheckKind"
Cohesion: 0.14
Nodes (32): validation_detail(), CheckKind, cmd(), report(), test_a_legacy_record_without_an_outcome_is_listed_as_before(), test_a_possible_secret_in_a_detail_is_withheld(), test_failed_blocked_and_skipped_results_have_distinct_labels(), test_nothing_that_did_not_pass_means_no_detail() (+24 more)

### Community 134 - "build_reference_tool"
Cohesion: 0.06
Nodes (24): Amendments (2026-11-25, owner-approved), Worker: research tools, ADR-011: Harness-side reference fetching for the coding agent, Alternatives, Context, Decision, Security implications, Verification (2026-11-26) (+16 more)

### Community 135 - "pytest"
Cohesion: 0.08
Nodes (22): test_application_clients_list_tables_on_floci(), _clients(), _require_floci(), test_bootstrapped_floci_stays_on_loopback_and_round_trips(), _ttl(), settings(), test_a_classic_token_is_refused_by_default_and_accepted_with_the_switch(), test_a_classic_token_with_the_needed_scope_passes() (+14 more)

### Community 136 - "ArtifactStore"
Cohesion: 0.12
Nodes (5): ArtifactStore, TestS3StoreContract, ArtifactBackdoor, ArtifactStoreContract, TestFilesystemStoreContract

### Community 137 - "discover_repository_dependencies"
Cohesion: 0.13
Nodes (35): discover_dependencies_from_files(), discover_repository_dependencies(), _reqs(), test_a_constraint_incompatible_with_a_requirement_is_a_conflict(), test_discover_dependencies_from_files_and_merge(), test_in_memory_mapping_reader_dot_slash_normalization(), test_in_memory_mapping_reader_limits_utf8_and_missing_include(), test_legacy_only_manifests_fail_closed() (+27 more)

### Community 138 - "test_pipeline_floci.py"
Cohesion: 0.10
Nodes (20): docker(), KillOnFirstCall, main(), child_implementation_script(), _fresh_cli_settings(), rig(), sandboxes_of(), small_planning_script() (+12 more)

### Community 139 - "Any"
Cohesion: 0.08
Nodes (11): _error(), _handle(), _line(), log(), run(), _send(), serve(), _stdin_reader() (+3 more)

### Community 141 - "test_resolver_tls_docker.py"
Cohesion: 0.09
Nodes (17): _drain(), _feed(), EgressViaTestNetwork, Index, Pki, _preparer(), RecordingRunner, _request() (+9 more)

### Community 142 - "test_delivery_and_report_retry.py"
Cohesion: 0.11
Nodes (16): recovery_for(), RetryQueue, worker_for(), automatic_rig(), failing_validation(), FailingReporter, status(), test_a_dead_hook_whose_failure_report_cannot_be_saved_is_listed_again() (+8 more)

### Community 143 - "test_cli_dynamo.py"
Cohesion: 0.10
Nodes (22): _AlreadyRecorded, DynamoUsageStore, acli(), cli(), cli_env(), _env(), _job(), test_changes_approve_is_hash_bound_and_sends_the_resume_job() (+14 more)

### Community 144 - "campaign_store.py"
Cohesion: 0.13
Nodes (13): CampaignAccountingError, CampaignBudgetExceededError, CampaignLedger, MemoryCampaignLedger, _AlreadySettled, DynamoCampaignLedger, _HoldExists, _OverBudget (+5 more)

### Community 145 - "test_task_options_rules.py"
Cohesion: 0.12
Nodes (30): changeset_violations(), is_test_path(), _cases(), change(), test_a_long_chain_of_names_stays_fast(), test_a_parser_resource_error_is_a_violation(), test_a_rename_into_or_out_of_a_test_path_is_a_test_file_change(), test_a_test_file_too_deep_to_parse_is_a_violation() (+22 more)

### Community 146 - "json_response"
Cohesion: 0.15
Nodes (30): comment_payload(), comments_page(), json_response(), user(), _reader(), test_bad_comment_page_shape(), test_comment_total_cap_marks_truncation(), handler() (+22 more)

### Community 147 - "subprocess"
Cohesion: 0.08
Nodes (24): docker(), main(), docker_ready(), gh_check(), runtime_image(), _requirements(), _docker(), docker_ready() (+16 more)

### Community 148 - "CommandPolicy"
Cohesion: 0.10
Nodes (21): CommandPolicy, bad(), CommandRule, _rule(), ToolchainPolicy, Finding, check(), test_allowed_commands() (+13 more)

### Community 149 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (26): classify_resolver_failure(), corporate_ca_certificates(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer() (+18 more)

### Community 150 - "test_execution_image.py"
Cohesion: 0.11
Nodes (24): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_context_is_only_dockerfile_and_requirements() (+16 more)

### Community 151 - "AttachmentGuard"
Cohesion: 0.08
Nodes (17): Failure policy, Flow, Known live-provider limits (not verified live), Multimodal Jira attachments (design), Not in scope, Provider representation, Reason codes (prompt and Jira report show the code as is), Security boundaries (unchanged or added) (+9 more)

### Community 152 - "task_options_rules.py"
Cohesion: 0.10
Nodes (18): _added_cases(), _argvalues(), _bindings(), _bindings_by_name(), _case_sets(), add(), visit(), _collect() (+10 more)

### Community 154 - "score.py"
Cohesion: 0.13
Nodes (25): _junit(), _terraform(), GateSpec, Case, _file_of(), _junit_gate(), parse_junit(), _result() (+17 more)

### Community 155 - "attachment_files.py"
Cohesion: 0.09
Nodes (20): gif(), jpeg(), objstm_pdf(), png_of_size(), webp(), zip_bomb_pdf(), _attachment(), _blocks() (+12 more)

### Community 156 - "Rig"
Cohesion: 0.14
Nodes (22): Rig, assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), run() (+14 more)

### Community 157 - "fetcher"
Cohesion: 0.09
Nodes (25): fetcher(), ok(), test_a_configured_redirect_limit_is_honoured(), once(), test_a_configured_url_cap_is_enforced_and_stated_in_the_tool_description(), handler(), test_a_host_resolving_to_public_and_private_addresses_is_refused(), handler() (+17 more)

### Community 158 - "environment"
Cohesion: 0.06
Nodes (35): name, FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_ECR_URI_STYLE, FLOCI_SERVICES_ECS_IMAGE_PULL_BEHAVIOR, FLOCI_SERVICES_RDS_ENDPOINT_HOST, FLOCI_SERVICES_RDS_PROXY_BASE_PORT, FLOCI_SERVICES_RDS_PROXY_MAX_PORT (+27 more)

### Community 159 - "safety.py"
Cohesion: 0.10
Nodes (16): AcceptanceCommandError, AcceptanceError, GitInfo, guard_argv(), SubprocessRunner, _git(), _place(), _primary() (+8 more)

### Community 160 - "artifacts/models.py"
Cohesion: 0.10
Nodes (13): ArtifactError, ArtifactIntegrityError, ArtifactNotFoundError, ArtifactRedactionError, ArtifactSecretError, ArtifactTooLargeError, redact_text(), prepare_for_storage() (+5 more)

### Community 161 - "usage.py"
Cohesion: 0.10
Nodes (11): extract_usage(), _int(), LlmCallRecord, ReportedUsage, _response_cost(), stage_of(), UsageCallbackHandler, UsageStore (+3 more)

### Community 162 - "test_costs.py"
Cohesion: 0.13
Nodes (20): AcceptingStore, anthropic_message(), _error_response(), handler(), MemoryQuery, MemoryStore, result(), _scenario() (+12 more)

### Community 163 - "DurableJiraReporter"
Cohesion: 0.10
Nodes (6): _final(), 5.7 Dead hooks and maintenance, DurableJiraReporter, _Missing, ReportState, when()

### Community 164 - "RepositoryProfile"
Cohesion: 0.09
Nodes (21): 7.1 Image, 7.2 Agent sandbox (one per phase), 7.3 Workspace baseline (no git clone), 7.5 Dependency provisioning and egress proxy, 7. Docker execution, Behaviour before this ADR (C2), CommandSpec, Indexing (+13 more)

### Community 165 - "test_pipeline.py"
Cohesion: 0.14
Nodes (19): checkbox_state(), document_hashes(), h2_status(), owner_authorization(), test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), FakeRunner, git_info() (+11 more)

### Community 166 - "local_status.py"
Cohesion: 0.10
Nodes (16): Deployment, ngrok_command(), app_table_name(), _depths(), floci(), idle(), infra(), job_queue_name() (+8 more)

### Community 167 - "CommentJira"
Cohesion: 0.14
Nodes (24): marker(), report_text(), CommentJira, Rig, test_a_200_posts_once_with_the_marker_and_settles_posted(), test_a_429_waits_retry_after_then_posts_after_checking_for_the_marker(), test_a_comment_by_someone_else_carrying_the_marker_does_not_suppress_the_report(), test_a_failed_lookup_never_posts_blindly() (+16 more)

### Community 168 - "test_slice4_config.py"
Cohesion: 0.16
Nodes (25): build_browser_provider(), clean_environment(), settings(), test_a_credentials_file_with_wrong_permissions_stops_start_up(), test_a_credentials_path_with_dotdot_is_refused(), test_a_disabled_browser_builds_nothing_and_never_reads_the_file(), test_a_group_readable_directory_stops_start_up(), test_a_missing_credentials_file_stops_start_up() (+17 more)

### Community 169 - "test_delivery_eligibility.py"
Cohesion: 0.18
Nodes (27): python_profile(), _evidence(), passed(), baseline(), refusals(), _runner(), test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(), test_a_legacy_report_is_refused_first_as_missing_evidence() (+19 more)

### Community 170 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 171 - "build_github_credentials"
Cohesion: 0.08
Nodes (12): build_github_credentials(), github_token_allowed(), _local_endpoint(), _owner_tokens(), _unique_pairs(), valid_token(), s(), test_a_malformed_or_classic_token_is_refused_without_echoing_it() (+4 more)

### Community 172 - "test_release_enforcement.py"
Cohesion: 0.17
Nodes (20): execution_adapters(), ReleaseManifest, _fresh_manifest_cache(), _manifest(), _no_manifest(), Probe, _prod(), _start() (+12 more)

### Community 173 - "test_workflow_browser.py"
Cohesion: 0.16
Nodes (24): FakeProvider, rig_for(), status(), test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result(), test_a_labelled_target_gets_one_fresh_session_per_phase_run(), test_a_phase_timeout_still_closes_the_session() (+16 more)

### Community 174 - "test_browser_release.py"
Cohesion: 0.17
Nodes (22): _fresh_cache(), _image_of(), _manifest(), Probe, _settings(), _start(), test_a_local_image_that_is_not_the_approved_artifact_is_refused(), test_a_manifest_edited_after_start_does_not_change_what_runs() (+14 more)

### Community 175 - "test_launcher_v2.py"
Cohesion: 0.11
Nodes (22): raw_frame(), test_a_failing_pytest_subtest_fails_its_test(), test_a_failing_unittest_subtest_fails_its_test(), test_a_node_id_over_500_characters_is_hashed(), test_a_path_mode_that_is_not_a_boolean_is_refused(), test_a_test_that_closes_the_frame_descriptor_leaves_no_frame_and_keeps_its_exit(), test_every_collected_file_has_collected_and_passed_counts(), test_more_than_1000_focus_tests_are_listed_as_hashes() (+14 more)

### Community 176 - "Architecture decisions (owner-approved 2026-11-25)"
Cohesion: 0.07
Nodes (19): Architecture decisions (owner-approved 2026-11-25), Execution sandbox acceptance (2026-12-09), Jira task options and unvalidated delivery (2026-12-09), Local AWS emulator (2026-11-27), Persistence on DynamoDB, SQS and S3 (2026-11-27), Platform test result capture (2026-12-05), Review feedback (2026-12-04), SDK finding recorded during implementation (+11 more)

### Community 177 - "test_execution_release_candidate.py"
Cohesion: 0.13
Nodes (21): _browser_runtime(), build_candidate(), CandidateError, _inspect(), main(), _run_chrome(), browser_docker(), docker() (+13 more)

### Community 178 - "test_jira_attachments.py"
Cohesion: 0.10
Nodes (15): BasicAuthenticator, _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable() (+7 more)

### Community 179 - "test_revision_webhook.py"
Cohesion: 0.16
Nodes (22): adf(), comment_payload(), policy(), send(), story_known(), test_a_comment_event_without_its_issue_or_comment_is_refused(), test_a_comment_in_another_project_is_out_of_scope(), test_a_comment_on_a_story_without_a_request_is_ignored() (+14 more)

### Community 180 - "test_delivery_evidence.py"
Cohesion: 0.16
Nodes (24): captured(), honest(), automatic(), awaiting_final(), kinds(), _legacy(), on_test(), _other_attempt() (+16 more)

### Community 181 - "test_settings.py"
Cohesion: 0.15
Nodes (27): s(), test_a_deployed_worker_or_cli_loads_without_the_webhook_keys(), test_aws_defaults_name_the_local_resources(), test_aws_resource_names_are_validated(), test_aws_settings_use_only_acca_names(), test_cost_settings_are_read_from_the_environment(), test_cost_settings_default_to_the_documented_values(), test_cost_settings_out_of_bounds_fail_fast() (+19 more)

### Community 182 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 183 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 184 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 185 - "test_paths_fs_policy.py"
Cohesion: 0.10
Nodes (19): DirectoryBaseline, base(), cmd(), profile(), test_a_command_id_that_is_not_in_the_profile_is_blocked(), test_a_fifo_in_a_tree_never_blocks_a_read_or_a_write(), test_create_never_overwrites_and_modify_needs_an_existing_file(), test_directory_baseline_refuses_symlinks_and_oversize_trees() (+11 more)

### Community 186 - "test_stored_target.py"
Cohesion: 0.13
Nodes (18): StubReader, RefusingPublisher, RevocableReader, run(), test_a_branch_pushed_by_an_earlier_delivery_run_is_still_named(), test_a_failure_after_the_branch_was_pushed_names_the_branch(), test_a_failure_before_any_branch_still_says_no_branch_exists(), test_a_grant_revoked_before_publishing_reaches_no_publisher() (+10 more)

### Community 187 - "_env.sh"
Cohesion: 0.12
Nodes (23): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, 30-ecr.sh script, 40-secrets.sh script, 50-logs.sh script, create_table() (+15 more)

### Community 188 - "to_rich_text"
Cohesion: 0.17
Nodes (24): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State, to_rich_text() (+16 more)

### Community 189 - "test_errors.py"
Cohesion: 0.17
Nodes (21): assert_clean(), _Broken, cancelled(), failed(), sleeps(), Sleeps, stubbed(), test_cancellation_for_other_reasons_names_the_reason_only() (+13 more)

### Community 190 - "test_env_scripts.py"
Cohesion: 0.25
Nodes (24): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments(), test_apply_is_idempotent() (+16 more)

### Community 191 - "MemoryReportStore"
Cohesion: 0.08
Nodes (3): ReportClaim, Clock, MemoryReportStore

### Community 192 - "classification.py"
Cohesion: 0.10
Nodes (17): is_test_harness_control(), Classification, classify(), _code(), _explain(), _explained(), _first_party_names(), is_test_file() (+9 more)

### Community 193 - "test_live_repository_check.py"
Cohesion: 0.13
Nodes (19): repository_uuid(), pat_auth(), body(), _connect(), _no_sleep(), no_wait_policy(), resolve(), rig() (+11 more)

### Community 194 - "RejectionCode"
Cohesion: 0.15
Nodes (16): RejectionCode, VerificationResult, JiraCloudSignatureVerifier, sign(), test_altered_body_mismatch(), test_malformed_signature(), test_missing_signature(), test_rejects_short_secret() (+8 more)

### Community 195 - "browser-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 196 - "execution-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 197 - ".run_once"
Cohesion: 0.09
Nodes (13): BeatScriptQueue, HangingBeatQueue, test_a_handler_that_finishes_after_a_heartbeat_timeout_is_not_completed(), test_a_hung_heartbeat_does_not_delay_a_job_that_finishes_in_time(), quick(), test_a_hung_heartbeat_times_out_before_the_lease_runs_out_and_records_nothing(), slow(), test_each_job_runs_inside_its_own_job_context() (+5 more)

### Community 198 - "test_workspace_limits_docker.py"
Cohesion: 0.14
Nodes (15): workspace_root_label(), assert_hardened(), Box, box(), _docker(), docker_ready(), inspect(), make() (+7 more)

### Community 199 - "AttemptStatus"
Cohesion: 0.20
Nodes (20): AttemptStatus, ResumeChanges, latest_report(), OptionsJira, ran_tests(), rig_with(), run(), test_a_plan_that_would_violate_a_file_option_is_refused_by_the_plan_policy() (+12 more)

### Community 200 - "s3_artifacts.py"
Cohesion: 0.14
Nodes (11): _mapped(), _error_code(), list_keys(), put_if_absent(), read_bounded(), S3ObjectExists, S3ObjectMissing, S3ObjectTooLarge (+3 more)

### Community 201 - "test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job"
Cohesion: 0.10
Nodes (12): mappings_of(), selected(), _never(), Resolver, target_of(), test_a_blocked_multi_repository_intake_is_reported_once(), get_issue(), test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job() (+4 more)

### Community 202 - "ast"
Cohesion: 0.11
Nodes (16): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_the_reporter_only_adds_a_comment(), imports() (+8 more)

### Community 203 - "test_webhook_items.py"
Cohesion: 0.12
Nodes (13): new_job(), NewJob, accepted(), FixedClock, issue_taken(), _no_sleep(), stubbed(), test_a_missing_guard_after_a_cancellation_is_a_persistence_error() (+5 more)

### Community 204 - "_SafeRepoReader"
Cohesion: 0.11
Nodes (7): DirEntry, _dir_entry(), _directory_tree(), _is_regular_file(), _MappingRepoReader, _SafeRepoReader, validate_manifest_relpath()

### Community 205 - "test_repair_cycles.py"
Cohesion: 0.20
Nodes (19): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+11 more)

### Community 206 - "GateStatus"
Cohesion: 0.20
Nodes (21): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+13 more)

### Community 207 - "test_change_retry.py"
Cohesion: 0.12
Nodes (11): MemoryChangeUow, assigned(), LosingRaces, lost(), Sleeps, test_a_lost_race_reruns_start_attempt_in_a_new_unit_of_work(), test_every_mutation_is_retried(), test_genuine_conflicts_are_not_retried() (+3 more)

### Community 208 - "lambda_handler.py"
Cohesion: 0.15
Nodes (10): error_body(), result_body(), _event_parts(), _headers(), _method(), _Refused, _request_id(), _response() (+2 more)

### Community 209 - "ResolverEgress"
Cohesion: 0.15
Nodes (10): ResolverEgress, test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files(), Docker, PsDocker, test_a_missing_network_is_created_internal_and_proxy_failure_fails_closed(), test_an_empty_allow_list_is_rejected(), test_an_existing_routable_network_is_never_used(), test_only_proxies_of_dead_local_workers_are_reaped() (+2 more)

### Community 210 - "test_verify_cli.py"
Cohesion: 0.16
Nodes (13): commit(), hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback() (+5 more)

### Community 211 - "test_safety.py"
Cohesion: 0.19
Nodes (16): credentials_are_dummy(), inspect_safety(), _load(), _git(), _settings(), test_a_clean_loopback_checkout_may_run(), test_a_developer_profile_is_not_the_session_key(), test_a_dirty_tree_is_local_but_not_a_pass() (+8 more)

### Community 212 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 213 - "body_bytes"
Cohesion: 0.24
Nodes (22): body_bytes(), payload(), make(), reject_code(), test_content_type_must_be_json(), test_delivery_id_missing_or_malformed_rejected(), test_duplicate_delivery_is_reported_duplicate(), test_every_issue_type_starts_a_change_request() (+14 more)

### Community 214 - "pipeline.py"
Cohesion: 0.21
Nodes (14): CommandResult, GateResult, _block(), _cases(), CommandRunner, _commands(), _ensure_work(), _failed() (+6 more)

### Community 215 - "test_report_attachment_section.py"
Cohesion: 0.19
Nodes (11): AttachmentNote, attachment_report_section(), _shown_type(), _Attachments, _report(), _rig(), test_an_unreadable_manifest_does_not_block_the_report(), test_an_untrusted_mime_type_is_shown_only_as_a_plain_type() (+3 more)

### Community 217 - "doctor.py"
Cohesion: 0.18
Nodes (11): arch_label(), ca_status(), check_docker(), check_uv(), classify_error(), default_run(), find_python(), find_tool() (+3 more)

### Community 218 - "costs/test_campaign_budget.py"
Cohesion: 0.19
Nodes (14): CampaignGuard, ledger(), test_a_call_that_does_not_fit_is_refused_and_spends_nothing(), test_a_priced_call_refunds_the_unused_reservation(), test_a_store_failure_refuses_the_call(), authorize(), settle(), test_concurrent_reservations_stop_at_the_ceiling() (+6 more)

### Community 219 - "test_architecture.py"
Cohesion: 0.17
Nodes (14): files(), imports(), test_github_adapters_use_rest_only_and_keep_the_token_out_of_urls_and_processes(), test_github_writes_never_merge_force_or_touch_other_verbs(), test_no_redis_no_static_allowlist_and_no_legacy_names(), test_nothing_imports_a_sql_driver_orm_or_migration_tool(), test_only_the_anthropic_and_bedrock_providers_exist(), test_sdk_imports_are_confined() (+6 more)

### Community 220 - "test_execution_references.py"
Cohesion: 0.20
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 221 - "BudgetGuard"
Cohesion: 0.14
Nodes (15): 6.6 Cost ledger and budget, Bedrock (staging and production), Capture, Limitations, LLM API usage and cost tracking, Persistence and idempotency, Pricing, Provider and model (+7 more)

### Community 222 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.10
Nodes (21): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification, 11. LLM modes, 12. Where data lives, 13. Cost (+13 more)

### Community 223 - "Page"
Cohesion: 0.22
Nodes (16): fetch(), comment_page_items(), collect_pages(), Page, _fetcher(), fetch(), test_collects_all_pages(), test_empty_first_page() (+8 more)

### Community 224 - "test_bedrock_proxy.py"
Cohesion: 0.17
Nodes (10): _docker(), _image(), MemoryStore, Proxy, proxy(), read_file(), settings(), test_a_stream_is_translated_into_bedrock_events() (+2 more)

### Community 225 - "test_login_runner.py"
Cohesion: 0.18
Nodes (12): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_get_and_head_still_work_while_a_grant_is_open(), test_login_arguments_are_validated_and_errors_never_echo_values(), test_no_grant_expired_grant_and_used_grant_mean_read_only() (+4 more)

### Community 226 - "logged_in_driver"
Cohesion: 0.13
Nodes (8): Browser, Cdp, Context, logged_in_driver(), _new_page(), _noop(), test_a_failed_storage_clear_is_a_failed_login_and_replaces_the_context(), test_a_successful_login_clears_storage_of_every_other_origin_before_the_lock_lifts()

### Community 227 - "test_issue_targets.py"
Cohesion: 0.16
Nodes (13): 10. Local POC demo on Floci, acceptance_criteria(), Story, story_of(), story(), test_a_documentation_link_in_the_environment_field_is_not_a_target(), test_a_url_in_the_environment_field_is_a_target(), test_an_ordinary_international_name_is_still_accepted() (+5 more)

### Community 228 - "test_doctor.py"
Cohesion: 0.18
Nodes (13): fake_run(), test_ca_status_reports_names_and_never_contents(), test_classify_error(), test_docker_states(), test_main_explain_and_script_runs_with_plain_python(), test_make_doctor_target_exists_and_python_version_pinned(), test_make_guard_reports_missing_uv_instead_of_make_error(), test_python_found_via_uv_then_path_and_wrong_version_rejected() (+5 more)

### Community 229 - "test_checkpointer.py"
Cohesion: 0.18
Nodes (9): _build(), RecordingSaver, test_a_checkpoint_with_an_implementation_plan_round_trips_without_a_warning(), test_the_built_saver_uses_the_allow_listed_serializer_everywhere(), test_the_checkpoint_ttl_follows_acca_checkpoint_ttl_days(), test_the_local_saver_uses_the_app_session_and_the_floci_endpoint_for_s3(), test_the_runner_builds_short_thread_ids(), test_without_an_override_s3_offload_has_no_endpoint() (+1 more)

### Community 230 - "check_execution_image.py"
Cohesion: 0.21
Nodes (9): build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image(), main(), resolve_image() (+1 more)

### Community 231 - "test_workspace_reaper_dynamo.py"
Cohesion: 0.27
Nodes (9): claimed(), JobClaim, now(), test_a_completed_job_removes_and_an_unreadable_state_skips(), test_a_lease_held_by_another_worker_is_kept(), test_an_active_lease_keeps_and_an_expired_one_removes(), test_an_expired_lease_within_the_grace_is_kept(), World (+1 more)

### Community 232 - "Any"
Cohesion: 0.17
Nodes (4): Future worker deployment (proposed, not implemented), Reporter, Runtime, SandboxStarter

### Community 233 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.11
Nodes (18): 1. Daily commands, 3. How to read a failed Story, 4. Story attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-story`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/acca revise`, ADR-022), Commit identity (+10 more)

### Community 234 - "Result"
Cohesion: 0.25
Nodes (3): BrowserDriver, _dispatch(), _parse_args()

### Community 235 - "acceptance/report.py"
Cohesion: 0.22
Nodes (12): AcceptanceReport, _actual(), build_report(), _focus(), _gate(), _handoff(), _matrix(), _passed() (+4 more)

### Community 236 - "parse_task_options"
Cohesion: 0.26
Nodes (11): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_each_label_is_one_option(), test_missing_null_or_empty_is_no_option() (+3 more)

### Community 237 - "test_webhook_ingress_policy.py"
Cohesion: 0.19
Nodes (11): _actions(), _policy(), _statement(), test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only(), test_dynamodb_is_limited_to_the_intake_partitions(), test_logs_are_limited_to_the_function_log_group(), test_no_other_service_is_granted(), test_policy_has_only_the_dynamodb_and_logs_statements() (+3 more)

### Community 238 - "test_workflow.py"
Cohesion: 0.25
Nodes (12): approve(), status(), test_a_profile_without_the_python_toolchain_blocks_the_attempt(), test_a_rejected_plan_ends_the_workflow(), test_a_thread_index_failure_never_fails_the_phase(), test_a_validation_failure_is_repaired_once_with_feedback(), test_an_operator_rejection_at_the_final_gate_names_that_gate(), test_an_operator_rejection_reason_is_shown_in_jira() (+4 more)

### Community 239 - "test_settings_docs.py"
Cohesion: 0.21
Nodes (13): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_exactly_the_settings_once_each(), test_env_example_marks_exactly_the_secret_settings_as_secret() (+5 more)

### Community 240 - "with"
Cohesion: 0.15
Nodes (17): ACCA_IMAGE_PIN_SOURCE, GITHUB_TOKEN, steps, env, id, if, name, run (+9 more)

### Community 241 - "with"
Cohesion: 0.15
Nodes (17): ACCA_IMAGE_PIN_SOURCE, GITHUB_TOKEN, steps, env, id, if, name, run (+9 more)

### Community 242 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 243 - "test_e2e_support.py"
Cohesion: 0.18
Nodes (7): e2e_ready(), skip_reason(), _docker(), ready(), test_a_live_sandbox_is_a_skip_with_a_reason(), test_everything_ready_means_no_skip(), test_missing_prerequisites_are_skips_with_a_reason()

### Community 244 - "AI Code Change Agent: High-Level Design"
Cohesion: 0.12
Nodes (16): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 5. Container and runtime architecture (+8 more)

### Community 245 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (16): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Context, Decision, Hardening and verified behaviour (2026-11-26), Implemented form, Interim change already made (within current C2) (+8 more)

### Community 246 - "S2138: dynamic browser access (architecture)"
Cohesion: 0.12
Nodes (16): 10. Downloads and uploads, 11. Events, 12. Limitations (stated up front), 13. Official documentation checked (and what it changed), 16. Security close-out (read-only browsing and denied host addresses), 18. AWS deployment notes (browser), 19. Browser image release identity (implemented; approval pending until a manifest is committed), 1. Goal and non-goals (+8 more)

### Community 247 - "linux-sandbox-acceptance.yml"
Cohesion: 0.12
Nodes (15): runs-on, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run, jobs (+7 more)

### Community 248 - "local/main.tf"
Cohesion: 0.22
Nodes (13): aws_cloudwatch_log_group.local, aws_dynamodb_table.local, aws_ecr_repository.smoke, aws_s3_bucket.local, aws_secretsmanager_secret.dummy, aws_secretsmanager_secret_version.dummy, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq (+5 more)

### Community 249 - "main"
Cohesion: 0.19
Nodes (7): run_acceptance(), main(), run(), _report(), test_a_blocked_report_exits_1(), test_acceptance_without_a_command_exits_2(), test_local_exits_0_only_for_technical_approval()

### Community 250 - "test_checkpoint_expiry.py"
Cohesion: 0.23
Nodes (8): FakeGraph, paused_rig(), resume_job(), test_a_successful_resume_posts_no_failure_report(), test_an_attempt_waiting_at_a_gate_can_fail(), test_an_expired_checkpoint_is_reported_to_jira_exactly_once(), test_the_cost_report_sees_the_expired_attempt_as_failed(), around()

### Community 251 - "steps"
Cohesion: 0.13
Nodes (15): steps, ACCA_IMAGE_PIN_SOURCE, ACCA_REQUIRE_DOCKER, env, if, name, run, uses (+7 more)

### Community 252 - "story_status"
Cohesion: 0.16
Nodes (6): story_status(), _status_stores(), _StatusTable, test_story_status_reads_job_attempt_and_report_from_dynamodb(), test_story_status_shows_the_parent_and_every_child(), test_story_status_without_a_report_or_request()

### Community 253 - "test_crash_recovery.py"
Cohesion: 0.30
Nodes (8): entries(), recover(), root(), run_worker(), test_a_crash_after_publication_is_reused_after_verification(), test_a_crash_before_publication_leaves_nothing_usable(), test_a_crashed_partial_bundle_never_verifies_as_a_cache_entry(), test_two_worker_processes_prepare_the_same_set_concurrently()

### Community 254 - "test_dependency_bundle_docker.py"
Cohesion: 0.23
Nodes (8): _ok(), preparer(), _requirements(), sandbox(), sandbox_without_bundle(), test_projects_with_very_large_index_pages_are_verified(), test_real_bundle_offline_install_cache_and_tamper_rejection(), test_unavailable_package_and_conflict_fail_closed()

### Community 255 - "test_boundaries.py"
Cohesion: 0.22
Nodes (9): imports(), test_the_agent_package_sees_the_browser_only_through_the_port_and_the_url_rules(), test_the_browser_package_is_confined_to_the_worker_and_the_container(), test_the_code_sandbox_and_the_dependency_proxy_do_not_know_about_the_browser(), test_the_proxy_script_starts_with_only_the_two_mounted_files(), test_the_pure_modules_use_only_the_standard_library(), test_the_runner_starts_with_only_the_two_mounted_files(), test_the_webhook_path_and_the_agent_package_do_not_import_browser_code() (+1 more)

### Community 256 - "JobRetryableError"
Cohesion: 0.24
Nodes (6): 6.2 Refusal, retry and failure paths, 5.4 Retries and failure, JobRetryableError, DeliveryOutcomeUnknownError, FailureReportError, TransientStepError

### Community 259 - "test_a_multi_repository_story_in_manual_mode_completes_its_parent_once"
Cohesion: 0.21
Nodes (8): cli(), test_a_multi_repository_story_in_manual_mode_completes_its_parent_once(), at_final(), b_ended(), both_at_plan(), parent_reported(), status_of(), tree()

### Community 260 - "test_plan_test_paths.py"
Cohesion: 0.28
Nodes (7): _plan(), _scope(), test_kan57_shape_passes_plan_scope_and_completion(), test_other_layouts(), test_plan_test_path(), test_unnamed_file_and_delete_still_rejected(), test_unusable_entries_allow_nothing()

### Community 261 - "Getting started: setup and run"
Cohesion: 0.15
Nodes (13): 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create a Story, 8. Operate (+5 more)

### Community 262 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 263 - "Multi-repository Stories"
Cohesion: 0.15
Nodes (13): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent Story), Lifecycle (+5 more)

### Community 264 - "test_jira_report_dynamo.py"
Cohesion: 0.24
Nodes (8): rig(), test_a_permanent_failure_is_recorded_once(), test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), test_cancel_settles_only_a_pending_report(), test_requeue_refuses_a_cancelled_report(), test_requeue_sends_only_a_permanent_failure_back_to_the_retry_index(), test_transient_rounds_are_retried_from_the_index_and_bounded()

### Community 265 - "test_tracing.py"
Cohesion: 0.29
Nodes (9): configure_tracing(), s(), test_agent_based_destination_with_region_and_workspace(), test_both_prefixes_of_every_tracing_name_are_removed(), test_every_other_way_the_sdk_can_turn_tracing_on_is_removed_from_the_environment(), test_incoherent_tracing_configuration_fails_fast(), test_project_based_destination(), test_the_api_key_is_never_rendered() (+1 more)

### Community 266 - "test_a_failing_on_dead_hook_never_escapes"
Cohesion: 0.18
Nodes (8): test_a_failing_on_dead_hook_never_escapes(), refused(), test_a_job_that_ends_dead_runs_its_kind_on_dead_hook_once(), on_dead(), refused(), test_a_refusal_the_store_did_not_record_as_dead_runs_no_hook(), refused(), test_the_dispatcher_runs_the_hook_of_a_job_another_path_recorded_dead()

### Community 267 - "socket"
Cohesion: 0.30
Nodes (6): decide(), global_addresses(), handle(), log(), main(), pipe()

### Community 268 - "build_parser"
Cohesion: 0.17
Nodes (6): add_acceptance_parser(), add_github_parser(), build_parser(), add_mappings_parser(), test_the_json_flag_is_parsed_and_strict_is_gone(), test_the_suggested_verify_command_parses_with_the_real_cli()

### Community 269 - "Docker debugging"
Cohesion: 0.18
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 272 - "test_resolver_network.py"
Cohesion: 0.27
Nodes (7): egress_hosts(), _index_reachable(), _ok(), _requirements(), test_a_proxy_left_by_a_sigkilled_worker_is_removed_by_the_next_route(), test_resolver_route_allows_only_the_index_through_the_proxy(), test_egress_hosts_are_the_index_host_plus_the_pypi_file_host()

### Community 274 - "Automated Jira-to-draft-PR pipeline"
Cohesion: 0.20
Nodes (10): Automated Jira-to-draft-PR pipeline, Automatic policy gates, Configuration (production-like), Failure, retry and idempotency, Flow, Jira reporting, LLM cost, Onboarding a repository (no registration, no redeploy) (+2 more)

### Community 275 - "GitHub setup (personal access tokens)"
Cohesion: 0.20
Nodes (10): Classic tokens (opt-in), Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access tokens), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 277 - "build_attachment_collector"
Cohesion: 0.29
Nodes (6): model_supports_attachments(), build_attachment_collector(), _settings(), test_an_unknown_allowed_type_is_a_configuration_error(), test_disabled_or_without_jira_rest_there_is_no_collector(), test_limits_come_from_settings_and_never_exceed_the_artifact_limit()

### Community 278 - "Local end-to-end run: one real Jira Story, one command"
Cohesion: 0.22
Nodes (9): Duplicates, Known limitations, Local end-to-end run: one real Jira Story, one command, Operations runbook, Review revisions locally, Targets, Test levels, The normal workflow (+1 more)

### Community 279 - "ScreenshotInvalidError"
Cohesion: 0.25
Nodes (4): _check_pixel_stream(), _check_png(), _chunk_length_ok(), ScreenshotInvalidError

### Community 280 - "docker/__init__.py"
Cohesion: 0.28
Nodes (3): test_ordinary_paths_are_not_state_changing(), test_state_changing_paths_are_recognised_after_percent_decoding(), test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them()

### Community 281 - "Architecture"
Cohesion: 0.25
Nodes (8): Architecture, Attempt states, Components, Flow, Multi-repository Stories and research, State and persistence, Story attachments, Why the agent cannot validate itself

### Community 282 - "Jira webhook setup"
Cohesion: 0.25
Nodes (8): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/acca revise`), Verification procedure (local)

### Community 283 - "require_trace_privacy"
Cohesion: 0.36
Nodes (5): require_trace_privacy(), _settings(), test_development_keeps_the_warning_only(), test_hidden_traces_or_no_tracing_start_fine(), test_tracing_a_browser_in_staging_or_production_needs_both_hide_flags()

### Community 287 - "AGENTS.md"
Cohesion: 0.29
Nodes (5): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants

### Community 288 - "How the project works (end to end)"
Cohesion: 0.29
Nodes (7): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository Story, Safety in one place, Single-repository Story, Where to go next

### Community 289 - "Python execution and documentation research"
Cohesion: 0.29
Nodes (7): Allowed commands, Dependency preparation (ADR-010), Documentation research (harness side), Execution image, Pytest plugins and validation outcomes, Python execution and documentation research, Sandbox

### Community 290 - "AI Code Change Agent"
Cohesion: 0.29
Nodes (7): AI Code Change Agent, Code graph (Graphify), Components, Local AWS emulator (Floci), Quick start, Start here, Webhook ingress (Lambda)

### Community 293 - "ADR-015: DynamoDB, SQS and S3 as the application's persistence"
Cohesion: 0.33
Nodes (6): ADR-015: DynamoDB, SQS and S3 as the application's persistence, Bedrock through Floci: canary (2026-11-27, owner-approved), Consequences, Context, Decision, Rejected alternatives

### Community 294 - "sitecustomize.py"
Cohesion: 0.40
Nodes (3): _exact(), wrapper(), _has_exact_case()

### Community 297 - "ADR-012: LLM usage and cost ledger"
Cohesion: 0.40
Nodes (4): ADR-012: LLM usage and cost ledger, Consequences, Context, Decision

### Community 298 - "ADR-014: Floci as the local AWS emulator"
Cohesion: 0.40
Nodes (5): ADR-014: Floci as the local AWS emulator, Consequences, Context, Decision, Rejected alternatives

### Community 299 - "ADR-017: Jira Story attachments as multimodal agent input"
Cohesion: 0.40
Nodes (5): ADR-017: Jira Story attachments as multimodal agent input, Alternatives rejected, Consequences, Context, Decision

### Community 300 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 301 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.40
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 303 - "retry_delay_seconds"
Cohesion: 0.40
Nodes (3): backoff_seconds(), retry_delay_seconds(), test_backoff_is_exponential_and_capped()

### Community 305 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 306 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 307 - "ADR-013-multi-repository-fan-out.md"
Cohesion: 0.50
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

### Community 308 - "ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence"
Cohesion: 0.50
Nodes (4): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision

### Community 309 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 310 - "ADR-020: Repository registry removed"
Cohesion: 0.50
Nodes (3): ADR-020: Repository registry removed, Consequences, Context

### Community 311 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 312 - "S2114 deployment readiness report"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 3985 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **84 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CodeChangeSteps` connect `CodeChangeAttempt` to `JobRetryableError`, `DependencyPolicyError`, `typing`, `CheckRecord`, `CheckKind`, `delivered`, `test_coding_agent.py`, `test_multirepo.py`, `CheckStatus`, `Coordinator`, `test_delivery_and_report_retry.py`, `steps.py`, `revision.py`, `Rig`, `changes/models.py`, `runtime.py`, `artifacts/models.py`, `ImplementationPlan`, `RepositoryProfile`, `workflow.py`, `publisher.py`, `JobFailedError`, `test_login_adapter.py`, `test_checkpointer_dynamo.py`, `Architecture decisions (owner-approved 2026-11-25)`, `worker_app`, `test_delivery_evidence.py`, `workspaces/errors.py`, `MemoryChanges`, `test_stored_target.py`, `make_rig`, `ArtifactKind`, `Decision`, `AttemptStatus`, `publish_rig`, `test_repair_cycles.py`, `ArtifactScope`, `fake_github.py`, `parse_task_options`, `test_checkpoint_expiry.py`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._
- **Are the 19 inferred relationships involving `Table` (e.g. with `DynamoCampaignLedger` and `DynamoChangeUnitOfWork`) actually correct?**
  _`Table` has 19 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `RepositorySelectionError` be split into smaller, more focused modules?**
  _Cohesion score 0.023233908948194663 - nodes in this community are weakly interconnected._
- **Why does `Settings` connect `Settings` to `RepositorySelectionError`, `test_execution_adapters.py`, `dynamodb/__init__.py`, `test_a_multi_repository_story_in_manual_mode_completes_its_parent_once`, `typing`, `build_reference_tool`, `pytest`, `test_coding_agent.py`, `test_tracing.py`, `test_pipeline_floci.py`, `GitHub setup (personal access tokens)`, `build_attachment_collector`, `json`, `test_agent_tools.py`, `CodeChangeService`, `attachments.py`, `test_resolver_tls.py`, `require_trace_privacy`, `safety.py`, `test_run_story.py`, `ImplementationPlan`, `DestinationPolicy`, `tests/conftest.py`, `test_pipeline.py`, `local_status.py`, `test_slice4_config.py`, `deploy_webhook_lambda_floci.py`, `build_github_credentials`, `test_release_enforcement.py`, `test_checkpointer_dynamo.py`, `test_lambda_handler.py`, `unique_name`, `test_browser_release.py`, `worker_app`, `test_settings.py`, `S3ArtifactStore`, `test_errors.py`, `ReferenceRefusedError`, `test_operations.py`, `release_manifest.py`, `test_webhook_items.py`, `GateStatus`, `lambda_handler.py`, `operations.py`, `test_browser_e2e_offline.py`, `test_safety.py`, `ArtifactScope`, `AI Code Change Agent: Low-Level Design`, `pipeline.py`, `ConfigurationError`, `fake_github.py`, `test_verify_cli.py`, `costs/test_campaign_budget.py`, `test_story_and_reporting.py`, `pydantic`, `cli.py`, `AwsClients`, `test_bedrock_proxy.py`, `costs/report.py`, `test_llm_provider.py`, `test_checkpointer.py`, `argparse`, `test_the_whole_pipeline_survives_a_crash_a_lost_message_and_a_large_checkpoint`, `PriceTable`, `test_webhook_ingress_policy.py`, `cli/mappings.py`, `test_settings_docs.py`, `test_portable_paths.py`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._
- **Are the 187 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 187 INFERRED edges - model-reasoned connections that need verification._
- **Should `DependencyPolicyError` be split into smaller, more focused modules?**
  _Cohesion score 0.038322295805739516 - nodes in this community are weakly interconnected._