# Graph Report - ai-code-change-agent

## Corpus Check
- 690 files · ~650,448 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 22 file(s) not represented in the graph (top: (none) 11, .tftpl 3, .example 2)

## Summary
- 14484 nodes · 48789 edges · 381 communities (305 shown, 76 thin omitted)
- Extraction: 84% EXTRACTED · 16% INFERRED · 0% AMBIGUOUS · INFERRED: 7952 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- typing
- validation/test_runner.py
- orchestration/intake.py
- CodeChangeAttempt
- DockerWorkspaceRuntime
- CheckStatus
- test_run_issue.py
- ListBaseline
- DependencyPolicyError
- test_multirepo.py
- test_workspace_limits.py
- CodeChangeService
- delivered
- agent.py
- test_coding_agent.py
- FileChange
- dynamodb/__init__.py
- deploy_webhook_lambda_floci.py
- test_agent_tools.py
- Coordinator
- revision.py
- MemoryChanges
- httpx
- Job
- test_job_queue_dynamo.py
- test_proxy.py
- test_lambda_handler.py
- DynamoUnitOfWork
- DependencyRequest
- json
- test_session.py
- ValidationReport
- make_rig
- DestinationPolicy
- test_execution_adapters.py
- worker_app
- GitHubTokenAuth
- Table
- BaselineError
- workspaces/errors.py
- publish_rig
- test_dependency_preparer.py
- ArtifactKind
- test_login_adapter.py
- composition.py
- inventory.py
- ReferenceRefusedError
- receive.py
- test_linux_sandbox_acceptance_script.py
- test_browser_e2e_local.py
- publisher.py
- run_launcher
- test_workspace_reaper.py
- PlaywrightDriver
- test_dependency_inventory.py
- S3ArtifactStore
- DynamoMultiRepoStore
- test_outcome_classification.py
- metadata_verifier.py
- test_credentials.py
- ArtifactScope
- targets.py
- test_baseline_reader.py
- os
- keys.py
- BrowserSession
- Outcome
- usage_store.py
- DynamoSqsJobQueue
- asyncio
- test_slice5_security_fixes.py
- change_store.py
- Settings
- Worker
- cli.py
- test_llm_provider.py
- test_dead_jobs.py
- test_pipeline_floci.py
- operations.py
- jira/errors.py
- attachments.py
- test_pytest_env.py
- ProcessResult
- test_source_coverage.py
- lambda_handler.py
- test_token.py
- ._run
- pytest
- test_lambda_package.py
- test_revision_dynamo.py
- browser_tools.py
- StoryContext
- tools.py
- release_manifest.py
- subprocess
- test_receive_webhook.py
- test_operations.py
- JiraIssue
- test_transient_step_errors.py
- ImplementationPlan
- make_client
- argparse
- test_attachment_requests.py
- ArtifactService
- costs/report.py
- test_slice4_config.py
- Rejection
- test_result_capture.py
- test_dependency_selection.py
- test_architecture.py
- test_queue_stubbed.py
- test_intake_resolution.py
- test_browser_e2e_offline.py
- test_reference_hosts.py
- test_result_capture_fix_wave2.py
- test_login_runner.py
- aws_lambda_function.webhook
- test_linux_sandbox_acceptance.py
- source_coverage.py
- BudgetGuard
- mapper.py
- DurableJiraReporter
- cli/mappings.py
- FakeGitHub
- test_delivery_evidence.py
- FakeDriver
- browser/adapter.py
- test_review_fixes.py
- test_collector.py
- AttemptStatus
- config.py
- resolver_network.py
- test_workflow_browser.py
- PriceTable
- test_makefile.py
- score.py
- unit/test_composition.py
- aws_local_test.py
- browser_proxy.py
- json_response
- test_portable_paths.py
- test_resolver_tls.py
- test_engine_fix_wave.py
- pipeline.py
- time
- artifacts/service.py
- ArtifactStore
- test_image_identity.py
- JobRetryableError
- ReportState
- test_costs.py
- test_settings.py
- browser/runner.py
- test_execution_release_candidate.py
- test_release_enforcement.py
- test_delivery_and_report_retry.py
- test_blocked_validation.py
- test_graphify_hook.py
- acca_pytest_launcher.py
- test_delivery_without_tests.py
- test_jira_attachments.py
- FakeContext
- execution_references.py
- test_env_scripts.py
- graphify-validation.yml
- test_model_fallback.py
- test_checkpointer.py
- test_local_status.py
- test_paths_fs_policy.py
- test_revision_webhook.py
- test_browser_release.py
- test_errors.py
- test_execution_image.py
- world.py
- main.py
- search_docs
- test_pipeline.py
- environment
- test_commit_identity.py
- frame
- test_resolver_tls_docker.py
- execution-image-release.yml
- MemoryReportStore
- s3_artifacts.py
- test_story_and_reporting.py
- WorkflowState
- StepResult
- GateStatus
- WorkflowRunner
- support/crash_worker.py
- test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job
- test_repair_cycles.py
- test_publisher_revision.py
- uuid
- logging.py
- test_change_retry.py
- test_verify_cli.py
- test_teardown_shield.py
- _env.sh
- test_safety.py
- test_checkpointer_dynamo.py
- MemoryChangeStore
- credentials.py
- test_bedrock_proxy.py
- e2e/conftest.py
- Env
- run
- aws_instance.worker
- ChangeStore
- PersistenceError
- JiraOutcomeReporter
- test_webhook_ingress_policy.py
- test_execution_references.py
- DynamoDB data model, job model and checkpointer
- Local end-to-end run: one real Jira issue, one command
- data.tf
- doctor.py
- test_report_attachment_section.py
- test_workspace_reaper_dynamo.py
- Page
- CommentJira
- test_a_multi_repository_story_in_manual_mode_completes_its_parent_once
- acceptance/report.py
- worker.py
- to_rich_text
- test_browser_login_redirect_docker.py
- test_agent_integration.py
- test_browser_image_release_workflow.py
- test_execution_image_release_workflow.py
- module.webhook
- test_sandbox_cleanup.py
- check_execution_image.py
- acceptance/runner.py
- test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down
- test_linux_sandbox_workflow.py
- publish
- parse_task_options
- test_dependency_bundle_docker.py
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- with
- with
- floci
- test_checkpoint_expiry.py
- Result
- logged_in_driver
- test_settings_docs.py
- AI Code Change Agent: High-Level Design
- Operations runbook: local commands and troubleshooting
- S2138: dynamic browser access (architecture)
- linux-sandbox-acceptance.yml
- test_dynamo_call_counts.py
- test_command_policy.py
- Getting started: setup and run
- steps
- aws/variables.tf
- test_worker_crash_dynamo.py
- safe_prose
- ContainerToolchain
- Multi-repository issues
- branch.py
- test_pdf_pages.py
- UUID
- Advanced: the default is fine
- Code graph (Graphify)
- local/main.tf
- monitor
- egress_proxy.py
- adf.py
- tests/conftest.py
- Tally
- test_mappings_cli.py
- browser-image-release.yml
- AI Code Change Agent
- Browser
- Docker debugging
- GitHub setup (personal access token)
- images
- scripts/__init__.py
- TraceRecorder
- Architecture
- Jira webhook setup
- test_workflow_attachments.py
- Deploy ACCA
- Dynamic dependency provisioning
- LLM API usage and cost tracking
- How the project works (end to end)
- Python execution and documentation research
- test_review_fixes2.py
- execution/browser/__init__.py
- _settings
- AGENTS.md
- BrowserProvider
- AWS deployment readiness
- floci
- test_check_image_present_reads_the_result_protocol_label
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-015: DynamoDB, SQS and S3 as the application's persistence
- ADR-017: Jira Story attachments as multimodal agent input
- ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- request_budget
- reference_sources.yaml
- Architecture documentation
- ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence
- ADR-019: Live PAT repository resolution
- ADR-022: Same-PR review revisions triggered by a Jira comment
- ADR-024: Platform-owned test result capture
- S2114-DEPLOYMENT-READINESS-REPORT.md
- ADR-013: Multi-repository Stories by parent/child fan-out
- ADR-020: Repository registry removed
- provider_override.tf
- aws/.terraform.lock.hcl
- acca-prepare.sh
- webhook-ingress/.terraform.lock.hcl
- local/.terraform.lock.hcl
- load-secret.sh
- install-uv-macos.sh
- seccomp_profile.NOTICE.md
- sample_service/README.md
- ai-code-change-agent

## God Nodes (most connected - your core abstractions)
1. `Table` - 257 edges
2. `Settings` - 249 edges
3. `ArtifactScope` - 181 edges
4. `DependencyPolicyError` - 167 edges
5. `FileChange` - 165 edges
6. `CodeChangeAttempt` - 152 edges
7. `CodeChangeSteps` - 149 edges
8. `make_rig()` - 142 edges
9. `Job` - 131 edges
10. `ArtifactKind` - 128 edges

## Surprising Connections (you probably didn't know these)
- `Decision` --references--> `CodingAgent`  [INFERRED]
  docs/decisions/ADR-012-llm-usage-and-cost-ledger.md → src/ai_code_change_agent/agents/coding/agent.py
- `Browser tools in the agent (S2138 slice 3, security close-out)` --references--> `browser_open()`  [INFERRED]
  docs/SECURITY.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `Optional: investigate a website the issue names` --references--> `browser_login()`  [INFERRED]
  docs/PROJECT-FLOW.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `20. Combined Python + browser boundary review (policy changes)` --references--> `browser_login()`  [INFERRED]
  docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `8. Security architecture` --references--> `search_docs()`  [INFERRED]
  docs/architecture/HLD.md → src/ai_code_change_agent/agents/coding/tools.py

## Import Cycles
- None detected.

## Communities (381 total, 76 thin omitted)

### Community 0 - "typing"
Cohesion: 0.02
Nodes (61): 7.4.4 Jira wording, document_hashes(), _as_list(), _requirements(), find_secrets(), SecretFinding, build_pull_request(), _option_labels() (+53 more)

### Community 1 - "validation/test_runner.py"
Cohesion: 0.02
Nodes (105): 7.4.5 Platform test result capture, storable_text(), current_claim(), CommandBlockedError, ApprovedCommand, CommandStatus, ResultCapture, is_test_harness_control() (+97 more)

### Community 2 - "orchestration/intake.py"
Cohesion: 0.02
Nodes (84): 3.3 Intake job (`code_change.intake`), 3.4 Repository resolution (live, PAT-authorised; no model), 3. Jira intake, Decision, resolve_declared(), RepositoryAccess, ResolutionRetryableError, named_reference() (+76 more)

### Community 3 - "CodeChangeAttempt"
Cohesion: 0.03
Nodes (47): 6.2 Steps (`orchestration/steps.py`), 7.5 Dependency provisioning and egress proxy, MultiRepoBrief, load_verified(), sha256_hex(), store_model(), DeliveryManifest, ArtifactIntegrityError (+39 more)

### Community 4 - "DockerWorkspaceRuntime"
Cohesion: 0.03
Nodes (53): Future worker deployment (proposed, not implemented), WorkspaceRuntimeError, ChangeLimits, CleanupResult, CommandResult, WorkspaceHandle, WorkspaceSpec, BaselineSource (+45 more)

### Community 5 - "CheckStatus"
Cohesion: 0.03
Nodes (95): 7.4.2 Outcomes and aggregation, 7.4.3 Repair eligibility and routing, 7.4.7 Tests are opt-in, Decision, validation_detail(), TaskOptions, _check_detail(), _options_line() (+87 more)

### Community 6 - "test_run_issue.py"
Cohesion: 0.03
Nodes (97): attachment_preview(), check_environment(), docker_ready(), draft_pr_lines(), final_lines(), gh_check(), issue_status(), main() (+89 more)

### Community 7 - "ListBaseline"
Cohesion: 0.03
Nodes (86): 7.8 Execution adapters, WorkspaceStatus, ContainerLimits, sandbox_run_argv(), SandboxLimits, SandboxManager, test_a_bundled_plugin_runs_async_tests_in_validation_and_the_sandbox(), baseline() (+78 more)

### Community 8 - "DependencyPolicyError"
Cohesion: 0.03
Nodes (78): canonical_json(), DirEntry, setup_cfg_declares_dependencies(), _agreeing(), _apply_constraints(), CategorizedDependencies, _check_lock_source(), _dir_entry() (+70 more)

### Community 9 - "test_multirepo.py"
Cohesion: 0.05
Nodes (101): 11.5 Multi-repository parent and child, ChildStatus, ContractDoc, ParentStatus, ReportState, CommentResult, declare(), artifact_service() (+93 more)

### Community 10 - "test_workspace_limits.py"
Cohesion: 0.03
Nodes (60): WorkspaceDiskSpaceLowError, WorkspaceFileCountError, WorkspaceLimitError, _run_capped(), evaluate(), _in_monitor_thread(), body(), settle() (+52 more)

### Community 11 - "CodeChangeService"
Cohesion: 0.04
Nodes (45): ChangeUnitOfWork, CodeChangeService, retry_concurrent(), wrapper(), retry_delay(), RetryingService, actor_allowed(), _approval_payload() (+37 more)

### Community 12 - "delivered"
Cohesion: 0.04
Nodes (91): FakeComments, FakePullRequests, RecordingReporter, Ctx, delivered(), paused_at_final(), test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused() (+83 more)

### Community 13 - "agent.py"
Cohesion: 0.03
Nodes (54): _part_size(), request_bytes(), task_message(), count_tokens(), media_block(), summarization_token_counter(), document_name(), jpeg() (+46 more)

### Community 14 - "test_coding_agent.py"
Cohesion: 0.05
Nodes (60): Revision slots (2026-12-08), Review revisions (ADR-022), AgentRunError, CodingAgent, _single_agent_profile(), AgentPhase, CodingAgentConfig, BrowserPort (+52 more)

### Community 15 - "FileChange"
Cohesion: 0.06
Nodes (80): Platform test result capture (ADR-024), ChangeOp, FileChange, Decision, _module_path(), touches_test_config(), _docker(), docker_ready() (+72 more)

### Community 16 - "dynamodb/__init__.py"
Cohesion: 0.04
Nodes (36): Clock, SystemClock, decode_enum(), decode_int(), decode_json(), decode_timestamp(), encode_epoch_seconds(), encode_json() (+28 more)

### Community 17 - "deploy_webhook_lambda_floci.py"
Cohesion: 0.04
Nodes (60): post(), _code(), delete(), deploy(), DeployError, Deployment, _ensure_api(), _ensure_function() (+52 more)

### Community 18 - "test_agent_tools.py"
Cohesion: 0.05
Nodes (77): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+69 more)

### Community 19 - "Coordinator"
Cohesion: 0.04
Nodes (19): 5.6 Job kinds, 8.3 Outbox evaluated, 8.4 Duplicate safety, 8.5 Dead jobs: every DEAD path runs the job kind's hook, 8.6 Jira reports (durable reporting), 8. Job model: DynamoDB state, SQS delivery, transactional outbox, _blocked_report(), ChildContext (+11 more)

### Community 20 - "revision.py"
Cohesion: 0.05
Nodes (19): 6.2.1 Review revision job (`code_change.revise`, ADR-022), JiraComment, CommentReader, PullRequestReader, RevisionConflictError, RevisionStore, can_transition(), newest_delivered() (+11 more)

### Community 21 - "MemoryChanges"
Cohesion: 0.06
Nodes (56): 6.1 LangGraph workflow graph, JobFailedError, IntakeHandler, CheckpointExpiredError, MemoryChanges, live_resolver(), RepositoryJira, FakeMappings (+48 more)

### Community 22 - "httpx"
Cohesion: 0.05
Nodes (61): classify(), GitHubRateLimitedError, http_date_epoch(), _int_header(), RateLimit, requests_left(), retry_after_seconds(), pat_auth() (+53 more)

### Community 23 - "Job"
Cohesion: 0.05
Nodes (54): Job, BeatScriptQueue, _dead(), job(), MemoryQueue, _ok(), _retry(), _RetryAfter (+46 more)

### Community 24 - "test_job_queue_dynamo.py"
Cohesion: 0.05
Nodes (54): JobStatus, resources(), pytest_collection_modifyitems(), _count(), handler(), _items(), worker_settings(), item() (+46 more)

### Community 25 - "test_proxy.py"
Cohesion: 0.05
Nodes (51): BrowserProxy, host_name_addresses(), HostAddresses, HostLookupError, fake_dns(), fetch(), get(), make_proxy() (+43 more)

### Community 26 - "test_lambda_handler.py"
Cohesion: 0.08
Nodes (70): reset(), test_a_signed_webhook_is_one_dynamodb_transaction(), http_api_event(), post(), body_bytes(), headers(), payload(), InMemoryWebhookRepository (+62 more)

### Community 27 - "DynamoUnitOfWork"
Cohesion: 0.04
Nodes (24): 4.1 Tables, 4.2 Index usage, 4.4 Conditional writes, `row_version` and transactions, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, resolve_failure() (+16 more)

### Community 28 - "DependencyRequest"
Cohesion: 0.05
Nodes (18): DependencyBundle, DependencyPreparer, LockedPackage, inventory_summary(), PythonDependencyToolchain, DependencyToolchain, safe_policy_detail(), DependencyRequest (+10 more)

### Community 29 - "json"
Cohesion: 0.04
Nodes (48): approval_delete_statements(), delete_item_permitted(), _delete_bucket(), _delete_queues(), _delete_tables(), _describe(), _queue_attributes(), _run() (+40 more)

### Community 30 - "test_session.py"
Cohesion: 0.06
Nodes (64): words(), BrowserSessionError, test_a_network_listing_failure_fails_the_session_closed(), test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash(), test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy(), test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails(), test_session_ids_are_96_bits_and_tmpfs_is_nodev(), test_the_session_passes_only_this_jobs_targets_to_the_proxy_container() (+56 more)

### Community 31 - "ValidationReport"
Cohesion: 0.06
Nodes (60): redact_text(), RepairEvidence, error_head(), _failed_commands(), failing_tests(), failure_fingerprint(), is_actionable(), _names() (+52 more)

### Community 32 - "make_rig"
Cohesion: 0.06
Nodes (58): FakeReporter, make_rig(), _container(), durable(), FakePreparer, jira_reports(), kinds(), _patch_baseline_files() (+50 more)

### Community 33 - "DestinationPolicy"
Cohesion: 0.05
Nodes (51): 13. Official documentation checked (and what it changed), canonical_host(), DestinationPolicy, _embedded_ipv4(), endpoint_denials(), is_private(), parse_ip(), parse_legacy_ipv4() (+43 more)

### Community 34 - "test_execution_adapters.py"
Cohesion: 0.05
Nodes (45): CommandSpec, Indexing, Limits, RepositoryProfile, _Strict, builtin_profile(), builtin_profile_document(), standard_profile() (+37 more)

### Community 35 - "worker_app"
Cohesion: 0.04
Nodes (42): 15. Known code findings, 2.2 Worker (`worker_app`, `composition.py:517-664`), 8.2 Flows, AWS services (DynamoDB, SQS, S3), credentials_are_dummy(), open_change_service(), UsageTracker, ProfileReader (+34 more)

### Community 36 - "GitHubTokenAuth"
Cohesion: 0.04
Nodes (25): ProviderRepositoryState, RepositoryAccessError, _NoToken, valid_default_branch(), GitHubTokenAuth, GitHubRequestBudgetError, job_grants(), response_message() (+17 more)

### Community 37 - "Table"
Cohesion: 0.06
Nodes (64): 5.1 Unit of work, ChangeConflictError, ConcurrentModificationError, _attempt_refused(), failure(), Table, attempt_at_plan_approval(), calls() (+56 more)

### Community 38 - "BaselineError"
Cohesion: 0.06
Nodes (28): BaselineReaders, ProviderRepository, RepositoryBaselineReader, VerifiedBaseline, BaselineError, BaselineFile, TargetBaselineProvider, VerifiedBaselineSource (+20 more)

### Community 39 - "workspaces/errors.py"
Cohesion: 0.04
Nodes (48): 7.1 Image, 7.2 Agent sandbox (one per phase), 7.3 Workspace baseline (no git clone), 7.4.1 Pytest plugins, 7.4.6 Source coverage, 7.4 Validation, 7.6 Cleanup, 7.7 Workspace limits, meta.json and the reaper (+40 more)

### Community 40 - "publish_rig"
Cohesion: 0.07
Nodes (65): DeliveryTarget, Fault, publish_rig(), name(), settings(), someone_elses_branch(), test_a_bad_format_stops_the_start_with_the_reason(), test_a_branch_taken_between_the_read_and_the_create_is_left_alone() (+57 more)

### Community 41 - "test_dependency_preparer.py"
Cohesion: 0.07
Nodes (56): PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), value_after(), FakeDocker (+48 more)

### Community 42 - "ArtifactKind"
Cohesion: 0.06
Nodes (57): ArtifactKind, _check_pixel_stream(), _check_png(), _chunk_length_ok(), EvidenceStoreError, _one_line(), safe_page_url(), safe_title() (+49 more)

### Community 43 - "test_login_adapter.py"
Cohesion: 0.07
Nodes (66): BrowserEvidenceContext, BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession, new_scope(), opened() (+58 more)

### Community 44 - "composition.py"
Cohesion: 0.04
Nodes (41): 7.8.1 Sandbox acceptance and execution image identity, Decision, main(), JobLeaseReader, _browser_image(), browser_in_use(), _browser_manifest(), build_baseline_provider() (+33 more)

### Community 45 - "inventory.py"
Cohesion: 0.06
Nodes (24): compact_inventory(), ExcludedPath, _Facts, failed_inventory(), InventoryNotice, InventoryReader, _join(), load_ini() (+16 more)

### Community 46 - "ReferenceRefusedError"
Cohesion: 0.05
Nodes (39): ReferenceDocument, ReferenceRefusedError, address_is_public(), HttpReferenceFetcher, _resolve(), _Text, fetcher(), html_to_text() (+31 more)

### Community 47 - "receive.py"
Cohesion: 0.06
Nodes (44): 3.1 Webhook verification (Lambda), adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor, CommentEvent, _CommentEvent (+36 more)

### Community 48 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (52): _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options(), Profile (+44 more)

### Community 49 - "test_browser_e2e_local.py"
Cohesion: 0.08
Nodes (48): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), _requirements(), rig_with(), run_agent() (+40 more)

### Community 50 - "publisher.py"
Cohesion: 0.08
Nodes (25): 8. GitHub integration, DeliveryError, WorkflowError, DeliveryReceipt, DeliveryRequest, DeliveryStep, PullRequestState, blob_sha() (+17 more)

### Community 51 - "run_launcher"
Cohesion: 0.08
Nodes (59): LauncherRun, run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away(), test_a_test_error_is_recorded_as_error() (+51 more)

### Community 52 - "test_workspace_reaper.py"
Cohesion: 0.06
Nodes (40): JobLease, AttemptGetter, AttemptStatusReader, decide(), Evidence, LeaseState, OwnerState, ReapDecision (+32 more)

### Community 53 - "PlaywrightDriver"
Cohesion: 0.05
Nodes (11): _changes_state(), _host_of(), log(), _origin_of(), _origin_path(), PlaywrightDriver, _port_of(), _request_target() (+3 more)

### Community 54 - "test_dependency_inventory.py"
Cohesion: 0.07
Nodes (63): LockfileRecord, ManifestRecord, inventory_repository_tree(), _bytes(), _codes(), _config(), _dump(), _excluded() (+55 more)

### Community 55 - "S3ArtifactStore"
Cohesion: 0.06
Nodes (28): ArtifactIntegrityError, S3ArtifactStore, S3StorageError, aws(), backdoor(), bucket(), _keys(), store() (+20 more)

### Community 56 - "DynamoMultiRepoStore"
Cohesion: 0.08
Nodes (34): ReportClaim, parent(), _child(), _child_values(), DynamoMultiRepoStore, _in(), _opt_str(), _Refused (+26 more)

### Community 57 - "test_outcome_classification.py"
Cohesion: 0.08
Nodes (64): _artifacts(), classify_captured(), classify_run(), _input(), _pytest_result(), rec(), _records(), _result() (+56 more)

### Community 58 - "metadata_verifier.py"
Cohesion: 0.05
Nodes (34): attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier, published_hashes(), trust_context(), WheelVerification, fetcher() (+26 more)

### Community 59 - "test_credentials.py"
Cohesion: 0.10
Nodes (59): load_credentials(), code_of(), doc(), entry(), load_doc(), test_a_directory_instead_of_a_file_is_refused(), test_a_duplicate_host_inside_one_entry_is_refused(), test_a_fifo_is_not_a_regular_file() (+51 more)

### Community 60 - "ArtifactScope"
Cohesion: 0.06
Nodes (21): ArtifactMeta, ArtifactScope, ScopedArtifacts, AttachmentCollector, AttachmentInput, _list(), _records(), JiraAttachmentReader (+13 more)

### Community 61 - "targets.py"
Cohesion: 0.07
Nodes (54): StoryBrowserTarget, acceptance_criteria(), story_of(), BrowserTarget, extract_targets(), _label_before(), Outcome, _rank() (+46 more)

### Community 62 - "test_baseline_reader.py"
Cohesion: 0.09
Nodes (56): blob_bytes(), git(), reader_rig(), ReaderRig, add_member(), run(), copy_all(), run() (+48 more)

### Community 63 - "os"
Cohesion: 0.07
Nodes (25): ArtifactStorageError, StoredArtifact, _is_regular_file(), encode_meta(), ensure_private_root(), _refuse(), storage_root_diagnostic(), LocalFilesystemArtifactStore (+17 more)

### Community 64 - "keys.py"
Cohesion: 0.09
Nodes (49): 4.3 Entities and key patterns, encode_uuid(), active_attempt_guard(), agent_thread(), approval(), approval_prefix(), approval_revocation(), approval_revocation_pk() (+41 more)

### Community 65 - "BrowserSession"
Cohesion: 0.10
Nodes (45): BrowserCommandError, BrowserSession, _finish(), connect_via_proxy(), exec_in(), _hits(), _login(), proxy_log() (+37 more)

### Community 66 - "Outcome"
Cohesion: 0.09
Nodes (35): 3.2 Dedupe and enqueue (one transaction), DeliveryIdReused, Outcome, ProcessingStatus, ReceivedDelivery, _comment_taken(), _CommentTaken, _delivery_exists() (+27 more)

### Community 67 - "usage_store.py"
Cohesion: 0.07
Nodes (34): LlmCallRecord, AttemptPointers, decode_decimal(), decode_uuid(), encode_decimal(), _AlreadyRecorded, _AttemptInfo, _bool() (+26 more)

### Community 68 - "DynamoSqsJobQueue"
Cohesion: 0.08
Nodes (16): encode_timestamp(), _code(), _Duplicate, DynamoSqsJobQueue, _ids(), _job_id(), _owned_by(), _seconds_until() (+8 more)

### Community 69 - "asyncio"
Cohesion: 0.04
Nodes (16): _docker(), Duplex, _labels(), _ProcessDuplex, reap_orphans(), _remove(), _ro_mount(), Spawner (+8 more)

### Community 70 - "test_slice5_security_fixes.py"
Cohesion: 0.06
Nodes (45): 14. Slice 2: the browser runtime (implemented and verified on real Docker), driver(), code_of(), decide(), driver_with_context(), entry(), FakeGuard, hop() (+37 more)

### Community 71 - "change_store.py"
Cohesion: 0.07
Nodes (24): _approval(), _attempt(), DynamoChangeStore, _encode_target(), _listing(), _opt_int(), _opt_str(), _opt_uuid() (+16 more)

### Community 72 - "Settings"
Cohesion: 0.05
Nodes (20): Branch names, Configuration (environment contract), Local only: not settings, Repository mapping and the GitHub token, Settings you set, _configured(), _settings_for_run(), build_jira_reporter() (+12 more)

### Community 73 - "Worker"
Cohesion: 0.06
Nodes (9): 8.1 State machine, JobQueue, _cancelled_by(), _code(), _lost(), Worker, test_the_dispatcher_relays_on_its_interval_and_sweeps_on_its_own(), test_the_relay_keeps_dispatching_while_jira_reporting_hangs() (+1 more)

### Community 74 - "cli.py"
Cohesion: 0.07
Nodes (36): build_event(), check_repositories(), check_story(), describe_response(), fetch_issue(), main(), printable(), RefusedError (+28 more)

### Community 75 - "test_llm_provider.py"
Cohesion: 0.07
Nodes (34): require_worker_environment(), local_session(), _build(), build_chat_model(), _floci_bedrock(), bedrock(), floci_bedrock(), s() (+26 more)

### Community 76 - "test_dead_jobs.py"
Cohesion: 0.08
Nodes (31): AttemptRecovery, _uuid(), intake_report_id(), attempt_in(), dead(), durable_intake(), FakeChild, FakeCoordinator (+23 more)

### Community 77 - "test_pipeline_floci.py"
Cohesion: 0.07
Nodes (32): docker(), Resources, all_s3_objects(), assert_token_never_stored(), change_items(), child_implementation_script(), deliver_twice(), depth() (+24 more)

### Community 78 - "operations.py"
Cohesion: 0.06
Nodes (25): 2.3 Configuration loading, 2. Composition, 6.3 Approvals, _actor(), add_parsers(), _approver(), ApproverIdentityError, _changes() (+17 more)

### Community 79 - "jira/errors.py"
Cohesion: 0.07
Nodes (19): run(), JiraAuthenticationError, JiraIntegrationError, JiraInvalidIssueReferenceError, JiraIssueNotFoundError, JiraPermissionError, JiraRateLimitError, JiraResponseError (+11 more)

### Community 80 - "attachments.py"
Cohesion: 0.07
Nodes (32): media_tokens(), AttachmentBundle, _note(), Budget, Candidate, check_content(), check_metadata(), context_budget_reason() (+24 more)

### Community 81 - "test_pytest_env.py"
Cohesion: 0.08
Nodes (37): _bundled_plugins(), _pytest11(), pytest_env(), _repository_mentions(), container_env(), launcher_argv(), PythonContainerToolchain, runs_pytest() (+29 more)

### Community 82 - "ProcessResult"
Cohesion: 0.09
Nodes (37): ProcessResult, captured(), answer(), honest_response(), _launcher(), launcher_module(), payload(), FakeRunner (+29 more)

### Community 83 - "test_source_coverage.py"
Cohesion: 0.12
Nodes (42): coverage(), delete(), mod(), new(), passing(), run(), plan(), test_a_changed_module_imported_by_a_passing_test_passes() (+34 more)

### Community 84 - "lambda_handler.py"
Cohesion: 0.06
Nodes (38): 10. Artifact storage, 11.1 Request lifecycle, 11.2 Job lifecycle (`JobStatus`), 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11. State machines, 12.1 Fields, 12.2 Cross-field rules (`core/config.py:343-453`) (+30 more)

### Community 85 - "test_token.py"
Cohesion: 0.07
Nodes (24): _document(), _load_settings(), run_github(), _text(), _verify(), GitHubAuthError, rate_limited(), GitHubAccessVerifier (+16 more)

### Community 86 - "._run"
Cohesion: 0.05
Nodes (24): 6.5 Model providers, 6.7 Tracing, 6. Agent orchestration, Failure policy, Flow, Known live-provider limits (not verified live), Multimodal Jira attachments (design), Not in scope (+16 more)

### Community 87 - "pytest"
Cohesion: 0.09
Nodes (44): discover_repository_dependencies(), discover_dependencies_from_files(), Colour, test_decimals_are_plain_strings(), test_json_documents_over_300_kb_are_refused_with_a_domain_error(), test_json_is_compact_and_keeps_key_order_and_unicode(), test_malformed_timestamps_are_corrupt(), test_naive_timestamps_are_refused() (+36 more)

### Community 88 - "test_lambda_package.py"
Cohesion: 0.08
Nodes (36): application_files(), archive_contents(), build_package(), check_no_secret_names(), collect_site_files(), _install_dependencies(), main(), module_closure() (+28 more)

### Community 89 - "test_revision_dynamo.py"
Cohesion: 0.08
Nodes (32): revision_id_for(), DynamoChangeUnitOfWork, DynamoRevisionStore, _SlotRefused, by_entity(), delivered_attempt(), items(), record() (+24 more)

### Community 90 - "browser_tools.py"
Cohesion: 0.08
Nodes (39): 15. Slice 3: agent tools, Story targets and worker wiring (implemented), 7. Agent tools (smallest surface), allowed_origins(), build_browser_tools(), browser_click(), browser_console(), render(), lines() (+31 more)

### Community 91 - "StoryContext"
Cohesion: 0.08
Nodes (35): _without(), StoryAttachmentNote, StoryContext, _attachments_text(), _browser_block(), implementation_system(), implementation_task(), _multi_repo_block() (+27 more)

### Community 92 - "tools.py"
Cohesion: 0.08
Nodes (29): build_reference_tool(), build_search_tool(), ReferenceFetcher, ReferenceSearcher, SearchHit, SearchResult, AnthropicDocumentSearch, test_the_agent_and_its_tools_cannot_name_a_repository() (+21 more)

### Community 93 - "release_manifest.py"
Cohesion: 0.08
Nodes (30): image_label(), _ImageManifest, _load(), load_browser_release_manifest(), load_release_manifest(), ManifestError, _no_duplicates(), release_image_state() (+22 more)

### Community 94 - "subprocess"
Cohesion: 0.06
Nodes (31): default_run(), worker_running(), check_image_present(), _docker(), docker_ready(), runtime_image(), _requirements(), _docker() (+23 more)

### Community 95 - "test_receive_webhook.py"
Cohesion: 0.09
Nodes (36): RejectionCode, VerificationResult, JiraCloudSignatureVerifier, sign(), make(), reject_code(), test_content_type_must_be_json(), test_delivery_id_missing_or_malformed_rejected() (+28 more)

### Community 96 - "test_operations.py"
Cohesion: 0.10
Nodes (26): FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue(), test_a_reason_that_is_empty_multi_line_or_too_long_is_refused() (+18 more)

### Community 97 - "JiraIssue"
Cohesion: 0.08
Nodes (19): JiraAttachment, JiraCommentList, JiraCustomField, JiraIssue, JiraProject, JiraRichText, JiraUser, _Model (+11 more)

### Community 98 - "test_transient_step_errors.py"
Cohesion: 0.09
Nodes (32): worker_for(), Rig, agent_error(), anthropic_status(), at_implement_model(), at_implement_store(), at_plan_jira(), at_plan_model() (+24 more)

### Community 99 - "ImplementationPlan"
Cohesion: 0.07
Nodes (24): 4.7 Checkpoints and S3 offload, 6.4 The Deep Agent, 9.4 Configuration (approved), Compatibility test, AgentRunUsage, ImplementationPlan, ImplementationReport, PlannedChange (+16 more)

### Community 100 - "make_client"
Cohesion: 0.09
Nodes (30): make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected(), test_non_object_json_rejected() (+22 more)

### Community 101 - "argparse"
Cohesion: 0.09
Nodes (21): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+13 more)

### Community 102 - "test_attachment_requests.py"
Cohesion: 0.08
Nodes (23): StoryAttachment, _transient(), transient_cause(), is_transient_model_error(), png(), _att(), _bedrock_error(), _Failing (+15 more)

### Community 103 - "ArtifactService"
Cohesion: 0.15
Nodes (33): ArtifactService, artifacts(), att(), collector(), issue(), limits(), manifest(), Reader (+25 more)

### Community 104 - "costs/report.py"
Cohesion: 0.08
Nodes (22): CostQuery, CostRow, _line(), session_summary(), task_report(), Totals, totals(), CostReporter (+14 more)

### Community 105 - "test_slice4_config.py"
Cohesion: 0.09
Nodes (30): _browser_policy(), build_browser_provider(), settings(), test_a_deployment_that_configured_no_browser_image_starts_without_a_browser(), test_an_issue_without_a_website_never_needs_the_browser_image(), test_the_browser_is_on_by_default(), clean_environment(), settings() (+22 more)

### Community 106 - "Rejection"
Cohesion: 0.10
Nodes (39): Rejection, gif(), _cand(), _cand(), _check(), _limits(), test_8000_pixels_per_side_is_the_inclusive_limit(), test_a_truncated_or_pointerless_pdf_is_corrupt() (+31 more)

### Community 107 - "test_result_capture.py"
Cohesion: 0.10
Nodes (41): extract_frame(), output(), _remove_frames(), _strip_partial_header(), node_hash(), _base(), _focus(), _node() (+33 more)

### Community 108 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (42): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+34 more)

### Community 109 - "test_architecture.py"
Cohesion: 0.07
Nodes (30): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_the_reporter_only_adds_a_comment(), files() (+22 more)

### Community 110 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 111 - "test_intake_resolution.py"
Cohesion: 0.10
Nodes (26): repo_state(), ScriptedAccess, mapping_item(), live_coordinator(), test_children_follow_dependencies_then_the_declared_order(), test_every_child_carries_the_target_the_live_check_authorised(), test_more_repositories_than_the_limit_are_refused_without_extra_requests(), test_one_bad_reference_fails_the_whole_story_before_any_child() (+18 more)

### Community 112 - "test_browser_e2e_offline.py"
Cohesion: 0.10
Nodes (26): credentials_file(), anthropic_over_fake_http(), image_sha(), passwords(), scope_of(), status(), store(), test_a_cancellation_mid_phase_closes_the_session() (+18 more)

### Community 113 - "test_reference_hosts.py"
Cohesion: 0.08
Nodes (32): host_allowed(), normalize_host(), url_refusal(), _secondary(), hop(), _public(), site(), handler() (+24 more)

### Community 114 - "test_result_capture_fix_wave2.py"
Cohesion: 0.12
Nodes (36): id_hashes(), _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check() (+28 more)

### Community 115 - "test_login_runner.py"
Cohesion: 0.06
Nodes (24): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), test_get_and_head_still_work_while_a_grant_is_open(), test_login_arguments_are_validated_and_errors_never_echo_values() (+16 more)

### Community 116 - "aws_lambda_function.webhook"
Cohesion: 0.09
Nodes (43): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role_policy.webhook_secret, aws_iam_role.webhook (+35 more)

### Community 117 - "test_linux_sandbox_acceptance.py"
Cohesion: 0.13
Nodes (32): SubprocessRunner, inspect(), mounts(), networks(), test_a_browser_failure_leaves_nothing_of_either_runtime_behind(), test_a_python_failure_leaves_no_browser_resources_behind(), test_concurrent_browser_sessions_share_nothing_and_repeats_do_not_accumulate(), test_the_python_and_browser_runtimes_share_nothing() (+24 more)

### Community 118 - "source_coverage.py"
Cohesion: 0.08
Nodes (22): _ancestors(), _beside(), classify(), _computed_import(), evaluate(), Evidence, import_targets(), _imports() (+14 more)

### Community 119 - "BudgetGuard"
Cohesion: 0.08
Nodes (18): 6.6 Cost ledger and budget, Capture, Persistence and idempotency, Runaway-cost guards (any model), BudgetExceededError, BudgetGuard, extract_usage(), _int() (+10 more)

### Community 120 - "mapper.py"
Cohesion: 0.10
Nodes (34): _full_jitter(), _custom_field(), _internal_note(), _is_option(), map_attachments(), map_comment(), map_issue(), map_project() (+26 more)

### Community 121 - "DurableJiraReporter"
Cohesion: 0.07
Nodes (5): 9. Durable Jira reporting, DurableJiraReporter, JiraReportStore, _Missing, ReportClaim

### Community 122 - "cli/mappings.py"
Cohesion: 0.12
Nodes (21): _run(), run_mappings(), RepositoryMapping, DynamoRepositoryMappingStore, MappingExistsError, _MappingKey, MappingNotFoundError, _now() (+13 more)

### Community 123 - "FakeGitHub"
Cohesion: 0.12
Nodes (3): Request, MultiHub, FakeGitHub

### Community 124 - "test_delivery_evidence.py"
Cohesion: 0.10
Nodes (33): honest(), runs_tests(), answer(), on_run(), run(), automatic(), awaiting_final(), kinds() (+25 more)

### Community 125 - "FakeDriver"
Cohesion: 0.14
Nodes (26): FakeDriver, one(), req(), run(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered(), test_driver_errors_keep_their_code() (+18 more)

### Community 126 - "browser/adapter.py"
Cohesion: 0.08
Nodes (13): 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), BrowserEvidenceSink, DockerBrowserProvider, LoginAttempts, _origin(), SessionPort, secret_variants(), BrowserLimits (+5 more)

### Community 127 - "test_review_fixes.py"
Cohesion: 0.10
Nodes (28): _body_length(), parse_request(), artifacts(), chunk(), crafted_png(), png_code(), post(), start_upstream() (+20 more)

### Community 128 - "test_collector.py"
Cohesion: 0.12
Nodes (25): model_supports_attachments(), artifacts(), _att(), _Broken, _collector(), _issue(), _Reader, scope() (+17 more)

### Community 129 - "AttemptStatus"
Cohesion: 0.15
Nodes (29): AttemptStatus, assert_reported_untested(), latest_report(), OptionsJira, ran_tests(), RefusingPreparer, rig_with(), run() (+21 more)

### Community 131 - "config.py"
Cohesion: 0.07
Nodes (16): build_attachment_collector(), _local_endpoint(), _split_set(), valid_github_token(), _hosts(), load_reference_sources(), ReferenceSources, valid_token() (+8 more)

### Community 132 - "resolver_network.py"
Cohesion: 0.09
Nodes (20): dead(), egress_hosts(), pid_alive(), ResolverEgress, _index_reachable(), _ok(), _requirements(), test_a_proxy_left_by_a_sigkilled_worker_is_removed_by_the_next_route() (+12 more)

### Community 133 - "test_workflow_browser.py"
Cohesion: 0.12
Nodes (25): FakeProvider, _Port, rig_for(), status(), test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result(), test_a_labelled_target_gets_one_fresh_session_per_phase_run() (+17 more)

### Community 134 - "PriceTable"
Cohesion: 0.09
Nodes (15): bedrock_base_model(), CallCost, _from_doc(), ModelPricing, PriceTable, Rates, _rates(), TokenUsage (+7 more)

### Community 135 - "test_makefile.py"
Cohesion: 0.13
Nodes (30): _cli(), _parsed(), _phony(), _recipe(), _repo_make(), _targets(), test_acceptance_cleans_up_on_any_exit(), test_approval_key_prints_a_new_key_and_writes_nothing() (+22 more)

### Community 136 - "score.py"
Cohesion: 0.13
Nodes (28): _junit(), _terraform(), GateResult, GateSpec, _block(), blocked(), Case, _file_of() (+20 more)

### Community 137 - "unit/test_composition.py"
Cohesion: 0.10
Nodes (19): describe(), floci_settings(), stub_tables(), test_a_failing_workspace_reaper_does_not_abort_worker_startup(), test_intake_builds_the_dynamodb_webhook_repository_and_no_sqs_or_s3_client(), test_startup_warns_when_automatic_mode_cannot_approve_final(), test_the_jira_reader_fetches_the_task_options_field_when_configured(), test_the_resume_handler_reports_through_the_cleanup_step_and_knows_the_coordinator() (+11 more)

### Community 138 - "aws_local_test.py"
Cohesion: 0.11
Nodes (16): check(), check_instance(), check_resources(), check_sandbox(), check_webhook_to_worker(), check_worker(), Instance, instance_volumes() (+8 more)

### Community 139 - "browser_proxy.py"
Cohesion: 0.09
Nodes (15): _close(), close_response_head(), default_gateways(), _Flow, forward_head(), is_upgrade(), log(), main() (+7 more)

### Community 140 - "json_response"
Cohesion: 0.15
Nodes (30): comment_payload(), comments_page(), json_response(), user(), _reader(), test_bad_comment_page_shape(), test_comment_total_cap_marks_truncation(), handler() (+22 more)

### Community 141 - "test_portable_paths.py"
Cohesion: 0.13
Nodes (28): find_repository_root(), checkout(), make_checkout(), notes(), settings(), test_a_dangling_var_symlink_is_not_replaced(), test_a_fresh_clone_gets_a_private_var_and_a_usable_workspace_root(), test_a_relative_root_reaching_the_check_is_still_refused() (+20 more)

### Community 142 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (26): classify_resolver_failure(), corporate_ca_certificates(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer() (+18 more)

### Community 143 - "test_engine_fix_wave.py"
Cohesion: 0.15
Nodes (27): _hiding(), test_a_change_that_repairs_a_baseline_collection_error_passes(), answer(), test_a_hook_added_to_a_helper_module_is_compared_with_the_baseline(), test_a_module_named_in_pytest_plugins_is_compared_with_the_baseline(), test_a_plain_source_change_still_needs_no_baseline(), _cmd(), collect() (+19 more)

### Community 144 - "pipeline.py"
Cohesion: 0.14
Nodes (20): AcceptanceCommandError, AcceptanceError, CommandResult, GitInfo, _cases(), CommandRunner, _commands(), _ensure_work() (+12 more)

### Community 145 - "time"
Cohesion: 0.07
Nodes (9): docker(), main(), Handler, _redirect(), Handler, _dynamo(), main(), test_manifest_hashes_files_and_fails_closed_on_special_entries() (+1 more)

### Community 146 - "artifacts/service.py"
Cohesion: 0.09
Nodes (17): ArtifactError, ArtifactNotFoundError, ArtifactRedactionError, ArtifactSecretError, ArtifactTooLargeError, prepare_for_storage(), decode_meta(), service() (+9 more)

### Community 147 - "ArtifactStore"
Cohesion: 0.14
Nodes (5): ArtifactStore, TestS3StoreContract, ArtifactBackdoor, ArtifactStoreContract, TestFilesystemStoreContract

### Community 148 - "test_image_identity.py"
Cohesion: 0.09
Nodes (21): _has_digest(), image_identity_state(), _parse(), Docker, _settings(), test_a_different_image_id_is_a_mismatch(), test_a_digest_reference_must_be_among_the_local_image_repo_digests(), test_a_matching_image_id_is_verified_by_inspecting_the_id_itself() (+13 more)

### Community 149 - "JobRetryableError"
Cohesion: 0.07
Nodes (25): 6.2 Refusal, retry and failure paths, 5.1 Queue and message format, 5.2 Relay, 5.3 Claim, lease and heartbeat, 5.4 Retries and failure, 5.5 DLQ, 5.7 Dead hooks and maintenance, 5.8 Graceful shutdown (+17 more)

### Community 150 - "ReportState"
Cohesion: 0.12
Nodes (24): marker(), report_text(), ReportState, Rig, test_a_200_posts_once_with_the_marker_and_settles_posted(), test_a_429_waits_retry_after_then_posts_after_checking_for_the_marker(), test_a_comment_by_someone_else_carrying_the_marker_does_not_suppress_the_report(), test_a_failed_lookup_never_posts_blindly() (+16 more)

### Community 151 - "test_costs.py"
Cohesion: 0.13
Nodes (20): AcceptingStore, anthropic_message(), _error_response(), handler(), MemoryQuery, MemoryStore, result(), _scenario() (+12 more)

### Community 152 - "test_settings.py"
Cohesion: 0.13
Nodes (28): s(), test_a_deployed_worker_or_cli_loads_without_the_webhook_keys(), test_a_shells_aws_variables_never_configure_the_application(), test_aws_defaults_name_the_local_resources(), test_aws_resource_names_are_validated(), test_configured_github_outside_development_and_test_requires_a_manual_final_gate(), test_cost_settings_are_read_from_the_environment(), test_cost_settings_default_to_the_documented_values() (+20 more)

### Community 153 - "browser/runner.py"
Cohesion: 0.09
Nodes (19): ErrorCode, redact(), _cookie_domain_matches(), _error(), _fixed_point(), _handle(), _key_names(), _line() (+11 more)

### Community 154 - "test_execution_release_candidate.py"
Cohesion: 0.13
Nodes (21): _browser_runtime(), build_candidate(), CandidateError, _inspect(), main(), _run_chrome(), browser_docker(), docker() (+13 more)

### Community 155 - "test_release_enforcement.py"
Cohesion: 0.17
Nodes (21): execution_adapters(), ReleaseManifest, test_the_composition_image_map_is_python_only(), _fresh_manifest_cache(), _manifest(), _no_manifest(), Probe, _prod() (+13 more)

### Community 156 - "test_delivery_and_report_retry.py"
Cohesion: 0.12
Nodes (15): recovery_for(), RetryQueue, automatic_rig(), failing_validation(), FailingReporter, status(), test_a_dead_hook_whose_failure_report_cannot_be_saved_is_listed_again(), test_an_intake_retry_after_an_unknown_delivery_resumes_deliver_without_jira() (+7 more)

### Community 157 - "test_blocked_validation.py"
Cohesion: 0.14
Nodes (20): assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), rig_with(), run() (+12 more)

### Community 158 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 159 - "acca_pytest_launcher.py"
Cohesion: 0.09
Nodes (13): encode_frame(), _fail(), _final(), id_hash(), id_key(), ids_digest(), _inside(), main() (+5 more)

### Community 160 - "test_delivery_without_tests.py"
Cohesion: 0.15
Nodes (23): commit_message(), check(), compiled(), compiler(), manifest_of(), refusals(), test_a_changed_test_file_fails_before_anything_runs(), test_a_compile_that_cannot_run_is_blocked_not_passed() (+15 more)

### Community 161 - "test_jira_attachments.py"
Cohesion: 0.10
Nodes (15): BasicAuthenticator, _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable() (+7 more)

### Community 162 - "FakeContext"
Cohesion: 0.08
Nodes (6): FakeBrowser, FakeContext, _Loc, __aenter__(), _targets(), test_a_second_submit_url_with_another_or_state_changing_query_is_refused()

### Community 163 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 164 - "test_env_scripts.py"
Cohesion: 0.23
Nodes (25): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_advanced_setting_is_known_and_survives_a_sync(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments() (+17 more)

### Community 165 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 166 - "test_model_fallback.py"
Cohesion: 0.14
Nodes (18): tool(), build_fallback_model(), answer(), down(), note(), plan_answer(), provider(), respond() (+10 more)

### Community 167 - "test_checkpointer.py"
Cohesion: 0.09
Nodes (13): checkpoint_serde(), checkpoint_ttl_seconds(), dynamodb_checkpointer(), use_checkpoint_serde(), _build(), RecordingSaver, test_a_checkpoint_with_an_implementation_plan_round_trips_without_a_warning(), test_the_built_saver_uses_the_allow_listed_serializer_everywhere() (+5 more)

### Community 168 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 169 - "test_paths_fs_policy.py"
Cohesion: 0.10
Nodes (20): DirectoryBaseline, base(), cmd(), profile(), test_a_command_id_that_is_not_in_the_profile_is_blocked(), test_a_fifo_in_a_tree_never_blocks_a_read_or_a_write(), test_a_profile_command_becomes_an_approved_command(), test_create_never_overwrites_and_modify_needs_an_existing_file() (+12 more)

### Community 170 - "test_revision_webhook.py"
Cohesion: 0.17
Nodes (21): adf(), comment_payload(), policy(), send(), story_known(), test_a_comment_event_without_its_issue_or_comment_is_refused(), test_a_comment_in_another_project_is_out_of_scope(), test_a_comment_on_a_story_without_a_request_is_ignored() (+13 more)

### Community 171 - "test_browser_release.py"
Cohesion: 0.19
Nodes (22): _fresh_cache(), _image_of(), _manifest(), Probe, _settings(), _start(), test_a_local_image_that_is_not_the_approved_artifact_is_refused(), test_a_manifest_edited_after_start_does_not_change_what_runs() (+14 more)

### Community 172 - "test_errors.py"
Cohesion: 0.16
Nodes (22): assert_clean(), _Broken, cancelled(), failed(), sleeps(), Sleeps, stubbed(), test_cancellation_for_other_reasons_names_the_reason_only() (+14 more)

### Community 173 - "test_execution_image.py"
Cohesion: 0.14
Nodes (21): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_context_is_only_dockerfile_and_requirements() (+13 more)

### Community 174 - "world.py"
Cohesion: 0.10
Nodes (11): KillOnFirstCall, main(), dump(), implementation_script(), make_settings(), planning_script(), reply(), settings_document() (+3 more)

### Community 175 - "main.py"
Cohesion: 0.09
Nodes (13): add_acceptance_parser(), run_acceptance(), add_github_parser(), build_parser(), main(), add_mappings_parser(), run(), _report() (+5 more)

### Community 176 - "search_docs"
Cohesion: 0.07
Nodes (29): Amendments (2026-11-25, owner-approved), Architecture decisions (owner-approved 2026-11-25), Execution sandbox acceptance (2026-12-09), Local AWS emulator (2026-11-27), Multi-repository, research and cost guards (2026-11-26), Persistence on DynamoDB, SQS and S3 (2026-11-27), Platform test result capture (2026-12-05), Review feedback (2026-12-04) (+21 more)

### Community 177 - "test_pipeline.py"
Cohesion: 0.17
Nodes (17): checkbox_state(), h2_status(), test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), test_decide_has_no_budget_or_owner_parameter(), FakeRunner, git_info(), settings() (+9 more)

### Community 178 - "environment"
Cohesion: 0.07
Nodes (29): name, FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_BIND_ADDRESS, FLOCI_SERVICES_UI_IMAGE, FLOCI_STORAGE_MODE, FLOCI_STORAGE_PERSISTENT_PATH, FLOCI_STORAGE_SERVICES_DYNAMODB_ITEM_LAYOUT (+21 more)

### Community 179 - "test_commit_identity.py"
Cohesion: 0.11
Nodes (15): DeliveryPublisher, DeliveryPublishers, build_delivery_publishers(), commit_identity(), publishers(), commits(), settings(), test_an_invalid_identity_email_is_refused_without_echoing_it() (+7 more)

### Community 180 - "frame"
Cohesion: 0.20
Nodes (24): verify_run(), focus(), frame(), _baseline(), _extract(), test_1001_created_tests_and_a_600_character_id_pass(), test_a_baseline_frame_keeps_per_file_counts_ids_and_deselection(), test_a_config_change_that_deselects_more_is_blocked() (+16 more)

### Community 181 - "test_resolver_tls_docker.py"
Cohesion: 0.13
Nodes (15): EgressViaTestNetwork, Index, Pki, _preparer(), RecordingRunner, _request(), _requirements(), _run() (+7 more)

### Community 182 - "execution-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 183 - "MemoryReportStore"
Cohesion: 0.09
Nodes (4): ReportRecord, adf_text(), Clock, MemoryReportStore

### Community 184 - "s3_artifacts.py"
Cohesion: 0.14
Nodes (11): _mapped(), _error_code(), list_keys(), put_if_absent(), read_bounded(), S3ObjectExists, S3ObjectMissing, S3ObjectTooLarge (+3 more)

### Community 185 - "test_story_and_reporting.py"
Cohesion: 0.14
Nodes (17): _adf(), CommentStatus, ReportOutcome, reporter(), test_a_permanent_comment_failure_is_reported_as_permanent(), test_a_retryable_comment_failure_is_reported_as_failed_not_raised(), test_adf_always_has_a_block_node_even_for_blank_text(), test_comment_post_failures_are_classified() (+9 more)

### Community 186 - "WorkflowState"
Cohesion: 0.20
Nodes (4): Nodes, _out(), WorkflowSteps, WorkflowState

### Community 187 - "StepResult"
Cohesion: 0.17
Nodes (13): StepResult, approve(), ScriptedSteps, status(), test_a_profile_without_the_python_toolchain_blocks_the_attempt(), test_a_rejected_plan_ends_the_workflow(), test_a_thread_index_failure_never_fails_the_phase(), test_a_validation_failure_is_repaired_once_with_feedback() (+5 more)

### Community 188 - "GateStatus"
Cohesion: 0.19
Nodes (20): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+12 more)

### Community 189 - "WorkflowRunner"
Cohesion: 0.16
Nodes (14): build_graph(), checked_thread_id(), _config(), WorkflowRunner, test_the_runner_starts_on_one_saver_and_resumes_on_another(), test_resume_with_a_checkpoint_resumes_the_thread(), test_resume_without_a_checkpoint_raises_checkpoint_expired_and_runs_nothing(), test_thread_ids_must_stay_under_200_characters() (+6 more)

### Community 190 - "support/crash_worker.py"
Cohesion: 0.15
Nodes (16): entries(), recover(), root(), run_worker(), test_a_crash_after_publication_is_reused_after_verification(), test_a_crash_before_publication_leaves_nothing_usable(), test_a_crashed_partial_bundle_never_verifies_as_a_cache_entry(), test_two_worker_processes_prepare_the_same_set_concurrently() (+8 more)

### Community 191 - "test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job"
Cohesion: 0.11
Nodes (12): annotations(), mappings_of(), selected(), _never(), Resolver, test_a_blocked_multi_repository_intake_is_reported_once(), get_issue(), test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job() (+4 more)

### Community 192 - "test_repair_cycles.py"
Cohesion: 0.20
Nodes (19): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+11 more)

### Community 193 - "test_publisher_revision.py"
Cohesion: 0.18
Nodes (16): DeliveryOutcome, PublishRig, test_a_branch_of_any_format_is_delivered_retried_and_revised(), delivered(), revision_request(), test_a_branch_moved_by_someone_else_is_pr_head_changed_and_never_overwritten(), test_a_closed_or_merged_pull_request_gets_no_write(), test_a_grant_removed_from_the_owner_token_stops_before_any_write() (+8 more)

### Community 194 - "uuid"
Cohesion: 0.18
Nodes (16): MultiRepoBlockedError, Changes, coordinator(), hub(), no_token(), resolver(), test_a_bare_dependency_name_shared_by_two_owners_is_refused(), test_a_multi_repository_intake_never_reads_a_description_repository() (+8 more)

### Community 195 - "logging.py"
Cohesion: 0.12
Nodes (13): bind_log_context(), configure_logging(), get_logger(), redact_sensitive(), _scrub(), run_once(), test_a_token_in_any_logged_value_is_masked(), test_the_logging_pipeline_redacts_after_formatting_the_traceback() (+5 more)

### Community 196 - "test_change_retry.py"
Cohesion: 0.13
Nodes (9): MemoryChangeUow, assigned(), LosingRaces, lost(), Sleeps, test_a_lost_race_reruns_start_attempt_in_a_new_unit_of_work(), test_every_mutation_is_retried(), test_genuine_conflicts_are_not_retried() (+1 more)

### Community 197 - "test_verify_cli.py"
Cohesion: 0.16
Nodes (13): commit(), hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback() (+5 more)

### Community 198 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 199 - "_env.sh"
Cohesion: 0.15
Nodes (20): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, create_table(), ensure_table(), gsi_layout(), 60-dynamodb.sh script (+12 more)

### Community 200 - "test_safety.py"
Cohesion: 0.21
Nodes (15): inspect_safety(), _load(), _git(), _settings(), test_a_clean_loopback_checkout_may_run(), test_a_developer_profile_is_not_the_session_key(), test_a_dirty_tree_is_local_but_not_a_pass(), test_a_settings_loader_failure_fails_closed() (+7 more)

### Community 201 - "test_checkpointer_dynamo.py"
Cohesion: 0.11
Nodes (4): after(), after_validate(), BlobState, test_the_official_conformance_suite_passes_in_full()

### Community 202 - "MemoryChangeStore"
Cohesion: 0.12
Nodes (3): AttemptListing, MemoryChangeStore, _State

### Community 203 - "credentials.py"
Cohesion: 0.17
Nodes (10): Credential, CredentialError, CredentialStore, _host(), _parse(), _ports(), _text(), test_an_empty_store_resolves_nothing() (+2 more)

### Community 204 - "test_bedrock_proxy.py"
Cohesion: 0.15
Nodes (10): _docker(), _image(), MemoryStore, Proxy, proxy(), read_file(), settings(), test_a_stream_is_translated_into_bedrock_events() (+2 more)

### Community 205 - "e2e/conftest.py"
Cohesion: 0.13
Nodes (9): e2e_ready(), _empty_bucket(), pytest_collection_modifyitems(), skip_reason(), _docker(), ready(), test_a_live_sandbox_is_a_skip_with_a_reason(), test_everything_ready_means_no_skip() (+1 more)

### Community 206 - "Env"
Cohesion: 0.17
Nodes (9): _blob_graph(), _config(), env(), Env, _payload(), test_checkpoints_expire_after_the_configured_retention(), test_floci_enforces_the_dynamodb_item_size_limit(), test_large_states_are_offloaded_round_tripped_and_deleted() (+1 more)

### Community 207 - "run"
Cohesion: 0.14
Nodes (13): RefusingPublisher, run(), test_a_branch_pushed_by_an_earlier_delivery_run_is_still_named(), test_a_failure_after_the_branch_was_pushed_names_the_branch(), test_a_failure_before_any_branch_still_says_no_branch_exists(), test_a_grant_revoked_before_the_baseline_stops_without_a_workspace(), test_a_missing_write_permission_is_terminal_and_names_the_permission(), test_a_rate_limited_publish_is_retried_not_failed() (+5 more)

### Community 208 - "aws_instance.worker"
Cohesion: 0.16
Nodes (21): aws_iam_instance_profile.worker, aws_iam_role_policy_attachment.worker_ssm, aws_iam_role.worker, aws_instance.worker, aws_s3_object.source, aws_security_group.worker, aws_vpc_security_group_egress_rule.worker, data.aws_iam_policy_document.assume_ec2 (+13 more)

### Community 210 - "PersistenceError"
Cohesion: 0.16
Nodes (12): PersistenceError, _FailingRepository, accepted(), FixedClock, issue_taken(), _no_sleep(), stubbed(), test_a_missing_guard_after_a_cancellation_is_a_persistence_error() (+4 more)

### Community 211 - "JiraOutcomeReporter"
Cohesion: 0.13
Nodes (5): _adf_text(), _classify(), JiraOutcomeReporter, _retry_after(), jira_reporter()

### Community 212 - "test_webhook_ingress_policy.py"
Cohesion: 0.14
Nodes (13): _actions(), _policy(), _statement(), test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only(), test_dynamodb_is_limited_to_the_intake_partitions(), test_every_partition_intake_touches_matches_a_leading_key_prefix(), test_logs_are_limited_to_the_function_log_group(), test_no_other_service_is_granted() (+5 more)

### Community 213 - "test_execution_references.py"
Cohesion: 0.20
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 214 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.10
Nodes (21): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification, 11. LLM modes, 12. Where data lives, 13. Cost (+13 more)

### Community 215 - "Local end-to-end run: one real Jira issue, one command"
Cohesion: 0.10
Nodes (21): Approval signing key, Approvals, reports and failed jobs, Command reference, Dry run, then the real run, Duplicates, `.env` settings for a real run, Issue Summary, Jira issues, runs and results (+13 more)

### Community 216 - "data.tf"
Cohesion: 0.17
Nodes (20): aws_cloudwatch_metric_alarm.jobs_dlq, aws_dynamodb_table.this, aws_iam_role_policy.worker, aws_s3_bucket_lifecycle_configuration.this, aws_s3_bucket_public_access_block.this, aws_s3_bucket_server_side_encryption_configuration.this, aws_s3_bucket.this, aws_secretsmanager_secret.worker (+12 more)

### Community 217 - "doctor.py"
Cohesion: 0.20
Nodes (10): arch_label(), ca_status(), check_docker(), check_uv(), classify_error(), find_python(), find_tool(), main() (+2 more)

### Community 218 - "test_report_attachment_section.py"
Cohesion: 0.21
Nodes (11): AttachmentNote, attachment_report_section(), _shown_type(), _Attachments, _report(), _rig(), test_an_unreadable_manifest_does_not_block_the_report(), test_an_untrusted_mime_type_is_shown_only_as_a_plain_type() (+3 more)

### Community 219 - "test_workspace_reaper_dynamo.py"
Cohesion: 0.24
Nodes (9): ServiceAttemptStatus, StoreOwnershipReader, now(), test_a_completed_job_removes_and_an_unreadable_state_skips(), test_a_lease_held_by_another_worker_is_kept(), test_an_active_lease_keeps_and_an_expired_one_removes(), test_an_expired_lease_within_the_grace_is_kept(), World (+1 more)

### Community 220 - "Page"
Cohesion: 0.22
Nodes (16): fetch(), comment_page_items(), collect_pages(), Page, _fetcher(), fetch(), test_collects_all_pages(), test_empty_first_page() (+8 more)

### Community 221 - "CommentJira"
Cohesion: 0.19
Nodes (9): rig(), test_a_permanent_failure_is_recorded_once(), test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), test_cancel_settles_only_a_pending_report(), test_requeue_refuses_a_cancelled_report(), test_requeue_sends_only_a_permanent_failure_back_to_the_retry_index(), test_transient_rounds_are_retried_from_the_index_and_bounded() (+1 more)

### Community 222 - "test_a_multi_repository_story_in_manual_mode_completes_its_parent_once"
Cohesion: 0.14
Nodes (13): cli(), test_a_crashed_last_attempt_ends_dead_terminal_and_reported_once_despite_jira_failures(), pending_report(), posted(), report_item(), test_a_multi_repository_story_in_manual_mode_completes_its_parent_once(), at_final(), b_ended() (+5 more)

### Community 223 - "acceptance/report.py"
Cohesion: 0.19
Nodes (13): owner_authorization(), AcceptanceReport, _actual(), build_report(), _focus(), _gate(), _handoff(), _matrix() (+5 more)

### Community 224 - "worker.py"
Cohesion: 0.13
Nodes (10): claimed(), JobClaim, backoff_seconds(), _correlation_ids(), _LeaseLost, retry_delay_seconds(), _ShutdownCancelled, bound_log_context() (+2 more)

### Community 225 - "to_rich_text"
Cohesion: 0.28
Nodes (18): to_rich_text(), adf(), _doc(), _p(), _t(), test_depth_limit_does_not_recurse_forever(), test_injection_text_is_plain_data(), test_inline_nodes() (+10 more)

### Community 226 - "test_browser_login_redirect_docker.py"
Cohesion: 0.19
Nodes (10): bodies(), login(), _requirements(), test_a_307_or_308_answer_to_the_login_post_never_repeats_the_password(), test_a_get_redirect_chain_to_a_state_changing_path_never_reaches_it(), test_a_redirect_of_the_login_post_to_a_state_changing_path_is_not_followed(), test_a_second_submit_button_with_a_state_changing_query_makes_it_no_login_form(), test_the_plain_login_still_signs_in_with_exactly_one_post() (+2 more)

### Community 227 - "test_agent_integration.py"
Cohesion: 0.15
Nodes (9): captured(), _Session, settings(), test_a_disabled_browser_builds_nothing_and_there_is_no_website_allowlist(), test_browser_tools_are_added_to_the_same_agent_next_to_the_other_tools(), test_implementation_task_carries_the_browser_block_too(), test_invalid_browser_settings_are_refused(), test_no_browser_tools_without_a_target_or_without_a_session() (+1 more)

### Community 228 - "test_browser_image_release_workflow.py"
Cohesion: 0.15
Nodes (14): _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux(), test_the_evidence_is_kept_even_when_a_step_fails(), test_the_image_is_built_once_and_only_in_the_publish_job() (+6 more)

### Community 229 - "test_execution_image_release_workflow.py"
Cohesion: 0.15
Nodes (14): _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux(), test_the_evidence_is_kept_even_when_a_step_fails(), test_the_image_is_built_once_and_only_in_the_publish_job() (+6 more)

### Community 230 - "module.webhook"
Cohesion: 0.14
Nodes (16): aws_cloudwatch_log_group.worker, aws_secretsmanager_secret.webhook, Terraform module: infra/terraform/aws, module.webhook, output.bucket_name, output.webhook_api_id, output.webhook_function_name, output.webhook_secret_name (+8 more)

### Community 231 - "test_sandbox_cleanup.py"
Cohesion: 0.19
Nodes (7): _PlantsEntry, _Raises, test_an_agent_created_link_or_special_file_fails_the_attempt_closed(), test_the_sandbox_and_workspace_are_cleaned_when_the_agent_raises(), test_the_sandbox_and_workspace_are_cleaned_when_the_phase_is_cancelled(), _to_implementation(), _workspaces()

### Community 232 - "check_execution_image.py"
Cohesion: 0.21
Nodes (9): build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image(), main(), resolve_image() (+1 more)

### Community 233 - "acceptance/runner.py"
Cohesion: 0.15
Nodes (7): guard_argv(), SubprocessRunner, test_a_timeout_is_exit_124(), test_apply_push_and_vendor_hosts_are_refused(), test_catalog_commands_are_allowed_and_do_not_apply(), test_child_processes_see_no_vendor_credentials(), test_terraform_gate_initialises_each_root_without_a_backend_before_validate()

### Community 234 - "test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down"
Cohesion: 0.11
Nodes (6): _ExecutorCostQuery, test_sigint_and_sigterm_stop_the_worker_and_a_second_signal_forces_it(), worker_app(), test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down(), worker_app(), worker_app()

### Community 235 - "test_linux_sandbox_workflow.py"
Cohesion: 0.11
Nodes (4): test_both_approved_images_are_pulled_by_digest_and_never_built(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_it_runs_on_a_hosted_ubuntu_runner_with_a_timeout(), test_it_touches_no_secret_deployment_or_repository_write_path()

### Community 236 - "publish"
Cohesion: 0.12
Nodes (18): BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs, publish, verify, reference, contents, packages (+10 more)

### Community 237 - "parse_task_options"
Cohesion: 0.25
Nodes (11): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_free_text_in_the_description_is_never_an_option(), test_missing_null_or_empty_is_no_option_so_no_tests() (+3 more)

### Community 238 - "test_dependency_bundle_docker.py"
Cohesion: 0.19
Nodes (10): validate_requests(), _ok(), preparer(), _requirements(), sandbox(), sandbox_without_bundle(), test_projects_with_very_large_index_pages_are_verified(), test_real_bundle_offline_install_cache_and_tamper_rejection() (+2 more)

### Community 239 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (17): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Behaviour before this ADR (C2), Context, Decision, Hardening and verified behaviour (2026-11-26), Implemented form (+9 more)

### Community 240 - "with"
Cohesion: 0.15
Nodes (17): GITHUB_TOKEN, IMAGE_PIN_SOURCE, steps, env, id, if, name, run (+9 more)

### Community 241 - "with"
Cohesion: 0.15
Nodes (17): GITHUB_TOKEN, IMAGE_PIN_SOURCE, steps, env, id, if, name, run (+9 more)

### Community 242 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 243 - "test_checkpoint_expiry.py"
Cohesion: 0.21
Nodes (8): FakeGraph, paused_rig(), resume_job(), test_a_successful_resume_posts_no_failure_report(), test_an_attempt_waiting_at_a_gate_can_fail(), test_an_expired_checkpoint_is_reported_to_jira_exactly_once(), test_the_cost_report_sees_the_expired_attempt_as_failed(), around()

### Community 244 - "Result"
Cohesion: 0.27
Nodes (3): BrowserDriver, _dispatch(), _parse_args()

### Community 245 - "logged_in_driver"
Cohesion: 0.16
Nodes (7): Cdp, Context, logged_in_driver(), _new_page(), _noop(), test_a_failed_storage_clear_is_a_failed_login_and_replaces_the_context(), test_a_successful_login_clears_storage_of_every_other_origin_before_the_lock_lifts()

### Community 246 - "test_settings_docs.py"
Cohesion: 0.22
Nodes (13): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_a_short_list_of_settings_once_each(), test_env_example_offers_the_optional_settings_commented_out() (+5 more)

### Community 247 - "AI Code Change Agent: High-Level Design"
Cohesion: 0.12
Nodes (16): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 5. Container and runtime architecture (+8 more)

### Community 248 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.12
Nodes (16): 1. Daily commands, 3. How to read a failed issue, 4. Issue attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-issue`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/revise`, ADR-022), Commit identity (+8 more)

### Community 249 - "S2138: dynamic browser access (architecture)"
Cohesion: 0.12
Nodes (16): 10. Downloads and uploads, 11. Events, 12. Limitations (stated up front), 16. Security close-out (read-only browsing and denied host addresses), 18. AWS deployment notes (browser), 19. Browser image release identity (implemented; the manifest `release/browser-image.json` is committed), 1. Goal and non-goals, 20. Combined Python + browser boundary review (policy changes) (+8 more)

### Community 250 - "linux-sandbox-acceptance.yml"
Cohesion: 0.12
Nodes (15): runs-on, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run, jobs (+7 more)

### Community 251 - "test_dynamo_call_counts.py"
Cohesion: 0.22
Nodes (7): Calls, calls(), item_size(), _size(), test_an_attempt_transition_is_three_reads_and_one_transaction(), test_idle_dispatcher_ticks_are_one_index_query_each(), test_webhook_intake_is_one_transaction()

### Community 252 - "test_command_policy.py"
Cohesion: 0.26
Nodes (13): check(), test_allowed_commands(), test_bad_cwd(), test_cross_family_executables_are_rejected(), test_cwd_ok(), test_denied_commands(), test_empty_argv(), test_environment_is_allow_listed() (+5 more)

### Community 253 - "Getting started: setup and run"
Cohesion: 0.13
Nodes (15): 10. Local POC demo on Floci, 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create an issue (+7 more)

### Community 254 - "steps"
Cohesion: 0.13
Nodes (15): steps, IMAGE_PIN_SOURCE, REQUIRE_DOCKER, env, if, name, run, uses (+7 more)

### Community 255 - "aws/variables.tf"
Cohesion: 0.24
Nodes (14): data.aws_vpc.worker, local.worker_environment, var.app_env, var.aws_region, var.browser_enabled, var.checkpoint_ttl_days, var.git_commit_identity_email, var.git_commit_identity_name (+6 more)

### Community 256 - "test_worker_crash_dynamo.py"
Cohesion: 0.20
Nodes (7): _system_random(), _job_id(), make(), test_a_sigkilled_worker_job_is_reclaimed_once_after_its_lease(), test_randomised_kill_and_restart_loses_no_job_and_never_runs_one_twice_at_once(), worker(), Tracker

### Community 257 - "safe_prose"
Cohesion: 0.21
Nodes (10): safe_prose(), shorten(), test_a_dot_inside_a_name_is_not_a_sentence_end(), test_a_long_text_ends_after_its_last_whole_sentence(), test_a_secret_beyond_the_cut_still_withholds_the_whole_text(), test_a_text_that_fits_is_unchanged_apart_from_its_whitespace(), test_one_unbroken_token_is_cut_where_it_must_be(), test_other_sentence_ends_count() (+2 more)

### Community 258 - "ContainerToolchain"
Cohesion: 0.16
Nodes (4): Execution adapters (2026-12-09), ExecutionAdapter, python_adapter(), ContainerToolchain

### Community 259 - "Multi-repository issues"
Cohesion: 0.14
Nodes (14): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent issue), Lifecycle (+6 more)

### Community 260 - "branch.py"
Cohesion: 0.23
Nodes (7): branch_name(), checked_branch_format(), _fill(), is_delivery_branch(), _valid_ref(), test_a_key_too_long_for_the_limit_is_refused(), test_jira_text_that_is_not_an_issue_key_is_never_put_into_a_name()

### Community 261 - "test_pdf_pages.py"
Cohesion: 0.19
Nodes (9): objstm_pdf(), zip_bomb_pdf(), _stream_pdf(), test_a_decompression_bomb_is_capped_quickly(), test_a_hidden_101_page_pdf_is_refused_by_the_page_limit(), test_a_neighbouring_outline_count_is_not_read_as_pages(), test_a_page_tree_with_nested_dictionaries_still_counts_and_over_100_is_refused(), test_pages_inside_object_streams_are_counted() (+1 more)

### Community 262 - "UUID"
Cohesion: 0.15
Nodes (3): HangingBeatQueue, test_a_hung_heartbeat_does_not_delay_a_job_that_finishes_in_time(), quick()

### Community 263 - "Advanced: the default is fine"
Cohesion: 0.15
Nodes (13): Advanced: the default is fine, Agent loop semantics, Budgets and limits, Common (all processes), GitHub, Jira REST, Lambda webhook intake, Model provider and Deep Agent (+5 more)

### Community 264 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 265 - "local/main.tf"
Cohesion: 0.27
Nodes (9): aws_dynamodb_table.local, aws_s3_bucket.artifacts, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq, Terraform module: infra/terraform/local, local.dynamodb_tables, local.prefix, provider.aws (+1 more)

### Community 266 - "monitor"
Cohesion: 0.21
Nodes (9): monitor(), _snap(), test_monitor_prints_changes_and_stops_at_a_terminal_state(), no_sleep(), test_monitor_stops_at_the_timeout_and_on_a_refused_intake(), blocked(), planning(), failed() (+1 more)

### Community 267 - "egress_proxy.py"
Cohesion: 0.30
Nodes (6): decide(), global_addresses(), handle(), log(), main(), pipe()

### Community 268 - "adf.py"
Cohesion: 0.41
Nodes (7): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State

### Community 269 - "tests/conftest.py"
Cohesion: 0.24
Nodes (6): _isolated_cwd(), _no_real_github_or_jira(), guarded(), guarded_async(), _refuse_vendors(), settings()

### Community 271 - "test_mappings_cli.py"
Cohesion: 0.44
Nodes (8): listed(), run(), table(), test_a_second_add_fails_and_keeps_the_first(), test_add_list_update_disable_and_enable(), test_an_invalid_keyword_and_an_empty_update_are_refused(), test_an_invalid_repository_is_never_stored(), test_an_unknown_keyword_fails_and_creates_nothing()

### Community 272 - "browser-image-release.yml"
Cohesion: 0.18
Nodes (10): concurrency, cancel-in-progress, group, defaults, run, name, on, workflow_dispatch (+2 more)

### Community 273 - "AI Code Change Agent"
Cohesion: 0.18
Nodes (11): AI Code Change Agent, Documentation, End-to-end flow, Features, Not built yet, Opt-in and opt-out, Pending testing, Quick start (+3 more)

### Community 274 - "Browser"
Cohesion: 0.18
Nodes (3): Browser, test_a_closed_guard_session_marks_the_runner_crashed(), test_the_guard_is_enabled_for_every_request_before_any_page_opens()

### Community 275 - "Docker debugging"
Cohesion: 0.20
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 276 - "GitHub setup (personal access token)"
Cohesion: 0.20
Nodes (10): Classic tokens, Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access token), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 277 - "images"
Cohesion: 0.20
Nodes (9): defaultDockerImage, images, architecture, creationDate, description, dockerImage, guestRuntime, imageId (+1 more)

### Community 280 - "Architecture"
Cohesion: 0.22
Nodes (9): Architecture, Attempt states, Components, Components, Flow, Issue attachments, Multi-repository issues and research, State and persistence (+1 more)

### Community 281 - "Jira webhook setup"
Cohesion: 0.22
Nodes (9): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/revise`), Task option: Add tests (optional) (+1 more)

### Community 282 - "test_workflow_attachments.py"
Cohesion: 0.31
Nodes (3): _record(), test_both_phases_receive_the_validated_attachments_downloaded_once(), test_without_a_collector_the_story_is_text_only_as_before()

### Community 283 - "Deploy ACCA"
Cohesion: 0.25
Nodes (8): 1. Test the whole stack locally on Floci, 2. What you need for AWS, 3. Apply, 4. Set the secrets, 5. Check, 6. Update and destroy, A real run on the local instance (optional; calls Jira, GitHub and a paid model), Deploy ACCA

### Community 284 - "Dynamic dependency provisioning"
Cohesion: 0.25
Nodes (8): Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Packages that cannot be obtained, Supply chain, When it runs, Workspace cleanup is a different mechanism

### Community 285 - "LLM API usage and cost tracking"
Cohesion: 0.25
Nodes (8): Bedrock (staging and production), Bedrock through Floci (local only): provider `bedrock-floci`, Limitations, LLM API usage and cost tracking, Pricing, Provider and model, Reports, Verified run: KAN-7, 2026-11-25

### Community 286 - "How the project works (end to end)"
Cohesion: 0.25
Nodes (8): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository issue, Optional: investigate a website the issue names, Safety in one place, Single-repository issue, Where to go next

### Community 287 - "Python execution and documentation research"
Cohesion: 0.25
Nodes (8): Allowed commands, Dependency preparation (ADR-010), Documentation research (harness side), Execution image, Pytest plugins and validation outcomes, Python execution and documentation research, Sandbox, TODO: other languages

### Community 288 - "test_review_fixes2.py"
Cohesion: 0.32
Nodes (3): test_ordinary_paths_are_not_state_changing(), test_state_changing_paths_are_recognised_after_percent_decoding(), test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them()

### Community 289 - "execution/browser/__init__.py"
Cohesion: 0.32
Nodes (3): make(), test_a_hostile_value_stays_one_argument(), test_deny_additions_become_flag_value_pairs()

### Community 290 - "_settings"
Cohesion: 0.32
Nodes (3): _settings(), test_worker_start_check_is_skipped_without_execution_settings(), test_worker_start_refuses_missing_image_with_actionable_message()

### Community 291 - "AGENTS.md"
Cohesion: 0.29
Nodes (5): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants

### Community 294 - "AWS deployment readiness"
Cohesion: 0.33
Nodes (6): 1. What is proven locally, 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary)

### Community 295 - "floci"
Cohesion: 0.33
Nodes (5): FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH, environment, volumes, services, floci

### Community 296 - "test_check_image_present_reads_the_result_protocol_label"
Cohesion: 0.40
Nodes (3): test_check_image_present_never_pulls(), fake_run(), test_check_image_present_reads_the_result_protocol_label()

### Community 297 - "ADR-012: LLM usage and cost ledger"
Cohesion: 0.40
Nodes (4): ADR-012: LLM usage and cost ledger, Consequences, Context, Decision

### Community 298 - "ADR-014: Floci as the local AWS emulator"
Cohesion: 0.40
Nodes (5): ADR-014: Floci as the local AWS emulator, Consequences, Context, Decision, Rejected alternatives

### Community 299 - "ADR-015: DynamoDB, SQS and S3 as the application's persistence"
Cohesion: 0.40
Nodes (5): ADR-015: DynamoDB, SQS and S3 as the application's persistence, Bedrock through Floci: canary (2026-11-27, owner-approved), Consequences, Context, Rejected alternatives

### Community 300 - "ADR-017: Jira Story attachments as multimodal agent input"
Cohesion: 0.40
Nodes (5): ADR-017: Jira Story attachments as multimodal agent input, Alternatives rejected, Consequences, Context, Decision

### Community 301 - "ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection"
Cohesion: 0.40
Nodes (5): ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope)

### Community 302 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 304 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 305 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 306 - "ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence"
Cohesion: 0.50
Nodes (4): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision

### Community 307 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 308 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 309 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.50
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 310 - "S2114-DEPLOYMENT-READINESS-REPORT.md"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

### Community 311 - "ADR-013: Multi-repository Stories by parent/child fan-out"
Cohesion: 0.67
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

### Community 312 - "ADR-020: Repository registry removed"
Cohesion: 0.67
Nodes (3): ADR-020: Repository registry removed, Consequences, Context

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 4036 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **76 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CodeChangeAttempt` connect `CodeChangeAttempt` to `typing`, `AttemptStatus`, `orchestration/intake.py`, `keys.py`, `DockerWorkspaceRuntime`, `Table`, `change_store.py`, `test_multirepo.py`, `MemoryChangeStore`, `CodeChangeService`, `ChangeStore`, `Coordinator`, `test_workspace_reaper.py`, `MemoryChanges`, `revision.py`, `DynamoMultiRepoStore`, `test_revision_dynamo.py`, `ValidationReport`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Table` (e.g. with `DynamoChangeUnitOfWork` and `DynamoJiraReportStore`) actually correct?**
  _`Table` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `typing` be split into smaller, more focused modules?**
  _Cohesion score 0.02209674383587427 - nodes in this community are weakly interconnected._
- **Why does `Settings` connect `Settings` to `typing`, `orchestration/intake.py`, `config.py`, `branch.py`, `test_run_issue.py`, `unit/test_composition.py`, `CodeChangeService`, `tests/conftest.py`, `test_coding_agent.py`, `test_resolver_tls.py`, `pipeline.py`, `deploy_webhook_lambda_floci.py`, `test_agent_tools.py`, `test_portable_paths.py`, `GitHub setup (personal access token)`, `test_image_identity.py`, `test_job_queue_dynamo.py`, `test_settings.py`, `test_lambda_handler.py`, `test_release_enforcement.py`, `json`, `DestinationPolicy`, `test_execution_adapters.py`, `worker_app`, `_settings`, `test_model_fallback.py`, `test_checkpointer.py`, `publish_rig`, `test_browser_release.py`, `composition.py`, `test_errors.py`, `world.py`, `receive.py`, `test_pipeline.py`, `test_browser_e2e_local.py`, `test_commit_identity.py`, `S3ArtifactStore`, `GateStatus`, `test_verify_cli.py`, `test_safety.py`, `cli.py`, `test_llm_provider.py`, `test_bedrock_proxy.py`, `test_pipeline_floci.py`, `operations.py`, `Env`, `PersistenceError`, `lambda_handler.py`, `test_token.py`, `test_webhook_ingress_policy.py`, `test_operations.py`, `test_agent_integration.py`, `argparse`, `test_slice4_config.py`, `Rejection`, `test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down`, `test_reference_hosts.py`, `test_settings_docs.py`, `cli/mappings.py`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._
- **Are the 187 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 187 INFERRED edges - model-reasoned connections that need verification._
- **Should `validation/test_runner.py` be split into smaller, more focused modules?**
  _Cohesion score 0.019638242894056846 - nodes in this community are weakly interconnected._