# Graph Report - ai-code-change-agent

## Corpus Check
- 690 files · ~650,841 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 22 file(s) not represented in the graph (top: (none) 11, .tftpl 3, .example 2)

## Summary
- 14486 nodes · 48796 edges · 396 communities (310 shown, 86 thin omitted)
- Extraction: 84% EXTRACTED · 16% INFERRED · 0% AMBIGUOUS · INFERRED: 7954 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- dataclasses
- test_multirepo.py
- workspaces/models.py
- orchestration/intake.py
- CodeChangeAttempt
- CheckStatus
- GitHubTokenAuth
- pathlib
- MemoryChanges
- test_slice5_security_fixes.py
- test_coding_agent.py
- test_run_issue.py
- sandbox.py
- attachments.py
- ListBaseline
- change_store.py
- Outcome
- FileChange
- pytest
- test_transient_step_errors.py
- manifests.py
- json
- asyncio
- Coordinator
- ArtifactService
- inventory.py
- test_session.py
- test_agent_tools.py
- test_workspace_limits.py
- test_engine_evidence.py
- BaselineError
- test_result_capture.py
- revision.py
- Table
- test_browser_e2e_local.py
- ProcessResult
- DynamoUnitOfWork
- ValidationReport
- typing
- StepResult
- httpx
- publish_rig
- test_outcome_classification.py
- publisher.py
- test_linux_sandbox_acceptance_script.py
- LocalFilesystemArtifactStore
- DependencyPolicyError
- run_launcher
- agent.py
- worker_app
- keys.py
- runtime.py
- operations.py
- receive.py
- test_login_adapter.py
- DynamoSqsJobQueue
- test_dependency_inventory.py
- metadata_verifier.py
- steps.py
- workflow.py
- DockerWorkspaceRuntime
- run_issue.py
- test_credentials.py
- make_rig
- ArtifactKind
- source_coverage.py
- test_baseline_reader.py
- browser/test_evidence.py
- test_token.py
- CodeChangeRequest
- docker/dependencies.py
- test_source_coverage.py
- DockerSandbox
- JiraIssue
- DestinationPolicy
- browser/adapter.py
- jira/errors.py
- Settings
- ArtifactMeta
- ParentStatus
- BrowserSession
- test_review_fixes.py
- usage.py
- fake_github.py
- test_browser_e2e_offline.py
- test_operations.py
- re
- hashlib
- ArtifactScope
- release_manifest.py
- test_lambda_package.py
- test_execution_adapters.py
- AttemptStatus
- test_workspace_reaper.py
- AwsClients
- test_story_and_reporting.py
- test_lambda_handler.py
- dependencies/policy.py
- delivered
- configuration.py
- ReferenceRefusedError
- PlaywrightDriver
- SandboxLimits
- subprocess
- test_proxy_ready_gate.py
- test_dead_jobs.py
- test_pipeline_floci.py
- composition.py
- DurableJiraReporter
- test_llm_provider.py
- test_revision_slots.py
- test_result_capture_fix_wave2.py
- test_dependency_selection.py
- os
- test_revision_dynamo.py
- AttachmentCollector
- env_contract.py
- test_queue_stubbed.py
- test_task_options_workflow.py
- test_linux_sandbox_acceptance.py
- test_intake_resolution.py
- aws_lambda_function.webhook
- test_slice4_config.py
- targets.py
- make_client
- test_worker.py
- pipeline.py
- session.py
- test_pytest_env.py
- json_response
- FakeDriver
- test_portable_paths.py
- test_webhook_items.py
- aws_local_test.py
- test_proxy.py
- Worker
- test_release_enforcement.py
- mapper.py
- browser_tools.py
- PriceTable
- uuid
- test_makefile.py
- CommentJira
- test_jira_webhook_simulator.py
- test_paths_fs_policy.py
- AI Code Change Agent: Low-Level Design
- test_reference_search.py
- FakeGitHub
- test_resolver_tls.py
- test_execution_image.py
- search_docs
- ResolverEgress
- test_delivery_evidence.py
- test_image_identity.py
- test_settings.py
- score.py
- test_execution_release_candidate.py
- browser_proxy.py
- test_browser_release.py
- test_costs.py
- test_graphify_hook.py
- test_checkpointer.py
- costs/report.py
- test_reference_hosts.py
- test_workflow_browser.py
- test_blocked_validation.py
- test_model_fallback.py
- test_checkpointer_dynamo.py
- test_jira_attachments.py
- world.py
- execution_references.py
- test_env_scripts.py
- graphify-validation.yml
- browser/runner.py
- test_local_status.py
- frame_untrusted
- to_rich_text
- fetcher.py
- RunnerError
- test_stored_target.py
- test_delivery_eligibility.py
- contextlib
- environment
- Decision
- test_resolver_tls_docker.py
- test_repair_cycles.py
- browser-image-release.yml
- execution-image-release.yml
- test_workspace_limits_docker.py
- test_aws_terraform.py
- GateStatus
- test_agent_integration.py
- body_bytes
- jira.py
- InMemoryWebhookRepository
- support/crash_worker.py
- test_revision_webhook.py
- search.py
- test_pipeline.py
- Job
- MemoryReportStore
- test_jira_architecture.py
- support/revisions.py
- JobQueue
- test_teardown_shield.py
- acceptance/report.py
- _env.sh
- browser.py
- test_report_attachment_section.py
- lambda_handler.py
- test_verify_cli.py
- test_safety.py
- profile.py
- test_workspace_reaper_dynamo.py
- test_private_policy.py
- aws_instance.worker
- doctor.py
- test_boundaries.py
- s3.py
- ResumeHandler
- test_architecture.py
- test_execution_references.py
- test_provider_payloads.py
- lambda_handler
- DynamoDB data model, job model and checkpointer
- Local end-to-end run: one real Jira issue, one command
- data.tf
- test_bedrock_proxy.py
- test_login_runner.py
- MemoryQueue
- browser_app.py
- test_webhook_ingress_policy.py
- test_a_multi_repository_story_in_manual_mode_completes_its_parent_once
- test_browser_login_redirect_docker.py
- module.webhook
- test_sandbox_cleanup.py
- check_execution_image.py
- test_workflow.py
- CostReporter
- parse_task_options
- .run_once
- Page
- Operations runbook: local commands and troubleshooting
- with
- with
- floci
- safe_prose
- logged_in_driver
- test_settings_docs.py
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- linux-sandbox-acceptance.yml
- acceptance/test_runner.py
- main
- test_command_policy.py
- JobRetryableError
- S2138: dynamic browser access (architecture)
- steps
- aws/variables.tf
- Result
- summary_selection.py
- ._generate
- Getting started: setup and run
- Multi-repository issues
- test_plan_test_paths.py
- Advanced: the default is fine
- Code graph (Graphify)
- branch.py
- python_toolchain.py
- HangingBeatQueue
- Ctx
- .execute
- local/main.tf
- test_jira_report_dynamo.py
- tests/conftest.py
- Tally
- test_e2e_support.py
- AI Code Change Agent
- redact_sensitive
- egress_proxy.py
- Browser
- test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down
- Automated Jira-to-draft-PR pipeline
- unobtainable
- Docker debugging
- GitHub setup (personal access token)
- images
- DeliveryPublishers
- test_sandbox_docker.py
- BeatScriptQueue
- Architecture
- Jira webhook setup
- docker/__init__.py
- Deploy ACCA
- Python execution and documentation research
- BrowserPort
- MultiHub
- _Port
- How the project works (end to end)
- sitecustomize.py
- transient.py
- AWS deployment readiness
- floci
- .handle
- test_session_deny_args.py
- _crash_naming_the_attempt
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-015: DynamoDB, SQS and S3 as the application's persistence
- ADR-017: Jira Story attachments as multimodal agent input
- ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- retry_delay_seconds
- protocol.py
- test_an_overtaken_last_attempt_resumes_the_recorded_attempt
- reference_sources.yaml
- Architecture documentation
- ADR-019: Live PAT repository resolution
- ADR-020: Repository registry removed
- ADR-022: Same-PR review revisions triggered by a Jira comment
- ADR-024: Platform-owned test result capture
- S2114-DEPLOYMENT-READINESS-REPORT.md
- _in_monitor_thread
- test_aws_clients_floci.py
- ADR-013: Multi-repository Stories by parent/child fan-out
- provider_override.tf
- aws/.terraform.lock.hcl
- acca-prepare.sh
- webhook-ingress/.terraform.lock.hcl
- bound_log_context
- _Reader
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
- `8. Security architecture` --references--> `search_docs()`  [INFERRED]
  docs/architecture/HLD.md → src/ai_code_change_agent/agents/coding/tools.py
- `12.1 Fields` --references--> `search_docs()`  [INFERRED]
  docs/architecture/LLD.md → src/ai_code_change_agent/agents/coding/tools.py
- `Worker: research tools` --references--> `search_docs()`  [INFERRED]
  docs/CONFIGURATION.md → src/ai_code_change_agent/agents/coding/tools.py

## Import Cycles
- None detected.

## Communities (396 total, 86 thin omitted)

### Community 0 - "dataclasses"
Cohesion: 0.03
Nodes (56): ChangeUnitOfWork, CodeChangeService, retry_concurrent(), wrapper(), retry_delay(), RetryingService, actor_allowed(), _approval_payload() (+48 more)

### Community 1 - "test_multirepo.py"
Cohesion: 0.04
Nodes (106): MultiRepoBlockedError, ChildStatus, ReportClaim, ReportState, CommentResult, ParentReportHandler, test_children_resumed_after_their_gates_finish_the_parent_once(), handler() (+98 more)

### Community 2 - "workspaces/models.py"
Cohesion: 0.03
Nodes (71): 7.4.5 Platform test result capture, CommandBlockedError, ApprovedCommand, CleanupResult, CommandResult, ResultCapture, TreeManifest, WorkspaceHandle (+63 more)

### Community 3 - "orchestration/intake.py"
Cohesion: 0.03
Nodes (67): 3.3 Intake job (`code_change.intake`), 3.4 Repository resolution (live, PAT-authorised; no model), 3. Jira intake, Decision, resolve_declared(), RepositoryAccess, ReportRetryableError, ResolutionRetryableError (+59 more)

### Community 4 - "CodeChangeAttempt"
Cohesion: 0.03
Nodes (31): 6.2 Steps (`orchestration/steps.py`), 7.5 Dependency provisioning and egress proxy, MultiRepoBrief, load_verified(), sha256_hex(), store_model(), DeliveryManifest, BaselineEntry (+23 more)

### Community 5 - "CheckStatus"
Cohesion: 0.04
Nodes (74): 7.4.2 Outcomes and aggregation, 7.4.3 Repair eligibility and routing, 7.4.6 Source coverage, 7.4.7 Tests are opt-in, 7.4 Validation, 7.8 Execution adapters, Decision, is_test_harness_control() (+66 more)

### Community 6 - "GitHubTokenAuth"
Cohesion: 0.03
Nodes (39): ProviderRepositoryState, RepositoryAccessError, _NoToken, valid_default_branch(), GitHubTokenAuth, _Budget, classify(), gate_key() (+31 more)

### Community 7 - "pathlib"
Cohesion: 0.04
Nodes (57): _code(), delete(), deploy(), DeployError, Deployment, _ensure_api(), _ensure_function(), _ensure_role() (+49 more)

### Community 8 - "MemoryChanges"
Cohesion: 0.05
Nodes (63): JobFailedError, resolve_summary(), IntakeHandler, test_a_refused_intake_leaves_the_request_item_blocked(), MemoryChanges, annotations(), live_resolver(), mappings_of() (+55 more)

### Community 9 - "test_slice5_security_fixes.py"
Cohesion: 0.03
Nodes (66): 14. Slice 2: the browser runtime (implemented and verified on real Docker), secret_variants(), test_get_and_head_still_work_while_a_grant_is_open(), driver(), _PlaywrightError, Route, test_a_page_cannot_flood_the_model_with_a_giant_title_or_url(), test_a_popup_is_closed_but_the_main_page_is_not() (+58 more)

### Community 10 - "test_coding_agent.py"
Cohesion: 0.06
Nodes (71): AgentRunError, CodingAgent, AgentPhase, CodingAgentConfig, StoryAttachment, transient_cause(), png(), call() (+63 more)

### Community 11 - "test_run_issue.py"
Cohesion: 0.05
Nodes (71): check_environment(), issue_status(), main(), preflight(), test_run_issue_preflight_prints_the_live_fix_without_registering(), _adf(), _Artifacts, _denied() (+63 more)

### Community 12 - "sandbox.py"
Cohesion: 0.03
Nodes (48): InvalidChangeError, ProtectedPathError, UnsafePathError, UnsupportedEntryError, WorkspaceDiskSpaceLowError, WorkspaceError, WorkspaceExistsError, WorkspaceFileCountError (+40 more)

### Community 13 - "attachments.py"
Cohesion: 0.04
Nodes (77): media_tokens(), _note(), Budget, Candidate, check_content(), check_metadata(), context_budget_reason(), _dictionary_top_level() (+69 more)

### Community 14 - "ListBaseline"
Cohesion: 0.04
Nodes (76): CommandStatus, WorkspaceStatus, test_exceeding_the_memory_limit_kills_the_command_not_the_host(), baseline(), created(), ListBaseline, make_runtime(), spec() (+68 more)

### Community 15 - "change_store.py"
Cohesion: 0.05
Nodes (43): _approval(), _attempt(), DynamoChangeStore, _encode_target(), _listing(), _opt_int(), _opt_str(), _opt_uuid() (+35 more)

### Community 16 - "Outcome"
Cohesion: 0.05
Nodes (55): 3.2 Dedupe and enqueue (one transaction), revision_id_for(), DeliveryIdReused, Outcome, PersistenceError, ProcessingStatus, ReceivedDelivery, _comment_taken() (+47 more)

### Community 17 - "FileChange"
Cohesion: 0.06
Nodes (73): Platform test result capture (ADR-024), ChangeOp, FileChange, ChangesetDocument, ChangesetFile, _docker(), docker_ready(), _left() (+65 more)

### Community 18 - "pytest"
Cohesion: 0.05
Nodes (70): 5.1 Unit of work, ChangeConflictError, ConcurrentModificationError, _attempt_refused(), failure(), count_calls(), item(), test_100_items_commit_and_the_101st_is_refused_before_any_call() (+62 more)

### Community 19 - "test_transient_step_errors.py"
Cohesion: 0.05
Nodes (53): ArtifactIntegrityError, WorkflowError, recovery_for(), RetryQueue, worker_for(), Rig, automatic_rig(), failing_validation() (+45 more)

### Community 20 - "manifests.py"
Cohesion: 0.05
Nodes (46): DirEntry, setup_cfg_declares_dependencies(), _agreeing(), CategorizedDependencies, _check_lock_source(), _dir_entry(), _discover(), _evaluate_marker() (+38 more)

### Community 21 - "json"
Cohesion: 0.04
Nodes (43): e2e_ready(), _empty_bucket(), pytest_collection_modifyitems(), resources(), skip_reason(), pytest_collection_modifyitems(), _count(), handler() (+35 more)

### Community 22 - "asyncio"
Cohesion: 0.04
Nodes (33): AttemptPointers, DynamoChangeUnitOfWork, Clock, SystemClock, Classified, classify(), _classify_cancellation(), _default_sleep() (+25 more)

### Community 23 - "Coordinator"
Cohesion: 0.05
Nodes (15): 5.6 Job kinds, 8.5 Dead jobs: every DEAD path runs the job kind's hook, _blocked_report(), ChildContext, Coordinator, parent_report_id(), UpstreamContract, Child (+7 more)

### Community 24 - "ArtifactService"
Cohesion: 0.06
Nodes (56): ArtifactService, EvidenceStoreError, artifacts(), _att(), _Broken, _collector(), _issue(), _Reader (+48 more)

### Community 25 - "inventory.py"
Cohesion: 0.05
Nodes (32): canonical_json(), compact_inventory(), ExcludedPath, _Facts, failed_inventory(), InventoryNotice, InventoryReader, _join() (+24 more)

### Community 26 - "test_session.py"
Cohesion: 0.06
Nodes (65): words(), BrowserLimits, BrowserSessionError, test_a_network_listing_failure_fails_the_session_closed(), test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash(), test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy(), test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails(), test_session_ids_are_96_bits_and_tmpfs_is_nodev() (+57 more)

### Community 27 - "test_agent_tools.py"
Cohesion: 0.06
Nodes (73): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+65 more)

### Community 28 - "test_workspace_limits.py"
Cohesion: 0.04
Nodes (45): WorkspaceMonitor, _open_fds(), _sandbox(), _swap_on_open(), test_a_crash_mid_write_leaves_no_partial_file(), test_a_directory_replaced_by_a_file_mid_scan_is_skipped(), test_a_directory_swapped_for_a_symlink_mid_scan_is_never_followed(), test_a_failed_delete_is_quarantined_and_never_reported_clean() (+37 more)

### Community 29 - "test_engine_evidence.py"
Cohesion: 0.06
Nodes (63): honest_response(), _launcher(), launcher_module(), payload(), FakeRunner, test_a_change_without_test_files_needs_no_baseline_run(), test_a_failing_run_keeps_the_exit_code_classifier_and_records_counts(), failing() (+55 more)

### Community 30 - "BaselineError"
Cohesion: 0.06
Nodes (26): BaselineReaders, ProviderRepository, RepositoryBaselineReader, VerifiedBaseline, BaselineError, BaselineFile, BaselineSource, TargetBaselineProvider (+18 more)

### Community 31 - "test_result_capture.py"
Cohesion: 0.06
Nodes (68): ChangeFocus, extract_frame(), output(), _remove_frames(), _strip_partial_header(), verify_run(), focus(), frame() (+60 more)

### Community 32 - "revision.py"
Cohesion: 0.06
Nodes (17): 6.2.1 Review revision job (`code_change.revise`, ADR-022), CommentReader, PullRequestReader, RevisionConflictError, RevisionStore, can_transition(), newest_delivered(), predecessors() (+9 more)

### Community 33 - "Table"
Cohesion: 0.07
Nodes (53): _system_random(), Table, acli(), cli(), cli_env(), _env(), _job(), test_changes_approve_is_hash_bound_and_sends_the_resume_job() (+45 more)

### Community 34 - "test_browser_e2e_local.py"
Cohesion: 0.07
Nodes (48): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), _requirements(), rig_with(), run_agent() (+40 more)

### Community 35 - "ProcessResult"
Cohesion: 0.07
Nodes (57): ProcessResult, PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), value_after() (+49 more)

### Community 36 - "DynamoUnitOfWork"
Cohesion: 0.05
Nodes (19): 4.1 Tables, 4.2 Index usage, 4.4 Conditional writes, `row_version` and transactions, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, resolve_failure() (+11 more)

### Community 37 - "ValidationReport"
Cohesion: 0.05
Nodes (45): 7.4.4 Jira wording, find_secrets(), redact_text(), SecretFinding, storable_text(), evidence_summary(), validation_detail(), _check_detail() (+37 more)

### Community 38 - "typing"
Cohesion: 0.06
Nodes (38): _LeaseLost, _ShutdownCancelled, add_acceptance_parser(), add_github_parser(), build_parser(), add_mappings_parser(), _run(), run_mappings() (+30 more)

### Community 39 - "StepResult"
Cohesion: 0.07
Nodes (21): build_graph(), Nodes, _out(), checked_thread_id(), GateState, StepResult, WorkflowSteps, after() (+13 more)

### Community 40 - "httpx"
Cohesion: 0.06
Nodes (55): GitHubRateLimitedError, pat_auth(), client(), handle(), body(), _connect(), _no_sleep(), no_wait_policy() (+47 more)

### Community 41 - "publish_rig"
Cohesion: 0.07
Nodes (62): Fault, publish_rig(), name(), settings(), someone_elses_branch(), test_a_bad_format_stops_the_start_with_the_reason(), test_a_branch_taken_between_the_read_and_the_create_is_left_alone(), test_a_branch_that_is_not_this_issues_is_never_written() (+54 more)

### Community 42 - "test_outcome_classification.py"
Cohesion: 0.07
Nodes (68): _artifacts(), classify_captured(), classify_run(), _input(), _pytest_result(), rec(), _records(), _result() (+60 more)

### Community 43 - "publisher.py"
Cohesion: 0.07
Nodes (27): 8. GitHub integration, DeliveryError, DeliveryReceipt, DeliveryRequest, DeliveryStep, PullRequestState, tree_hash(), blob_sha() (+19 more)

### Community 44 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (52): _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options(), Profile (+44 more)

### Community 45 - "LocalFilesystemArtifactStore"
Cohesion: 0.06
Nodes (30): ArtifactError, ArtifactIntegrityError, ArtifactNotFoundError, ArtifactRedactionError, ArtifactSecretError, ArtifactStorageError, ArtifactTooLargeError, prepare_for_storage() (+22 more)

### Community 46 - "DependencyPolicyError"
Cohesion: 0.06
Nodes (47): inventory_summary(), PythonDependencyToolchain, DependencyToolchain, _apply_constraints(), discover_repository_dependencies(), merge_dependency_requests(), safe_policy_detail(), DependencyPolicyError (+39 more)

### Community 47 - "run_launcher"
Cohesion: 0.08
Nodes (58): LauncherRun, node_hash(), run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away() (+50 more)

### Community 48 - "agent.py"
Cohesion: 0.05
Nodes (28): _part_size(), request_bytes(), request_size(), task_message(), count_tokens(), media_block(), summarization_token_counter(), document_name() (+20 more)

### Community 49 - "worker_app"
Cohesion: 0.05
Nodes (40): main(), _configured(), _settings_for_run(), build_baseline_provider(), build_github_auth(), build_jira_reader(), build_jira_reporter(), build_price_table() (+32 more)

### Community 50 - "keys.py"
Cohesion: 0.08
Nodes (51): ReportRecord, DynamoJiraReportStore, _record(), _Refused, _ts(), active_attempt_guard(), agent_thread(), approval() (+43 more)

### Community 51 - "runtime.py"
Cohesion: 0.05
Nodes (20): AttemptGetter, AttemptStatusReader, Clock, decide(), Evidence, OwnershipReader, OwnerState, quarantine_removable() (+12 more)

### Community 52 - "operations.py"
Cohesion: 0.04
Nodes (28): 6.3 Approvals, _actor(), add_parsers(), _approver(), ApproverIdentityError, _changes(), _costs(), _hard_exit() (+20 more)

### Community 53 - "receive.py"
Cohesion: 0.06
Nodes (43): 3.1 Webhook verification (Lambda), adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor, CommentEvent, _CommentEvent (+35 more)

### Community 54 - "test_login_adapter.py"
Cohesion: 0.08
Nodes (59): BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession, new_scope(), opened(), Opened (+51 more)

### Community 55 - "DynamoSqsJobQueue"
Cohesion: 0.07
Nodes (19): JobStatus, decode_json(), encode_epoch_seconds(), encode_timestamp(), _code(), _Duplicate, DynamoSqsJobQueue, _ids() (+11 more)

### Community 56 - "test_dependency_inventory.py"
Cohesion: 0.08
Nodes (62): inventory_repository_tree(), _bytes(), _codes(), _config(), _dump(), _excluded(), inventory_dependency_files(), _lock() (+54 more)

### Community 57 - "metadata_verifier.py"
Cohesion: 0.05
Nodes (34): attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier, published_hashes(), trust_context(), WheelVerification, fetcher() (+26 more)

### Community 58 - "steps.py"
Cohesion: 0.04
Nodes (34): Future worker deployment (proposed, not implemented), commit_message(), tests_not_run_line(), WorkflowPreconditionError, DeliveryTarget, blocked_by_validation(), blocked_notice(), branch_exists_line() (+26 more)

### Community 59 - "workflow.py"
Cohesion: 0.05
Nodes (28): 4.7 Checkpoints and S3 offload, 9.4 Configuration (approved), Revision slots (2026-12-08), Compatibility test, Review revisions (ADR-022), AgentRunUsage, _without(), StoryContext (+20 more)

### Community 60 - "DockerWorkspaceRuntime"
Cohesion: 0.07
Nodes (29): 7.7 Workspace limits, meta.json and the reaper, current_claim(), ChangeLimits, DockerWorkspaceRuntime, kill(), kill(), _empty_directory(), _ids() (+21 more)

### Community 61 - "run_issue.py"
Cohesion: 0.05
Nodes (44): build_event(), check_story(), serialize(), signature(), attachment_preview(), draft_pr_lines(), final_lines(), monitor() (+36 more)

### Community 62 - "test_credentials.py"
Cohesion: 0.10
Nodes (59): load_credentials(), code_of(), doc(), entry(), load_doc(), test_a_directory_instead_of_a_file_is_refused(), test_a_duplicate_host_inside_one_entry_is_refused(), test_a_fifo_is_not_a_regular_file() (+51 more)

### Community 63 - "make_rig"
Cohesion: 0.08
Nodes (46): complete_plan_scope(), FakeReporter, make_rig(), _container(), durable(), jira_reports(), kinds(), plan_with() (+38 more)

### Community 64 - "ArtifactKind"
Cohesion: 0.06
Nodes (27): ArtifactKind, S3ArtifactStore, aws(), backdoor(), bucket(), _keys(), store(), test_a_missing_bucket_maps_to_a_fixed_storage_error() (+19 more)

### Community 65 - "source_coverage.py"
Cohesion: 0.05
Nodes (38): Classification, classify(), _code(), _explain(), _explained(), _first_party_names(), is_test_file(), _names_changed_file() (+30 more)

### Community 66 - "test_baseline_reader.py"
Cohesion: 0.08
Nodes (56): commit(), git(), reader_rig(), ReaderRig, add_member(), run(), copy_all(), run() (+48 more)

### Community 67 - "browser/test_evidence.py"
Cohesion: 0.07
Nodes (44): _check_pixel_stream(), _check_png(), _chunk_length_ok(), _one_line(), safe_page_url(), safe_title(), ScreenshotInvalidError, StoredEvidence (+36 more)

### Community 68 - "test_token.py"
Cohesion: 0.06
Nodes (28): _document(), _load_settings(), run_github(), _text(), _verify(), GitHubAuthError, rate_limited(), valid_token() (+20 more)

### Community 69 - "CodeChangeRequest"
Cohesion: 0.05
Nodes (13): AttemptListing, ChangeStore, CodeChangeRequest, MemoryChangeStore, MemoryChangeUow, _State, assigned(), LosingRaces (+5 more)

### Community 70 - "docker/dependencies.py"
Cohesion: 0.06
Nodes (14): DependencyBundle, LockedPackage, _docker(), _remove(), DockerDependencyPreparer, _freeze(), _remove(), ResolverEgressPort (+6 more)

### Community 71 - "test_source_coverage.py"
Cohesion: 0.09
Nodes (50): runs_tests(), answer(), on_run(), run(), run(), run_cli(), coverage(), delete() (+42 more)

### Community 72 - "DockerSandbox"
Cohesion: 0.05
Nodes (26): 6.1 LangGraph workflow graph, 6.4 The Deep Agent, 6.5 Model providers, 6.7 Tracing, 6. Agent orchestration, Failure policy, Flow, Known live-provider limits (not verified live) (+18 more)

### Community 73 - "JiraIssue"
Cohesion: 0.06
Nodes (24): JiraAttachment, JiraCommentList, JiraCustomField, JiraIssue, JiraProject, JiraRichText, JiraUser, _Model (+16 more)

### Community 74 - "DestinationPolicy"
Cohesion: 0.06
Nodes (33): 13. Official documentation checked (and what it changed), _browser_policy(), canonical_host(), DestinationPolicy, _embedded_ipv4(), endpoint_denials(), is_private(), parse_ip() (+25 more)

### Community 75 - "browser/adapter.py"
Cohesion: 0.06
Nodes (20): 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), Credential, CredentialError, CredentialStore, _host(), _parse(), _ports(), _text() (+12 more)

### Community 76 - "jira/errors.py"
Cohesion: 0.07
Nodes (23): run(), JiraAuthenticationError, JiraIntegrationError, JiraInvalidIssueReferenceError, JiraIssueNotFoundError, JiraPermissionError, JiraRateLimitError, JiraResponseError (+15 more)

### Community 77 - "Settings"
Cohesion: 0.05
Nodes (15): Branch names, Configuration (environment contract), Local only: not settings, Repository mapping and the GitHub token, Settings you set, open_change_service(), build_reference_tools(), _create_checkout_storage_parent() (+7 more)

### Community 78 - "ArtifactMeta"
Cohesion: 0.07
Nodes (10): StoredArtifact, ArtifactMeta, ArtifactStore, ScopedArtifacts, _prefix(), S3Backdoor, TestS3StoreContract, ArtifactBackdoor (+2 more)

### Community 79 - "ParentStatus"
Cohesion: 0.10
Nodes (31): ParentStatus, _child(), _child_values(), DynamoMultiRepoStore, _in(), _opt_str(), _parent(), _Refused (+23 more)

### Community 80 - "BrowserSession"
Cohesion: 0.11
Nodes (42): BrowserCommandError, BrowserSession, _finish(), connect_via_proxy(), exec_in(), _hits(), _login(), proxy_log() (+34 more)

### Community 81 - "test_review_fixes.py"
Cohesion: 0.06
Nodes (43): _body_length(), parse_request(), a_sink(), artifacts(), big(), Captures, chunk(), crafted_png() (+35 more)

### Community 82 - "usage.py"
Cohesion: 0.06
Nodes (29): 6.6 Cost ledger and budget, Bedrock (staging and production), Bedrock through Floci (local only): provider `bedrock-floci`, Capture, Limitations, LLM API usage and cost tracking, Persistence and idempotency, Pricing (+21 more)

### Community 83 - "fake_github.py"
Cohesion: 0.07
Nodes (32): build_pull_request(), _option_labels(), pull_request_title(), _result(), safe(), DeliveryOutcome, PullRequestSpec, blob_bytes() (+24 more)

### Community 84 - "test_browser_e2e_offline.py"
Cohesion: 0.08
Nodes (36): anthropic_over_fake_http(), image_sha(), passwords(), scope_of(), status(), store(), test_a_cancellation_mid_phase_closes_the_session(), test_a_model_failure_mid_phase_closes_the_session_and_fails_the_attempt() (+28 more)

### Community 85 - "test_operations.py"
Cohesion: 0.07
Nodes (30): FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue(), test_a_reason_that_is_empty_multi_line_or_too_long_is_refused() (+22 more)

### Community 86 - "re"
Cohesion: 0.05
Nodes (33): test_terraform_decodes_the_same_schema_files(), _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux(), test_the_evidence_is_kept_even_when_a_step_fails() (+25 more)

### Community 87 - "hashlib"
Cohesion: 0.06
Nodes (29): TaskOptions, TreeEntry, add(), _tree(), _argv_sha256(), delivery_refusals(), _inconsistent(), _options_differ() (+21 more)

### Community 88 - "ArtifactScope"
Cohesion: 0.11
Nodes (34): ArtifactScope, FailingArtifacts, artifacts(), att(), collector(), issue(), limits(), manifest() (+26 more)

### Community 89 - "release_manifest.py"
Cohesion: 0.08
Nodes (32): docker_client_env(), image_label(), _ImageManifest, _load(), load_browser_release_manifest(), load_release_manifest(), ManifestError, _no_duplicates() (+24 more)

### Community 90 - "test_lambda_package.py"
Cohesion: 0.08
Nodes (36): application_files(), archive_contents(), build_package(), check_no_secret_names(), collect_site_files(), _install_dependencies(), main(), module_closure() (+28 more)

### Community 91 - "test_execution_adapters.py"
Cohesion: 0.09
Nodes (31): single_toolchain(), dependency_preparation(), ChecksBlocked, python_profile(), test_dependencies_that_need_network_are_reported_not_enabled(), bound_tests(), check(), Counting (+23 more)

### Community 92 - "AttemptStatus"
Cohesion: 0.08
Nodes (39): 11.1 Request lifecycle, 11.2 Job lifecycle (`JobStatus`), 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11.5 Multi-repository parent and child, 11. State machines, AttemptStatus, attempt_at_plan_approval() (+31 more)

### Community 93 - "test_workspace_reaper.py"
Cohesion: 0.10
Nodes (34): JobLease, LeaseState, StoreOwnershipReader, Attempts, Clock, Docker, ev(), home() (+26 more)

### Community 94 - "AwsClients"
Cohesion: 0.07
Nodes (28): 2.1 Webhook Lambda (`ingress`), 8.2 Flows, AWS services (DynamoDB, SQS, S3), Decision, credentials_are_dummy(), _default_store(), build_artifact_service(), build_change_service() (+20 more)

### Community 95 - "test_story_and_reporting.py"
Cohesion: 0.07
Nodes (24): 9. Durable Jira reporting, JiraAuthenticator, _adf(), _adf_text(), _classify(), CommentStatus, JiraOutcomeReporter, ReportOutcome (+16 more)

### Community 96 - "test_lambda_handler.py"
Cohesion: 0.14
Nodes (44): http_api_event(), headers(), call(), error_code(), _malformed(), _NoEncode, test_a_deployed_lambda_without_webhook_config_refuses_to_start(), test_a_re_serialised_body_fails_the_signature() (+36 more)

### Community 97 - "dependencies/policy.py"
Cohesion: 0.07
Nodes (31): resolve_dep_group(), resolve_optional_group(), _bump_release_prefix(), _compatible_upper(), normalise(), _normalise_hashes(), parse_manifest_requirement(), parse_request() (+23 more)

### Community 98 - "delivered"
Cohesion: 0.09
Nodes (41): delivered(), paused_at_final(), test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused(), test_a_comment_whose_author_differs_from_the_signed_event_is_refused(), test_a_crash_after_the_attempt_started_resumes_it_and_never_starts_another(), test_a_dead_job_after_the_attempt_started_ends_and_reports_it(), test_a_deleted_or_invisible_comment_is_refused() (+33 more)

### Community 99 - "configuration.py"
Cohesion: 0.07
Nodes (35): StoryAttachmentNote, _attachments_text(), _browser_block(), implementation_system(), implementation_task(), _multi_repo_block(), planning_system(), planning_task() (+27 more)

### Community 100 - "ReferenceRefusedError"
Cohesion: 0.08
Nodes (33): ReferenceRefusedError, fetcher(), html_to_text(), ok(), test_a_configured_redirect_limit_is_honoured(), once(), test_a_configured_url_cap_is_enforced_and_stated_in_the_tool_description(), handler() (+25 more)

### Community 102 - "SandboxLimits"
Cohesion: 0.07
Nodes (14): WorkspaceRuntimeError, dependency_args(), sandbox_run_argv(), SandboxLimits, SandboxManager, ContainerToolchain, test_a_bundled_plugin_runs_async_tests_in_validation_and_the_sandbox(), test_a_read_only_sandbox_refuses_uploads_and_reads_safely() (+6 more)

### Community 103 - "subprocess"
Cohesion: 0.06
Nodes (29): docker(), main(), docker_ready(), gh_check(), _run(), _docker(), docker_ready(), runtime_image() (+21 more)

### Community 104 - "test_proxy_ready_gate.py"
Cohesion: 0.08
Nodes (25): BrowserProxy, host_name_addresses(), HostAddresses, HostLookupError, main(), fake_dns(), make_proxy(), make() (+17 more)

### Community 105 - "test_dead_jobs.py"
Cohesion: 0.10
Nodes (29): intake_report_id(), attempt_in(), dead(), durable_intake(), FakeChild, FakeCoordinator, FakeStore, FlakyStore (+21 more)

### Community 106 - "test_pipeline_floci.py"
Cohesion: 0.08
Nodes (25): docker(), all_s3_objects(), assert_token_never_stored(), change_items(), child_implementation_script(), deliver_twice(), depth(), _fresh_cli_settings() (+17 more)

### Community 107 - "composition.py"
Cohesion: 0.07
Nodes (31): 2.2 Worker (`worker_app`, `composition.py:517-664`), 7.8.1 Sandbox acceptance and execution image identity, JobLeaseReader, _browser_image(), browser_in_use(), _browser_manifest(), build_delivery_publishers(), build_dependency_preparer() (+23 more)

### Community 108 - "DurableJiraReporter"
Cohesion: 0.06
Nodes (11): 5.1 Queue and message format, 5.2 Relay, 5.3 Claim, lease and heartbeat, 5.5 DLQ, 5.7 Dead hooks and maintenance, 5.8 Graceful shutdown, 5. Queue and worker, DurableJiraReporter (+3 more)

### Community 109 - "test_llm_provider.py"
Cohesion: 0.09
Nodes (33): require_worker_environment(), _build(), build_chat_model(), _floci_bedrock(), bedrock(), floci_bedrock(), s(), test_an_empty_bedrock_endpoint_means_real_bedrock() (+25 more)

### Community 110 - "test_revision_slots.py"
Cohesion: 0.10
Nodes (35): before_start(), _overlapped(), start_attempt(), _set(), test_a_change_before_the_agent_starts_runs_no_model_and_spends_no_slot(), test_a_crash_before_the_record_names_its_attempt_adopts_that_attempt(), test_a_dead_job_before_the_agent_releases_the_reservation_once(), test_a_duplicate_job_of_a_refused_revision_changes_nothing() (+27 more)

### Community 111 - "test_result_capture_fix_wave2.py"
Cohesion: 0.11
Nodes (38): id_hashes(), _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check() (+30 more)

### Community 112 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (42): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+34 more)

### Community 113 - "os"
Cohesion: 0.06
Nodes (16): encode_frame(), _fail(), _final(), id_hash(), id_key(), ids_digest(), _inside(), main() (+8 more)

### Community 114 - "test_revision_dynamo.py"
Cohesion: 0.10
Nodes (26): 4.3 Entities and key patterns, revision(), revision_slot(), DynamoRevisionStore, _opt_str(), _refused(), _Refused, revision_from_item() (+18 more)

### Community 115 - "AttachmentCollector"
Cohesion: 0.07
Nodes (21): AttachmentBundle, AttachmentCollector, AttachmentInput, _list(), model_supports_attachments(), _records(), JiraAttachmentReader, build_attachment_collector() (+13 more)

### Community 116 - "env_contract.py"
Cohesion: 0.09
Nodes (21): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+13 more)

### Community 117 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 118 - "test_task_options_workflow.py"
Cohesion: 0.13
Nodes (33): FakePreparer, _patch_baseline_files(), _event(), _stored(), test_competing_lockfiles_block_planning_and_log_a_safe_detail(), test_planning_provisions_requirements_behind_a_build_only_pyproject(), assert_reported_untested(), latest_report() (+25 more)

### Community 119 - "test_linux_sandbox_acceptance.py"
Cohesion: 0.13
Nodes (33): SubprocessRunner, inspect(), mounts(), networks(), test_a_browser_failure_leaves_nothing_of_either_runtime_behind(), test_a_python_failure_leaves_no_browser_resources_behind(), test_concurrent_browser_sessions_share_nothing_and_repeats_do_not_accumulate(), test_the_python_and_browser_runtimes_share_nothing() (+25 more)

### Community 120 - "test_intake_resolution.py"
Cohesion: 0.11
Nodes (25): repo_state(), ScriptedAccess, mapping_item(), summary_for(), live_coordinator(), test_children_follow_dependencies_then_the_declared_order(), test_every_child_carries_the_target_the_live_check_authorised(), test_more_repositories_than_the_limit_are_refused_without_extra_requests() (+17 more)

### Community 121 - "aws_lambda_function.webhook"
Cohesion: 0.09
Nodes (43): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role_policy.webhook_secret, aws_iam_role.webhook (+35 more)

### Community 122 - "test_slice4_config.py"
Cohesion: 0.10
Nodes (29): build_browser_provider(), settings(), test_a_deployment_that_configured_no_browser_image_starts_without_a_browser(), test_an_issue_without_a_website_never_needs_the_browser_image(), test_the_browser_is_on_by_default(), clean_environment(), settings(), test_a_credentials_file_with_wrong_permissions_stops_start_up() (+21 more)

### Community 123 - "targets.py"
Cohesion: 0.11
Nodes (38): BrowserTarget, extract_targets(), _label_before(), Outcome, _rank(), _redacted(), RejectedUrl, Rejection (+30 more)

### Community 124 - "make_client"
Cohesion: 0.10
Nodes (27): jira_reader(), make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected() (+19 more)

### Community 125 - "test_worker.py"
Cohesion: 0.09
Nodes (30): _dead(), job(), _ok(), _retry(), _RetryAfter, _slow(), test_a_claimed_job_is_logged_with_its_attempt_and_never_its_payload(), test_a_jira_rate_limit_carries_its_retry_after_into_the_queue() (+22 more)

### Community 126 - "pipeline.py"
Cohesion: 0.11
Nodes (24): AcceptanceCommandError, AcceptanceError, CommandResult, GitInfo, document_hashes(), _cases(), CommandRunner, _commands() (+16 more)

### Community 127 - "session.py"
Cohesion: 0.06
Nodes (13): Duplex, _labels(), _ProcessDuplex, reap_orphans(), dead(), _ro_mount(), Spawner, SubprocessSpawner (+5 more)

### Community 128 - "test_pytest_env.py"
Cohesion: 0.12
Nodes (32): 7.4.1 Pytest plugins, pytest_env(), _release(), install(), addopts(), async_project(), container_env(), dist() (+24 more)

### Community 129 - "json_response"
Cohesion: 0.12
Nodes (34): comment_payload(), comments_page(), json_response(), user(), handler(), handler(), handler(), handler() (+26 more)

### Community 130 - "FakeDriver"
Cohesion: 0.14
Nodes (26): FakeDriver, one(), req(), run(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered(), test_driver_errors_keep_their_code() (+18 more)

### Community 131 - "test_portable_paths.py"
Cohesion: 0.11
Nodes (31): find_repository_root(), ensure_private_root(), _refuse(), storage_root_diagnostic(), checkout(), make_checkout(), notes(), settings() (+23 more)

### Community 132 - "test_webhook_items.py"
Cohesion: 0.08
Nodes (22): encode_json(), new_job(), NewJob, _index_keys(), projections(), schema(), test_both_tables_are_on_demand_standard_class(), test_indexes_are_sparse() (+14 more)

### Community 133 - "aws_local_test.py"
Cohesion: 0.10
Nodes (20): check(), check_instance(), check_resources(), check_sandbox(), check_webhook_to_worker(), post(), check_worker(), Instance (+12 more)

### Community 134 - "test_proxy.py"
Cohesion: 0.13
Nodes (27): fetch(), get(), ok(), start_server(), test_a_connect_timeout_is_a_502_not_a_hang(), test_a_long_one_way_download_is_not_cut_by_the_quiet_client_side(), test_a_name_that_resolves_to_infrastructure_is_refused(), test_a_redirect_is_a_new_request_and_is_judged_on_its_own() (+19 more)

### Community 136 - "Worker"
Cohesion: 0.09
Nodes (7): _cancelled_by(), _code(), _correlation_ids(), _lost(), Worker, test_a_dead_hook_cut_off_by_the_maintenance_budget_counts_as_a_failure(), test_the_dispatcher_relays_on_its_interval_and_sweeps_on_its_own()

### Community 137 - "test_release_enforcement.py"
Cohesion: 0.13
Nodes (24): DependencyPreparer, execution_adapters(), ExecutionAdapter, python_adapter(), ReleaseManifest, test_the_composition_image_map_is_python_only(), _fresh_manifest_cache(), _manifest() (+16 more)

### Community 138 - "mapper.py"
Cohesion: 0.11
Nodes (32): _full_jitter(), _custom_field(), _is_option(), map_attachments(), map_issue(), map_project(), map_user(), _name() (+24 more)

### Community 139 - "browser_tools.py"
Cohesion: 0.11
Nodes (31): Optional: investigate a website the issue names, 15. Slice 3: agent tools, Story targets and worker wiring (implemented), 20. Combined Python + browser boundary review (policy changes), 7. Agent tools (smallest surface), allowed_origins(), build_browser_tools(), browser_click(), browser_console() (+23 more)

### Community 140 - "PriceTable"
Cohesion: 0.09
Nodes (15): bedrock_base_model(), CallCost, _from_doc(), ModelPricing, PriceTable, Rates, _rates(), TokenUsage (+7 more)

### Community 141 - "uuid"
Cohesion: 0.10
Nodes (26): _clean_ref(), declarations_for(), _match_name(), _parse(), reference_key(), safe_detail(), _short(), _split_refs() (+18 more)

### Community 142 - "test_makefile.py"
Cohesion: 0.13
Nodes (30): _cli(), _parsed(), _phony(), _recipe(), _repo_make(), _targets(), test_acceptance_cleans_up_on_any_exit(), test_approval_key_prints_a_new_key_and_writes_nothing() (+22 more)

### Community 143 - "CommentJira"
Cohesion: 0.13
Nodes (26): marker(), report_text(), ReportState, test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), CommentJira, Rig, test_a_200_posts_once_with_the_marker_and_settles_posted(), test_a_429_waits_retry_after_then_posts_after_checking_for_the_marker() (+18 more)

### Community 144 - "test_jira_webhook_simulator.py"
Cohesion: 0.13
Nodes (22): describe_response(), fetch_issue(), main(), printable(), _issue(), _settings(), test_a_summary_the_worker_would_block_is_refused_before_sending(), test_an_unreadable_mapping_table_sends_nothing() (+14 more)

### Community 145 - "test_paths_fs_policy.py"
Cohesion: 0.08
Nodes (20): DirectoryBaseline, base(), cmd(), profile(), test_a_command_id_that_is_not_in_the_profile_is_blocked(), test_a_fifo_in_a_tree_never_blocks_a_read_or_a_write(), test_create_never_overwrites_and_modify_needs_an_existing_file(), test_directory_baseline_refuses_symlinks_and_oversize_trees() (+12 more)

### Community 146 - "AI Code Change Agent: Low-Level Design"
Cohesion: 0.06
Nodes (34): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 5. Container and runtime architecture (+26 more)

### Community 147 - "test_reference_search.py"
Cohesion: 0.12
Nodes (23): SearchHit, SearchResult, AnthropicDocumentSearch, FakeMessages, FakeSearcher, provider(), result_block(), test_a_billed_search_error_is_recorded_and_refused_to_the_agent() (+15 more)

### Community 149 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (26): classify_resolver_failure(), corporate_ca_certificates(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer() (+18 more)

### Community 150 - "test_execution_image.py"
Cohesion: 0.11
Nodes (24): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_context_is_only_dockerfile_and_requirements() (+16 more)

### Community 151 - "search_docs"
Cohesion: 0.06
Nodes (35): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants, Amendments (2026-11-25, owner-approved), Architecture decisions (owner-approved 2026-11-25), Execution adapters (2026-12-09) (+27 more)

### Community 152 - "ResolverEgress"
Cohesion: 0.11
Nodes (17): egress_hosts(), ResolverEgress, _index_reachable(), _ok(), _requirements(), test_a_proxy_left_by_a_sigkilled_worker_is_removed_by_the_next_route(), test_resolver_route_allows_only_the_index_through_the_proxy(), test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files() (+9 more)

### Community 153 - "test_delivery_evidence.py"
Cohesion: 0.14
Nodes (27): captured(), answer(), honest(), automatic(), awaiting_final(), forge(), kinds(), _legacy() (+19 more)

### Community 154 - "test_image_identity.py"
Cohesion: 0.09
Nodes (20): _has_digest(), image_identity_state(), Docker, _settings(), test_a_different_image_id_is_a_mismatch(), test_a_digest_reference_must_be_among_the_local_image_repo_digests(), test_a_matching_image_id_is_verified_by_inspecting_the_id_itself(), test_a_null_repo_digest_list_is_an_empty_list_not_a_mismatch_for_an_id_pin() (+12 more)

### Community 155 - "test_settings.py"
Cohesion: 0.13
Nodes (28): s(), test_a_deployed_worker_or_cli_loads_without_the_webhook_keys(), test_a_shells_aws_variables_never_configure_the_application(), test_aws_defaults_name_the_local_resources(), test_aws_resource_names_are_validated(), test_configured_github_outside_development_and_test_requires_a_manual_final_gate(), test_cost_settings_are_read_from_the_environment(), test_cost_settings_default_to_the_documented_values() (+20 more)

### Community 156 - "score.py"
Cohesion: 0.16
Nodes (26): GateResult, GateSpec, _block(), blocked(), Case, _file_of(), _junit_gate(), parse_junit() (+18 more)

### Community 157 - "test_execution_release_candidate.py"
Cohesion: 0.13
Nodes (21): _browser_runtime(), build_candidate(), CandidateError, _inspect(), main(), _run_chrome(), browser_docker(), docker() (+13 more)

### Community 158 - "browser_proxy.py"
Cohesion: 0.09
Nodes (12): _close(), close_response_head(), default_gateways(), _Flow, forward_head(), is_upgrade(), log(), _pipe() (+4 more)

### Community 159 - "test_browser_release.py"
Cohesion: 0.17
Nodes (22): BrowserReleaseManifest, _fresh_cache(), _image_of(), _manifest(), Probe, _settings(), _start(), test_a_local_image_that_is_not_the_approved_artifact_is_refused() (+14 more)

### Community 160 - "test_costs.py"
Cohesion: 0.14
Nodes (19): AcceptingStore, anthropic_message(), _error_response(), handler(), MemoryQuery, MemoryStore, result(), _scenario() (+11 more)

### Community 161 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 162 - "test_checkpointer.py"
Cohesion: 0.09
Nodes (14): checkpoint_serde(), checkpoint_ttl_seconds(), dynamodb_checkpointer(), use_checkpoint_serde(), _build(), RecordingSaver, test_a_checkpoint_with_an_implementation_plan_round_trips_without_a_warning(), test_the_built_saver_uses_the_allow_listed_serializer_everywhere() (+6 more)

### Community 163 - "costs/report.py"
Cohesion: 0.12
Nodes (17): CostQuery, CostRow, _line(), session_summary(), task_report(), Totals, totals(), cost_of_issue() (+9 more)

### Community 164 - "test_reference_hosts.py"
Cohesion: 0.14
Nodes (27): load_reference_sources(), hop(), _public(), site(), handler(), test_a_chain_of_listed_hosts_is_followed(), test_a_missing_host_file_means_no_trusted_host(), test_agent_urls_cannot_carry_story_or_secret_data() (+19 more)

### Community 165 - "test_workflow_browser.py"
Cohesion: 0.16
Nodes (24): FakeProvider, rig_for(), status(), test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result(), test_a_labelled_target_gets_one_fresh_session_per_phase_run(), test_a_phase_timeout_still_closes_the_session() (+16 more)

### Community 166 - "test_blocked_validation.py"
Cohesion: 0.14
Nodes (19): assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), rig_with(), run() (+11 more)

### Community 167 - "test_model_fallback.py"
Cohesion: 0.14
Nodes (19): tool(), build_fallback_model(), answer(), down(), note(), plan_answer(), provider(), respond() (+11 more)

### Community 168 - "test_checkpointer_dynamo.py"
Cohesion: 0.12
Nodes (11): _blob_graph(), BlobState, _config(), env(), Env, _payload(), test_checkpoints_expire_after_the_configured_retention(), test_floci_enforces_the_dynamodb_item_size_limit() (+3 more)

### Community 169 - "test_jira_attachments.py"
Cohesion: 0.10
Nodes (15): BasicAuthenticator, _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable() (+7 more)

### Community 170 - "world.py"
Cohesion: 0.12
Nodes (16): Resources, KillOnFirstCall, main(), rig(), build_world(), dump(), implementation_script(), install() (+8 more)

### Community 171 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 172 - "test_env_scripts.py"
Cohesion: 0.23
Nodes (25): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_advanced_setting_is_known_and_survives_a_sync(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments() (+17 more)

### Community 173 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 174 - "browser/runner.py"
Cohesion: 0.11
Nodes (17): _changes_state(), _error(), _fixed_point(), _handle(), _key_names(), _line(), log(), main() (+9 more)

### Community 175 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 176 - "frame_untrusted"
Cohesion: 0.12
Nodes (14): render(), lines(), render(), build_reference_tool(), fetch_reference(), build_search_tool(), frame_untrusted(), one_line() (+6 more)

### Community 177 - "to_rich_text"
Cohesion: 0.17
Nodes (25): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State, to_rich_text() (+17 more)

### Community 178 - "fetcher.py"
Cohesion: 0.09
Nodes (7): ReferenceDocument, address_is_public(), HttpReferenceFetcher, _resolve(), _Text, test_a_hostile_content_type_is_replaced_and_stays_inside_the_frame(), test_unresolvable_hosts_are_refused()

### Community 179 - "RunnerError"
Cohesion: 0.09
Nodes (15): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision, _cookie_domain_matches(), _host_of(), _LoginGrant, _origin_of() (+7 more)

### Community 180 - "test_stored_target.py"
Cohesion: 0.14
Nodes (17): StubReader, RefusingPublisher, RevocableReader, run(), test_a_branch_pushed_by_an_earlier_delivery_run_is_still_named(), test_a_failure_after_the_branch_was_pushed_names_the_branch(), test_a_failure_before_any_branch_still_says_no_branch_exists(), test_a_grant_revoked_before_publishing_reaches_no_publisher() (+9 more)

### Community 181 - "test_delivery_eligibility.py"
Cohesion: 0.21
Nodes (24): _evidence(), passed(), baseline(), refusals(), _runner(), test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(), test_a_legacy_report_is_refused_first_as_missing_evidence(), test_a_legacy_report_without_evidence_is_never_deliverable() (+16 more)

### Community 182 - "contextlib"
Cohesion: 0.16
Nodes (17): _delete_bucket(), _delete_queues(), _delete_tables(), _describe(), _queue_attributes(), _run(), _script_env(), _snapshot() (+9 more)

### Community 183 - "environment"
Cohesion: 0.07
Nodes (29): name, FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_BIND_ADDRESS, FLOCI_SERVICES_UI_IMAGE, FLOCI_STORAGE_MODE, FLOCI_STORAGE_PERSISTENT_PATH, FLOCI_STORAGE_SERVICES_DYNAMODB_ITEM_LAYOUT (+21 more)

### Community 184 - "Decision"
Cohesion: 0.20
Nodes (22): Decision, check(), compiled(), compiler(), manifest_of(), refusals(), test_a_changed_test_file_fails_before_anything_runs(), test_a_compile_that_cannot_run_is_blocked_not_passed() (+14 more)

### Community 185 - "test_resolver_tls_docker.py"
Cohesion: 0.13
Nodes (15): EgressViaTestNetwork, Index, Pki, _preparer(), RecordingRunner, _request(), _requirements(), _run() (+7 more)

### Community 186 - "test_repair_cycles.py"
Cohesion: 0.19
Nodes (20): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+12 more)

### Community 187 - "browser-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 188 - "execution-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 189 - "test_workspace_limits_docker.py"
Cohesion: 0.15
Nodes (15): ContainerLimits, workspace_root_label(), assert_hardened(), Box, box(), _docker(), docker_ready(), inspect() (+7 more)

### Community 190 - "test_aws_terraform.py"
Cohesion: 0.11
Nodes (14): approval_delete_statements(), delete_item_permitted(), allowed(), run_prepare(), setting_names(), statements(), test_artifacts_are_write_once(), test_delete_item_matches_the_application_access_policy() (+6 more)

### Community 191 - "GateStatus"
Cohesion: 0.19
Nodes (20): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+12 more)

### Community 192 - "test_agent_integration.py"
Cohesion: 0.11
Nodes (15): story(), test_a_multi_repository_run_is_told_what_the_other_repositories_are_for(), test_a_single_repository_run_is_told_what_its_repository_is_for(), test_nothing_is_added_without_a_mapping(), build(), captured(), _Session, settings() (+7 more)

### Community 193 - "body_bytes"
Cohesion: 0.22
Nodes (23): RejectionCode, body_bytes(), payload(), make(), reject_code(), test_content_type_must_be_json(), test_delivery_id_missing_or_malformed_rejected(), test_duplicate_delivery_is_reported_duplicate() (+15 more)

### Community 194 - "jira.py"
Cohesion: 0.14
Nodes (16): VerificationResult, JiraCloudSignatureVerifier, adf(), sign(), test_altered_body_mismatch(), test_malformed_signature(), test_missing_signature(), test_rejects_short_secret() (+8 more)

### Community 195 - "InMemoryWebhookRepository"
Cohesion: 0.13
Nodes (16): WebhookHandler, InMemoryWebhookRepository, _Exploding, handler(), json_logging(), _LoopRecordingRepository, repo(), service() (+8 more)

### Community 196 - "support/crash_worker.py"
Cohesion: 0.15
Nodes (16): entries(), recover(), root(), run_worker(), test_a_crash_after_publication_is_reused_after_verification(), test_a_crash_before_publication_leaves_nothing_usable(), test_a_crashed_partial_bundle_never_verifies_as_a_cache_entry(), test_two_worker_processes_prepare_the_same_set_concurrently() (+8 more)

### Community 197 - "test_revision_webhook.py"
Cohesion: 0.21
Nodes (21): comment_payload(), policy(), send(), story_known(), test_a_comment_event_without_its_issue_or_comment_is_refused(), test_a_comment_in_another_project_is_out_of_scope(), test_a_comment_on_a_story_without_a_request_is_ignored(), test_a_malformed_comment_is_refused() (+13 more)

### Community 198 - "search.py"
Cohesion: 0.10
Nodes (10): host_allowed(), _hosts(), normalize_host(), ReferenceSources, url_refusal(), _fetchable(), _secondary(), test_compose_pins_the_console_to_loopback() (+2 more)

### Community 199 - "test_pipeline.py"
Cohesion: 0.20
Nodes (16): checkbox_state(), test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), test_decide_has_no_budget_or_owner_parameter(), FakeRunner, git_info(), settings(), test_a_changed_owner_document_blocks_the_run() (+8 more)

### Community 200 - "Job"
Cohesion: 0.09
Nodes (12): Job, Tracker, test_a_job_claimed_after_stop_is_given_back_with_its_attempt(), claim(), test_each_job_runs_inside_its_own_job_context(), handler(), test_every_log_line_of_a_job_carries_its_correlation_ids_and_no_secret(), test_heartbeat_failures_never_escape_into_the_completion_path() (+4 more)

### Community 202 - "test_jira_architecture.py"
Cohesion: 0.12
Nodes (16): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_the_reporter_only_adds_a_comment(), imports() (+8 more)

### Community 203 - "support/revisions.py"
Cohesion: 0.11
Nodes (4): FakeComments, FakePullRequests, MemoryRevisionStore, RecordingReporter

### Community 204 - "JobQueue"
Cohesion: 0.09
Nodes (6): 8.1 State machine, 8.3 Outbox evaluated, 8.4 Duplicate safety, 8.6 Jira reports (durable reporting), 8. Job model: DynamoDB state, SQS delivery, transactional outbox, JobQueue

### Community 205 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 206 - "acceptance/report.py"
Cohesion: 0.14
Nodes (14): h2_status(), owner_authorization(), AcceptanceReport, _actual(), build_report(), _focus(), _gate(), _handoff() (+6 more)

### Community 207 - "_env.sh"
Cohesion: 0.15
Nodes (20): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, create_table(), ensure_table(), gsi_layout(), 60-dynamodb.sh script (+12 more)

### Community 208 - "browser.py"
Cohesion: 0.12
Nodes (11): StoryBrowserTarget, BrowserProvider, with_browser_targets(), story(), test_a_documentation_link_in_the_environment_field_is_not_a_target(), test_a_url_in_the_environment_field_is_a_target(), test_an_ordinary_international_name_is_still_accepted(), test_every_issue_type_keeps_its_environment_field() (+3 more)

### Community 209 - "test_report_attachment_section.py"
Cohesion: 0.17
Nodes (12): AttachmentNote, attachment_report_section(), _shown_type(), safe_line(), _Attachments, _report(), _rig(), test_an_unreadable_manifest_does_not_block_the_report() (+4 more)

### Community 210 - "lambda_handler.py"
Cohesion: 0.16
Nodes (10): error_body(), result_body(), _event_parts(), _headers(), _method(), _Refused, _request_id(), _response() (+2 more)

### Community 211 - "test_verify_cli.py"
Cohesion: 0.17
Nodes (12): hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback(), test_json_output_is_one_document_without_the_token() (+4 more)

### Community 212 - "test_safety.py"
Cohesion: 0.21
Nodes (15): inspect_safety(), _load(), _git(), _settings(), test_a_clean_loopback_checkout_may_run(), test_a_developer_profile_is_not_the_session_key(), test_a_dirty_tree_is_local_but_not_a_pass(), test_a_settings_loader_failure_fails_closed() (+7 more)

### Community 213 - "profile.py"
Cohesion: 0.12
Nodes (9): CommandSpec, Indexing, Limits, _Strict, builtin_profile(), builtin_profile_document(), standard_profile(), test_the_standard_profile_is_valid_and_has_a_test_command() (+1 more)

### Community 214 - "test_workspace_reaper_dynamo.py"
Cohesion: 0.21
Nodes (10): claimed(), JobClaim, now(), test_a_completed_job_removes_and_an_unreadable_state_skips(), test_a_lease_held_by_another_worker_is_kept(), test_an_active_lease_keeps_and_an_expired_one_removes(), test_an_expired_lease_within_the_grace_is_kept(), World (+2 more)

### Community 215 - "test_private_policy.py"
Cohesion: 0.17
Nodes (17): judged(), parse_policy(), policy_for(), test_a_named_host_cannot_move_to_other_private_addresses_during_the_session(), test_a_private_address_the_issue_does_not_name_is_refused(), test_a_target_of_the_issue_may_resolve_to_any_private_form(), test_a_target_that_also_resolves_publicly_may_not_reach_private_addresses(), test_an_http_target_may_upgrade_to_https_but_not_the_reverse() (+9 more)

### Community 216 - "aws_instance.worker"
Cohesion: 0.16
Nodes (21): aws_iam_instance_profile.worker, aws_iam_role_policy_attachment.worker_ssm, aws_iam_role.worker, aws_instance.worker, aws_s3_object.source, aws_security_group.worker, aws_vpc_security_group_egress_rule.worker, data.aws_iam_policy_document.assume_ec2 (+13 more)

### Community 217 - "doctor.py"
Cohesion: 0.18
Nodes (11): arch_label(), ca_status(), check_docker(), check_uv(), classify_error(), default_run(), find_python(), find_tool() (+3 more)

### Community 218 - "test_boundaries.py"
Cohesion: 0.14
Nodes (14): acceptance_criteria(), Story, story_of(), imports(), story(), test_a_story_without_a_url_is_unchanged(), test_the_agent_package_sees_the_browser_only_through_the_port_and_the_url_rules(), test_the_browser_package_is_confined_to_the_worker_and_the_container() (+6 more)

### Community 219 - "s3.py"
Cohesion: 0.16
Nodes (9): _error_code(), list_keys(), put_if_absent(), read_bounded(), S3ObjectExists, S3ObjectTooLarge, S3Unavailable, _transient() (+1 more)

### Community 220 - "ResumeHandler"
Cohesion: 0.16
Nodes (11): ResumeHandler, CheckpointExpiredError, FakeGraph, paused_rig(), resume_job(), test_a_successful_resume_posts_no_failure_report(), test_an_attempt_waiting_at_a_gate_can_fail(), test_an_expired_checkpoint_is_reported_to_jira_exactly_once() (+3 more)

### Community 221 - "test_architecture.py"
Cohesion: 0.17
Nodes (14): files(), imports(), test_github_adapters_use_rest_only_and_keep_the_token_out_of_urls_and_processes(), test_github_writes_never_merge_force_or_touch_other_verbs(), test_no_redis_and_no_static_allowlist(), test_nothing_imports_a_sql_driver_orm_or_migration_tool(), test_only_the_anthropic_and_bedrock_providers_exist(), test_sdk_imports_are_confined() (+6 more)

### Community 222 - "test_execution_references.py"
Cohesion: 0.20
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 223 - "test_provider_payloads.py"
Cohesion: 0.13
Nodes (9): _att(), _bedrock(), test_anthropic_payload_parity_for_every_image_format_and_a_pdf(), test_bedrock_converse_request_with_every_image_format_and_a_pdf_passes_validation(), test_bedrock_receives_raw_bytes_not_base64_text(), test_bedrock_text_only_request_is_unchanged(), test_inference_profile_ids_are_multimodal(), test_the_converse_validator_rejects_an_invalid_document_block() (+1 more)

### Community 224 - "lambda_handler"
Cohesion: 0.14
Nodes (17): 1.1 Package tree, 1.2 Entry points, 1. Repository and module architecture, ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API, Consequences, Context, Decision, Rejected alternatives (+9 more)

### Community 225 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.10
Nodes (21): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification, 11. LLM modes, 12. Where data lives, 13. Cost (+13 more)

### Community 226 - "Local end-to-end run: one real Jira issue, one command"
Cohesion: 0.10
Nodes (21): Approval signing key, Approvals, reports and failed jobs, Command reference, Dry run, then the real run, Duplicates, `.env` settings for a real run, Issue Summary, Jira issues, runs and results (+13 more)

### Community 227 - "data.tf"
Cohesion: 0.17
Nodes (20): aws_cloudwatch_metric_alarm.jobs_dlq, aws_dynamodb_table.this, aws_iam_role_policy.worker, aws_s3_bucket_lifecycle_configuration.this, aws_s3_bucket_public_access_block.this, aws_s3_bucket_server_side_encryption_configuration.this, aws_s3_bucket.this, aws_secretsmanager_secret.worker (+12 more)

### Community 228 - "test_bedrock_proxy.py"
Cohesion: 0.17
Nodes (10): _docker(), _image(), MemoryStore, Proxy, proxy(), read_file(), settings(), test_a_stream_is_translated_into_bedrock_events() (+2 more)

### Community 229 - "test_login_runner.py"
Cohesion: 0.17
Nodes (12): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), test_login_arguments_are_validated_and_errors_never_echo_values(), test_no_grant_expired_grant_and_used_grant_mean_read_only() (+4 more)

### Community 230 - "MemoryQueue"
Cohesion: 0.13
Nodes (3): FlakyQueue, MemoryQueue, test_the_relay_keeps_dispatching_while_jira_reporting_hangs()

### Community 231 - "browser_app.py"
Cohesion: 0.12
Nodes (3): Handler, _redirect(), Handler

### Community 232 - "test_webhook_ingress_policy.py"
Cohesion: 0.16
Nodes (12): _actions(), _policy(), _statement(), test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only(), test_dynamodb_is_limited_to_the_intake_partitions(), test_logs_are_limited_to_the_function_log_group(), test_no_other_service_is_granted(), test_policy_has_only_the_dynamodb_and_logs_statements() (+4 more)

### Community 233 - "test_a_multi_repository_story_in_manual_mode_completes_its_parent_once"
Cohesion: 0.15
Nodes (13): cli(), test_a_crashed_last_attempt_ends_dead_terminal_and_reported_once_despite_jira_failures(), pending_report(), posted(), report_item(), test_a_multi_repository_story_in_manual_mode_completes_its_parent_once(), at_final(), b_ended() (+5 more)

### Community 234 - "test_browser_login_redirect_docker.py"
Cohesion: 0.19
Nodes (10): bodies(), login(), _requirements(), test_a_307_or_308_answer_to_the_login_post_never_repeats_the_password(), test_a_get_redirect_chain_to_a_state_changing_path_never_reaches_it(), test_a_redirect_of_the_login_post_to_a_state_changing_path_is_not_followed(), test_a_second_submit_button_with_a_state_changing_query_makes_it_no_login_form(), test_the_plain_login_still_signs_in_with_exactly_one_post() (+2 more)

### Community 235 - "module.webhook"
Cohesion: 0.14
Nodes (16): aws_cloudwatch_log_group.worker, aws_secretsmanager_secret.webhook, Terraform module: infra/terraform/aws, module.webhook, output.bucket_name, output.webhook_api_id, output.webhook_function_name, output.webhook_secret_name (+8 more)

### Community 236 - "test_sandbox_cleanup.py"
Cohesion: 0.19
Nodes (7): _PlantsEntry, _Raises, test_an_agent_created_link_or_special_file_fails_the_attempt_closed(), test_the_sandbox_and_workspace_are_cleaned_when_the_agent_raises(), test_the_sandbox_and_workspace_are_cleaned_when_the_phase_is_cancelled(), _to_implementation(), _workspaces()

### Community 237 - "check_execution_image.py"
Cohesion: 0.21
Nodes (9): build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image(), main(), resolve_image() (+1 more)

### Community 238 - "test_workflow.py"
Cohesion: 0.24
Nodes (11): approve(), status(), test_a_profile_without_the_python_toolchain_blocks_the_attempt(), test_a_rejected_plan_ends_the_workflow(), test_a_thread_index_failure_never_fails_the_phase(), test_a_validation_failure_is_repaired_once_with_feedback(), test_an_operator_rejection_at_the_final_gate_names_that_gate(), test_an_operator_rejection_reason_is_shown_in_jira() (+3 more)

### Community 239 - "CostReporter"
Cohesion: 0.16
Nodes (6): CostReporter, run(), test_failed_task_report_prints_its_accumulated_cost(), status(), test_paused_attempts_are_not_reported_until_they_finish(), test_worker_restart_recovers_session_and_task_totals_from_persisted_records()

### Community 240 - "parse_task_options"
Cohesion: 0.25
Nodes (11): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_free_text_in_the_description_is_never_an_option(), test_missing_null_or_empty_is_no_option_so_no_tests() (+3 more)

### Community 241 - ".run_once"
Cohesion: 0.15
Nodes (10): test_a_dead_hook_gets_the_code_and_a_failing_one_is_listed_again(), refused(), test_a_failing_on_dead_hook_never_escapes(), refused(), test_a_job_that_ends_dead_runs_its_kind_on_dead_hook_once(), on_dead(), refused(), test_a_refusal_the_store_did_not_record_as_dead_runs_no_hook() (+2 more)

### Community 242 - "Page"
Cohesion: 0.26
Nodes (14): collect_pages(), Page, _fetcher(), fetch(), test_collects_all_pages(), test_empty_first_page(), fetch(), test_exact_boundary_is_not_truncated() (+6 more)

### Community 243 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.12
Nodes (17): 1. Daily commands, 2. Failure: `validation_failed` with `plan_scope: outside the approved plan: <test file>`, 3. How to read a failed issue, 4. Issue attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-issue`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/revise`, ADR-022) (+9 more)

### Community 244 - "with"
Cohesion: 0.15
Nodes (17): GITHUB_TOKEN, IMAGE_PIN_SOURCE, steps, env, id, if, name, run (+9 more)

### Community 245 - "with"
Cohesion: 0.15
Nodes (17): GITHUB_TOKEN, IMAGE_PIN_SOURCE, steps, env, id, if, name, run (+9 more)

### Community 246 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 247 - "safe_prose"
Cohesion: 0.18
Nodes (11): clarification_detail(), safe_prose(), shorten(), test_a_dot_inside_a_name_is_not_a_sentence_end(), test_a_long_text_ends_after_its_last_whole_sentence(), test_a_secret_beyond_the_cut_still_withholds_the_whole_text(), test_a_text_that_fits_is_unchanged_apart_from_its_whitespace(), test_one_unbroken_token_is_cut_where_it_must_be() (+3 more)

### Community 248 - "logged_in_driver"
Cohesion: 0.16
Nodes (7): Cdp, Context, logged_in_driver(), _new_page(), _noop(), test_a_failed_storage_clear_is_a_failed_login_and_replaces_the_context(), test_a_successful_login_clears_storage_of_every_other_origin_before_the_lock_lifts()

### Community 249 - "test_settings_docs.py"
Cohesion: 0.22
Nodes (13): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_a_short_list_of_settings_once_each(), test_env_example_offers_the_optional_settings_commented_out() (+5 more)

### Community 250 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (16): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Behaviour before this ADR (C2), Context, Decision, Hardening and verified behaviour (2026-11-26), Interim change already made (within current C2) (+8 more)

### Community 251 - "linux-sandbox-acceptance.yml"
Cohesion: 0.12
Nodes (15): runs-on, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run, jobs (+7 more)

### Community 252 - "acceptance/test_runner.py"
Cohesion: 0.14
Nodes (6): _junit(), _terraform(), test_a_timeout_is_exit_124(), test_apply_push_and_vendor_hosts_are_refused(), test_child_processes_see_no_vendor_credentials(), test_terraform_gate_initialises_each_root_without_a_backend_before_validate()

### Community 253 - "main"
Cohesion: 0.19
Nodes (7): run_acceptance(), main(), run(), _report(), test_a_blocked_report_exits_1(), test_acceptance_without_a_command_exits_2(), test_local_exits_0_only_for_technical_approval()

### Community 254 - "test_command_policy.py"
Cohesion: 0.26
Nodes (13): check(), test_allowed_commands(), test_bad_cwd(), test_cross_family_executables_are_rejected(), test_cwd_ok(), test_denied_commands(), test_empty_argv(), test_environment_is_allow_listed() (+5 more)

### Community 255 - "JobRetryableError"
Cohesion: 0.22
Nodes (6): 6.2 Refusal, retry and failure paths, 5.4 Retries and failure, JobRetryableError, DeliveryOutcomeUnknownError, FailureReportError, TransientStepError

### Community 256 - "S2138: dynamic browser access (architecture)"
Cohesion: 0.13
Nodes (15): 10. Downloads and uploads, 11. Events, 12. Limitations (stated up front), 16. Security close-out (read-only browsing and denied host addresses), 18. AWS deployment notes (browser), 19. Browser image release identity (implemented; the manifest `release/browser-image.json` is committed), 1. Goal and non-goals, 2. Three execution responsibilities (+7 more)

### Community 257 - "steps"
Cohesion: 0.13
Nodes (15): steps, IMAGE_PIN_SOURCE, REQUIRE_DOCKER, env, if, name, run, uses (+7 more)

### Community 258 - "aws/variables.tf"
Cohesion: 0.24
Nodes (14): data.aws_vpc.worker, local.worker_environment, var.app_env, var.aws_region, var.browser_enabled, var.checkpoint_ttl_days, var.git_commit_identity_email, var.git_commit_identity_name (+6 more)

### Community 260 - "summary_selection.py"
Cohesion: 0.13
Nodes (5): check_repositories(), RefusedError, repository_mappings(), require_loopback(), RepositoryMappingReader

### Community 261 - "._generate"
Cohesion: 0.15
Nodes (3): _bedrock_error(), _generate(), _generate()

### Community 262 - "Getting started: setup and run"
Cohesion: 0.14
Nodes (14): 10. Local POC demo on Floci, 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create an issue (+6 more)

### Community 263 - "Multi-repository issues"
Cohesion: 0.14
Nodes (14): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent issue), Lifecycle (+6 more)

### Community 264 - "test_plan_test_paths.py"
Cohesion: 0.28
Nodes (7): _plan(), _scope(), test_kan57_shape_passes_plan_scope_and_completion(), test_other_layouts(), test_plan_test_path(), test_unnamed_file_and_delete_still_rejected(), test_unusable_entries_allow_nothing()

### Community 265 - "Advanced: the default is fine"
Cohesion: 0.15
Nodes (13): Advanced: the default is fine, Agent loop semantics, Budgets and limits, Common (all processes), GitHub, Jira REST, Lambda webhook intake, Model provider and Deep Agent (+5 more)

### Community 266 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 267 - "branch.py"
Cohesion: 0.26
Nodes (6): branch_name(), checked_branch_format(), _fill(), is_delivery_branch(), _valid_ref(), test_a_key_too_long_for_the_limit_is_refused()

### Community 268 - "python_toolchain.py"
Cohesion: 0.23
Nodes (4): container_env(), launcher_argv(), PythonContainerToolchain, runs_pytest()

### Community 269 - "HangingBeatQueue"
Cohesion: 0.17
Nodes (7): HangingBeatQueue, test_a_handler_that_finishes_after_a_heartbeat_timeout_is_not_completed(), test_a_handler_that_swallows_the_shutdown_cancel_is_never_completed(), test_a_hung_heartbeat_does_not_delay_a_job_that_finishes_in_time(), quick(), stubborn(), test_worker_shutdown_with_a_hung_heartbeat_stops_cleanly()

### Community 270 - "Ctx"
Cohesion: 0.22
Nodes (4): Ctx, _failing_release(), _refused_start(), test_a_refusal_after_the_claim_releases_the_slot()

### Community 272 - "local/main.tf"
Cohesion: 0.27
Nodes (9): aws_dynamodb_table.local, aws_s3_bucket.artifacts, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq, Terraform module: infra/terraform/local, local.dynamodb_tables, local.prefix, provider.aws (+1 more)

### Community 273 - "test_jira_report_dynamo.py"
Cohesion: 0.26
Nodes (7): rig(), test_a_permanent_failure_is_recorded_once(), test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_cancel_settles_only_a_pending_report(), test_requeue_refuses_a_cancelled_report(), test_requeue_sends_only_a_permanent_failure_back_to_the_retry_index(), test_transient_rounds_are_retried_from_the_index_and_bounded()

### Community 274 - "tests/conftest.py"
Cohesion: 0.24
Nodes (6): _isolated_cwd(), _no_real_github_or_jira(), guarded(), guarded_async(), _refuse_vendors(), settings()

### Community 276 - "test_e2e_support.py"
Cohesion: 0.26
Nodes (5): _docker(), ready(), test_a_live_sandbox_is_a_skip_with_a_reason(), test_everything_ready_means_no_skip(), test_missing_prerequisites_are_skips_with_a_reason()

### Community 277 - "AI Code Change Agent"
Cohesion: 0.18
Nodes (11): AI Code Change Agent, Documentation, End-to-end flow, Features, Not built yet, Opt-in and opt-out, Pending testing, Quick start (+3 more)

### Community 278 - "redact_sensitive"
Cohesion: 0.24
Nodes (6): redact_sensitive(), _scrub(), test_a_token_in_any_logged_value_is_masked(), test_every_sensitive_key_family_is_redacted(), test_github_token_and_authorization_log_fields_are_redacted(), test_redacts_sensitive_keys()

### Community 279 - "egress_proxy.py"
Cohesion: 0.33
Nodes (6): decide(), global_addresses(), handle(), log(), main(), pipe()

### Community 280 - "Browser"
Cohesion: 0.18
Nodes (3): Browser, test_a_closed_guard_session_marks_the_runner_crashed(), test_the_guard_is_enabled_for_every_request_before_any_page_opens()

### Community 281 - "test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down"
Cohesion: 0.18
Nodes (3): _ExecutorCostQuery, test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down(), worker_app()

### Community 282 - "Automated Jira-to-draft-PR pipeline"
Cohesion: 0.20
Nodes (10): Automated Jira-to-draft-PR pipeline, Automatic policy gates, Configuration (production-like), Failure, retry and idempotency, Flow, Jira reporting, LLM cost, Onboarding a repository (no registration, no redeploy) (+2 more)

### Community 283 - "unobtainable"
Cohesion: 0.20
Nodes (10): Implemented form, Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Packages that cannot be obtained, Supply chain, When it runs (+2 more)

### Community 284 - "Docker debugging"
Cohesion: 0.20
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 285 - "GitHub setup (personal access token)"
Cohesion: 0.20
Nodes (10): Classic tokens, Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access token), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 286 - "images"
Cohesion: 0.20
Nodes (9): defaultDockerImage, images, architecture, creationDate, description, dockerImage, guestRuntime, imageId (+1 more)

### Community 287 - "DeliveryPublishers"
Cohesion: 0.24
Nodes (3): DeliveryPublisher, DeliveryPublishers, publishers()

### Community 288 - "test_sandbox_docker.py"
Cohesion: 0.33
Nodes (7): _docker(), docker_ready(), leftovers(), start(), test_the_deep_agent_plans_and_implements_inside_the_real_sandbox(), test_the_planning_sandbox_cannot_change_the_workspace(), test_the_sandbox_is_isolated_and_bounded()

### Community 289 - "BeatScriptQueue"
Cohesion: 0.22
Nodes (5): BeatScriptQueue, test_a_hung_heartbeat_times_out_before_the_lease_runs_out_and_records_nothing(), slow(), test_inner_timeouts_that_persist_give_up_before_the_lease_expires(), test_persistent_heartbeat_failure_gives_up_before_the_lease_expires()

### Community 290 - "Architecture"
Cohesion: 0.22
Nodes (9): Architecture, Attempt states, Components, Components, Flow, Issue attachments, Multi-repository issues and research, State and persistence (+1 more)

### Community 291 - "Jira webhook setup"
Cohesion: 0.22
Nodes (9): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/revise`), Task option: Add tests (optional) (+1 more)

### Community 292 - "docker/__init__.py"
Cohesion: 0.28
Nodes (3): test_ordinary_paths_are_not_state_changing(), test_state_changing_paths_are_recognised_after_percent_decoding(), test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them()

### Community 293 - "Deploy ACCA"
Cohesion: 0.25
Nodes (8): 1. Test the whole stack locally on Floci, 2. What you need for AWS, 3. Apply, 4. Set the secrets, 5. Check, 6. Update and destroy, A real run on the local instance (optional; calls Jira, GitHub and a paid model), Deploy ACCA

### Community 294 - "Python execution and documentation research"
Cohesion: 0.25
Nodes (8): Allowed commands, Dependency preparation (ADR-010), Documentation research (harness side), Execution image, Pytest plugins and validation outcomes, Python execution and documentation research, Sandbox, TODO: other languages

### Community 298 - "How the project works (end to end)"
Cohesion: 0.29
Nodes (7): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository issue, Safety in one place, Single-repository issue, Where to go next

### Community 299 - "sitecustomize.py"
Cohesion: 0.33
Nodes (3): _exact(), wrapper(), _has_exact_case()

### Community 301 - "AWS deployment readiness"
Cohesion: 0.33
Nodes (6): 1. What is proven locally, 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary)

### Community 302 - "floci"
Cohesion: 0.33
Nodes (5): FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH, environment, volumes, services, floci

### Community 304 - "test_session_deny_args.py"
Cohesion: 0.47
Nodes (3): make(), test_a_hostile_value_stays_one_argument(), test_deny_additions_become_flag_value_pairs()

### Community 305 - "_crash_naming_the_attempt"
Cohesion: 0.33
Nodes (4): start(), _crash_naming_the_attempt(), crash(), test_adopting_an_attempt_the_record_names_never_moves_it_back()

### Community 306 - "ADR-012: LLM usage and cost ledger"
Cohesion: 0.40
Nodes (4): ADR-012: LLM usage and cost ledger, Consequences, Context, Decision

### Community 307 - "ADR-014: Floci as the local AWS emulator"
Cohesion: 0.40
Nodes (5): ADR-014: Floci as the local AWS emulator, Consequences, Context, Decision, Rejected alternatives

### Community 308 - "ADR-015: DynamoDB, SQS and S3 as the application's persistence"
Cohesion: 0.40
Nodes (5): ADR-015: DynamoDB, SQS and S3 as the application's persistence, Bedrock through Floci: canary (2026-11-27, owner-approved), Consequences, Context, Rejected alternatives

### Community 309 - "ADR-017: Jira Story attachments as multimodal agent input"
Cohesion: 0.40
Nodes (5): ADR-017: Jira Story attachments as multimodal agent input, Alternatives rejected, Consequences, Context, Decision

### Community 310 - "ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection"
Cohesion: 0.40
Nodes (5): ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope)

### Community 311 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 312 - "retry_delay_seconds"
Cohesion: 0.40
Nodes (3): backoff_seconds(), retry_delay_seconds(), test_backoff_is_exponential_and_capped()

### Community 315 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 316 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 317 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 318 - "ADR-020: Repository registry removed"
Cohesion: 0.50
Nodes (3): ADR-020: Repository registry removed, Consequences, Context

### Community 319 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 320 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.50
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 321 - "S2114-DEPLOYMENT-READINESS-REPORT.md"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

### Community 322 - "_in_monitor_thread"
Cohesion: 0.67
Nodes (3): _in_monitor_thread(), body(), settle()

### Community 325 - "ADR-013: Multi-repository Stories by parent/child fan-out"
Cohesion: 0.67
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 4037 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **86 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CodeChangeAttempt` connect `CodeChangeAttempt` to `dataclasses`, `revision.py`, `test_multirepo.py`, `orchestration/intake.py`, `CodeChangeRequest`, `change_store.py`, `keys.py`, `runtime.py`, `pytest`, `asyncio`, `Coordinator`, `steps.py`, `AttemptStatus`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Table` (e.g. with `DynamoChangeUnitOfWork` and `DynamoJiraReportStore`) actually correct?**
  _`Table` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `dataclasses` be split into smaller, more focused modules?**
  _Cohesion score 0.030377399650959862 - nodes in this community are weakly interconnected._
- **Why does `DurableJiraReporter` connect `DurableJiraReporter` to `test_multirepo.py`, `MemoryChanges`, `MemoryReportStore`, `test_dead_jobs.py`, `composition.py`, `CommentJira`, `worker_app`, `test_jira_report_dynamo.py`, `operations.py`, `asyncio`, `make_rig`, `test_story_and_reporting.py`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._
- **Are the 187 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 187 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_multirepo.py` be split into smaller, more focused modules?**
  _Cohesion score 0.035789347264757104 - nodes in this community are weakly interconnected._