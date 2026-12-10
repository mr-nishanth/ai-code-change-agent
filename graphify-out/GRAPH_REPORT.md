# Graph Report - ai-code-change-agent

## Corpus Check
- 672 files · ~643,371 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 17 file(s) not represented in the graph (top: (none) 10, .in 2, .fixture 2)

## Summary
- 14284 nodes · 48311 edges · 411 communities (327 shown, 84 thin omitted)
- Extraction: 83% EXTRACTED · 17% INFERRED · 0% AMBIGUOUS · INFERRED: 7973 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- orchestration/intake.py
- CodeChangeAttempt
- test_multirepo.py
- validation/schemas.py
- typing
- DependencyPolicyError
- CodeChangeSteps
- dynamodb/__init__.py
- test_coding_agent.py
- test_workspace_limits.py
- workspaces/models.py
- Table
- agent.py
- publisher.py
- DockerWorkspaceRuntime
- revision.py
- pathlib
- test_pipeline_floci.py
- FileChange
- Coordinator
- test_agent_tools.py
- ProcessResult
- BaselineError
- CheckStatus
- json
- change_store.py
- MemoryChanges
- ListBaseline
- ValidationReport
- test_outcome_classification.py
- test_execution_adapters.py
- JobFailedError
- Outcome
- deploy_webhook_lambda_floci.py
- pytest
- test_dependency_preparer.py
- make_rig
- test_linux_sandbox_acceptance_script.py
- steps.py
- run_launcher
- re
- test_run_issue.py
- test_session.py
- DynamoSqsJobQueue
- httpx
- test_baseline_reader.py
- test_login_adapter.py
- test_workspace_reaper.py
- test_dependency_inventory.py
- attachments.py
- test_credentials.py
- S3ArtifactStore
- receive.py
- StepResult
- keys.py
- test_browser_e2e_local.py
- ChangeOp
- DestinationPolicy
- targets.py
- _Scanner
- test_source_coverage.py
- worker_app
- test_slice5_security_fixes.py
- test_browser_e2e_offline.py
- ChangeConflictError
- StoryContext
- uuid
- DynamoMultiRepoStore
- workspaces/errors.py
- preflight
- publish_rig
- MonkeyPatch
- jira/errors.py
- test_lambda_handler.py
- ArtifactKind
- GitHubTokenAuth
- test_intake_resolution.py
- MetadataVerifier
- fake_github.py
- test_lambda_package.py
- browser/test_evidence.py
- test_review_fixes.py
- delivered
- DockerDependencyPreparer
- recorded_prs
- test_proxy_ready_gate.py
- usage_store.py
- DockerSandbox
- LocalFilesystemArtifactStore
- ArtifactMeta
- ImplementationPlan
- collector.py
- dynamo.py
- BrowserSession
- test_revision_dynamo.py
- ConfigurationError
- PlaywrightDriver
- credentials.py
- test_llm_provider.py
- test_result_capture.py
- make_client
- test_revision_slots.py
- Rejection
- FakeGitHub
- source_coverage.py
- config.py
- env_contract.py
- test_queue_stubbed.py
- Settings
- lambda_handler.py
- cli/mappings.py
- mapper.py
- test_result_capture_fix_wave2.py
- test_dependency_selection.py
- release_manifest.py
- test_proxy.py
- test_webhook_items.py
- test_portable_paths.py
- graph.py
- FakeDriver
- test_collector.py
- test_owner_preflight.py
- test_workflow_browser.py
- browser_tools.py
- test_delivery_and_report_retry.py
- test_errors.py
- aws_lambda_function.webhook
- DurableJiraReporter
- JiraIssue
- test_linux_sandbox_acceptance.py
- test_worker.py
- test_makefile.py
- test_pytest_env.py
- test_live_repository_check.py
- test_reference_hosts.py
- test_browser_image_release_workflow.py
- TransientStepError
- test_jira_webhook_simulator.py
- ReportState
- json_response
- test_reference_fetcher.py
- test_settings.py
- usage.py
- safety.py
- test_resolver_tls.py
- hashlib
- Any
- Rig
- unit/test_composition.py
- test_slice4_config.py
- test_release_enforcement.py
- test_graphify_hook.py
- AttemptStatus
- pipeline.py
- subprocess
- s3_artifacts.py
- test_delivery_evidence.py
- test_scrubbing_variants.py
- unique_name
- test_model_fallback.py
- test_checkpointer.py
- test_checkpointer_dynamo.py
- test_agent_integration.py
- FakeContext
- test_delivery_eligibility.py
- execution_references.py
- graphify-validation.yml
- test_execution_release_candidate.py
- test_local_status.py
- CostRow
- DockerBrowserProvider
- test_execution_image.py
- SandboxLimits
- jira.py
- PriceTable
- Worker
- to_rich_text
- frame
- ast
- test_env_scripts.py
- environment
- test_repair_cycles.py
- python.py
- execution-image-release.yml
- ReferenceRefusedError
- CliStores
- body_bytes
- MemoryChangeStore
- test_revision_webhook.py
- test_costs.py
- AI Code Change Agent: Low-Level Design
- test_pipeline.py
- test_resolver_tls_docker.py
- local_status.py
- test_story_and_reporting.py
- test_browser_release.py
- test_release_manifest.py
- find_secrets
- test_safety.py
- GateStatus
- reap_orphans
- MemoryQueue
- test_validation_opt_out.py
- 2.2 Worker (`worker_app`, `composition.py:517-664`)
- SubprocessRunner
- test_reference_search.py
- test_floci_bootstrap_resources.py
- test_stored_target.py
- DynamoDB data model, job model and checkpointer
- test_webhook_ingress_policy.py
- test_teardown_shield.py
- _env.sh
- InMemoryWebhookRepository
- test_browser_login_redirect_docker.py
- test_verify_cli.py
- shutil
- test_report_attachment_section.py
- _SafeRepoReader
- JiraOutcomeReporter
- search_docs
- UsageTracker
- ChangeStore
- test_private_policy.py
- ResolverEgress
- CommentJira
- test_runner_driver.py
- build_search_tool
- Job
- test_workspace_limits_docker.py
- test_login_runner.py
- test_architecture.py
- test_execution_references.py
- Configuration (environment contract)
- JobQueue
- doctor.py
- test_workspace_reaper_dynamo.py
- Page
- test_bedrock_proxy.py
- test_jira_attachments.py
- test_score.py
- acceptance/report.py
- build_cost_reporter
- Local end-to-end run: one real Jira issue, one command
- test_sandbox_cleanup.py
- check_execution_image.py
- tools.py
- build_reference_tools
- Operations runbook: local commands and troubleshooting
- publish
- Result
- CostReporter
- parse_task_options
- .run_once
- ._serve
- Ctx
- test_settings_docs.py
- _approver
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- S2138: dynamic browser access (architecture)
- with
- with
- floci
- test_dependency_bundle_docker.py
- test_e2e_support.py
- _case_sets
- linux-sandbox-acceptance.yml
- test_validation_comment_lines.py
- main
- aws/__init__.py
- test_command_policy.py
- JobRetryableError
- Getting started: setup and run
- steps
- test_crash_recovery.py
- ._generate
- test_attachments_s3.py
- Code graph (Graphify)
- Multi-repository issues
- test_a_file_that_grew_after_its_size_was_checked_is_refused
- local/main.tf
- monitor
- tests/conftest.py
- Tally
- TraceRecorder
- 5. Queue and worker
- Docker debugging
- .execute
- browser-image-release.yml
- redact_sensitive
- LoginAttempts
- test_resolver_network.py
- test_each_job_runs_inside_its_own_job_context
- GitHub setup (personal access tokens)
- test_revocation_and_consumption_are_outside_the_delete_allow
- scripts/__init__.py
- BasicAuthenticator
- test_sandbox_docker.py
- BeatScriptQueue
- Architecture
- Automated Jira-to-draft-PR pipeline
- _Text
- docker/__init__.py
- BrowserPort
- .check
- test_both_phases_receive_the_validated_attachments_downloaded_once
- _settings
- How the project works (end to end)
- Jira webhook setup
- ._rejected
- require_trace_privacy
- execution/browser/__init__.py
- RecordingRunner
- AGENTS.md
- Python execution and documentation research
- AI Code Change Agent
- measure_tree
- transient.py
- Handler
- Clock
- test_a_job_claimed_after_stop_is_given_back_with_its_attempt
- test_shutdown_cancels_a_long_job_after_the_grace_and_gives_its_lease_back
- test_a_validation_command_over_the_entry_cap_fails_without_a_repair
- ADR-015: DynamoDB, SQS and S3 as the application's persistence
- test_acceptance_can_build_no_publisher_and_no_reporter
- support/mappings.py
- _crash_naming_the_attempt
- test_check_image_present_reads_the_result_protocol_label
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-017: Jira Story attachments as multimodal agent input
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- ADR-024: Platform-owned test result capture
- acceptance/catalog.py
- retry_delay_seconds
- build_sandbox_manager
- test_a_failed_refresh_never_shrinks_the_known_host_addresses
- test_a_handler_that_swallows_the_shutdown_cancel_is_never_completed
- test_an_overtaken_last_attempt_resumes_the_recorded_attempt
- reference_sources.yaml
- Architecture documentation
- ADR-013-multi-repository-fan-out.md
- ADR-019: Live PAT repository resolution
- ADR-020: Repository registry removed
- ADR-022: Same-PR review revisions triggered by a Jira comment
- S2114 deployment readiness report
- address_is_public
- TypedJira
- local/.terraform.lock.hcl
- webhook-ingress/.terraform.lock.hcl
- install-uv-macos.sh
- seccomp_profile.NOTICE.md
- sample_service/README.md
- ai-code-change-agent

## God Nodes (most connected - your core abstractions)
1. `Table` - 257 edges
2. `Settings` - 255 edges
3. `ArtifactScope` - 182 edges
4. `FileChange` - 163 edges
5. `DependencyPolicyError` - 156 edges
6. `CodeChangeAttempt` - 150 edges
7. `CodeChangeSteps` - 143 edges
8. `make_rig()` - 139 edges
9. `Job` - 131 edges
10. `ArtifactKind` - 126 edges

## Surprising Connections (you probably didn't know these)
- `Decision` --references--> `CodingAgent`  [INFERRED]
  docs/decisions/ADR-012-llm-usage-and-cost-ledger.md → src/ai_code_change_agent/agents/coding/agent.py
- `Optional: investigate a website the issue names` --references--> `browser_login()`  [INFERRED]
  docs/PROJECT-FLOW.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `20. Combined Python + browser boundary review (policy changes)` --references--> `browser_login()`  [INFERRED]
  docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `8. Security architecture` --references--> `search_docs()`  [INFERRED]
  docs/architecture/HLD.md → src/ai_code_change_agent/agents/coding/tools.py
- `12.1 Fields` --references--> `search_docs()`  [INFERRED]
  docs/architecture/LLD.md → src/ai_code_change_agent/agents/coding/tools.py

## Import Cycles
- None detected.

## Communities (411 total, 84 thin omitted)

### Community 0 - "orchestration/intake.py"
Cohesion: 0.02
Nodes (80): 3.3 Intake job (`code_change.intake`), 3.4 Repository resolution (live, PAT-authorised; no model), 3. Jira intake, check_repositories(), RefusedError, repository_mappings(), require_loopback(), resolve_declared() (+72 more)

### Community 1 - "CodeChangeAttempt"
Cohesion: 0.03
Nodes (68): 5.1 Unit of work, Decision, AttemptListing, ChangeUnitOfWork, CodeChangeService, retry_concurrent(), actor_allowed(), _approval_payload() (+60 more)

### Community 2 - "test_multirepo.py"
Cohesion: 0.04
Nodes (113): 11.5 Multi-repository parent and child, ChildStatus, ParentStatus, ReportClaim, ReportState, CommentResult, test_children_resumed_after_their_gates_finish_the_parent_once(), declare() (+105 more)

### Community 3 - "validation/schemas.py"
Cohesion: 0.02
Nodes (86): 7.4.5 Platform test result capture, Decision, storable_text(), CommandBlockedError, ApprovedCommand, CommandResult, CommandStatus, ResultCapture (+78 more)

### Community 4 - "typing"
Cohesion: 0.03
Nodes (26): BrowserProvider, _from_doc(), Rates, _rates(), JobLeaseReader, _LeaseLost, _ShutdownCancelled, AttemptGetter (+18 more)

### Community 5 - "DependencyPolicyError"
Cohesion: 0.03
Nodes (86): canonical_json(), PythonDependencyToolchain, compact_inventory(), failed_inventory(), InventoryNotice, InventoryReader, load_ini(), ManifestRecord (+78 more)

### Community 6 - "CodeChangeSteps"
Cohesion: 0.04
Nodes (25): 6.2 Steps (`orchestration/steps.py`), load_verified(), sha256_hex(), store_model(), StoredArtifact, WorkflowPreconditionError, AutomaticDecisionDoc, _blocked_stage() (+17 more)

### Community 7 - "dynamodb/__init__.py"
Cohesion: 0.03
Nodes (32): 4.4 Conditional writes, `row_version` and transactions, Classified, classify(), _classify_cancellation(), DocumentTooLargeError, _Kind, resolve_failure(), RetryPolicy (+24 more)

### Community 8 - "test_coding_agent.py"
Cohesion: 0.05
Nodes (69): main(), AgentRunError, CodingAgent, CodingAgentConfig, StoryAttachment, transient_cause(), png(), call() (+61 more)

### Community 9 - "test_workspace_limits.py"
Cohesion: 0.03
Nodes (57): WorkspaceDiskSpaceLowError, WorkspaceFileCountError, WorkspaceLimitError, ContainerLimits, kill(), evaluate(), _in_monitor_thread(), body() (+49 more)

### Community 10 - "workspaces/models.py"
Cohesion: 0.04
Nodes (39): Future worker deployment (proposed, not implemented), 7.8 Execution adapters, ProtectedPathError, WorkspaceError, WorkspaceExistsError, WorkspaceNotFoundError, ChangeLimits, CleanupResult (+31 more)

### Community 11 - "Table"
Cohesion: 0.05
Nodes (81): JobStatus, Table, attempt_at_plan_approval(), calls(), collection(), seed_request(), service(), test_a_base_commit_change_is_refused() (+73 more)

### Community 12 - "agent.py"
Cohesion: 0.03
Nodes (47): _part_size(), task_message(), StoryAttachmentNote, count_tokens(), media_block(), summarization_token_counter(), document_name(), jpeg() (+39 more)

### Community 13 - "publisher.py"
Cohesion: 0.04
Nodes (38): 8. GitHub integration, ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope), DeliveryError, DeliveryPublisher (+30 more)

### Community 14 - "DockerWorkspaceRuntime"
Cohesion: 0.05
Nodes (35): 7.7 Workspace limits, meta.json and the reaper, WorkspaceRuntimeError, OwnershipReader, ReapPolicy, DockerWorkspaceRuntime, finish(), kill(), _empty_directory() (+27 more)

### Community 15 - "revision.py"
Cohesion: 0.04
Nodes (25): 6.2.1 Review revision job (`code_change.revise`, ADR-022), CommentReader, PullRequestReader, RevisionConflictError, RevisionStore, can_transition(), newest_delivered(), predecessors() (+17 more)

### Community 16 - "pathlib"
Cohesion: 0.03
Nodes (31): quarantine_removable(), _labels(), dependency_args(), docker_client_env(), _feed(), ProcessRunner, StdinProcessRunner, _bundled_plugins() (+23 more)

### Community 17 - "test_pipeline_floci.py"
Cohesion: 0.04
Nodes (57): build_change_service(), docker(), _empty_bucket(), pytest_collection_modifyitems(), Resources, KillOnFirstCall, main(), all_s3_objects() (+49 more)

### Community 18 - "FileChange"
Cohesion: 0.06
Nodes (75): Platform test result capture (ADR-024), FileChange, changeset(), ChangesetDocument, Decision, _docker(), docker_ready(), _left() (+67 more)

### Community 19 - "Coordinator"
Cohesion: 0.04
Nodes (20): 5.6 Job kinds, 8.5 Dead jobs: every DEAD path runs the job kind's hook, _blocked_report(), ChildContext, Coordinator, MultiRepoBlockedError, parent_report_id(), UpstreamContract (+12 more)

### Community 20 - "test_agent_tools.py"
Cohesion: 0.06
Nodes (71): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+63 more)

### Community 21 - "ProcessResult"
Cohesion: 0.07
Nodes (64): ProcessResult, answer(), honest_response(), _launcher(), launcher_module(), payload(), FakeRunner, test_a_validation_command_growing_past_the_limit_is_killed_by_name() (+56 more)

### Community 22 - "BaselineError"
Cohesion: 0.05
Nodes (29): BaselineReaders, ProviderRepository, RepositoryBaselineReader, VerifiedBaseline, BaselineError, BaselineFile, BaselineSource, TargetBaselineProvider (+21 more)

### Community 23 - "CheckStatus"
Cohesion: 0.05
Nodes (57): 7.4.3 Repair eligibility and routing, 7.4.4 Jira wording, 7.4.6 Source coverage, 7.4 Validation, 2. Failure: `validation_failed` with `plan_scope: outside the approved plan: <test file>`, is_protected(), is_test_harness_control(), plan_test_path() (+49 more)

### Community 24 - "json"
Cohesion: 0.04
Nodes (41): _document(), run_github(), _text(), _verify(), _verify_owners(), build_github_credentials(), GitHubAuthError, GitHubCredentials (+33 more)

### Community 25 - "change_store.py"
Cohesion: 0.05
Nodes (44): _approval(), _attempt(), DynamoChangeUnitOfWork, _encode_target(), _listing(), _opt_int(), _opt_str(), _opt_uuid() (+36 more)

### Community 26 - "MemoryChanges"
Cohesion: 0.05
Nodes (41): AttemptRecovery, _uuid(), intake_report_id(), MemoryChanges, MemoryReportStore, assigned(), LosingRaces, Sleeps (+33 more)

### Community 27 - "ListBaseline"
Cohesion: 0.06
Nodes (60): claimed(), JobClaim, WorkspaceStatus, baseline(), created(), ListBaseline, make_runtime(), spec() (+52 more)

### Community 28 - "ValidationReport"
Cohesion: 0.05
Nodes (52): 7.4.2 Outcomes and aggregation, _check_detail(), error_head(), _failed_commands(), failing_tests(), failure_fingerprint(), is_actionable(), _names() (+44 more)

### Community 29 - "test_outcome_classification.py"
Cohesion: 0.06
Nodes (75): _artifacts(), chk(), classify_captured(), classify_run(), _input(), _old_report(), _pytest_result(), rec() (+67 more)

### Community 30 - "test_execution_adapters.py"
Cohesion: 0.06
Nodes (50): 7.1 Image, 7.2 Agent sandbox (one per phase), 7.3 Workspace baseline (no git clone), 7.5 Dependency provisioning and egress proxy, 7.6 Cleanup, 7. Docker execution, CommandSpec, Indexing (+42 more)

### Community 31 - "JobFailedError"
Cohesion: 0.07
Nodes (40): JobFailedError, IntakeHandler, live_resolver(), RepositoryJira, FakeMappings, FakeJira, NoRepositoryJira, UnregisteredRepositoryJira (+32 more)

### Community 32 - "Outcome"
Cohesion: 0.07
Nodes (45): 3.2 Dedupe and enqueue (one transaction), DeliveryIdReused, Outcome, PersistenceError, ProcessingStatus, ReceivedDelivery, encode_epoch_seconds(), issue_guard() (+37 more)

### Community 33 - "deploy_webhook_lambda_floci.py"
Cohesion: 0.05
Nodes (45): _code(), delete(), deploy(), DeployError, _ensure_api(), _ensure_function(), _ensure_role(), find_api_ids() (+37 more)

### Community 34 - "pytest"
Cohesion: 0.06
Nodes (59): discover_repository_dependencies(), discover_dependencies_from_files(), DirectoryBaseline, base(), test_a_fifo_in_a_tree_never_blocks_a_read_or_a_write(), test_create_never_overwrites_and_modify_needs_an_existing_file(), test_directory_baseline_refuses_symlinks_and_oversize_trees(), test_directory_baseline_streams_files_and_skips_git() (+51 more)

### Community 35 - "test_dependency_preparer.py"
Cohesion: 0.07
Nodes (55): WheelVerification, PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files() (+47 more)

### Community 36 - "make_rig"
Cohesion: 0.07
Nodes (50): FakeReporter, FakeSandbox, FakeSandboxes, make_rig(), _container(), durable(), FakePreparer, kinds() (+42 more)

### Community 37 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (53): 7.8.1 Sandbox acceptance and execution image identity, _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options() (+45 more)

### Community 38 - "steps.py"
Cohesion: 0.04
Nodes (30): DeliveryManifest, branch_name(), commit_message(), build_pull_request(), not_validated_line(), _option_labels(), pull_request_title(), _result() (+22 more)

### Community 39 - "run_launcher"
Cohesion: 0.08
Nodes (59): LauncherRun, run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away(), test_a_test_error_is_recorded_as_error() (+51 more)

### Community 40 - "re"
Cohesion: 0.04
Nodes (28): main(), ErrorCode, _changes_state(), _fixed_point(), _host_of(), _key_names(), _LoginGrant, main() (+20 more)

### Community 41 - "test_run_issue.py"
Cohesion: 0.06
Nodes (41): check_environment(), gh_check(), issue_status(), main(), send(), _adf(), _Artifacts, _failed() (+33 more)

### Community 42 - "test_session.py"
Cohesion: 0.08
Nodes (55): BrowserSessionError, test_a_network_listing_failure_fails_the_session_closed(), test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash(), test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy(), test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails(), test_session_ids_are_96_bits_and_tmpfs_is_nodev(), test_the_session_passes_only_this_jobs_targets_to_the_proxy_container(), test_a_failed_gateway_helper_is_removed_by_the_cleanup() (+47 more)

### Community 43 - "DynamoSqsJobQueue"
Cohesion: 0.07
Nodes (18): encode_timestamp(), _code(), _Duplicate, DynamoSqsJobQueue, _ids(), _job_id(), job_id_of_message(), _owned_by() (+10 more)

### Community 44 - "httpx"
Cohesion: 0.07
Nodes (42): classify(), GitHubRateLimitedError, _int_header(), RateLimit, requests_left(), response_message(), client(), handle() (+34 more)

### Community 45 - "test_baseline_reader.py"
Cohesion: 0.08
Nodes (57): blob_bytes(), commit(), git(), reader_rig(), ReaderRig, add_member(), run(), copy_all() (+49 more)

### Community 46 - "test_login_adapter.py"
Cohesion: 0.09
Nodes (57): BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession, new_scope(), opened(), Opened (+49 more)

### Community 47 - "test_workspace_reaper.py"
Cohesion: 0.07
Nodes (39): JobLease, decide(), Evidence, LeaseState, OwnerState, ReapDecision, StoreOwnershipReader, Attempts (+31 more)

### Community 48 - "test_dependency_inventory.py"
Cohesion: 0.08
Nodes (62): LockfileRecord, _bytes(), _codes(), _config(), _dump(), _excluded(), inventory_dependency_files(), _lock() (+54 more)

### Community 49 - "attachments.py"
Cohesion: 0.05
Nodes (41): media_tokens(), _note(), Budget, Candidate, check_content(), check_metadata(), context_budget_reason(), _dictionary_top_level() (+33 more)

### Community 50 - "test_credentials.py"
Cohesion: 0.10
Nodes (58): load_credentials(), code_of(), doc(), entry(), load_doc(), test_a_directory_instead_of_a_file_is_refused(), test_a_duplicate_host_inside_one_entry_is_refused(), test_a_fifo_is_not_a_regular_file() (+50 more)

### Community 51 - "S3ArtifactStore"
Cohesion: 0.06
Nodes (27): S3ArtifactStore, S3StorageError, aws(), backdoor(), bucket(), _keys(), _prefix(), store() (+19 more)

### Community 52 - "receive.py"
Cohesion: 0.06
Nodes (41): 2.1 Webhook Lambda (`ingress`), 3.1 Webhook verification (Lambda), adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor, CommentEvent (+33 more)

### Community 53 - "StepResult"
Cohesion: 0.06
Nodes (35): 6.1 LangGraph workflow graph, build_graph(), checked_thread_id(), StepResult, CheckpointExpiredError, _config(), WorkflowRunner, test_the_runner_starts_on_one_saver_and_resumes_on_another() (+27 more)

### Community 54 - "keys.py"
Cohesion: 0.08
Nodes (43): ReportClaim, ReportRecord, encode_uuid(), DynamoJiraReportStore, _record(), _Refused, _ts(), active_attempt_guard() (+35 more)

### Community 55 - "test_browser_e2e_local.py"
Cohesion: 0.10
Nodes (43): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), _requirements(), rig_with(), run_agent() (+35 more)

### Community 56 - "ChangeOp"
Cohesion: 0.08
Nodes (43): TaskOptions, ChangeOp, TaskOption, _added_cases(), _bindings(), changeset_violations(), _collect(), visit() (+35 more)

### Community 57 - "DestinationPolicy"
Cohesion: 0.06
Nodes (34): 13. Official documentation checked (and what it changed), _browser_policy(), canonical_host(), DestinationPolicy, _embedded_ipv4(), endpoint_denials(), is_private(), parse_ip() (+26 more)

### Community 58 - "targets.py"
Cohesion: 0.07
Nodes (52): StoryBrowserTarget, story_of(), BrowserTarget, extract_targets(), _label_before(), Outcome, _rank(), _redacted() (+44 more)

### Community 59 - "_Scanner"
Cohesion: 0.07
Nodes (15): ExcludedPath, _Facts, _join(), _load_json(), _load_toml(), _manifest_root(), _manifest_type(), _parent() (+7 more)

### Community 60 - "test_source_coverage.py"
Cohesion: 0.10
Nodes (49): runs_tests(), answer(), on_run(), run(), run_cli(), answer(), coverage(), delete() (+41 more)

### Community 61 - "worker_app"
Cohesion: 0.06
Nodes (27): 8.2 Flows, AWS services (DynamoDB, SQS, S3), build_artifact_service(), build_github_policy(), build_job_queue(), build_usage_store(), require_tables(), worker_app() (+19 more)

### Community 62 - "test_slice5_security_fixes.py"
Cohesion: 0.06
Nodes (41): secret_variants(), driver(), test_a_long_encoded_form_cut_at_the_limit_leaves_no_prefix(), test_a_malformed_request_url_is_aborted(), test_console_text_is_kept_long_enough_to_scrub_a_long_encoded_form(), test_the_runner_scrubs_each_encoded_form_from_output(), decide(), driver_with_context() (+33 more)

### Community 63 - "test_browser_e2e_offline.py"
Cohesion: 0.08
Nodes (37): credentials_file(), anthropic_over_fake_http(), image_sha(), passwords(), RealPlanner, scope_of(), status(), store() (+29 more)

### Community 64 - "ChangeConflictError"
Cohesion: 0.06
Nodes (29): ChangeConflictError, ConcurrentModificationError, _attempt_refused(), failure(), DynamoChangeStore, attempt(), request(), count_calls() (+21 more)

### Community 65 - "StoryContext"
Cohesion: 0.07
Nodes (38): 7.4.7 Jira task options and unvalidated delivery, Revision slots (2026-12-08), Review revisions (ADR-022), _without(), MultiRepoBrief, StoryContext, _attachments_text(), _browser_block() (+30 more)

### Community 66 - "uuid"
Cohesion: 0.11
Nodes (36): ArtifactScope, FailingArtifacts, artifacts(), att(), collector(), issue(), limits(), manifest() (+28 more)

### Community 67 - "DynamoMultiRepoStore"
Cohesion: 0.10
Nodes (29): parent(), _child(), _child_values(), DynamoMultiRepoStore, _in(), _opt_str(), _Refused, _str() (+21 more)

### Community 68 - "workspaces/errors.py"
Cohesion: 0.06
Nodes (21): _exact(), wrapper(), _has_exact_case(), _as_list(), _requirements(), InvalidChangeError, UnsafePathError, UnsupportedEntryError (+13 more)

### Community 69 - "preflight"
Cohesion: 0.08
Nodes (34): attachment_preview(), preflight(), _configured(), ProviderRepositoryState, RepositoryAccessError, _NoToken, test_run_issue_preflight_prints_the_live_fix_without_registering(), _denied() (+26 more)

### Community 70 - "publish_rig"
Cohesion: 0.09
Nodes (45): DeliveryTarget, Fault, publish_rig(), base_request(), NoNetwork, posts(), target(), test_a_branch_that_exists_with_another_commit_is_never_overwritten() (+37 more)

### Community 71 - "MonkeyPatch"
Cohesion: 0.06
Nodes (30): FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue(), test_a_reason_that_is_empty_multi_line_or_too_long_is_refused() (+22 more)

### Community 72 - "jira/errors.py"
Cohesion: 0.08
Nodes (19): Flow, run(), JiraAuthenticationError, JiraIntegrationError, JiraInvalidIssueReferenceError, JiraIssueNotFoundError, JiraPermissionError, JiraRateLimitError (+11 more)

### Community 73 - "test_lambda_handler.py"
Cohesion: 0.12
Nodes (45): http_api_event(), post(), headers(), call(), error_code(), _Exploding, _malformed(), _NoEncode (+37 more)

### Community 74 - "ArtifactKind"
Cohesion: 0.09
Nodes (38): ArtifactRedactionError, ArtifactTooLargeError, ArtifactKind, redact_text(), ArtifactService, prepare_for_storage(), EvidenceStoreError, test_the_per_attempt_quota_applies_through_the_service() (+30 more)

### Community 75 - "GitHubTokenAuth"
Cohesion: 0.06
Nodes (24): GitHubTokenAuth, GitHubRequestBudgetError, http_date_epoch(), job_grants(), _body(), credential(), _error(), _forbidden() (+16 more)

### Community 76 - "test_intake_resolution.py"
Cohesion: 0.07
Nodes (29): annotations(), mappings_of(), repo_state(), ScriptedAccess, selected(), mapping_item(), test_a_blocked_multi_repository_intake_is_reported_once(), get_issue() (+21 more)

### Community 77 - "MetadataVerifier"
Cohesion: 0.07
Nodes (30): attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier, published_hashes(), trust_context(), fetcher(), json_page() (+22 more)

### Community 78 - "fake_github.py"
Cohesion: 0.08
Nodes (33): DeliveryOutcome, commit_identity(), later_policy(), _no_sleep(), pat_auth(), single_owner(), PublishRig, commits() (+25 more)

### Community 79 - "test_lambda_package.py"
Cohesion: 0.08
Nodes (36): application_files(), archive_contents(), build_package(), check_no_secret_names(), collect_site_files(), _install_dependencies(), main(), module_closure() (+28 more)

### Community 80 - "browser/test_evidence.py"
Cohesion: 0.08
Nodes (37): _check_pixel_stream(), _check_png(), _chunk_length_ok(), _one_line(), safe_page_url(), safe_title(), ScreenshotInvalidError, StoredEvidence (+29 more)

### Community 81 - "test_review_fixes.py"
Cohesion: 0.08
Nodes (40): _body_length(), parse_request(), a_sink(), big(), Captures, chunk(), crafted_png(), new_scope() (+32 more)

### Community 82 - "delivered"
Cohesion: 0.09
Nodes (42): delivered(), paused_at_final(), test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused(), test_a_comment_whose_author_differs_from_the_signed_event_is_refused(), test_a_crash_after_the_attempt_started_resumes_it_and_never_starts_another(), test_a_dead_job_after_the_attempt_started_ends_and_reports_it(), test_a_deleted_or_invisible_comment_is_refused() (+34 more)

### Community 83 - "DockerDependencyPreparer"
Cohesion: 0.07
Nodes (16): Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Supply chain, Workspace cleanup is a different mechanism, LockedPackage, _reap_dependency_orphans() (+8 more)

### Community 84 - "recorded_prs"
Cohesion: 0.07
Nodes (32): build_event(), check_story(), serialize(), draft_pr_lines(), final_lines(), Plan, recorded_prs(), RecordedPr (+24 more)

### Community 85 - "test_proxy_ready_gate.py"
Cohesion: 0.08
Nodes (27): BrowserProxy, host_name_addresses(), HostAddresses, HostLookupError, main(), fake_dns(), make_proxy(), make() (+19 more)

### Community 86 - "usage_store.py"
Cohesion: 0.07
Nodes (28): AttemptPointers, decode_decimal(), encode_decimal(), _AlreadyRecorded, _AttemptInfo, _bool(), _cost_text(), DynamoUsageStore (+20 more)

### Community 87 - "DockerSandbox"
Cohesion: 0.05
Nodes (21): 6.5 Model providers, 6.7 Tracing, 6. Agent orchestration, Known live-provider limits (not verified live), Multimodal Jira attachments (design), Not in scope, Provider representation, Security boundaries (unchanged or added) (+13 more)

### Community 88 - "LocalFilesystemArtifactStore"
Cohesion: 0.08
Nodes (22): ArtifactStorageError, encode_meta(), LocalFilesystemArtifactStore, _private_dir(), _read_file(), _write_new(), artifacts(), artifacts() (+14 more)

### Community 89 - "ArtifactMeta"
Cohesion: 0.09
Nodes (6): ArtifactMeta, ArtifactStore, S3Backdoor, TestS3StoreContract, ArtifactBackdoor, ArtifactStoreContract

### Community 90 - "ImplementationPlan"
Cohesion: 0.06
Nodes (26): 4.7 Checkpoints and S3 offload, 6.4 The Deep Agent, 9.4 Configuration (approved), Compatibility test, Failure policy, Reason codes (prompt and Jira report show the code as is), AgentRunUsage, ImplementationPlan (+18 more)

### Community 91 - "collector.py"
Cohesion: 0.06
Nodes (17): ArtifactError, ArtifactIntegrityError, ArtifactNotFoundError, ArtifactSecretError, ScopedArtifacts, AttachmentCollector, AttachmentInput, _list() (+9 more)

### Community 92 - "dynamo.py"
Cohesion: 0.07
Nodes (26): resources(), pytest_collection_modifyitems(), _count(), handler(), _items(), _settings(), test_a_signed_webhook_is_one_dynamodb_transaction(), test_the_worker_app_enters_and_exits_cleanly_against_floci() (+18 more)

### Community 93 - "BrowserSession"
Cohesion: 0.15
Nodes (40): BrowserCommandError, BrowserSession, connect_via_proxy(), exec_in(), _hits(), _login(), proxy_log(), test_a_browser_crash_is_reported_and_cleaned_up() (+32 more)

### Community 94 - "test_revision_dynamo.py"
Cohesion: 0.09
Nodes (34): 4.1 Tables, 4.2 Index usage, 4.3 Entities and key patterns, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, revision() (+26 more)

### Community 95 - "ConfigurationError"
Cohesion: 0.07
Nodes (30): build_dependency_preparer(), dependency_root(), _image(), _release_enforced(), _release_manifest(), require_execution_image(), _require_image_identity(), _require_release_identity() (+22 more)

### Community 96 - "PlaywrightDriver"
Cohesion: 0.07
Nodes (11): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision, 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), redact(), _cookie_domain_matches(), PlaywrightDriver (+3 more)

### Community 97 - "credentials.py"
Cohesion: 0.08
Nodes (18): Credential, CredentialError, CredentialStore, _host(), _parse(), _ports(), _text(), BrowserEvidenceContext (+10 more)

### Community 98 - "test_llm_provider.py"
Cohesion: 0.09
Nodes (33): require_worker_environment(), _build(), build_chat_model(), _floci_bedrock(), bedrock(), floci_bedrock(), s(), test_an_empty_bedrock_endpoint_means_real_bedrock() (+25 more)

### Community 99 - "test_result_capture.py"
Cohesion: 0.10
Nodes (42): extract_frame(), output(), _remove_frames(), _strip_partial_header(), node_hash(), _base(), _focus(), _node() (+34 more)

### Community 100 - "make_client"
Cohesion: 0.09
Nodes (30): make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected(), test_non_object_json_rejected() (+22 more)

### Community 101 - "test_revision_slots.py"
Cohesion: 0.10
Nodes (35): before_start(), _overlapped(), start_attempt(), _set(), test_a_change_before_the_agent_starts_runs_no_model_and_spends_no_slot(), test_a_crash_before_the_record_names_its_attempt_adopts_that_attempt(), test_a_dead_job_before_the_agent_releases_the_reservation_once(), test_a_duplicate_job_of_a_refused_revision_changes_nothing() (+27 more)

### Community 102 - "Rejection"
Cohesion: 0.10
Nodes (39): Rejection, gif(), _cand(), _cand(), _check(), _limits(), test_8000_pixels_per_side_is_the_inclusive_limit(), test_a_truncated_or_pointerless_pdf_is_corrupt() (+31 more)

### Community 103 - "FakeGitHub"
Cohesion: 0.10
Nodes (6): forward_head(), is_upgrade(), Request, FakeGitHub, _connect(), _timeout()

### Community 104 - "source_coverage.py"
Cohesion: 0.08
Nodes (25): _python_tree(), _ancestors(), _beside(), classify(), _computed_import(), evaluate(), Evidence, import_targets() (+17 more)

### Community 105 - "config.py"
Cohesion: 0.05
Nodes (14): add_acceptance_parser(), add_github_parser(), build_parser(), add_mappings_parser(), add_parsers(), _reason(), _DuplicateKeyError, _local_endpoint() (+6 more)

### Community 106 - "env_contract.py"
Cohesion: 0.09
Nodes (21): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+13 more)

### Community 107 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 108 - "Settings"
Cohesion: 0.07
Nodes (13): 9. Durable Jira reporting, _load_settings(), build_jira_reader(), build_jira_reporter(), _jira_authenticator(), _create_checkout_storage_parent(), repository_root(), resolve_path_setting() (+5 more)

### Community 109 - "lambda_handler.py"
Cohesion: 0.07
Nodes (28): 1.1 Package tree, 1.2 Entry points, 1. Repository and module architecture, ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API, Consequences, Context, Decision, Rejected alternatives (+20 more)

### Community 110 - "cli/mappings.py"
Cohesion: 0.12
Nodes (23): _default_store(), _run(), run_mappings(), build_repository_mappings(), RepositoryMapping, DynamoRepositoryMappingStore, MappingExistsError, _MappingKey (+15 more)

### Community 111 - "mapper.py"
Cohesion: 0.10
Nodes (35): _full_jitter(), _custom_field(), _internal_note(), _is_option(), map_attachments(), map_comment(), map_issue(), map_project() (+27 more)

### Community 112 - "test_result_capture_fix_wave2.py"
Cohesion: 0.12
Nodes (36): id_hashes(), _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check() (+28 more)

### Community 113 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (40): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+32 more)

### Community 114 - "release_manifest.py"
Cohesion: 0.07
Nodes (24): 19. Browser image release identity (implemented; approval pending until a manifest is committed), _browser_image(), _browser_manifest(), require_browser_image(), _require_browser_reference(), BrowserReleaseManifest, image_label(), _ImageManifest (+16 more)

### Community 115 - "test_proxy.py"
Cohesion: 0.11
Nodes (29): _ports(), fetch(), get(), ok(), start_server(), test_a_connect_timeout_is_a_502_not_a_hang(), test_a_long_one_way_download_is_not_cut_by_the_quiet_client_side(), test_a_name_that_resolves_to_infrastructure_is_refused() (+21 more)

### Community 116 - "test_webhook_items.py"
Cohesion: 0.07
Nodes (23): encode_json(), new_job(), NewJob, _index_keys(), projections(), schema(), test_both_tables_are_on_demand_standard_class(), test_indexes_are_sparse() (+15 more)

### Community 117 - "test_portable_paths.py"
Cohesion: 0.11
Nodes (32): find_repository_root(), ensure_private_root(), _refuse(), storage_root_diagnostic(), checkout(), make_checkout(), notes(), settings() (+24 more)

### Community 118 - "graph.py"
Cohesion: 0.12
Nodes (7): Nodes, _out(), GateState, WorkflowSteps, after(), after_validate(), WorkflowState

### Community 119 - "FakeDriver"
Cohesion: 0.14
Nodes (26): FakeDriver, one(), req(), run(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered(), test_driver_errors_keep_their_code() (+18 more)

### Community 120 - "test_collector.py"
Cohesion: 0.12
Nodes (24): JiraAttachment, artifacts(), _att(), _Broken, _collector(), _issue(), _Reader, test_a_blob_that_cannot_be_fetched_again_is_reported_not_retried_forever() (+16 more)

### Community 121 - "test_owner_preflight.py"
Cohesion: 0.11
Nodes (23): declarations_for(), safe_detail(), test_the_owner_preflight_record_is_stored_without_any_token(), Hub, repo(), test_the_live_check_uses_each_owners_own_token_and_refuses_an_unknown_owner(), coordinator(), credentials() (+15 more)

### Community 122 - "test_workflow_browser.py"
Cohesion: 0.12
Nodes (26): FakeProvider, _Port, rig_for(), status(), _StoryJira, test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result() (+18 more)

### Community 123 - "browser_tools.py"
Cohesion: 0.10
Nodes (33): 15. Slice 3: agent tools, Story targets and worker wiring (implemented), 7. Agent tools (smallest surface), Browser destinations (S2138, in progress), Browser tools in the agent (S2138 slice 3, security close-out), allowed_origins(), build_browser_tools(), browser_click(), browser_console() (+25 more)

### Community 124 - "test_delivery_and_report_retry.py"
Cohesion: 0.10
Nodes (18): recovery_for(), RetryQueue, worker_for(), automatic_rig(), failing_validation(), FailingReporter, status(), test_a_dead_hook_whose_failure_report_cannot_be_saved_is_listed_again() (+10 more)

### Community 125 - "test_errors.py"
Cohesion: 0.11
Nodes (27): assert_clean(), _Broken, cancelled(), failed(), sleeps(), Sleeps, stubbed(), test_cancellation_for_other_reasons_names_the_reason_only() (+19 more)

### Community 126 - "aws_lambda_function.webhook"
Cohesion: 0.10
Nodes (38): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role.webhook, aws_lambda_function.webhook (+30 more)

### Community 127 - "DurableJiraReporter"
Cohesion: 0.08
Nodes (4): _final(), DurableJiraReporter, JiraReportStore, _Missing

### Community 128 - "JiraIssue"
Cohesion: 0.10
Nodes (14): JiraComment, JiraCommentList, JiraCustomField, JiraIssue, JiraProject, JiraRichText, JiraUser, _Model (+6 more)

### Community 129 - "test_linux_sandbox_acceptance.py"
Cohesion: 0.14
Nodes (27): inspect(), mounts(), networks(), test_the_python_and_browser_runtimes_share_nothing(), Box, box(), _dependency_argv(), _docker() (+19 more)

### Community 130 - "test_worker.py"
Cohesion: 0.10
Nodes (28): _dead(), job(), _ok(), _retry(), _RetryAfter, _slow(), test_a_claimed_job_is_logged_with_its_attempt_and_never_its_payload(), test_a_jira_rate_limit_carries_its_retry_after_into_the_queue() (+20 more)

### Community 131 - "test_makefile.py"
Cohesion: 0.13
Nodes (30): _cli(), _parsed(), _phony(), _recipe(), _repo_make(), _targets(), test_acceptance_cleans_up_on_any_exit(), test_approval_key_prints_a_new_key_and_writes_nothing() (+22 more)

### Community 132 - "test_pytest_env.py"
Cohesion: 0.15
Nodes (31): 7.4.1 Pytest plugins, pytest_env(), install(), addopts(), async_project(), container_env(), dist(), repo() (+23 more)

### Community 133 - "test_live_repository_check.py"
Cohesion: 0.08
Nodes (19): ProfileReader, repository_uuid(), valid_default_branch(), StepDependencies, StaticProfiles, body(), _no_sleep(), no_wait_policy() (+11 more)

### Community 134 - "test_reference_hosts.py"
Cohesion: 0.11
Nodes (31): _hosts(), load_reference_sources(), ReferenceSources, test_compose_pins_the_console_to_loopback(), hop(), _public(), site(), handler() (+23 more)

### Community 135 - "test_browser_image_release_workflow.py"
Cohesion: 0.07
Nodes (28): _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux(), test_the_evidence_is_kept_even_when_a_step_fails(), test_the_image_is_built_once_and_only_in_the_publish_job() (+20 more)

### Community 136 - "TransientStepError"
Cohesion: 0.09
Nodes (26): TransientStepError, agent_error(), anthropic_status(), at_implement_model(), at_implement_store(), at_plan_jira(), at_plan_model(), at_prepare() (+18 more)

### Community 137 - "test_jira_webhook_simulator.py"
Cohesion: 0.13
Nodes (22): describe_response(), fetch_issue(), main(), printable(), _issue(), _settings(), test_a_summary_the_worker_would_block_is_refused_before_sending(), test_an_unreadable_mapping_table_sends_nothing() (+14 more)

### Community 138 - "ReportState"
Cohesion: 0.11
Nodes (24): marker(), report_text(), ReportState, Rig, test_a_200_posts_once_with_the_marker_and_settles_posted(), test_a_429_waits_retry_after_then_posts_after_checking_for_the_marker(), test_a_comment_by_someone_else_carrying_the_marker_does_not_suppress_the_report(), test_a_failed_lookup_never_posts_blindly() (+16 more)

### Community 139 - "json_response"
Cohesion: 0.15
Nodes (30): comment_payload(), comments_page(), json_response(), user(), _reader(), test_bad_comment_page_shape(), test_comment_total_cap_marks_truncation(), handler() (+22 more)

### Community 140 - "test_reference_fetcher.py"
Cohesion: 0.10
Nodes (25): fetcher(), ok(), test_a_configured_redirect_limit_is_honoured(), once(), test_a_configured_url_cap_is_enforced_and_stated_in_the_tool_description(), handler(), test_a_host_resolving_to_public_and_private_addresses_is_refused(), handler() (+17 more)

### Community 141 - "test_settings.py"
Cohesion: 0.12
Nodes (30): s(), test_a_deployed_worker_or_cli_loads_without_the_webhook_keys(), test_a_removed_write_switch_left_in_an_old_env_file_is_ignored(), test_aws_defaults_name_the_local_resources(), test_aws_resource_names_are_validated(), test_aws_settings_use_only_acca_names(), test_configured_github_outside_development_and_test_requires_a_manual_final_gate(), test_cost_settings_are_read_from_the_environment() (+22 more)

### Community 142 - "usage.py"
Cohesion: 0.09
Nodes (12): Capture, Persistence and idempotency, extract_usage(), _int(), LlmCallRecord, ReportedUsage, UsageCallbackHandler, UsageStore (+4 more)

### Community 143 - "safety.py"
Cohesion: 0.09
Nodes (16): AcceptanceCommandError, AcceptanceError, GitInfo, guard_argv(), SubprocessRunner, _git(), _place(), _primary() (+8 more)

### Community 144 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (26): classify_resolver_failure(), corporate_ca_certificates(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer() (+18 more)

### Community 146 - "hashlib"
Cohesion: 0.09
Nodes (14): encode_frame(), _fail(), id_hash(), id_key(), ids_digest(), _inside(), main(), node_hash() (+6 more)

### Community 147 - "Any"
Cohesion: 0.08
Nodes (11): _error(), _handle(), _line(), log(), run(), _send(), serve(), _stdin_reader() (+3 more)

### Community 148 - "Rig"
Cohesion: 0.14
Nodes (22): Rig, assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), run() (+14 more)

### Community 149 - "unit/test_composition.py"
Cohesion: 0.09
Nodes (18): build_workspace_reaper(), validation_engine(), workspace_reap_policy(), describe(), floci_settings(), stub_tables(), test_a_failing_workspace_reaper_does_not_abort_worker_startup(), test_intake_builds_the_dynamodb_webhook_repository_and_no_sqs_or_s3_client() (+10 more)

### Community 150 - "test_slice4_config.py"
Cohesion: 0.16
Nodes (25): build_browser_provider(), clean_environment(), settings(), test_a_credentials_file_with_wrong_permissions_stops_start_up(), test_a_credentials_path_with_dotdot_is_refused(), test_a_disabled_browser_builds_nothing_and_never_reads_the_file(), test_a_group_readable_directory_stops_start_up(), test_a_missing_credentials_file_stops_start_up() (+17 more)

### Community 151 - "test_release_enforcement.py"
Cohesion: 0.17
Nodes (21): execution_adapters(), ReleaseManifest, test_the_composition_image_map_is_python_only(), _fresh_manifest_cache(), _manifest(), _no_manifest(), Probe, _prod() (+13 more)

### Community 152 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 153 - "AttemptStatus"
Cohesion: 0.15
Nodes (24): 11.1 Request lifecycle, 11.2 Job lifecycle (`JobStatus`), 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11. State machines, AttemptStatus, latest_report(), OptionsJira (+16 more)

### Community 154 - "pipeline.py"
Cohesion: 0.18
Nodes (21): CommandResult, GateResult, GateSpec, _block(), _cases(), CommandRunner, _commands(), _ensure_work() (+13 more)

### Community 155 - "subprocess"
Cohesion: 0.10
Nodes (20): docker(), main(), default_run(), _run(), worker_running(), runtime_image(), fake_run(), test_ca_status_reports_names_and_never_contents() (+12 more)

### Community 156 - "s3_artifacts.py"
Cohesion: 0.11
Nodes (15): _mapped(), _error_code(), list_keys(), put_if_absent(), read_bounded(), S3ObjectExists, S3ObjectMissing, S3ObjectTooLarge (+7 more)

### Community 157 - "test_delivery_evidence.py"
Cohesion: 0.16
Nodes (25): captured(), honest(), automatic(), awaiting_final(), kinds(), _legacy(), on_test(), _other_attempt() (+17 more)

### Community 158 - "test_scrubbing_variants.py"
Cohesion: 0.10
Nodes (16): Browser, Cdp, Context, encoded_forms(), Log, logged_in_driver(), _new_page(), _noop() (+8 more)

### Community 159 - "unique_name"
Cohesion: 0.09
Nodes (19): 1. What is proven locally, 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary), _as_dict(), test_s3_object_lifecycle_and_presigned_get() (+11 more)

### Community 160 - "test_model_fallback.py"
Cohesion: 0.14
Nodes (19): tool(), build_fallback_model(), answer(), down(), note(), plan_answer(), provider(), respond() (+11 more)

### Community 161 - "test_checkpointer.py"
Cohesion: 0.09
Nodes (13): checkpoint_serde(), checkpoint_ttl_seconds(), dynamodb_checkpointer(), use_checkpoint_serde(), _build(), RecordingSaver, test_a_checkpoint_with_an_implementation_plan_round_trips_without_a_warning(), test_the_built_saver_uses_the_allow_listed_serializer_everywhere() (+5 more)

### Community 162 - "test_checkpointer_dynamo.py"
Cohesion: 0.12
Nodes (11): _blob_graph(), BlobState, _config(), env(), Env, _payload(), test_checkpoints_expire_after_the_configured_retention(), test_floci_enforces_the_dynamodb_item_size_limit() (+3 more)

### Community 163 - "test_agent_integration.py"
Cohesion: 0.10
Nodes (17): AgentPhase, story(), test_a_multi_repository_run_is_told_what_the_other_repositories_are_for(), test_a_single_repository_run_is_told_what_its_repository_is_for(), test_nothing_is_added_without_a_mapping(), build(), captured(), _Session (+9 more)

### Community 164 - "FakeContext"
Cohesion: 0.08
Nodes (6): FakeContext, _Loc, _LoginPage, __aenter__(), _targets(), test_a_second_submit_url_with_another_or_state_changing_query_is_refused()

### Community 165 - "test_delivery_eligibility.py"
Cohesion: 0.19
Nodes (26): _evidence(), passed(), baseline(), refusals(), _runner(), test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(), test_a_legacy_report_is_refused_first_as_missing_evidence(), test_a_legacy_report_without_evidence_is_never_deliverable() (+18 more)

### Community 166 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 167 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 168 - "test_execution_release_candidate.py"
Cohesion: 0.13
Nodes (20): _browser_runtime(), build_candidate(), CandidateError, _inspect(), _run_chrome(), browser_docker(), docker(), run() (+12 more)

### Community 169 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 170 - "CostRow"
Cohesion: 0.10
Nodes (17): CostQuery, CostRow, _line(), session_summary(), task_report(), Totals, totals(), build_coordinator() (+9 more)

### Community 171 - "DockerBrowserProvider"
Cohesion: 0.07
Nodes (7): DockerBrowserProvider, BrowserLimits, Duplex, _ProcessDuplex, Spawner, SubprocessSpawner, test_subprocess_spawner_exchanges_lines_with_a_real_process()

### Community 172 - "test_execution_image.py"
Cohesion: 0.14
Nodes (21): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_context_is_only_dockerfile_and_requirements() (+13 more)

### Community 173 - "SandboxLimits"
Cohesion: 0.12
Nodes (10): sandbox_run_argv(), SandboxLimits, SandboxManager, test_a_bundled_plugin_runs_async_tests_in_validation_and_the_sandbox(), box(), test_a_read_only_sandbox_refuses_uploads_and_reads_safely(), test_a_writable_sandbox_writes_only_inside_the_workspace(), test_identity_and_root_are_refused() (+2 more)

### Community 174 - "jira.py"
Cohesion: 0.12
Nodes (18): signature(), VerificationResult, JiraCloudSignatureVerifier, adf(), sign(), test_altered_body_mismatch(), test_malformed_signature(), test_missing_signature() (+10 more)

### Community 175 - "PriceTable"
Cohesion: 0.12
Nodes (13): bedrock_base_model(), CallCost, ModelPricing, PriceTable, TokenUsage, test_bedrock_usage_and_ids_are_understood(), test_haiku_long_prompt_pricing_counts_cache_reads_and_writes_in_the_prompt(), test_haiku_standard_pricing_at_the_100k_boundary() (+5 more)

### Community 176 - "Worker"
Cohesion: 0.12
Nodes (7): _code(), _correlation_ids(), Worker, test_a_dead_hook_cut_off_by_the_maintenance_budget_counts_as_a_failure(), test_shutdown_lets_a_short_job_finish(), test_the_dispatcher_relays_on_its_interval_and_sweeps_on_its_own(), test_the_relay_keeps_dispatching_while_jira_reporting_hangs()

### Community 177 - "to_rich_text"
Cohesion: 0.17
Nodes (24): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State, to_rich_text() (+16 more)

### Community 178 - "frame"
Cohesion: 0.19
Nodes (24): verify_run(), focus(), frame(), _baseline(), _extract(), test_1001_created_tests_and_a_600_character_id_pass(), test_a_baseline_frame_keeps_per_file_counts_ids_and_deselection(), test_a_config_change_that_deselects_more_is_blocked() (+16 more)

### Community 179 - "ast"
Cohesion: 0.10
Nodes (17): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_public_surface_is_read_only(), test_the_reporter_only_adds_a_comment() (+9 more)

### Community 180 - "test_env_scripts.py"
Cohesion: 0.25
Nodes (24): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments(), test_apply_is_idempotent() (+16 more)

### Community 181 - "environment"
Cohesion: 0.07
Nodes (29): name, FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_BIND_ADDRESS, FLOCI_SERVICES_UI_IMAGE, FLOCI_STORAGE_MODE, FLOCI_STORAGE_PERSISTENT_PATH, FLOCI_STORAGE_SERVICES_DYNAMODB_ITEM_LAYOUT (+21 more)

### Community 182 - "test_repair_cycles.py"
Cohesion: 0.19
Nodes (20): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+12 more)

### Community 183 - "python.py"
Cohesion: 0.11
Nodes (7): Execution adapters (2026-12-09), DependencyBundle, DependencyPreparer, DependencyToolchain, ExecutionAdapter, python_adapter(), ContainerToolchain

### Community 184 - "execution-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 185 - "ReferenceRefusedError"
Cohesion: 0.11
Nodes (10): ReferenceDocument, ReferenceRefusedError, HttpReferenceFetcher, _resolve(), test_a_refusal_code_with_a_newline_or_spaces_is_sanitised(), fetch(), test_every_redirect_hop_is_checked_against_the_allow_list(), test_html_with_megabytes_of_head_scripts_still_yields_its_body_text() (+2 more)

### Community 186 - "CliStores"
Cohesion: 0.13
Nodes (12): _changes(), _costs(), _jobs(), _line_buffered_output(), _report_row(), when(), _reports(), run() (+4 more)

### Community 187 - "body_bytes"
Cohesion: 0.21
Nodes (23): RejectionCode, body_bytes(), payload(), make(), reject_code(), test_content_type_must_be_json(), test_delivery_id_missing_or_malformed_rejected(), test_duplicate_delivery_is_reported_duplicate() (+15 more)

### Community 188 - "MemoryChangeStore"
Cohesion: 0.09
Nodes (4): MemoryChangeStore, MemoryChangeUow, _State, lost()

### Community 189 - "test_revision_webhook.py"
Cohesion: 0.20
Nodes (22): comment_payload(), policy(), send(), story_known(), test_a_comment_event_without_its_issue_or_comment_is_refused(), test_a_comment_in_another_project_is_out_of_scope(), test_a_comment_on_a_story_without_a_request_is_ignored(), test_a_malformed_comment_is_refused() (+14 more)

### Community 190 - "test_costs.py"
Cohesion: 0.18
Nodes (17): anthropic_message(), _error_response(), handler(), MemoryQuery, MemoryStore, result(), _scenario(), test_a_failed_call_without_streamed_usage_is_unknown_and_adds_nothing_known() (+9 more)

### Community 191 - "AI Code Change Agent: Low-Level Design"
Cohesion: 0.08
Nodes (24): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 5. Container and runtime architecture (+16 more)

### Community 192 - "test_pipeline.py"
Cohesion: 0.19
Nodes (16): checkbox_state(), h2_status(), test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), FakeRunner, git_info(), settings(), test_a_changed_owner_document_blocks_the_run() (+8 more)

### Community 193 - "test_resolver_tls_docker.py"
Cohesion: 0.15
Nodes (14): EgressViaTestNetwork, Index, Pki, _preparer(), _request(), _requirements(), _run(), test_the_coding_sandbox_has_no_network() (+6 more)

### Community 194 - "local_status.py"
Cohesion: 0.13
Nodes (14): Deployment, ngrok_command(), app_table_name(), _depths(), floci(), idle(), infra(), job_queue_name() (+6 more)

### Community 195 - "test_story_and_reporting.py"
Cohesion: 0.14
Nodes (17): acceptance_criteria(), CommentStatus, ReportOutcome, reporter(), test_a_permanent_comment_failure_is_reported_as_permanent(), test_a_retryable_comment_failure_is_reported_as_failed_not_raised(), test_acceptance_criteria_are_read_from_the_marked_section(), test_comment_post_failures_are_classified() (+9 more)

### Community 196 - "test_browser_release.py"
Cohesion: 0.22
Nodes (17): _fresh_cache(), _image_of(), _manifest(), Probe, _settings(), _start(), test_a_local_image_that_is_not_the_approved_artifact_is_refused(), test_a_manifest_edited_after_start_does_not_change_what_runs() (+9 more)

### Community 197 - "test_release_manifest.py"
Cohesion: 0.19
Nodes (17): Docker, _load(), _state(), test_a_different_image_id_is_a_mismatch(), test_a_missing_image_is_missing_and_other_docker_failures_fail_closed(), test_a_valid_manifest_names_the_immutable_reference(), test_another_platform_is_refused_even_when_the_id_and_digest_match(), test_docker_not_installed_or_hanging_fails_closed() (+9 more)

### Community 198 - "find_secrets"
Cohesion: 0.13
Nodes (8): find_secrets(), SecretFinding, host_allowed(), normalize_host(), url_refusal(), _fetchable(), _secondary(), test_idna_hosts_are_compared_in_punycode()

### Community 199 - "test_safety.py"
Cohesion: 0.18
Nodes (17): credentials_are_dummy(), inspect_safety(), _load(), _git(), _settings(), test_a_clean_loopback_checkout_may_run(), test_a_developer_profile_is_not_the_session_key(), test_a_dirty_tree_is_local_but_not_a_pass() (+9 more)

### Community 200 - "GateStatus"
Cohesion: 0.20
Nodes (21): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+13 more)

### Community 201 - "reap_orphans"
Cohesion: 0.10
Nodes (7): _docker(), _finish(), reap_orphans(), dead(), _remove(), _ro_mount(), test_runner_stderr_is_logged_as_a_size_never_as_text()

### Community 202 - "MemoryQueue"
Cohesion: 0.11
Nodes (6): FlakyQueue, HangingBeatQueue, MemoryQueue, test_a_hung_heartbeat_does_not_delay_a_job_that_finishes_in_time(), quick(), test_worker_shutdown_with_a_hung_heartbeat_stops_cleanly()

### Community 203 - "test_validation_opt_out.py"
Cohesion: 0.23
Nodes (22): _forged(), manifest_of(), opted_out(), opts(), ran_tests(), refusals(), status(), test_a_failed_or_blocked_report_still_builds_no_pull_request() (+14 more)

### Community 204 - "2.2 Worker (`worker_app`, `composition.py:517-664`)"
Cohesion: 0.11
Nodes (14): 2.2 Worker (`worker_app`, `composition.py:517-664`), 2.3 Configuration loading, 2. Composition, open_change_service(), configure_tracing(), test_staging_and_delivery_refuse_to_start_without_a_signing_key(), s(), test_agent_based_destination_with_region_and_workspace() (+6 more)

### Community 205 - "SubprocessRunner"
Cohesion: 0.13
Nodes (17): SubprocessRunner, _pairs(), _stdin(), test_a_baseline_collect_only_request_is_marked_in_the_request(), test_a_captured_test_command_runs_through_the_launcher(), test_a_child_that_never_reads_stdin_does_not_hang_the_runner(), test_an_image_without_the_launcher_fails_closed(), test_capture_changes_nothing_in_the_sandbox_hardening() (+9 more)

### Community 206 - "test_reference_search.py"
Cohesion: 0.18
Nodes (14): AnthropicDocumentSearch, FakeMessages, provider(), result_block(), test_a_billed_search_error_is_recorded_and_refused_to_the_agent(), test_a_search_error_object_is_refused(), test_official_documentation_ranks_before_registries_and_raw_sources(), test_only_https_urls_on_allowed_hosts_are_returned_with_a_timestamp() (+6 more)

### Community 207 - "test_floci_bootstrap_resources.py"
Cohesion: 0.18
Nodes (16): _delete_bucket(), _delete_queues(), _delete_tables(), _describe(), _queue_attributes(), _run(), _script_env(), _snapshot() (+8 more)

### Community 208 - "test_stored_target.py"
Cohesion: 0.17
Nodes (15): RefusingPublisher, run(), test_a_branch_pushed_by_an_earlier_delivery_run_is_still_named(), test_a_failure_after_the_branch_was_pushed_names_the_branch(), test_a_failure_before_any_branch_still_says_no_branch_exists(), test_a_grant_revoked_before_publishing_reaches_no_publisher(), test_a_grant_revoked_before_the_baseline_stops_without_a_workspace(), test_a_missing_write_permission_is_terminal_and_names_the_permission() (+7 more)

### Community 209 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.08
Nodes (25): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification, 11. LLM modes, 12. Where data lives, 13. Cost (+17 more)

### Community 210 - "test_webhook_ingress_policy.py"
Cohesion: 0.12
Nodes (14): wrapper(), retry_delay(), RetryingService, _actions(), _policy(), _statement(), test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only(), test_dynamodb_is_limited_to_the_intake_partitions() (+6 more)

### Community 211 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 212 - "_env.sh"
Cohesion: 0.15
Nodes (20): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, create_table(), ensure_table(), gsi_layout(), 60-dynamodb.sh script (+12 more)

### Community 213 - "InMemoryWebhookRepository"
Cohesion: 0.16
Nodes (16): WebhookHandler, InMemoryWebhookRepository, _FailingRepository, handler(), json_logging(), _LoopRecordingRepository, repo(), service() (+8 more)

### Community 214 - "test_browser_login_redirect_docker.py"
Cohesion: 0.14
Nodes (13): bodies(), login(), _requirements(), test_a_307_or_308_answer_to_the_login_post_never_repeats_the_password(), test_a_get_redirect_chain_to_a_state_changing_path_never_reaches_it(), test_a_redirect_of_the_login_post_to_a_state_changing_path_is_not_followed(), test_a_second_submit_button_with_a_state_changing_query_makes_it_no_login_form(), test_the_plain_login_still_signs_in_with_exactly_one_post() (+5 more)

### Community 215 - "test_verify_cli.py"
Cohesion: 0.17
Nodes (12): hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback(), test_json_output_is_one_document_without_the_token() (+4 more)

### Community 216 - "shutil"
Cohesion: 0.12
Nodes (13): docker_ready(), _docker(), docker_ready(), _requirements(), imports(), test_the_agent_package_sees_the_browser_only_through_the_port_and_the_url_rules(), test_the_browser_package_is_confined_to_the_worker_and_the_container(), test_the_code_sandbox_and_the_dependency_proxy_do_not_know_about_the_browser() (+5 more)

### Community 217 - "test_report_attachment_section.py"
Cohesion: 0.18
Nodes (12): AttachmentBundle, AttachmentNote, attachment_report_section(), _shown_type(), _Attachments, _report(), _rig(), test_an_unreadable_manifest_does_not_block_the_report() (+4 more)

### Community 218 - "_SafeRepoReader"
Cohesion: 0.12
Nodes (6): DirEntry, _dir_entry(), _is_regular_file(), _SafeRepoReader, _directory_tree(), MappingRepoReader

### Community 219 - "JiraOutcomeReporter"
Cohesion: 0.12
Nodes (7): _adf(), _adf_text(), _classify(), JiraOutcomeReporter, _retry_after(), jira_reporter(), test_adf_always_has_a_block_node_even_for_blank_text()

### Community 220 - "search_docs"
Cohesion: 0.09
Nodes (22): Amendments (2026-11-25, owner-approved), Architecture decisions (owner-approved 2026-11-25), Execution sandbox acceptance (2026-12-09), Jira task options and unvalidated delivery (2026-12-09), Local AWS emulator (2026-11-27), Persistence on DynamoDB, SQS and S3 (2026-11-27), Platform test result capture (2026-12-05), Review feedback (2026-12-04) (+14 more)

### Community 221 - "UsageTracker"
Cohesion: 0.14
Nodes (11): 6.6 Cost ledger and budget, Runaway-cost guards (any model), BudgetExceededError, BudgetGuard, stage_of(), UsageTracker, usage_tracker(), test_budget_guard_never_treats_an_unpriced_model_as_free() (+3 more)

### Community 223 - "test_private_policy.py"
Cohesion: 0.17
Nodes (17): judged(), parse_policy(), policy_for(), test_a_named_host_cannot_move_to_other_private_addresses_during_the_session(), test_a_private_address_the_issue_does_not_name_is_refused(), test_a_target_of_the_issue_may_resolve_to_any_private_form(), test_a_target_that_also_resolves_publicly_may_not_reach_private_addresses(), test_an_http_target_may_upgrade_to_https_but_not_the_reverse() (+9 more)

### Community 224 - "ResolverEgress"
Cohesion: 0.17
Nodes (9): ResolverEgress, Docker, PsDocker, test_a_missing_network_is_created_internal_and_proxy_failure_fails_closed(), test_an_empty_allow_list_is_rejected(), test_an_existing_routable_network_is_never_used(), test_only_proxies_of_dead_local_workers_are_reaped(), test_proxy_decisions() (+1 more)

### Community 225 - "CommentJira"
Cohesion: 0.16
Nodes (10): rig(), test_a_permanent_failure_is_recorded_once(), test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), test_cancel_settles_only_a_pending_report(), test_requeue_refuses_a_cancelled_report(), test_requeue_sends_only_a_permanent_failure_back_to_the_retry_index(), test_transient_rounds_are_retried_from_the_index_and_bounded() (+2 more)

### Community 226 - "test_runner_driver.py"
Cohesion: 0.10
Nodes (9): _PlaywrightError, Route, test_a_page_cannot_flood_the_model_with_a_giant_title_or_url(), test_a_popup_is_closed_but_the_main_page_is_not(), test_console_and_page_errors_are_bounded_and_cleared_by_reading(), test_only_web_schemes_are_let_through(), test_the_browser_is_read_only_no_request_that_changes_state_leaves_it(), test_an_allowed_request_records_its_origin_for_the_clear() (+1 more)

### Community 227 - "build_search_tool"
Cohesion: 0.15
Nodes (12): Multi-repository, research and cost guards (2026-11-26), build_search_tool(), ReferenceSearcher, SearchHit, SearchResult, FakeSearcher, test_a_search_error_code_with_a_newline_is_sanitised(), search() (+4 more)

### Community 228 - "Job"
Cohesion: 0.14
Nodes (4): Job, _cancelled_by(), _lost(), Tracker

### Community 229 - "test_workspace_limits_docker.py"
Cohesion: 0.22
Nodes (13): assert_hardened(), Box, box(), _docker(), docker_ready(), inspect(), make(), sandbox() (+5 more)

### Community 230 - "test_login_runner.py"
Cohesion: 0.16
Nodes (13): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), test_get_and_head_still_work_while_a_grant_is_open(), test_login_arguments_are_validated_and_errors_never_echo_values() (+5 more)

### Community 231 - "test_architecture.py"
Cohesion: 0.17
Nodes (14): files(), imports(), test_github_adapters_use_rest_only_and_keep_the_token_out_of_urls_and_processes(), test_github_writes_never_merge_force_or_touch_other_verbs(), test_no_redis_no_static_allowlist_and_no_legacy_names(), test_nothing_imports_a_sql_driver_orm_or_migration_tool(), test_only_the_anthropic_and_bedrock_providers_exist(), test_sdk_imports_are_confined() (+6 more)

### Community 232 - "test_execution_references.py"
Cohesion: 0.20
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 233 - "Configuration (environment contract)"
Cohesion: 0.10
Nodes (17): 6.1 Approval gates, Agent loop semantics, Budgets and limits, Common (all processes), Configuration (environment contract), GitHub, Jira REST, Lambda webhook intake (+9 more)

### Community 235 - "doctor.py"
Cohesion: 0.20
Nodes (10): arch_label(), ca_status(), check_docker(), check_uv(), classify_error(), find_python(), find_tool(), main() (+2 more)

### Community 236 - "test_workspace_reaper_dynamo.py"
Cohesion: 0.21
Nodes (8): ServiceAttemptStatus, StepClock, now(), test_a_completed_job_removes_and_an_unreadable_state_skips(), test_a_lease_held_by_another_worker_is_kept(), test_an_active_lease_keeps_and_an_expired_one_removes(), test_an_expired_lease_within_the_grace_is_kept(), World

### Community 237 - "Page"
Cohesion: 0.22
Nodes (16): fetch(), comment_page_items(), collect_pages(), Page, _fetcher(), fetch(), test_collects_all_pages(), test_empty_first_page() (+8 more)

### Community 238 - "test_bedrock_proxy.py"
Cohesion: 0.17
Nodes (10): _docker(), _image(), MemoryStore, Proxy, proxy(), read_file(), settings(), test_a_stream_is_translated_into_bedrock_events() (+2 more)

### Community 239 - "test_jira_attachments.py"
Cohesion: 0.17
Nodes (11): _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable(), test_download_uses_the_id_path_redirect_false_and_auth() (+3 more)

### Community 240 - "test_score.py"
Cohesion: 0.24
Nodes (15): _file_of(), parse_junit(), score_suite(), _status(), test_a_failure_and_an_error_are_recorded(), test_a_nonzero_exit_without_a_coverage_explanation_fails_the_suite(), test_a_parse_error_fails_every_junit_gate(), test_a_skip_fails_the_gate() (+7 more)

### Community 241 - "acceptance/report.py"
Cohesion: 0.19
Nodes (13): owner_authorization(), AcceptanceReport, _actual(), build_report(), _focus(), _gate(), _handoff(), _matrix() (+5 more)

### Community 242 - "build_cost_reporter"
Cohesion: 0.11
Nodes (10): Bedrock (staging and production), Bedrock through Floci (local only): provider `bedrock-floci`, Limitations, LLM API usage and cost tracking, Pricing, Provider and model, Reports, Verified run: KAN-7, 2026-11-25 (+2 more)

### Community 243 - "Local end-to-end run: one real Jira issue, one command"
Cohesion: 0.11
Nodes (19): Approvals, reports and failed jobs, Command reference, Dry run, then the real run, Duplicates, `.env` settings for a real run, Issue Summary, Jira issues, runs and results, Known limitations (+11 more)

### Community 244 - "test_sandbox_cleanup.py"
Cohesion: 0.19
Nodes (7): _PlantsEntry, _Raises, test_an_agent_created_link_or_special_file_fails_the_attempt_closed(), test_the_sandbox_and_workspace_are_cleaned_when_the_agent_raises(), test_the_sandbox_and_workspace_are_cleaned_when_the_phase_is_cancelled(), _to_implementation(), _workspaces()

### Community 245 - "check_execution_image.py"
Cohesion: 0.21
Nodes (9): build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image(), main(), resolve_image() (+1 more)

### Community 246 - "tools.py"
Cohesion: 0.19
Nodes (9): render(), build_reference_tool(), fetch_reference(), one_line(), safe_code(), safe_media_type(), ReferenceFetcher, test_one_line_and_safe_code_flatten_untrusted_values() (+1 more)

### Community 247 - "build_reference_tools"
Cohesion: 0.11
Nodes (8): ADR-011: Harness-side reference fetching for the coding agent, Alternatives, Context, Decision, Security implications, Verification (2026-11-26), build_reference_tools(), test_composition_passes_the_reference_limits_and_ranking_hosts_through()

### Community 248 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.11
Nodes (18): 1. Daily commands, 3. How to read a failed issue, 4. Issue attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-issue`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/acca revise`, ADR-022), Commit identity (+10 more)

### Community 249 - "publish"
Cohesion: 0.12
Nodes (18): BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs, publish, verify, reference, contents, packages (+10 more)

### Community 250 - "Result"
Cohesion: 0.25
Nodes (3): BrowserDriver, _dispatch(), _parse_args()

### Community 251 - "CostReporter"
Cohesion: 0.16
Nodes (6): CostReporter, run(), test_failed_task_report_prints_its_accumulated_cost(), status(), test_paused_attempts_are_not_reported_until_they_finish(), test_worker_restart_recovers_session_and_task_totals_from_persisted_records()

### Community 252 - "parse_task_options"
Cohesion: 0.26
Nodes (11): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_each_label_is_one_option(), test_missing_null_or_empty_is_no_option() (+3 more)

### Community 253 - ".run_once"
Cohesion: 0.15
Nodes (10): test_a_dead_hook_gets_the_code_and_a_failing_one_is_listed_again(), refused(), test_a_failing_on_dead_hook_never_escapes(), refused(), test_a_job_that_ends_dead_runs_its_kind_on_dead_hook_once(), on_dead(), refused(), test_a_refusal_the_store_did_not_record_as_dead_runs_no_hook() (+2 more)

### Community 254 - "._serve"
Cohesion: 0.18
Nodes (5): _close(), close_response_head(), _Flow, log(), _pipe()

### Community 255 - "Ctx"
Cohesion: 0.14
Nodes (6): FakePullRequests, RecordingReporter, Ctx, _failing_release(), _refused_start(), test_a_refusal_after_the_claim_releases_the_slot()

### Community 256 - "test_settings_docs.py"
Cohesion: 0.21
Nodes (13): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_exactly_the_settings_once_each(), test_env_example_marks_exactly_the_secret_settings_as_secret() (+5 more)

### Community 257 - "_approver"
Cohesion: 0.15
Nodes (7): 6.3 Approvals, _actor(), _approver(), ApproverIdentityError, caller_arn(), CallerIdentityError, test_floci_sts_get_caller_identity()

### Community 258 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (17): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Behaviour before this ADR (C2), Context, Decision, Hardening and verified behaviour (2026-11-26), Implemented form (+9 more)

### Community 259 - "S2138: dynamic browser access (architecture)"
Cohesion: 0.12
Nodes (17): 10. Downloads and uploads, 11. Events, 12. Limitations (stated up front), 14. Slice 2: the browser runtime (implemented and verified on real Docker), 16. Security close-out (read-only browsing and denied host addresses), 18. AWS deployment notes (browser), 1. Goal and non-goals, 20. Combined Python + browser boundary review (policy changes) (+9 more)

### Community 260 - "with"
Cohesion: 0.15
Nodes (17): ACCA_IMAGE_PIN_SOURCE, GITHUB_TOKEN, steps, env, id, if, name, run (+9 more)

### Community 261 - "with"
Cohesion: 0.15
Nodes (17): ACCA_IMAGE_PIN_SOURCE, GITHUB_TOKEN, steps, env, id, if, name, run (+9 more)

### Community 262 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 263 - "test_dependency_bundle_docker.py"
Cohesion: 0.21
Nodes (9): validate_requests(), _ok(), preparer(), _requirements(), sandbox(), sandbox_without_bundle(), test_projects_with_very_large_index_pages_are_verified(), test_real_bundle_offline_install_cache_and_tamper_rejection() (+1 more)

### Community 264 - "test_e2e_support.py"
Cohesion: 0.18
Nodes (7): e2e_ready(), skip_reason(), _docker(), ready(), test_a_live_sandbox_is_a_skip_with_a_reason(), test_everything_ready_means_no_skip(), test_missing_prerequisites_are_skips_with_a_reason()

### Community 265 - "_case_sets"
Cohesion: 0.17
Nodes (8): _argvalues(), _bindings_by_name(), _case_sets(), add(), visit(), _count(), _shown(), _single_value()

### Community 266 - "linux-sandbox-acceptance.yml"
Cohesion: 0.12
Nodes (15): runs-on, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run, jobs (+7 more)

### Community 267 - "test_validation_comment_lines.py"
Cohesion: 0.23
Nodes (11): validation_detail(), cmd(), report(), test_a_legacy_record_without_an_outcome_is_listed_as_before(), test_a_possible_secret_in_a_detail_is_withheld(), test_every_blocking_code_has_a_short_hint(), test_failed_blocked_and_skipped_results_have_distinct_labels(), test_nothing_that_did_not_pass_means_no_detail() (+3 more)

### Community 268 - "main"
Cohesion: 0.19
Nodes (7): run_acceptance(), main(), run(), _report(), test_a_blocked_report_exits_1(), test_acceptance_without_a_command_exits_2(), test_local_exits_0_only_for_technical_approval()

### Community 269 - "aws/__init__.py"
Cohesion: 0.17
Nodes (6): test_application_clients_list_tables_on_floci(), _clients(), _require_floci(), test_bootstrapped_floci_stays_on_loopback_and_round_trips(), _ttl(), floci_reachable()

### Community 270 - "test_command_policy.py"
Cohesion: 0.26
Nodes (13): check(), test_allowed_commands(), test_bad_cwd(), test_cross_family_executables_are_rejected(), test_cwd_ok(), test_denied_commands(), test_empty_argv(), test_environment_is_allow_listed() (+5 more)

### Community 271 - "JobRetryableError"
Cohesion: 0.19
Nodes (7): 6.2 Refusal, retry and failure paths, 6. End-to-end workflow, 5.4 Retries and failure, Failure, retry and idempotency, JobRetryableError, DeliveryOutcomeUnknownError, FailureReportError

### Community 272 - "Getting started: setup and run"
Cohesion: 0.13
Nodes (15): 10. Local POC demo on Floci, 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create an issue (+7 more)

### Community 273 - "steps"
Cohesion: 0.13
Nodes (15): steps, ACCA_IMAGE_PIN_SOURCE, ACCA_REQUIRE_DOCKER, env, if, name, run, uses (+7 more)

### Community 274 - "test_crash_recovery.py"
Cohesion: 0.30
Nodes (8): entries(), recover(), root(), run_worker(), test_a_crash_after_publication_is_reused_after_verification(), test_a_crash_before_publication_leaves_nothing_usable(), test_a_crashed_partial_bundle_never_verifies_as_a_cache_entry(), test_two_worker_processes_prepare_the_same_set_concurrently()

### Community 275 - "._generate"
Cohesion: 0.15
Nodes (3): _bedrock_error(), _generate(), _generate()

### Community 276 - "test_attachments_s3.py"
Cohesion: 0.24
Nodes (8): artifacts(), _blob_key(), _blobs(), _issue(), Reader, test_a_missing_or_wrong_blob_is_fetched_again_once(), test_a_second_phase_reloads_the_manifest_with_zero_downloads(), test_twins_are_stored_once_and_the_distinct_pdf_is_kept()

### Community 277 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 278 - "Multi-repository issues"
Cohesion: 0.15
Nodes (13): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent issue), Lifecycle (+5 more)

### Community 279 - "test_a_file_that_grew_after_its_size_was_checked_is_refused"
Cohesion: 0.28
Nodes (9): code_of(), entry(), test_a_credentials_file_with_a_second_hard_link_is_refused(), test_a_fifo_without_a_writer_is_refused_at_once_instead_of_hanging(), load(), test_a_file_that_grew_after_its_size_was_checked_is_refused(), test_the_credentials_file_is_opened_through_the_checked_directory(), test_the_loader_refuses_a_credential_value_too_short_to_scrub() (+1 more)

### Community 280 - "local/main.tf"
Cohesion: 0.27
Nodes (9): aws_dynamodb_table.local, aws_s3_bucket.artifacts, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq, Terraform module: infra/terraform/local, local.dynamodb_tables, local.prefix, provider.aws (+1 more)

### Community 281 - "monitor"
Cohesion: 0.21
Nodes (9): monitor(), _snap(), test_monitor_prints_changes_and_stops_at_a_terminal_state(), no_sleep(), test_monitor_stops_at_the_timeout_and_on_a_refused_intake(), blocked(), planning(), failed() (+1 more)

### Community 282 - "tests/conftest.py"
Cohesion: 0.24
Nodes (6): _isolated_cwd(), _no_real_github_or_jira(), guarded(), guarded_async(), _refuse_vendors(), settings()

### Community 285 - "5. Queue and worker"
Cohesion: 0.18
Nodes (7): 5.1 Queue and message format, 5.2 Relay, 5.3 Claim, lease and heartbeat, 5.5 DLQ, 5.7 Dead hooks and maintenance, 5.8 Graceful shutdown, 5. Queue and worker

### Community 286 - "Docker debugging"
Cohesion: 0.18
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 288 - "browser-image-release.yml"
Cohesion: 0.18
Nodes (10): concurrency, cancel-in-progress, group, defaults, run, name, on, workflow_dispatch (+2 more)

### Community 289 - "redact_sensitive"
Cohesion: 0.24
Nodes (6): redact_sensitive(), _scrub(), test_a_token_in_any_logged_value_is_masked(), test_every_sensitive_key_family_is_redacted(), test_github_token_and_authorization_log_fields_are_redacted(), test_redacts_sensitive_keys()

### Community 291 - "test_resolver_network.py"
Cohesion: 0.27
Nodes (7): egress_hosts(), _index_reachable(), _ok(), _requirements(), test_a_proxy_left_by_a_sigkilled_worker_is_removed_by_the_next_route(), test_resolver_route_allows_only_the_index_through_the_proxy(), test_egress_hosts_are_the_index_host_plus_the_pypi_file_host()

### Community 292 - "test_each_job_runs_inside_its_own_job_context"
Cohesion: 0.18
Nodes (5): test_each_job_runs_inside_its_own_job_context(), handler(), test_every_log_line_of_a_job_carries_its_correlation_ids_and_no_secret(), test_heartbeat_failures_never_escape_into_the_completion_path(), test_run_loop_respects_concurrency_and_stops()

### Community 293 - "GitHub setup (personal access tokens)"
Cohesion: 0.20
Nodes (10): Classic tokens, Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access tokens), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 294 - "test_revocation_and_consumption_are_outside_the_delete_allow"
Cohesion: 0.27
Nodes (3): approval_delete_statements(), delete_item_permitted(), test_revocation_and_consumption_are_outside_the_delete_allow()

### Community 296 - "BasicAuthenticator"
Cohesion: 0.29
Nodes (4): BasicAuthenticator, test_basic_header(), test_headers_returns_a_copy(), test_repr_and_str_never_expose_credentials()

### Community 297 - "test_sandbox_docker.py"
Cohesion: 0.33
Nodes (7): _docker(), docker_ready(), leftovers(), start(), test_the_deep_agent_plans_and_implements_inside_the_real_sandbox(), test_the_planning_sandbox_cannot_change_the_workspace(), test_the_sandbox_is_isolated_and_bounded()

### Community 298 - "BeatScriptQueue"
Cohesion: 0.22
Nodes (5): BeatScriptQueue, test_a_hung_heartbeat_times_out_before_the_lease_runs_out_and_records_nothing(), slow(), test_inner_timeouts_that_persist_give_up_before_the_lease_expires(), test_persistent_heartbeat_failure_gives_up_before_the_lease_expires()

### Community 299 - "Architecture"
Cohesion: 0.22
Nodes (9): Architecture, Attempt states, Components, Components, Flow, Issue attachments, Multi-repository issues and research, State and persistence (+1 more)

### Community 300 - "Automated Jira-to-draft-PR pipeline"
Cohesion: 0.22
Nodes (9): Automated Jira-to-draft-PR pipeline, Automatic policy gates, Configuration (production-like), Flow, Jira reporting, LLM cost, Onboarding a repository (no registration, no redeploy), Several repositories in one issue (+1 more)

### Community 301 - "_Text"
Cohesion: 0.22
Nodes (3): _Text, html_to_text(), test_html_is_reduced_to_text_without_scripts()

### Community 302 - "docker/__init__.py"
Cohesion: 0.28
Nodes (3): test_ordinary_paths_are_not_state_changing(), test_state_changing_paths_are_recognised_after_percent_decoding(), test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them()

### Community 304 - ".check"
Cohesion: 0.25
Nodes (6): bad(), CommandRule, _rule(), Finding, test_policy_is_extensible_by_catalog_not_by_profile(), codes()

### Community 305 - "test_both_phases_receive_the_validated_attachments_downloaded_once"
Cohesion: 0.25
Nodes (4): _JiraWithAttachments, _record(), test_both_phases_receive_the_validated_attachments_downloaded_once(), test_without_a_collector_the_story_is_text_only_as_before()

### Community 306 - "_settings"
Cohesion: 0.28
Nodes (4): _settings(), test_worker_start_check_is_skipped_without_execution_settings(), test_worker_start_refuses_an_image_older_than_the_result_protocol(), test_worker_start_refuses_missing_image_with_actionable_message()

### Community 307 - "How the project works (end to end)"
Cohesion: 0.25
Nodes (8): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository issue, Optional: investigate a website the issue names, Safety in one place, Single-repository issue, Where to go next

### Community 308 - "Jira webhook setup"
Cohesion: 0.25
Nodes (8): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/acca revise`), Verification procedure (local)

### Community 310 - "require_trace_privacy"
Cohesion: 0.36
Nodes (5): require_trace_privacy(), _settings(), test_development_keeps_the_warning_only(), test_hidden_traces_or_no_tracing_start_fine(), test_tracing_a_browser_in_staging_or_production_needs_both_hide_flags()

### Community 311 - "execution/browser/__init__.py"
Cohesion: 0.32
Nodes (3): make(), test_a_hostile_value_stays_one_argument(), test_deny_additions_become_flag_value_pairs()

### Community 313 - "AGENTS.md"
Cohesion: 0.29
Nodes (5): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants

### Community 314 - "Python execution and documentation research"
Cohesion: 0.29
Nodes (7): Allowed commands, Dependency preparation (ADR-010), Documentation research (harness side), Execution image, Pytest plugins and validation outcomes, Python execution and documentation research, Sandbox

### Community 315 - "AI Code Change Agent"
Cohesion: 0.29
Nodes (7): AI Code Change Agent, Code graph (Graphify), Components, Local AWS emulator (Floci), Quick start, Start here, Webhook ingress (Lambda)

### Community 316 - "measure_tree"
Cohesion: 0.38
Nodes (4): _disk_bytes(), measure_tree(), scan(), _open_subdir()

### Community 320 - "test_a_job_claimed_after_stop_is_given_back_with_its_attempt"
Cohesion: 0.29
Nodes (4): test_a_job_claimed_after_stop_is_given_back_with_its_attempt(), claim(), test_only_the_shutdown_cancel_path_bounds_its_refund(), claim()

### Community 322 - "test_a_validation_command_over_the_entry_cap_fails_without_a_repair"
Cohesion: 0.33
Nodes (4): small(), test_a_breach_during_implementation_cancels_the_agent_and_fails_the_attempt(), test_a_validation_command_over_the_entry_cap_fails_without_a_repair(), flood()

### Community 323 - "ADR-015: DynamoDB, SQS and S3 as the application's persistence"
Cohesion: 0.33
Nodes (6): ADR-015: DynamoDB, SQS and S3 as the application's persistence, Bedrock through Floci: canary (2026-11-27, owner-approved), Consequences, Context, Decision, Rejected alternatives

### Community 326 - "_crash_naming_the_attempt"
Cohesion: 0.33
Nodes (4): start(), _crash_naming_the_attempt(), crash(), test_adopting_an_attempt_the_record_names_never_moves_it_back()

### Community 327 - "test_check_image_present_reads_the_result_protocol_label"
Cohesion: 0.40
Nodes (3): test_check_image_present_never_pulls(), fake_run(), test_check_image_present_reads_the_result_protocol_label()

### Community 328 - "ADR-012: LLM usage and cost ledger"
Cohesion: 0.40
Nodes (4): ADR-012: LLM usage and cost ledger, Consequences, Context, Decision

### Community 329 - "ADR-014: Floci as the local AWS emulator"
Cohesion: 0.40
Nodes (5): ADR-014: Floci as the local AWS emulator, Consequences, Context, Decision, Rejected alternatives

### Community 330 - "ADR-017: Jira Story attachments as multimodal agent input"
Cohesion: 0.40
Nodes (5): ADR-017: Jira Story attachments as multimodal agent input, Alternatives rejected, Consequences, Context, Decision

### Community 331 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 332 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.40
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 334 - "retry_delay_seconds"
Cohesion: 0.40
Nodes (3): backoff_seconds(), retry_delay_seconds(), test_backoff_is_exponential_and_capped()

### Community 335 - "build_sandbox_manager"
Cohesion: 0.50
Nodes (3): build_sandbox_manager(), build_workspace_runtime(), test_the_settings_reach_the_runtime_and_the_sandbox()

### Community 336 - "test_a_failed_refresh_never_shrinks_the_known_host_addresses"
Cohesion: 0.40
Nodes (3): test_a_failed_refresh_never_shrinks_the_known_host_addresses(), test_host_addresses_are_looked_up_once_per_refresh_and_kept(), fake()

### Community 337 - "test_a_handler_that_swallows_the_shutdown_cancel_is_never_completed"
Cohesion: 0.40
Nodes (3): test_a_handler_that_finishes_after_a_heartbeat_timeout_is_not_completed(), test_a_handler_that_swallows_the_shutdown_cancel_is_never_completed(), stubborn()

### Community 339 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 340 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 341 - "ADR-013-multi-repository-fan-out.md"
Cohesion: 0.50
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

### Community 342 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 343 - "ADR-020: Repository registry removed"
Cohesion: 0.50
Nodes (3): ADR-020: Repository registry removed, Consequences, Context

### Community 344 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 345 - "S2114 deployment readiness report"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 3978 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **84 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `Settings` to `orchestration/intake.py`, `CodeChangeAttempt`, `_approver`, `test_settings_docs.py`, `typing`, `test_reference_hosts.py`, `test_coding_agent.py`, `test_jira_webhook_simulator.py`, `agent.py`, `publisher.py`, `aws/__init__.py`, `safety.py`, `test_resolver_tls.py`, `test_pipeline_floci.py`, `test_settings.py`, `test_agent_tools.py`, `unit/test_composition.py`, `test_slice4_config.py`, `test_release_enforcement.py`, `json`, `pipeline.py`, `tests/conftest.py`, `test_execution_adapters.py`, `test_model_fallback.py`, `deploy_webhook_lambda_floci.py`, `test_checkpointer.py`, `test_checkpointer_dynamo.py`, `test_agent_integration.py`, `GitHub setup (personal access tokens)`, `test_run_issue.py`, `CostRow`, `_settings`, `S3ArtifactStore`, `receive.py`, `keys.py`, `require_trace_privacy`, `DestinationPolicy`, `CliStores`, `worker_app`, `AI Code Change Agent: Low-Level Design`, `test_pipeline.py`, `test_browser_e2e_offline.py`, `test_acceptance_can_build_no_publisher_and_no_reporter`, `preflight`, `test_browser_release.py`, `test_safety.py`, `GateStatus`, `MonkeyPatch`, `GitHubTokenAuth`, `2.2 Worker (`worker_app`, `composition.py:517-664`)`, `fake_github.py`, `build_sandbox_manager`, `test_webhook_ingress_policy.py`, `recorded_prs`, `InMemoryWebhookRepository`, `test_verify_cli.py`, `collector.py`, `dynamo.py`, `ConfigurationError`, `test_private_policy.py`, `test_llm_provider.py`, `Rejection`, `Configuration (environment contract)`, `env_contract.py`, `config.py`, `lambda_handler.py`, `cli/mappings.py`, `test_bedrock_proxy.py`, `release_manifest.py`, `build_cost_reporter`, `test_webhook_items.py`, `test_portable_paths.py`, `build_reference_tools`, `test_errors.py`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Table` (e.g. with `DynamoChangeUnitOfWork` and `DynamoJiraReportStore`) actually correct?**
  _`Table` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `orchestration/intake.py` be split into smaller, more focused modules?**
  _Cohesion score 0.024233592400690847 - nodes in this community are weakly interconnected._
- **Why does `CodeChangeSteps` connect `CodeChangeSteps` to `CodeChangeAttempt`, `test_multirepo.py`, `validation/schemas.py`, `typing`, `DependencyPolicyError`, `test_coding_agent.py`, `test_workspace_limits.py`, `workspaces/models.py`, `agent.py`, `publisher.py`, `JobRetryableError`, `revision.py`, `FileChange`, `Coordinator`, `Rig`, `CheckStatus`, `AttemptStatus`, `MemoryChanges`, `ValidationReport`, `test_delivery_evidence.py`, `test_execution_adapters.py`, `JobFailedError`, `make_rig`, `steps.py`, `test_both_phases_receive_the_validated_attachments_downloaded_once`, `StepResult`, `test_repair_cycles.py`, `python.py`, `ChangeOp`, `worker_app`, `StoryContext`, `uuid`, `publish_rig`, `ArtifactKind`, `fake_github.py`, `test_stored_target.py`, `delivered`, `ImplementationPlan`, `collector.py`, `credentials.py`, `test_delivery_and_report_retry.py`, `graph.py`, `parse_task_options`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Are the 190 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 190 INFERRED edges - model-reasoned connections that need verification._
- **Should `CodeChangeAttempt` be split into smaller, more focused modules?**
  _Cohesion score 0.032315565522396644 - nodes in this community are weakly interconnected._