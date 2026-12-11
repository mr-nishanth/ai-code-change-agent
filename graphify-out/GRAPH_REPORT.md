# Graph Report - ai-code-change-agent

## Corpus Check
- 689 files · ~645,582 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 22 file(s) not represented in the graph (top: (none) 11, .tftpl 3, .example 2)

## Summary
- 14452 nodes · 48580 edges · 383 communities (306 shown, 77 thin omitted)
- Extraction: 84% EXTRACTED · 16% INFERRED · 0% AMBIGUOUS · INFERRED: 7918 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- pathlib
- manifests.py
- typing
- steps.py
- CheckStatus
- test_run_issue.py
- workspaces/models.py
- uuid
- test_coding_agent.py
- validation/test_runner.py
- delivered
- dataclasses
- CodeChangeSteps
- attachments.py
- S3ArtifactStore
- FileChange
- AttemptStatus
- DockerWorkspaceRuntime
- agent.py
- revision.py
- Table
- test_pipeline_floci.py
- publisher.py
- test_lambda_handler.py
- json
- BaselineError
- deploy_webhook_lambda_floci.py
- Coordinator
- test_session.py
- JobFailedError
- DynamoSqsJobQueue
- TaskOption
- test_agent_tools.py
- httpx
- test_browser_e2e_local.py
- make_rig
- ProcessResult
- argparse
- AwsClients
- keys.py
- DynamoWebhookRepository
- CodeChangeRequest
- test_dependency_preparer.py
- DependencyPolicyError
- subprocess
- test_linux_sandbox_acceptance_script.py
- test_browser_e2e_offline.py
- test_login_adapter.py
- test_outcome_classification.py
- run_launcher
- test_multirepo.py
- Job
- test_workspace_reaper.py
- PlaywrightDriver
- test_baseline_reader.py
- test_credentials.py
- browser/test_evidence.py
- test_dependency_inventory.py
- Settings
- test_source_coverage.py
- ArtifactScope
- ArtifactKind
- test_operations.py
- usage_store.py
- GitHubTokenAuth
- DestinationPolicy
- BrowserSession
- test_publisher_unit.py
- transactions.py
- MemoryChanges
- asyncio
- logging.py
- config.py
- browser_tools.py
- test_token.py
- _Scanner
- jira/errors.py
- receive.py
- ParentStatus
- worker_app
- StoryContext
- test_slice5_security_fixes.py
- re
- run_issue.py
- dynamodb/errors.py
- test_review_fixes.py
- Worker
- StepResult
- destinations.py
- test_llm_provider.py
- usage.py
- test_pytest_env.py
- pytest
- Path
- test_receive_webhook.py
- release_manifest.py
- targets.py
- DockerDependencyPreparer
- ArtifactMeta
- CommentJira
- test_collector_hardening.py
- test_execution_adapters.py
- test_story_and_reporting.py
- stores.py
- LocalFilesystemArtifactStore
- test_revision_dynamo.py
- test_portable_paths.py
- queue.py
- make_client
- ResumeHandler
- FakeGitHub
- test_intake_resolution.py
- test_dependency_selection.py
- ast
- env_contract.py
- Outcome
- test_queue_stubbed.py
- result_frames.py
- test_result_capture.py
- test_workflow.py
- test_result_capture_fix_wave2.py
- source_coverage.py
- rules.py
- aws_lambda_function.webhook
- mapper.py
- 2.2 Worker (`worker_app`, `composition.py:517-664`)
- DurableJiraReporter
- ImplementationReport
- test_dependency_bundle_docker.py
- credentials.py
- test_login_runner.py
- FakeDriver
- composition.py
- test_publisher_revision.py
- JiraIssue
- browser_proxy.py
- test_transient_step_errors.py
- PriceTable
- dynamodb/__init__.py
- test_image_identity.py
- test_reference_fetcher.py
- test_linux_sandbox_acceptance.py
- test_makefile.py
- score.py
- test_usage_dynamo.py
- test_delivery_and_report_retry.py
- safety.py
- browser/runner.py
- json_response
- test_costs.py
- AttachmentGuard
- test_execution_image.py
- pipeline.py
- test_model_fallback.py
- test_resolver_tls.py
- Rig
- test_settings.py
- test_checkpointer_dynamo.py
- test_execution_release_candidate.py
- ResolverEgress
- test_slice4_config.py
- test_browser_release.py
- test_graphify_hook.py
- os
- test_reference_hosts.py
- test_workflow_browser.py
- fetcher.py
- test_jira_webhook_simulator.py
- FakeContext
- test_workspace_limits.py
- execution_references.py
- test_env_scripts.py
- graphify-validation.yml
- test_local_status.py
- test_release_enforcement.py
- test_errors.py
- test_delivery_evidence.py
- test_delivery_eligibility.py
- test_resolver_tls_docker.py
- test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job
- environment
- browser-image-release.yml
- execution-image-release.yml
- _SafeRepoReader
- GateStatus
- test_agent_integration.py
- test_preflight.py
- test_branch_format.py
- HostAddresses
- build_lambda_package.py
- WorkspaceMonitor
- test_repair_cycles.py
- test_table_schema.py
- search_docs
- ArtifactIntegrityError
- test_teardown_shield.py
- test_pipeline.py
- _env.sh
- test_issue_targets.py
- test_verify_cli.py
- HttpReferenceFetcher
- test_private_policy.py
- test_live_repository_check.py
- LimitBreach
- test_reference_search.py
- test_task_options_workflow.py
- test_lambda_package.py
- test_report_attachment_section.py
- .run_once
- test_aws_terraform.py
- AI Code Change Agent: Low-Level Design
- DynamoDB data model, job model and checkpointer
- aws_instance.worker
- test_checkpointer.py
- ReferenceRefusedError
- to_rich_text
- test_execution_references.py
- build_search_tool
- Automated Jira-to-draft-PR pipeline
- Local end-to-end run: one real Jira issue, one command
- urllib_parse
- data.tf
- doctor.py
- test_workspace_limits_docker.py
- Page
- test_bedrock_proxy.py
- test_jira_attachments.py
- logged_in_driver
- acceptance/report.py
- test_composition_wires_one_auth_object_and_least_privilege
- test_webhook_ingress_policy.py
- module.webhook
- check_execution_image.py
- acceptance/runner.py
- parse_task_options
- BeatScriptQueue
- test_webhook_items.py
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- with
- with
- floci
- Result
- _ProcessDuplex
- jira_reports.py
- test_e2e_support.py
- test_settings_docs.py
- Operations runbook: local commands and troubleshooting
- linux-sandbox-acceptance.yml
- WorkspaceQuota
- test_command_policy.py
- steps
- aws/variables.tf
- test_browser_login_redirect_docker.py
- test_boundaries.py
- Reporter
- ._generate
- Getting started: setup and run
- test_default_on.py
- base64
- AI Code Change Agent: High-Level Design
- Advanced: the default is fine
- Code graph (Graphify)
- Multi-repository issues
- safe_prose
- test_dynamo_call_counts.py
- test_a_file_that_grew_after_its_size_was_checked_is_refused
- Architecture decisions (owner-approved 2026-11-25)
- local/main.tf
- egress_proxy.py
- build_parser
- main
- adf.py
- tests/conftest.py
- Tally
- Docker debugging
- .execute
- _SpaceArbiter
- BrowserEvidenceContext
- test_workflow_attachments.py
- Architecture
- GitHub setup (personal access token)
- check_no_secret_names
- images
- BrowserPort
- test_an_unexpected_error_in_a_scan_fails_closed
- test_each_job_runs_inside_its_own_job_context
- Deploy ACCA
- LLM API usage and cost tracking
- Python execution and documentation research
- Jira webhook setup
- build_attachment_collector
- _Port
- ParentReportHandler
- test_a_validation_command_over_the_entry_cap_fails_without_a_repair
- AWS deployment readiness
- floci
- AI Code Change Agent
- test_session_deny_args.py
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API
- ADR-017: Jira Story attachments as multimodal agent input
- ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- ADR-024: Platform-owned test result capture
- test_a_failed_refresh_never_shrinks_the_known_host_addresses
- reference_sources.yaml
- Architecture documentation
- ADR-013-multi-repository-fan-out.md
- ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence
- ADR-019: Live PAT repository resolution
- ADR-020: Repository registry removed
- ADR-022: Same-PR review revisions triggered by a Jira comment
- S2114 deployment readiness report
- Tracker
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
2. `Settings` - 248 edges
3. `ArtifactScope` - 180 edges
4. `FileChange` - 163 edges
5. `DependencyPolicyError` - 156 edges
6. `CodeChangeAttempt` - 150 edges
7. `CodeChangeSteps` - 143 edges
8. `make_rig()` - 141 edges
9. `Job` - 131 edges
10. `ChangeOp` - 126 edges

## Surprising Connections (you probably didn't know these)
- `Decision` --references--> `CodingAgent`  [INFERRED]
  docs/decisions/ADR-012-llm-usage-and-cost-ledger.md → src/ai_code_change_agent/agents/coding/agent.py
- `Browser tools in the agent (S2138 slice 3, security close-out)` --references--> `browser_open()`  [INFERRED]
  docs/SECURITY.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `12.1 Fields` --references--> `search_docs()`  [INFERRED]
  docs/architecture/LLD.md → src/ai_code_change_agent/agents/coding/tools.py
- `Worker: research tools` --references--> `search_docs()`  [INFERRED]
  docs/CONFIGURATION.md → src/ai_code_change_agent/agents/coding/tools.py
- `9. Evidence and redaction` --references--> `ArtifactService`  [INFERRED]
  docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md → src/ai_code_change_agent/application/artifacts/service.py

## Import Cycles
- None detected.

## Communities (383 total, 77 thin omitted)

### Community 0 - "pathlib"
Cohesion: 0.02
Nodes (70): 7.7 Workspace limits, meta.json and the reaper, 7.8 Execution adapters, _exact(), wrapper(), _has_exact_case(), InvalidChangeError, ProtectedPathError, UnsafePathError (+62 more)

### Community 1 - "manifests.py"
Cohesion: 0.03
Nodes (91): DependencyBundle, DependencyPreparer, inventory_summary(), PythonDependencyToolchain, DependencyToolchain, compact_inventory(), failed_inventory(), InventoryNotice (+83 more)

### Community 2 - "typing"
Cohesion: 0.03
Nodes (72): 3.3 Intake job (`code_change.intake`), 3.4 Repository resolution (live, PAT-authorised; no model), 3. Jira intake, RepositoryAccess, ResolutionRetryableError, named_reference(), plan_dependencies(), Preflight (+64 more)

### Community 3 - "steps.py"
Cohesion: 0.02
Nodes (67): 4.7 Checkpoints and S3 offload, 7.1 Image, 7.2 Agent sandbox (one per phase), 7.3 Workspace baseline (no git clone), 7.5 Dependency provisioning and egress proxy, 7.6 Cleanup, 7. Docker execution, _as_list() (+59 more)

### Community 4 - "CheckStatus"
Cohesion: 0.04
Nodes (94): 7.4.2 Outcomes and aggregation, 7.4.3 Repair eligibility and routing, Decision, redact_text(), _check_detail(), error_head(), _failed_commands(), failing_tests() (+86 more)

### Community 5 - "test_run_issue.py"
Cohesion: 0.03
Nodes (77): attachment_preview(), check_environment(), gh_check(), issue_status(), main(), preflight(), ProviderRepositoryState, RepositoryAccessError (+69 more)

### Community 6 - "workspaces/models.py"
Cohesion: 0.03
Nodes (53): ChangeLimits, CleanupResult, ResultCapture, TreeEntry, TreeManifest, WorkspaceHandle, WorkspaceSpec, WorkspaceRuntime (+45 more)

### Community 7 - "uuid"
Cohesion: 0.04
Nodes (58): CodeChangeService, retry_concurrent(), actor_allowed(), _approval_payload(), ApprovalAuthority, format_timestamp(), _mac(), ApprovalRequiredError (+50 more)

### Community 8 - "test_coding_agent.py"
Cohesion: 0.05
Nodes (80): Revision slots (2026-12-08), Review revisions (ADR-022), main(), AgentRunError, CodingAgent, CodingAgentConfig, StoryAttachment, transient_cause() (+72 more)

### Community 9 - "validation/test_runner.py"
Cohesion: 0.03
Nodes (70): 7.4.5 Platform test result capture, storable_text(), CommandBlockedError, ApprovedCommand, CommandResult, authorise_command(), CommandPolicy, finish() (+62 more)

### Community 10 - "delivered"
Cohesion: 0.04
Nodes (90): FakePullRequests, RecordingReporter, Ctx, delivered(), paused_at_final(), RevisionAgent, test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused() (+82 more)

### Community 11 - "dataclasses"
Cohesion: 0.04
Nodes (86): CommandStatus, WorkspaceStatus, CommandKind, bad(), CommandRule, _rule(), ToolchainPolicy, Finding (+78 more)

### Community 12 - "CodeChangeSteps"
Cohesion: 0.04
Nodes (28): 6.2 Steps (`orchestration/steps.py`), canonical_json(), load_verified(), sha256_hex(), store_model(), StoredArtifact, DeliveryManifest, AutomaticDecisionDoc (+20 more)

### Community 13 - "attachments.py"
Cohesion: 0.04
Nodes (84): 6.4 The Deep Agent, Flow, media_tokens(), Budget, Candidate, check_content(), check_metadata(), context_budget_reason() (+76 more)

### Community 14 - "S3ArtifactStore"
Cohesion: 0.03
Nodes (50): ArtifactError, ArtifactIntegrityError, ArtifactNotFoundError, ArtifactRedactionError, ArtifactSecretError, ArtifactTooLargeError, prepare_for_storage(), decode_meta() (+42 more)

### Community 15 - "FileChange"
Cohesion: 0.05
Nodes (86): Platform test result capture (ADR-024), ChangeOp, FileChange, changeset(), Decision, touches_test_config(), _docker(), docker_ready() (+78 more)

### Community 16 - "AttemptStatus"
Cohesion: 0.04
Nodes (60): 5.1 Unit of work, Decision, wrapper(), retry_delay(), RetryingService, ActiveAttemptError, ChangeConflictError, ChangeError (+52 more)

### Community 17 - "DockerWorkspaceRuntime"
Cohesion: 0.05
Nodes (35): current_claim(), WorkspaceRuntimeError, OwnershipReader, ReapPolicy, DockerWorkspaceRuntime, kill(), kill(), _empty_directory() (+27 more)

### Community 18 - "agent.py"
Cohesion: 0.03
Nodes (44): _is_bad_request(), _is_request_too_large(), _part_size(), request_bytes(), request_size(), _single_agent_profile(), task_message(), _without() (+36 more)

### Community 19 - "revision.py"
Cohesion: 0.04
Nodes (21): 6.2.1 Review revision job (`code_change.revise`, ADR-022), JobRetryableError, CommentReader, PullRequestReader, RevisionConflictError, RevisionStore, can_transition(), newest_delivered() (+13 more)

### Community 20 - "Table"
Cohesion: 0.05
Nodes (72): Table, acli(), cli(), cli_env(), _env(), _job(), test_changes_approve_is_hash_bound_and_sends_the_resume_job(), test_costs_by_attempt_and_issue_from_the_dynamodb_ledger() (+64 more)

### Community 21 - "test_pipeline_floci.py"
Cohesion: 0.05
Nodes (55): build_change_service(), docker(), Resources, KillOnFirstCall, main(), all_s3_objects(), assert_token_never_stored(), change_items() (+47 more)

### Community 22 - "publisher.py"
Cohesion: 0.05
Nodes (31): 8. GitHub integration, DeliveryError, WorkflowError, DeliveryPublisher, DeliveryPublishers, DeliveryReceipt, DeliveryRequest, DeliveryStep (+23 more)

### Community 23 - "test_lambda_handler.py"
Cohesion: 0.07
Nodes (70): reset(), WebhookHandler, http_api_event(), post(), body_bytes(), headers(), payload(), InMemoryWebhookRepository (+62 more)

### Community 24 - "json"
Cohesion: 0.04
Nodes (47): _empty_bucket(), pytest_collection_modifyitems(), resources(), pytest_collection_modifyitems(), _count(), handler(), _items(), _settings() (+39 more)

### Community 25 - "BaselineError"
Cohesion: 0.06
Nodes (30): BaselineReaders, ProviderRepository, RepositoryBaselineReader, VerifiedBaseline, BaselineError, BaselineFile, BaselineSource, TargetBaselineProvider (+22 more)

### Community 26 - "deploy_webhook_lambda_floci.py"
Cohesion: 0.05
Nodes (50): _code(), delete(), deploy(), Deployment, _ensure_api(), _ensure_function(), _ensure_role(), find_api_ids() (+42 more)

### Community 27 - "Coordinator"
Cohesion: 0.05
Nodes (17): 8.5 Dead jobs: every DEAD path runs the job kind's hook, _blocked_report(), ChildContext, Coordinator, parent_report_id(), UpstreamContract, Child, ContractDoc (+9 more)

### Community 28 - "test_session.py"
Cohesion: 0.06
Nodes (66): secret_variants(), BrowserSessionError, test_a_network_listing_failure_fails_the_session_closed(), test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash(), test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy(), test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails(), test_session_ids_are_96_bits_and_tmpfs_is_nodev(), test_the_session_passes_only_this_jobs_targets_to_the_proxy_container() (+58 more)

### Community 29 - "JobFailedError"
Cohesion: 0.07
Nodes (46): JobFailedError, IntakeHandler, RepositoryJira, FakeMappings, FakeJira, NoRepositoryJira, UnregisteredRepositoryJira, test_a_description_marker_never_overrides_the_single_selected_repository() (+38 more)

### Community 30 - "DynamoSqsJobQueue"
Cohesion: 0.06
Nodes (26): JobLease, JobStatus, StoreOwnershipReader, encode_timestamp(), new_job(), NewJob, _code(), _Duplicate (+18 more)

### Community 31 - "TaskOption"
Cohesion: 0.05
Nodes (52): TaskOptions, TaskOption, _options_line(), _report_options(), _added_cases(), _argvalues(), _bindings(), _bindings_by_name() (+44 more)

### Community 32 - "test_agent_tools.py"
Cohesion: 0.06
Nodes (70): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+62 more)

### Community 33 - "httpx"
Cohesion: 0.05
Nodes (48): _Budget, classify(), gate_key(), GitHubRateLimitedError, GitHubRequestBudgetError, _int_header(), RateLimit, request_budget() (+40 more)

### Community 34 - "test_browser_e2e_local.py"
Cohesion: 0.07
Nodes (46): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), _requirements(), rig_with(), run_agent() (+38 more)

### Community 35 - "make_rig"
Cohesion: 0.07
Nodes (51): FakeReporter, make_rig(), test_every_skip_reason_reaches_the_prompt_input_and_the_jira_report(), _container(), durable(), FakePreparer, jira_reports(), kinds() (+43 more)

### Community 36 - "ProcessResult"
Cohesion: 0.06
Nodes (57): _drain(), ProcessResult, honest_response(), launcher_module(), FakeRunner, test_a_validation_command_growing_past_the_limit_is_killed_by_name(), run(), slow_fill() (+49 more)

### Community 37 - "argparse"
Cohesion: 0.05
Nodes (38): check(), check_instance(), check_resources(), check_sandbox(), check_webhook_to_worker(), post(), check_worker(), Instance (+30 more)

### Community 38 - "AwsClients"
Cohesion: 0.04
Nodes (32): 8.2 Flows, 9.1 Options, 9.2 DynamoDBSaver facts (source at tag 1.3.0), 9.3 Verified on Floci (2026-11-27, scratch venv, no project files changed), 9.4 Configuration (approved), 9. LangGraph checkpointer, AWS services (DynamoDB, SQS, S3), build_artifact_service() (+24 more)

### Community 39 - "keys.py"
Cohesion: 0.07
Nodes (47): DynamoChangeStore, active_attempt_guard(), agent_thread(), approval(), approval_prefix(), approval_revocation(), approval_revocation_pk(), approval_use() (+39 more)

### Community 40 - "DynamoWebhookRepository"
Cohesion: 0.07
Nodes (46): 3.2 Dedupe and enqueue (one transaction), revision_id_for(), DeliveryIdReused, PersistenceError, ProcessingStatus, ReceivedDelivery, _comment_taken(), _CommentTaken (+38 more)

### Community 41 - "CodeChangeRequest"
Cohesion: 0.04
Nodes (15): AttemptListing, ChangeStore, ChangeUnitOfWork, CodeChangeRequest, MemoryChangeStore, MemoryChangeUow, _State, assigned() (+7 more)

### Community 42 - "test_dependency_preparer.py"
Cohesion: 0.07
Nodes (53): PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), value_after(), FakeDocker (+45 more)

### Community 43 - "DependencyPolicyError"
Cohesion: 0.06
Nodes (35): LockedPackage, DependencyPolicyError, corporate_ca_certificates(), WheelVerifierPort, attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier (+27 more)

### Community 44 - "subprocess"
Cohesion: 0.05
Nodes (44): docker(), main(), default_run(), docker_ready(), egress_hosts(), _docker(), docker_ready(), _delete_bucket() (+36 more)

### Community 45 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (52): _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options(), Profile (+44 more)

### Community 46 - "test_browser_e2e_offline.py"
Cohesion: 0.06
Nodes (39): credentials_file(), anthropic_over_fake_http(), FakeSession, image_sha(), OfflineProvider, passwords(), RealPlanner, scope_of() (+31 more)

### Community 47 - "test_login_adapter.py"
Cohesion: 0.08
Nodes (59): BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession, new_scope(), opened(), Opened (+51 more)

### Community 48 - "test_outcome_classification.py"
Cohesion: 0.08
Nodes (66): _artifacts(), classify_captured(), classify_run(), _input(), _pytest_result(), _records(), _result(), run_pytest() (+58 more)

### Community 49 - "run_launcher"
Cohesion: 0.08
Nodes (57): LauncherRun, run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away(), test_a_test_error_is_recorded_as_error() (+49 more)

### Community 50 - "test_multirepo.py"
Cohesion: 0.09
Nodes (64): 11.5 Multi-repository parent and child, MultiRepoBlockedError, ChildStatus, ReportState, CommentResult, declare(), artifact_service(), entry() (+56 more)

### Community 51 - "Job"
Cohesion: 0.07
Nodes (37): Job, _dead(), FlakyQueue, HangingBeatQueue, job(), MemoryQueue, _ok(), _retry() (+29 more)

### Community 52 - "test_workspace_reaper.py"
Cohesion: 0.07
Nodes (38): AttemptGetter, AttemptStatusReader, Clock, decide(), Evidence, LeaseState, OwnerState, quarantine_removable() (+30 more)

### Community 53 - "PlaywrightDriver"
Cohesion: 0.06
Nodes (10): _host_of(), log(), _origin_of(), _origin_path(), PlaywrightDriver, _port_of(), _request_target(), RunnerError (+2 more)

### Community 54 - "test_baseline_reader.py"
Cohesion: 0.08
Nodes (57): blob_bytes(), commit(), git(), reader_rig(), ReaderRig, add_member(), run(), copy_all() (+49 more)

### Community 55 - "test_credentials.py"
Cohesion: 0.10
Nodes (59): load_credentials(), code_of(), doc(), entry(), load_doc(), test_a_directory_instead_of_a_file_is_refused(), test_a_duplicate_host_inside_one_entry_is_refused(), test_a_fifo_is_not_a_regular_file() (+51 more)

### Community 56 - "browser/test_evidence.py"
Cohesion: 0.07
Nodes (53): BrowserEvidenceSink, _check_pixel_stream(), _check_png(), _chunk_length_ok(), EvidenceStoreError, _one_line(), safe_page_url(), safe_title() (+45 more)

### Community 57 - "test_dependency_inventory.py"
Cohesion: 0.08
Nodes (62): ManifestRecord, _bytes(), _codes(), _config(), _dump(), _excluded(), inventory_dependency_files(), _lock() (+54 more)

### Community 58 - "Settings"
Cohesion: 0.04
Nodes (17): Branch names, Configuration (environment contract), Local only: not settings, Repository mapping and the GitHub token, Settings you set, open_change_service(), _load_settings(), build_reference_tools() (+9 more)

### Community 59 - "test_source_coverage.py"
Cohesion: 0.08
Nodes (52): runs_tests(), answer(), on_run(), run(), run_cli(), outcome_for(), answer(), coverage() (+44 more)

### Community 60 - "ArtifactScope"
Cohesion: 0.06
Nodes (23): ArtifactScope, ScopedArtifacts, AttachmentBundle, AttachmentCollector, AttachmentInput, _list(), model_supports_attachments(), _note() (+15 more)

### Community 61 - "ArtifactKind"
Cohesion: 0.08
Nodes (43): ArtifactKind, ArtifactService, _blobs(), test_the_per_attempt_quota_applies_through_the_service(), artifacts(), _att(), _Broken, _collector() (+35 more)

### Community 62 - "test_operations.py"
Cohesion: 0.06
Nodes (32): _ExecutorCostQuery, FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue() (+24 more)

### Community 63 - "usage_store.py"
Cohesion: 0.07
Nodes (35): _approval(), _attempt(), _listing(), _opt_int(), _opt_str(), _opt_uuid(), _plain(), _request() (+27 more)

### Community 64 - "GitHubTokenAuth"
Cohesion: 0.05
Nodes (25): GitHubTokenAuth, http_date_epoch(), job_grants(), response_message(), _body(), _error(), _forbidden(), GitHubRepositoryClient (+17 more)

### Community 65 - "DestinationPolicy"
Cohesion: 0.08
Nodes (41): DestinationPolicy, fake_dns(), fetch(), get(), make_proxy(), make(), ok(), started() (+33 more)

### Community 66 - "BrowserSession"
Cohesion: 0.10
Nodes (44): BrowserCommandError, BrowserSession, _finish(), connect_via_proxy(), exec_in(), _hits(), _login(), proxy_log() (+36 more)

### Community 67 - "test_publisher_unit.py"
Cohesion: 0.08
Nodes (50): DeliveryTarget, Fault, later_policy(), _no_sleep(), publish_rig(), test_a_name_acca_could_not_have_generated_is_never_written(), test_the_default_branch_is_never_written_even_if_it_looks_like_ours(), base_request() (+42 more)

### Community 68 - "transactions.py"
Cohesion: 0.06
Nodes (19): 4.1 Tables, 4.2 Index usage, 4.4 Conditional writes, `row_version` and transactions, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, TransactionTooLargeError (+11 more)

### Community 69 - "MemoryChanges"
Cohesion: 0.08
Nodes (31): intake_report_id(), MemoryChanges, MemoryReportStore, attempt_in(), dead(), durable_intake(), FakeChild, FakeCoordinator (+23 more)

### Community 70 - "asyncio"
Cohesion: 0.05
Nodes (20): _reap_browser_orphans(), DockerBrowserProvider, BrowserLimits, _docker(), Duplex, _labels(), reap_orphans(), dead() (+12 more)

### Community 71 - "logging.py"
Cohesion: 0.05
Nodes (33): 12.2 Cross-field rules (`core/config.py:343-453`), 1.1 Package tree, 1.2 Entry points, 1. Repository and module architecture, 2.1 Webhook Lambda (`ingress`), bind_log_context(), configure_logging(), get_logger() (+25 more)

### Community 72 - "config.py"
Cohesion: 0.05
Nodes (25): 6.3 Approvals, resolve_declared(), _actor(), add_parsers(), _approver(), ApproverIdentityError, _changes(), _costs() (+17 more)

### Community 73 - "browser_tools.py"
Cohesion: 0.05
Nodes (56): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository issue, Optional: investigate a website the issue names, Safety in one place, Single-repository issue, Where to go next (+48 more)

### Community 74 - "test_token.py"
Cohesion: 0.06
Nodes (27): _document(), run_github(), _text(), _verify(), build_github_auth(), GitHubAuthError, rate_limited(), GitHubAccessVerifier (+19 more)

### Community 75 - "_Scanner"
Cohesion: 0.07
Nodes (14): ExcludedPath, _Facts, _join(), _load_json(), _manifest_root(), _manifest_type(), _parent(), _requirement_names() (+6 more)

### Community 76 - "jira/errors.py"
Cohesion: 0.06
Nodes (21): run(), JiraAuthenticationError, JiraIntegrationError, JiraInvalidIssueReferenceError, JiraIssueNotFoundError, JiraPermissionError, JiraRateLimitError, JiraResponseError (+13 more)

### Community 77 - "receive.py"
Cohesion: 0.06
Nodes (36): 3.1 Webhook verification (Lambda), adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor, CommentEvent, _CommentEvent (+28 more)

### Community 78 - "ParentStatus"
Cohesion: 0.10
Nodes (28): ParentStatus, _child_values(), DynamoMultiRepoStore, _in(), _Refused, all_items(), child(), count_calls() (+20 more)

### Community 79 - "worker_app"
Cohesion: 0.05
Nodes (29): 6.1 Approval gates, Bedrock through Floci (local only): provider `bedrock-floci`, build_coordinator(), cost_of_issue(), build_cost_reporter(), build_github_policy(), build_sandbox_manager(), build_workspace_reaper() (+21 more)

### Community 80 - "StoryContext"
Cohesion: 0.07
Nodes (37): MultiRepoBrief, StoryContext, _attachments_text(), _browser_block(), _forbids_tests(), implementation_system(), implementation_task(), _multi_repo_block() (+29 more)

### Community 81 - "test_slice5_security_fixes.py"
Cohesion: 0.06
Nodes (38): driver(), test_a_malformed_request_url_is_aborted(), test_the_runner_scrubs_each_encoded_form_from_output(), decide(), driver_with_context(), FakeBrowser, FakeGuard, hop() (+30 more)

### Community 82 - "re"
Cohesion: 0.05
Nodes (34): test_compose_pins_the_console_to_loopback(), test_terraform_decodes_the_same_schema_files(), _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux() (+26 more)

### Community 83 - "run_issue.py"
Cohesion: 0.07
Nodes (38): draft_pr_lines(), final_lines(), monitor(), Plan, recorded_prs(), RecordedPr, run(), _run() (+30 more)

### Community 84 - "dynamodb/errors.py"
Cohesion: 0.06
Nodes (15): Classified, classify(), _classify_cancellation(), _Kind, resolve_failure(), RetryPolicy, _system_random(), terminal_error() (+7 more)

### Community 85 - "test_review_fixes.py"
Cohesion: 0.07
Nodes (38): _body_length(), parse_request(), artifacts(), big(), Captures, chunk(), crafted_png(), credential_store() (+30 more)

### Community 86 - "Worker"
Cohesion: 0.06
Nodes (14): backoff_seconds(), _cancelled_by(), _code(), _correlation_ids(), _lost(), retry_delay_seconds(), Worker, bound_log_context() (+6 more)

### Community 87 - "StepResult"
Cohesion: 0.10
Nodes (9): Nodes, _out(), GateState, StepResult, WorkflowSteps, after(), after_validate(), WorkflowState (+1 more)

### Community 88 - "destinations.py"
Cohesion: 0.07
Nodes (27): 13. Official documentation checked (and what it changed), _browser_policy(), canonical_host(), _embedded_ipv4(), endpoint_denials(), is_private(), parse_ip(), parse_legacy_ipv4() (+19 more)

### Community 89 - "test_llm_provider.py"
Cohesion: 0.08
Nodes (33): require_worker_environment(), _build(), build_chat_model(), _floci_bedrock(), bedrock(), floci_bedrock(), s(), test_an_empty_bedrock_endpoint_means_real_bedrock() (+25 more)

### Community 90 - "usage.py"
Cohesion: 0.07
Nodes (20): 6.6 Cost ledger and budget, Capture, Persistence and idempotency, Runaway-cost guards (any model), BudgetExceededError, BudgetGuard, extract_usage(), _int() (+12 more)

### Community 91 - "test_pytest_env.py"
Cohesion: 0.09
Nodes (36): 7.4.1 Pytest plugins, pytest_env(), _release(), container_env(), launcher_argv(), PythonContainerToolchain, runs_pytest(), install() (+28 more)

### Community 92 - "pytest"
Cohesion: 0.09
Nodes (43): discover_repository_dependencies(), discover_dependencies_from_files(), Colour, test_decimals_are_plain_strings(), test_json_documents_over_300_kb_are_refused_with_a_domain_error(), test_json_is_compact_and_keeps_key_order_and_unicode(), test_malformed_timestamps_are_corrupt(), test_naive_timestamps_are_refused() (+35 more)

### Community 93 - "Path"
Cohesion: 0.08
Nodes (35): AttemptChanges, begin(), by_key(), complete_with_report(), expired(), paused_children(), published_backend(), resume_job() (+27 more)

### Community 94 - "test_receive_webhook.py"
Cohesion: 0.09
Nodes (37): RejectionCode, VerificationResult, JiraCloudSignatureVerifier, adf(), sign(), make(), reject_code(), test_content_type_must_be_json() (+29 more)

### Community 95 - "release_manifest.py"
Cohesion: 0.08
Nodes (29): image_label(), _ImageManifest, _load(), load_release_manifest(), ManifestError, _no_duplicates(), release_image_state(), gone() (+21 more)

### Community 96 - "targets.py"
Cohesion: 0.09
Nodes (44): BrowserTarget, _canonical_target_host(), extract_targets(), _label_before(), normalize_url(), NormalizedUrl, Outcome, _rank() (+36 more)

### Community 97 - "DockerDependencyPreparer"
Cohesion: 0.07
Nodes (14): Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Supply chain, Workspace cleanup is a different mechanism, _reap_dependency_orphans(), DockerDependencyPreparer (+6 more)

### Community 98 - "ArtifactMeta"
Cohesion: 0.10
Nodes (7): ArtifactMeta, ArtifactStore, _prefix(), S3Backdoor, ArtifactBackdoor, ArtifactStoreContract, FailingOn

### Community 99 - "CommentJira"
Cohesion: 0.10
Nodes (33): marker(), report_text(), ReportState, rig(), test_a_permanent_failure_is_recorded_once(), test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), test_cancel_settles_only_a_pending_report() (+25 more)

### Community 100 - "test_collector_hardening.py"
Cohesion: 0.12
Nodes (34): JiraAttachment, png_of_size(), artifacts(), att(), collector(), issue(), limits(), manifest() (+26 more)

### Community 101 - "test_execution_adapters.py"
Cohesion: 0.11
Nodes (34): Execution adapters (2026-12-09), execution_adapters(), validation_engine(), ExecutionAdapter, python_adapter(), test_the_composition_image_map_is_python_only(), bound_tests(), check() (+26 more)

### Community 102 - "test_story_and_reporting.py"
Cohesion: 0.07
Nodes (23): 9. Durable Jira reporting, _adf(), _adf_text(), _classify(), CommentStatus, JiraOutcomeReporter, ReportOutcome, _retry_after() (+15 more)

### Community 103 - "stores.py"
Cohesion: 0.10
Nodes (23): _default_store(), _run(), run_mappings(), build_repository_mappings(), RepositoryMapping, DynamoRepositoryMappingStore, MappingExistsError, _MappingKey (+15 more)

### Community 104 - "LocalFilesystemArtifactStore"
Cohesion: 0.08
Nodes (18): encode_meta(), LocalFilesystemArtifactStore, _private_dir(), _read_file(), _write_new(), artifacts(), artifacts(), backdoor() (+10 more)

### Community 105 - "test_revision_dynamo.py"
Cohesion: 0.10
Nodes (27): 4.3 Entities and key patterns, revision(), revision_slot(), DynamoRevisionStore, _opt_str(), _refused(), _Refused, revision_from_item() (+19 more)

### Community 106 - "test_portable_paths.py"
Cohesion: 0.10
Nodes (36): ArtifactStorageError, find_repository_root(), ensure_private_root(), _refuse(), storage_root_diagnostic(), test_root_must_be_absolute_and_private(), test_root_that_is_a_file_is_refused(), test_root_with_a_symlink_component_is_refused() (+28 more)

### Community 107 - "queue.py"
Cohesion: 0.07
Nodes (14): claimed(), JobClaim, JobLeaseReader, JobQueue, _LeaseLost, _ShutdownCancelled, ServiceAttemptStatus, now() (+6 more)

### Community 108 - "make_client"
Cohesion: 0.09
Nodes (30): make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected(), test_non_object_json_rejected() (+22 more)

### Community 109 - "ResumeHandler"
Cohesion: 0.07
Nodes (13): 5.6 Job kinds, AttemptRecovery, _uuid(), ResumeHandler, handler(), FakeGraph, paused_rig(), resume_job() (+5 more)

### Community 110 - "FakeGitHub"
Cohesion: 0.10
Nodes (5): Request, MultiHub, FakeGitHub, _connect(), _timeout()

### Community 111 - "test_intake_resolution.py"
Cohesion: 0.10
Nodes (24): live_resolver(), repo_state(), ScriptedAccess, keyword_for(), mapping_item(), summary_for(), Intake, Jira (+16 more)

### Community 112 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (42): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+34 more)

### Community 113 - "ast"
Cohesion: 0.07
Nodes (30): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_the_reporter_only_adds_a_comment(), files() (+22 more)

### Community 114 - "env_contract.py"
Cohesion: 0.09
Nodes (21): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+13 more)

### Community 115 - "Outcome"
Cohesion: 0.12
Nodes (30): IgnoreReason, IssueRef, Outcome, EventKind, ScopePolicy, comment_payload(), policy(), send() (+22 more)

### Community 116 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 117 - "result_frames.py"
Cohesion: 0.11
Nodes (32): ChangeFocus, verify_run(), captured(), answer(), focus(), frame(), _launcher(), payload() (+24 more)

### Community 118 - "test_result_capture.py"
Cohesion: 0.11
Nodes (40): extract_frame(), output(), _remove_frames(), _strip_partial_header(), node_hash(), _base(), _focus(), _node() (+32 more)

### Community 119 - "test_workflow.py"
Cohesion: 0.09
Nodes (27): 6.1 LangGraph workflow graph, build_graph(), checked_thread_id(), CheckpointExpiredError, _config(), WorkflowRunner, test_the_runner_starts_on_one_saver_and_resumes_on_another(), test_resume_with_a_checkpoint_resumes_the_thread() (+19 more)

### Community 120 - "test_result_capture_fix_wave2.py"
Cohesion: 0.12
Nodes (36): id_hashes(), _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check() (+28 more)

### Community 121 - "source_coverage.py"
Cohesion: 0.08
Nodes (23): _ancestors(), _beside(), classify(), _computed_import(), evaluate(), Evidence, import_targets(), _imports() (+15 more)

### Community 122 - "rules.py"
Cohesion: 0.07
Nodes (31): 7.4.4 Jira wording, 7.4.6 Source coverage, 7.4.7 Jira task options and unvalidated delivery, 7.4 Validation, 2. Failure: `validation_failed` with `plan_scope: outside the approved plan: <test file>`, is_protected(), is_test_harness_control(), plan_test_path() (+23 more)

### Community 123 - "aws_lambda_function.webhook"
Cohesion: 0.09
Nodes (43): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role_policy.webhook_secret, aws_iam_role.webhook (+35 more)

### Community 124 - "mapper.py"
Cohesion: 0.10
Nodes (35): JiraProject, _full_jitter(), _custom_field(), _internal_note(), _is_option(), map_attachments(), map_comment(), map_issue() (+27 more)

### Community 125 - "2.2 Worker (`worker_app`, `composition.py:517-664`)"
Cohesion: 0.09
Nodes (20): 2.2 Worker (`worker_app`, `composition.py:517-664`), CostQuery, CostRow, _line(), session_summary(), task_report(), Totals, totals() (+12 more)

### Community 126 - "DurableJiraReporter"
Cohesion: 0.07
Nodes (5): 5.7 Dead hooks and maintenance, DurableJiraReporter, JiraReportStore, _Missing, ReportClaim

### Community 127 - "ImplementationReport"
Cohesion: 0.08
Nodes (16): AgentRunUsage, ImplementationReport, FakeAgent, _implement(), _Reports, _summary(), test_blocked_with_changes_still_goes_to_validation(), test_blocked_without_changes_fails_before_validation() (+8 more)

### Community 128 - "test_dependency_bundle_docker.py"
Cohesion: 0.09
Nodes (26): validate_requests(), entries(), recover(), root(), run_worker(), test_a_crash_after_publication_is_reused_after_verification(), test_a_crash_before_publication_leaves_nothing_usable(), test_a_crashed_partial_bundle_never_verifies_as_a_cache_entry() (+18 more)

### Community 129 - "credentials.py"
Cohesion: 0.09
Nodes (16): 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), Credential, CredentialError, CredentialStore, _host(), _parse(), _ports(), _text() (+8 more)

### Community 130 - "test_login_runner.py"
Cohesion: 0.07
Nodes (22): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), test_get_and_head_still_work_while_a_grant_is_open(), test_login_arguments_are_validated_and_errors_never_echo_values() (+14 more)

### Community 131 - "FakeDriver"
Cohesion: 0.14
Nodes (26): FakeDriver, one(), req(), run(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered(), test_driver_errors_keep_their_code() (+18 more)

### Community 132 - "composition.py"
Cohesion: 0.09
Nodes (30): 7.8.1 Sandbox acceptance and execution image identity, ADR-015: DynamoDB, SQS and S3 as the application's persistence, Bedrock through Floci: canary (2026-11-27, owner-approved), Consequences, Context, Decision, Rejected alternatives, 19. Browser image release identity (implemented; approval pending until a manifest is committed) (+22 more)

### Community 133 - "test_publisher_revision.py"
Cohesion: 0.11
Nodes (26): DeliveryOutcome, commit_identity(), PublishRig, test_a_custom_branch_is_delivered_retried_and_revised(), commits(), settings(), test_an_invalid_identity_email_is_refused_without_echoing_it(), test_an_unusable_identity_name_is_refused() (+18 more)

### Community 134 - "JiraIssue"
Cohesion: 0.10
Nodes (13): JiraComment, JiraCommentList, JiraCustomField, JiraIssue, JiraRichText, JiraUser, _Model, JiraIssueReader (+5 more)

### Community 135 - "browser_proxy.py"
Cohesion: 0.08
Nodes (18): BrowserProxy, _close(), close_response_head(), default_gateways(), _Flow, forward_head(), is_upgrade(), log() (+10 more)

### Community 136 - "test_transient_step_errors.py"
Cohesion: 0.11
Nodes (27): TransientStepError, agent_error(), anthropic_status(), at_deliver_github_read(), at_implement_model(), at_implement_store(), at_plan_jira(), at_plan_model() (+19 more)

### Community 137 - "PriceTable"
Cohesion: 0.09
Nodes (16): bedrock_base_model(), CallCost, _from_doc(), ModelPricing, PriceTable, Rates, _rates(), TokenUsage (+8 more)

### Community 138 - "dynamodb/__init__.py"
Cohesion: 0.08
Nodes (8): ReportRecord, DynamoChangeUnitOfWork, Clock, SystemClock, DynamoJiraReportStore, _record(), _Refused, _ts()

### Community 139 - "test_image_identity.py"
Cohesion: 0.08
Nodes (22): _has_digest(), image_identity_state(), _parse(), docker_client_env(), check_image_present(), Docker, _settings(), test_a_different_image_id_is_a_mismatch() (+14 more)

### Community 140 - "test_reference_fetcher.py"
Cohesion: 0.09
Nodes (27): fetcher(), html_to_text(), ok(), test_a_configured_redirect_limit_is_honoured(), once(), test_a_configured_url_cap_is_enforced_and_stated_in_the_tool_description(), handler(), test_a_host_resolving_to_public_and_private_addresses_is_refused() (+19 more)

### Community 141 - "test_linux_sandbox_acceptance.py"
Cohesion: 0.14
Nodes (27): inspect(), mounts(), networks(), test_the_python_and_browser_runtimes_share_nothing(), Box, box(), _dependency_argv(), _docker() (+19 more)

### Community 142 - "test_makefile.py"
Cohesion: 0.13
Nodes (30): _cli(), _parsed(), _phony(), _recipe(), _repo_make(), _targets(), test_acceptance_cleans_up_on_any_exit(), test_approval_key_prints_a_new_key_and_writes_nothing() (+22 more)

### Community 143 - "score.py"
Cohesion: 0.13
Nodes (28): _junit(), _terraform(), GateResult, GateSpec, _block(), blocked(), Case, _file_of() (+20 more)

### Community 144 - "test_usage_dynamo.py"
Cohesion: 0.10
Nodes (19): AttemptPointers, _AlreadyRecorded, DynamoUsageStore, test_the_pointer_cache_is_bounded(), all_items(), call(), count_calls(), ledger() (+11 more)

### Community 145 - "test_delivery_and_report_retry.py"
Cohesion: 0.11
Nodes (16): recovery_for(), RetryQueue, worker_for(), automatic_rig(), failing_validation(), FailingReporter, status(), test_a_dead_hook_whose_failure_report_cannot_be_saved_is_listed_again() (+8 more)

### Community 146 - "safety.py"
Cohesion: 0.13
Nodes (24): GitInfo, credentials_are_dummy(), _git(), inspect_safety(), _load(), _place(), _primary(), read_git() (+16 more)

### Community 147 - "browser/runner.py"
Cohesion: 0.08
Nodes (21): ErrorCode, redact(), _changes_state(), _cookie_domain_matches(), _error(), _fixed_point(), _handle(), _key_names() (+13 more)

### Community 148 - "json_response"
Cohesion: 0.15
Nodes (30): comment_payload(), comments_page(), json_response(), user(), _reader(), test_bad_comment_page_shape(), test_comment_total_cap_marks_truncation(), handler() (+22 more)

### Community 149 - "test_costs.py"
Cohesion: 0.12
Nodes (22): AcceptingStore, anthropic_message(), _error_response(), handler(), MemoryQuery, MemoryStore, result(), _scenario() (+14 more)

### Community 150 - "AttachmentGuard"
Cohesion: 0.08
Nodes (18): 6.5 Model providers, 6.7 Tracing, 6. Agent orchestration, Failure policy, Known live-provider limits (not verified live), Multimodal Jira attachments (design), Not in scope, Provider representation (+10 more)

### Community 151 - "test_execution_image.py"
Cohesion: 0.11
Nodes (24): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_context_is_only_dockerfile_and_requirements() (+16 more)

### Community 153 - "pipeline.py"
Cohesion: 0.12
Nodes (17): AcceptanceCommandError, AcceptanceError, CommandResult, checkbox_state(), document_hashes(), _cases(), CommandRunner, _commands() (+9 more)

### Community 154 - "test_model_fallback.py"
Cohesion: 0.12
Nodes (19): tool(), build_fallback_model(), answer(), down(), note(), plan_answer(), provider(), respond() (+11 more)

### Community 155 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (25): classify_resolver_failure(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer(), _req() (+17 more)

### Community 156 - "Rig"
Cohesion: 0.14
Nodes (22): Rig, assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), run() (+14 more)

### Community 157 - "test_settings.py"
Cohesion: 0.13
Nodes (28): s(), test_a_deployed_worker_or_cli_loads_without_the_webhook_keys(), test_a_shells_aws_variables_never_configure_the_application(), test_aws_defaults_name_the_local_resources(), test_aws_resource_names_are_validated(), test_configured_github_outside_development_and_test_requires_a_manual_final_gate(), test_cost_settings_are_read_from_the_environment(), test_cost_settings_default_to_the_documented_values() (+20 more)

### Community 158 - "test_checkpointer_dynamo.py"
Cohesion: 0.11
Nodes (11): _blob_graph(), BlobState, _config(), env(), Env, _payload(), test_checkpoints_expire_after_the_configured_retention(), test_floci_enforces_the_dynamodb_item_size_limit() (+3 more)

### Community 159 - "test_execution_release_candidate.py"
Cohesion: 0.13
Nodes (21): _browser_runtime(), build_candidate(), CandidateError, _inspect(), main(), _run_chrome(), browser_docker(), docker() (+13 more)

### Community 160 - "ResolverEgress"
Cohesion: 0.10
Nodes (13): ResolverEgress, test_ordinary_paths_are_not_state_changing(), test_state_changing_paths_are_recognised_after_percent_decoding(), test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them(), test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files(), Docker, PsDocker, test_a_missing_network_is_created_internal_and_proxy_failure_fails_closed() (+5 more)

### Community 161 - "test_slice4_config.py"
Cohesion: 0.16
Nodes (25): build_browser_provider(), clean_environment(), settings(), test_a_credentials_file_with_wrong_permissions_stops_start_up(), test_a_credentials_path_with_dotdot_is_refused(), test_a_disabled_browser_builds_nothing_and_never_reads_the_file(), test_a_group_readable_directory_stops_start_up(), test_a_missing_credentials_file_stops_start_up() (+17 more)

### Community 162 - "test_browser_release.py"
Cohesion: 0.17
Nodes (23): load_browser_release_manifest(), _fresh_cache(), _image_of(), _manifest(), Probe, _settings(), _start(), test_a_local_image_that_is_not_the_approved_artifact_is_refused() (+15 more)

### Community 163 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 164 - "os"
Cohesion: 0.10
Nodes (13): encode_frame(), _fail(), _final(), id_hash(), id_key(), ids_digest(), _inside(), main() (+5 more)

### Community 165 - "test_reference_hosts.py"
Cohesion: 0.14
Nodes (27): load_reference_sources(), hop(), _public(), site(), handler(), test_a_chain_of_listed_hosts_is_followed(), test_a_missing_host_file_means_no_trusted_host(), test_agent_urls_cannot_carry_story_or_secret_data() (+19 more)

### Community 166 - "test_workflow_browser.py"
Cohesion: 0.16
Nodes (24): FakeProvider, rig_for(), status(), test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result(), test_a_labelled_target_gets_one_fresh_session_per_phase_run(), test_a_phase_timeout_still_closes_the_session() (+16 more)

### Community 167 - "fetcher.py"
Cohesion: 0.09
Nodes (11): host_allowed(), _hosts(), normalize_host(), ReferenceSources, url_refusal(), address_is_public(), _resolve(), _fetchable() (+3 more)

### Community 168 - "test_jira_webhook_simulator.py"
Cohesion: 0.15
Nodes (19): fetch_issue(), _issue(), _settings(), test_a_summary_the_worker_would_block_is_refused_before_sending(), test_an_unreadable_mapping_table_sends_nothing(), test_bad_key_or_remote_url_is_refused(), test_dry_run_sends_nothing(), test_duplicate_delivery_is_reported_distinctly() (+11 more)

### Community 169 - "FakeContext"
Cohesion: 0.08
Nodes (6): FakeContext, _Loc, _LoginPage, __aenter__(), _targets(), test_a_second_submit_url_with_another_or_state_changing_query_is_refused()

### Community 170 - "test_workspace_limits.py"
Cohesion: 0.12
Nodes (20): _open_fds(), _sandbox(), _swap_on_open(), test_a_crash_mid_write_leaves_no_partial_file(), test_a_directory_replaced_by_a_file_mid_scan_is_skipped(), test_a_directory_swapped_for_a_symlink_mid_scan_is_never_followed(), test_a_post_command_breach_refuses_every_later_command(), test_a_scan_stopped_at_the_root_leaks_no_descriptor() (+12 more)

### Community 171 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 172 - "test_env_scripts.py"
Cohesion: 0.23
Nodes (25): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_advanced_setting_is_known_and_survives_a_sync(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments() (+17 more)

### Community 173 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 174 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 175 - "test_release_enforcement.py"
Cohesion: 0.19
Nodes (19): ReleaseManifest, _fresh_manifest_cache(), _manifest(), _no_manifest(), Probe, _prod(), _start(), test_a_local_image_that_is_not_the_approved_artifact_is_refused() (+11 more)

### Community 176 - "test_errors.py"
Cohesion: 0.16
Nodes (22): _default_sleep(), assert_clean(), _Broken, cancelled(), failed(), sleeps(), Sleeps, stubbed() (+14 more)

### Community 177 - "test_delivery_evidence.py"
Cohesion: 0.18
Nodes (24): honest(), automatic(), awaiting_final(), kinds(), _legacy(), on_test(), _other_attempt(), _other_changeset() (+16 more)

### Community 178 - "test_delivery_eligibility.py"
Cohesion: 0.20
Nodes (25): _evidence(), passed(), baseline(), refusals(), _runner(), test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(), test_a_legacy_report_is_refused_first_as_missing_evidence(), test_a_legacy_report_without_evidence_is_never_deliverable() (+17 more)

### Community 179 - "test_resolver_tls_docker.py"
Cohesion: 0.13
Nodes (15): EgressViaTestNetwork, Index, Pki, _preparer(), RecordingRunner, _request(), _requirements(), _run() (+7 more)

### Community 180 - "test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job"
Cohesion: 0.09
Nodes (13): annotations(), mappings_of(), selected(), _never(), Resolver, target_of(), test_a_blocked_multi_repository_intake_is_reported_once(), get_issue() (+5 more)

### Community 181 - "environment"
Cohesion: 0.07
Nodes (29): name, FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_BIND_ADDRESS, FLOCI_SERVICES_UI_IMAGE, FLOCI_STORAGE_MODE, FLOCI_STORAGE_PERSISTENT_PATH, FLOCI_STORAGE_SERVICES_DYNAMODB_ITEM_LAYOUT (+21 more)

### Community 182 - "browser-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 183 - "execution-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 184 - "_SafeRepoReader"
Cohesion: 0.10
Nodes (6): DirEntry, _dir_entry(), _is_regular_file(), _SafeRepoReader, _directory_tree(), MappingRepoReader

### Community 185 - "GateStatus"
Cohesion: 0.18
Nodes (21): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+13 more)

### Community 186 - "test_agent_integration.py"
Cohesion: 0.11
Nodes (15): AgentPhase, build(), captured(), _Session, settings(), test_a_cancelled_browser_call_is_never_turned_into_a_tool_result(), call(), test_a_disabled_browser_builds_nothing_and_there_is_no_website_allowlist() (+7 more)

### Community 187 - "test_preflight.py"
Cohesion: 0.14
Nodes (17): declarations_for(), safe_detail(), Changes, durable(), Queue, coordinator(), hub(), no_token() (+9 more)

### Community 188 - "test_branch_format.py"
Cohesion: 0.13
Nodes (18): branch_name(), checked_branch_format(), _fill(), is_delivery_branch(), _valid_ref(), valid_default_branch(), name(), settings() (+10 more)

### Community 189 - "HostAddresses"
Cohesion: 0.11
Nodes (11): host_name_addresses(), HostAddresses, HostLookupError, failing(), test_a_failing_lookup_keeps_the_proxy_refusing(), test_a_host_name_that_does_not_exist_is_skipped(), test_an_unanswered_host_name_lookup_is_a_failure_not_an_empty_answer(), test_main_reports_ready_only_after_the_host_lookup_completed() (+3 more)

### Community 190 - "build_lambda_package.py"
Cohesion: 0.12
Nodes (16): application_files(), archive_contents(), build_package(), collect_site_files(), _install_dependencies(), main(), module_closure(), PackageError (+8 more)

### Community 191 - "WorkspaceMonitor"
Cohesion: 0.10
Nodes (9): WorkspaceMonitor, test_a_phase_that_finishes_cleanly_returns_its_result(), test_low_free_space_stops_only_the_growing_workspace(), monitor(), test_low_free_space_without_a_growing_workspace_stops_nobody(), test_one_floor_stop_at_a_time_until_its_workspace_is_destroyed(), test_rapid_growth_during_a_command_is_killed_within_about_one_interval(), kill() (+1 more)

### Community 192 - "test_repair_cycles.py"
Cohesion: 0.20
Nodes (19): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+11 more)

### Community 193 - "test_table_schema.py"
Cohesion: 0.11
Nodes (16): usage_item(), _index_keys(), projections(), schema(), test_both_tables_are_on_demand_standard_class(), test_indexes_are_sparse(), test_no_index_projects_all_attributes(), test_terraform_and_bootstrap_enable_the_same_ttl_attributes() (+8 more)

### Community 194 - "search_docs"
Cohesion: 0.08
Nodes (22): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants, Amendments (2026-11-25, owner-approved), 8. Security architecture, ADR-011: Harness-side reference fetching for the coding agent (+14 more)

### Community 195 - "ArtifactIntegrityError"
Cohesion: 0.12
Nodes (15): ArtifactIntegrityError, test_a_permanently_unreadable_failure_detail_falls_back_to_a_minimal_report(), corrupt(), RefusingPublisher, run(), test_a_failure_after_the_branch_was_pushed_names_the_branch(), test_a_failure_before_any_branch_still_says_no_branch_exists(), test_a_grant_revoked_before_the_baseline_stops_without_a_workspace() (+7 more)

### Community 196 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 197 - "test_pipeline.py"
Cohesion: 0.22
Nodes (15): h2_status(), test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), FakeRunner, git_info(), settings(), test_a_changed_owner_document_blocks_the_run(), test_a_failing_suite_stays_blocked_and_owner_stays_unauthorized() (+7 more)

### Community 198 - "_env.sh"
Cohesion: 0.15
Nodes (20): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, create_table(), ensure_table(), gsi_layout(), 60-dynamodb.sh script (+12 more)

### Community 199 - "test_issue_targets.py"
Cohesion: 0.12
Nodes (14): StoryBrowserTarget, acceptance_criteria(), Story, story_of(), with_browser_targets(), story(), test_a_documentation_link_in_the_environment_field_is_not_a_target(), test_a_url_in_the_environment_field_is_a_target() (+6 more)

### Community 200 - "test_verify_cli.py"
Cohesion: 0.17
Nodes (12): hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback(), test_json_output_is_one_document_without_the_token() (+4 more)

### Community 201 - "HttpReferenceFetcher"
Cohesion: 0.11
Nodes (6): HttpReferenceFetcher, _Text, test_every_redirect_hop_is_checked_against_the_allow_list(), test_html_with_megabytes_of_head_scripts_still_yields_its_body_text(), public(), test_unresolvable_hosts_are_refused()

### Community 202 - "test_private_policy.py"
Cohesion: 0.16
Nodes (18): test_every_resolved_address_is_checked_so_a_mixed_answer_is_refused(), judged(), parse_policy(), policy_for(), test_a_named_host_cannot_move_to_other_private_addresses_during_the_session(), test_a_private_address_the_issue_does_not_name_is_refused(), test_a_target_of_the_issue_may_resolve_to_any_private_form(), test_a_target_that_also_resolves_publicly_may_not_reach_private_addresses() (+10 more)

### Community 203 - "test_live_repository_check.py"
Cohesion: 0.16
Nodes (14): repository_uuid(), body(), _no_sleep(), no_wait_policy(), resolve(), rig(), test_a_granted_python_repository_resolves_to_its_canonical_target(), test_a_malformed_provider_id_or_branch_is_unexpected() (+6 more)

### Community 204 - "LimitBreach"
Cohesion: 0.12
Nodes (8): _in_monitor_thread(), body(), settle(), LimitBreach, test_a_failing_kill_still_stops_the_phase(), broken(), test_a_breach_reported_as_the_plan_finishes_never_yields_a_plan(), plan_then_breach()

### Community 205 - "test_reference_search.py"
Cohesion: 0.20
Nodes (14): AnthropicDocumentSearch, FakeMessages, provider(), result_block(), test_a_billed_search_error_is_recorded_and_refused_to_the_agent(), test_a_search_error_object_is_refused(), test_official_documentation_ranks_before_registries_and_raw_sources(), test_only_https_urls_on_allowed_hosts_are_returned_with_a_timestamp() (+6 more)

### Community 206 - "test_task_options_workflow.py"
Cohesion: 0.23
Nodes (18): latest_report(), OptionsJira, ran_tests(), rig_with(), run(), test_a_plan_that_would_violate_a_file_option_is_refused_by_the_plan_policy(), test_a_revision_asking_to_skip_validation_is_blocked_without_spending_a_slot(), test_a_revision_snapshots_its_own_options() (+10 more)

### Community 207 - "test_lambda_package.py"
Cohesion: 0.18
Nodes (17): _contents(), fake_site(), install(), FakeInstall, test_archive_contents_ignore_host_file_modes(), test_build_package_writes_the_merged_archive(), test_dependency_shadowing_an_application_file_is_refused(), test_entries_are_sorted_with_fixed_timestamp_mode_and_compression() (+9 more)

### Community 208 - "test_report_attachment_section.py"
Cohesion: 0.19
Nodes (11): AttachmentNote, attachment_report_section(), _shown_type(), _Attachments, _report(), _rig(), test_an_unreadable_manifest_does_not_block_the_report(), test_an_untrusted_mime_type_is_shown_only_as_a_plain_type() (+3 more)

### Community 209 - ".run_once"
Cohesion: 0.11
Nodes (12): test_a_dead_hook_gets_the_code_and_a_failing_one_is_listed_again(), refused(), test_a_failing_on_dead_hook_never_escapes(), refused(), test_a_hung_heartbeat_does_not_delay_a_job_that_finishes_in_time(), quick(), test_a_job_that_ends_dead_runs_its_kind_on_dead_hook_once(), on_dead() (+4 more)

### Community 210 - "test_aws_terraform.py"
Cohesion: 0.14
Nodes (13): approval_delete_statements(), allowed(), run_prepare(), setting_names(), statements(), test_artifacts_are_write_once(), test_delete_item_matches_the_application_access_policy(), test_every_environment_variable_the_stack_sets_is_a_setting() (+5 more)

### Community 211 - "AI Code Change Agent: Low-Level Design"
Cohesion: 0.09
Nodes (22): 10. Artifact storage, 11.1 Request lifecycle, 11.2 Job lifecycle (`JobStatus`), 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11. State machines, 12.1 Fields, 12. Configuration reference (+14 more)

### Community 212 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.09
Nodes (22): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification, 11. LLM modes, 12. Where data lives, 13. Cost (+14 more)

### Community 213 - "aws_instance.worker"
Cohesion: 0.16
Nodes (21): aws_iam_instance_profile.worker, aws_iam_role_policy_attachment.worker_ssm, aws_iam_role.worker, aws_instance.worker, aws_s3_object.source, aws_security_group.worker, aws_vpc_security_group_egress_rule.worker, data.aws_iam_policy_document.assume_ec2 (+13 more)

### Community 214 - "test_checkpointer.py"
Cohesion: 0.15
Nodes (11): _build(), _plan(), RecordingSaver, test_a_checkpoint_with_an_implementation_plan_round_trips_without_a_warning(), test_the_built_saver_uses_the_allow_listed_serializer_everywhere(), test_the_checkpoint_serializer_allows_the_app_schema_types_explicitly(), test_the_checkpoint_ttl_follows_acca_checkpoint_ttl_days(), test_the_local_saver_uses_the_app_session_and_the_floci_endpoint_for_s3() (+3 more)

### Community 215 - "ReferenceRefusedError"
Cohesion: 0.14
Nodes (9): build_reference_tool(), fetch_reference(), safe_media_type(), ReferenceDocument, ReferenceFetcher, ReferenceRefusedError, test_a_hostile_content_type_is_replaced_and_stays_inside_the_frame(), test_a_refusal_code_with_a_newline_or_spaces_is_sanitised() (+1 more)

### Community 216 - "to_rich_text"
Cohesion: 0.24
Nodes (18): to_rich_text(), adf(), _doc(), _p(), _t(), test_depth_limit_does_not_recurse_forever(), test_injection_text_is_plain_data(), test_inline_nodes() (+10 more)

### Community 217 - "test_execution_references.py"
Cohesion: 0.20
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 218 - "build_search_tool"
Cohesion: 0.16
Nodes (12): Multi-repository, research and cost guards (2026-11-26), build_search_tool(), ReferenceSearcher, SearchHit, SearchResult, FakeSearcher, test_a_search_error_code_with_a_newline_is_sanitised(), search() (+4 more)

### Community 219 - "Automated Jira-to-draft-PR pipeline"
Cohesion: 0.10
Nodes (15): 6.2 Refusal, retry and failure paths, 6. End-to-end workflow, 5.4 Retries and failure, Automated Jira-to-draft-PR pipeline, Automatic policy gates, Configuration (production-like), Failure, retry and idempotency, Flow (+7 more)

### Community 220 - "Local end-to-end run: one real Jira issue, one command"
Cohesion: 0.10
Nodes (21): Approval signing key, Approvals, reports and failed jobs, Command reference, Dry run, then the real run, Duplicates, `.env` settings for a real run, Issue Summary, Jira issues, runs and results (+13 more)

### Community 221 - "urllib_parse"
Cohesion: 0.11
Nodes (3): Handler, _redirect(), Handler

### Community 222 - "data.tf"
Cohesion: 0.17
Nodes (20): aws_cloudwatch_metric_alarm.jobs_dlq, aws_dynamodb_table.this, aws_iam_role_policy.worker, aws_s3_bucket_lifecycle_configuration.this, aws_s3_bucket_public_access_block.this, aws_s3_bucket_server_side_encryption_configuration.this, aws_s3_bucket.this, aws_secretsmanager_secret.worker (+12 more)

### Community 223 - "doctor.py"
Cohesion: 0.20
Nodes (10): arch_label(), ca_status(), check_docker(), check_uv(), classify_error(), find_python(), find_tool(), main() (+2 more)

### Community 224 - "test_workspace_limits_docker.py"
Cohesion: 0.23
Nodes (13): ContainerLimits, assert_hardened(), Box, box(), _docker(), inspect(), make(), sandbox() (+5 more)

### Community 225 - "Page"
Cohesion: 0.22
Nodes (16): fetch(), comment_page_items(), collect_pages(), Page, _fetcher(), fetch(), test_collects_all_pages(), test_empty_first_page() (+8 more)

### Community 226 - "test_bedrock_proxy.py"
Cohesion: 0.17
Nodes (10): _docker(), _image(), MemoryStore, Proxy, proxy(), read_file(), settings(), test_a_stream_is_translated_into_bedrock_events() (+2 more)

### Community 227 - "test_jira_attachments.py"
Cohesion: 0.17
Nodes (11): _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable(), test_download_uses_the_id_path_redirect_false_and_auth() (+3 more)

### Community 228 - "logged_in_driver"
Cohesion: 0.13
Nodes (8): Browser, Cdp, Context, logged_in_driver(), _new_page(), _noop(), test_a_failed_storage_clear_is_a_failed_login_and_replaces_the_context(), test_a_successful_login_clears_storage_of_every_other_origin_before_the_lock_lifts()

### Community 229 - "acceptance/report.py"
Cohesion: 0.19
Nodes (13): owner_authorization(), AcceptanceReport, _actual(), build_report(), _focus(), _gate(), _handoff(), _matrix() (+5 more)

### Community 230 - "test_composition_wires_one_auth_object_and_least_privilege"
Cohesion: 0.14
Nodes (10): build_jira_reader(), build_jira_reporter(), _jira_authenticator(), test_acceptance_can_build_no_publisher_and_no_reporter(), settings(), test_composition_passes_the_reference_limits_and_ranking_hosts_through(), test_composition_wires_one_auth_object_and_least_privilege(), test_composition_without_configuration_fails_fast_or_stays_disabled() (+2 more)

### Community 231 - "test_webhook_ingress_policy.py"
Cohesion: 0.16
Nodes (12): _actions(), _policy(), _statement(), test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only(), test_dynamodb_is_limited_to_the_intake_partitions(), test_logs_are_limited_to_the_function_log_group(), test_no_other_service_is_granted(), test_policy_has_only_the_dynamodb_and_logs_statements() (+4 more)

### Community 232 - "module.webhook"
Cohesion: 0.14
Nodes (16): aws_cloudwatch_log_group.worker, aws_secretsmanager_secret.webhook, Terraform module: infra/terraform/aws, module.webhook, output.bucket_name, output.webhook_api_id, output.webhook_function_name, output.webhook_secret_name (+8 more)

### Community 233 - "check_execution_image.py"
Cohesion: 0.21
Nodes (9): build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image(), main(), resolve_image() (+1 more)

### Community 234 - "acceptance/runner.py"
Cohesion: 0.15
Nodes (7): guard_argv(), SubprocessRunner, test_a_timeout_is_exit_124(), test_apply_push_and_vendor_hosts_are_refused(), test_catalog_commands_are_allowed_and_do_not_apply(), test_child_processes_see_no_vendor_credentials(), test_terraform_gate_initialises_each_root_without_a_backend_before_validate()

### Community 235 - "parse_task_options"
Cohesion: 0.25
Nodes (12): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_each_label_is_one_option(), test_free_text_in_the_description_is_never_an_option() (+4 more)

### Community 236 - "BeatScriptQueue"
Cohesion: 0.12
Nodes (9): BeatScriptQueue, test_a_hung_heartbeat_times_out_before_the_lease_runs_out_and_records_nothing(), slow(), test_a_timeout_raised_by_the_heartbeat_call_itself_is_a_transient_failure(), test_a_transient_heartbeat_failure_is_retried_and_the_job_completes(), test_heartbeat_failures_never_escape_into_the_completion_path(), medium(), test_inner_timeouts_that_persist_give_up_before_the_lease_expires() (+1 more)

### Community 237 - "test_webhook_items.py"
Cohesion: 0.21
Nodes (10): accepted(), FixedClock, issue_taken(), _no_sleep(), stubbed(), test_a_missing_guard_after_a_cancellation_is_a_persistence_error(), test_duplicate_issue_uses_the_guard_image_without_a_read(), test_duplicate_issue_without_an_old_image_reads_the_guard() (+2 more)

### Community 238 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (17): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Behaviour before this ADR (C2), Context, Decision, Hardening and verified behaviour (2026-11-26), Implemented form (+9 more)

### Community 239 - "with"
Cohesion: 0.15
Nodes (17): GITHUB_TOKEN, IMAGE_PIN_SOURCE, steps, env, id, if, name, run (+9 more)

### Community 240 - "with"
Cohesion: 0.15
Nodes (17): GITHUB_TOKEN, IMAGE_PIN_SOURCE, steps, env, id, if, name, run (+9 more)

### Community 241 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 242 - "Result"
Cohesion: 0.27
Nodes (3): BrowserDriver, _dispatch(), _parse_args()

### Community 243 - "_ProcessDuplex"
Cohesion: 0.14
Nodes (4): _ProcessDuplex, SubprocessSpawner, test_subprocess_spawner_exchanges_lines_with_a_real_process(), test_no_docker_client_environment_holds_the_token()

### Community 245 - "test_e2e_support.py"
Cohesion: 0.18
Nodes (7): e2e_ready(), skip_reason(), _docker(), ready(), test_a_live_sandbox_is_a_skip_with_a_reason(), test_everything_ready_means_no_skip(), test_missing_prerequisites_are_skips_with_a_reason()

### Community 246 - "test_settings_docs.py"
Cohesion: 0.22
Nodes (13): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_a_short_list_of_settings_once_each(), test_env_example_offers_the_optional_settings_commented_out() (+5 more)

### Community 247 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.12
Nodes (16): 1. Daily commands, 3. How to read a failed issue, 4. Issue attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-issue`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/revise`, ADR-022), Commit identity (+8 more)

### Community 248 - "linux-sandbox-acceptance.yml"
Cohesion: 0.12
Nodes (15): runs-on, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run, jobs (+7 more)

### Community 249 - "WorkspaceQuota"
Cohesion: 0.17
Nodes (10): evaluate(), measure(), WorkspaceQuota, TreeUsage, test_an_unmeasurable_tree_is_a_breach(), test_bytes_are_blocks_on_disk_and_below_at_above_the_limit(), test_low_free_space_is_its_own_code(), test_nested_growth_and_many_empty_files_are_counted() (+2 more)

### Community 250 - "test_command_policy.py"
Cohesion: 0.26
Nodes (13): check(), test_allowed_commands(), test_bad_cwd(), test_cross_family_executables_are_rejected(), test_cwd_ok(), test_denied_commands(), test_empty_argv(), test_environment_is_allow_listed() (+5 more)

### Community 251 - "steps"
Cohesion: 0.13
Nodes (15): steps, IMAGE_PIN_SOURCE, REQUIRE_DOCKER, env, if, name, run, uses (+7 more)

### Community 252 - "aws/variables.tf"
Cohesion: 0.24
Nodes (14): data.aws_vpc.worker, local.worker_environment, var.app_env, var.aws_region, var.browser_enabled, var.checkpoint_ttl_days, var.git_commit_identity_email, var.git_commit_identity_name (+6 more)

### Community 253 - "test_browser_login_redirect_docker.py"
Cohesion: 0.26
Nodes (9): bodies(), login(), _requirements(), test_a_307_or_308_answer_to_the_login_post_never_repeats_the_password(), test_a_get_redirect_chain_to_a_state_changing_path_never_reaches_it(), test_a_redirect_of_the_login_post_to_a_state_changing_path_is_not_followed(), test_a_second_submit_button_with_a_state_changing_query_makes_it_no_login_form(), test_the_plain_login_still_signs_in_with_exactly_one_post() (+1 more)

### Community 254 - "test_boundaries.py"
Cohesion: 0.22
Nodes (9): imports(), test_the_agent_package_sees_the_browser_only_through_the_port_and_the_url_rules(), test_the_browser_package_is_confined_to_the_worker_and_the_container(), test_the_code_sandbox_and_the_dependency_proxy_do_not_know_about_the_browser(), test_the_proxy_script_starts_with_only_the_two_mounted_files(), test_the_pure_modules_use_only_the_standard_library(), test_the_runner_starts_with_only_the_two_mounted_files(), test_the_webhook_path_and_the_agent_package_do_not_import_browser_code() (+1 more)

### Community 256 - "._generate"
Cohesion: 0.15
Nodes (3): _bedrock_error(), _generate(), _generate()

### Community 257 - "Getting started: setup and run"
Cohesion: 0.14
Nodes (14): 10. Local POC demo on Floci, 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create an issue (+6 more)

### Community 258 - "test_default_on.py"
Cohesion: 0.19
Nodes (4): settings(), test_a_deployment_that_configured_no_browser_image_starts_without_a_browser(), test_an_issue_without_a_website_never_needs_the_browser_image(), test_the_browser_is_on_by_default()

### Community 259 - "base64"
Cohesion: 0.26
Nodes (4): BasicAuthenticator, test_basic_header(), test_headers_returns_a_copy(), test_repr_and_str_never_expose_credentials()

### Community 260 - "AI Code Change Agent: High-Level Design"
Cohesion: 0.15
Nodes (13): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 5. Container and runtime architecture (+5 more)

### Community 261 - "Advanced: the default is fine"
Cohesion: 0.15
Nodes (13): Advanced: the default is fine, Agent loop semantics, Budgets and limits, Common (all processes), GitHub, Jira REST, Lambda webhook intake, Model provider and Deep Agent (+5 more)

### Community 262 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 263 - "Multi-repository issues"
Cohesion: 0.15
Nodes (13): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent issue), Lifecycle (+5 more)

### Community 264 - "safe_prose"
Cohesion: 0.26
Nodes (9): safe_prose(), test_a_dot_inside_a_name_is_not_a_sentence_end(), test_a_long_text_ends_after_its_last_whole_sentence(), test_a_secret_beyond_the_cut_still_withholds_the_whole_text(), test_a_text_that_fits_is_unchanged_apart_from_its_whitespace(), test_one_unbroken_token_is_cut_where_it_must_be(), test_other_sentence_ends_count(), test_the_limit_is_never_exceeded() (+1 more)

### Community 265 - "test_dynamo_call_counts.py"
Cohesion: 0.27
Nodes (6): Calls, calls(), item_size(), _size(), test_idle_dispatcher_ticks_are_one_index_query_each(), test_webhook_intake_is_one_transaction()

### Community 266 - "test_a_file_that_grew_after_its_size_was_checked_is_refused"
Cohesion: 0.28
Nodes (9): code_of(), entry(), test_a_credentials_file_with_a_second_hard_link_is_refused(), test_a_fifo_without_a_writer_is_refused_at_once_instead_of_hanging(), load(), test_a_file_that_grew_after_its_size_was_checked_is_refused(), test_the_credentials_file_is_opened_through_the_checked_directory(), test_the_loader_refuses_a_credential_value_too_short_to_scrub() (+1 more)

### Community 267 - "Architecture decisions (owner-approved 2026-11-25)"
Cohesion: 0.17
Nodes (12): Architecture decisions (owner-approved 2026-11-25), Execution sandbox acceptance (2026-12-09), Jira task options and unvalidated delivery (2026-12-09), Local AWS emulator (2026-11-27), Persistence on DynamoDB, SQS and S3 (2026-11-27), Platform test result capture (2026-12-05), Review feedback (2026-12-04), SDK finding recorded during implementation (+4 more)

### Community 268 - "local/main.tf"
Cohesion: 0.27
Nodes (9): aws_dynamodb_table.local, aws_s3_bucket.artifacts, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq, Terraform module: infra/terraform/local, local.dynamodb_tables, local.prefix, provider.aws (+1 more)

### Community 269 - "egress_proxy.py"
Cohesion: 0.30
Nodes (6): decide(), global_addresses(), handle(), log(), main(), pipe()

### Community 270 - "build_parser"
Cohesion: 0.17
Nodes (6): add_acceptance_parser(), add_github_parser(), build_parser(), add_mappings_parser(), test_the_json_flag_is_parsed_and_strict_is_gone(), test_the_suggested_verify_command_parses_with_the_real_cli()

### Community 271 - "main"
Cohesion: 0.29
Nodes (6): main(), run(), _report(), test_a_blocked_report_exits_1(), test_acceptance_without_a_command_exits_2(), test_local_exits_0_only_for_technical_approval()

### Community 272 - "adf.py"
Cohesion: 0.41
Nodes (7): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State

### Community 273 - "tests/conftest.py"
Cohesion: 0.24
Nodes (6): _isolated_cwd(), _no_real_github_or_jira(), guarded(), guarded_async(), _refuse_vendors(), settings()

### Community 275 - "Docker debugging"
Cohesion: 0.18
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 278 - "BrowserEvidenceContext"
Cohesion: 0.31
Nodes (3): BrowserEvidenceContext, BrowserProvider, browser_for_phase()

### Community 279 - "test_workflow_attachments.py"
Cohesion: 0.25
Nodes (4): _JiraWithAttachments, _record(), test_both_phases_receive_the_validated_attachments_downloaded_once(), test_without_a_collector_the_story_is_text_only_as_before()

### Community 280 - "Architecture"
Cohesion: 0.20
Nodes (10): Architecture, Attempt states, Components, Components, Flow, Future worker deployment (proposed, not implemented), Issue attachments, Multi-repository issues and research (+2 more)

### Community 281 - "GitHub setup (personal access token)"
Cohesion: 0.20
Nodes (10): Classic tokens, Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access token), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 282 - "check_no_secret_names"
Cohesion: 0.22
Nodes (4): check_no_secret_names(), delete_item_permitted(), test_secret_name_guard_allows_ordinary_files_and_the_public_ca_bundle(), test_secret_name_guard_refuses()

### Community 283 - "images"
Cohesion: 0.20
Nodes (9): defaultDockerImage, images, architecture, creationDate, description, dockerImage, guestRuntime, imageId (+1 more)

### Community 285 - "test_an_unexpected_error_in_a_scan_fails_closed"
Cohesion: 0.22
Nodes (4): noop(), test_a_stalled_scan_is_a_breach(), test_an_unexpected_error_in_a_scan_fails_closed(), test_the_monitor_still_breaches_with_the_default_executor_saturated()

### Community 286 - "test_each_job_runs_inside_its_own_job_context"
Cohesion: 0.22
Nodes (5): test_a_job_claimed_after_stop_is_given_back_with_its_attempt(), claim(), test_each_job_runs_inside_its_own_job_context(), handler(), test_every_log_line_of_a_job_carries_its_correlation_ids_and_no_secret()

### Community 287 - "Deploy ACCA"
Cohesion: 0.25
Nodes (8): 1. Test the whole stack locally on Floci, 2. What you need for AWS, 3. Apply, 4. Set the secrets, 5. Check, 6. Update and destroy, A real run on the local instance (optional; calls Jira, GitHub and a paid model), Deploy ACCA

### Community 288 - "LLM API usage and cost tracking"
Cohesion: 0.25
Nodes (8): Bedrock (staging and production), Compatibility test, Limitations, LLM API usage and cost tracking, Pricing, Provider and model, Reports, Verified run: KAN-7, 2026-11-25

### Community 289 - "Python execution and documentation research"
Cohesion: 0.25
Nodes (8): Allowed commands, Dependency preparation (ADR-010), Documentation research (harness side), Execution image, Pytest plugins and validation outcomes, Python execution and documentation research, Sandbox, TODO: other languages

### Community 290 - "Jira webhook setup"
Cohesion: 0.25
Nodes (8): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/revise`), Verification procedure (local)

### Community 291 - "build_attachment_collector"
Cohesion: 0.39
Nodes (5): build_attachment_collector(), _settings(), test_an_unknown_allowed_type_is_a_configuration_error(), test_disabled_or_without_jira_rest_there_is_no_collector(), test_limits_come_from_settings_and_never_exceed_the_artifact_limit()

### Community 294 - "test_a_validation_command_over_the_entry_cap_fails_without_a_repair"
Cohesion: 0.33
Nodes (4): small(), test_a_breach_during_implementation_cancels_the_agent_and_fails_the_attempt(), test_a_validation_command_over_the_entry_cap_fails_without_a_repair(), flood()

### Community 295 - "AWS deployment readiness"
Cohesion: 0.33
Nodes (6): 1. What is proven locally, 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary)

### Community 296 - "floci"
Cohesion: 0.33
Nodes (5): FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH, environment, volumes, services, floci

### Community 297 - "AI Code Change Agent"
Cohesion: 0.33
Nodes (6): AI Code Change Agent, Documentation, End-to-end flow, Features, Quick start, Status

### Community 298 - "test_session_deny_args.py"
Cohesion: 0.47
Nodes (3): make(), test_a_hostile_value_stays_one_argument(), test_deny_additions_become_flag_value_pairs()

### Community 299 - "ADR-012: LLM usage and cost ledger"
Cohesion: 0.40
Nodes (4): ADR-012: LLM usage and cost ledger, Consequences, Context, Decision

### Community 300 - "ADR-014: Floci as the local AWS emulator"
Cohesion: 0.40
Nodes (5): ADR-014: Floci as the local AWS emulator, Consequences, Context, Decision, Rejected alternatives

### Community 301 - "ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API"
Cohesion: 0.40
Nodes (5): ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API, Consequences, Context, Decision, Rejected alternatives

### Community 302 - "ADR-017: Jira Story attachments as multimodal agent input"
Cohesion: 0.40
Nodes (5): ADR-017: Jira Story attachments as multimodal agent input, Alternatives rejected, Consequences, Context, Decision

### Community 303 - "ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection"
Cohesion: 0.40
Nodes (5): ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope)

### Community 304 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 305 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.40
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 306 - "test_a_failed_refresh_never_shrinks_the_known_host_addresses"
Cohesion: 0.40
Nodes (3): test_a_failed_refresh_never_shrinks_the_known_host_addresses(), test_host_addresses_are_looked_up_once_per_refresh_and_kept(), fake()

### Community 307 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 308 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 309 - "ADR-013-multi-repository-fan-out.md"
Cohesion: 0.50
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

### Community 310 - "ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence"
Cohesion: 0.50
Nodes (4): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision

### Community 311 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 312 - "ADR-020: Repository registry removed"
Cohesion: 0.50
Nodes (3): ADR-020: Repository registry removed, Consequences, Context

### Community 313 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 314 - "S2114 deployment readiness report"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 4018 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **77 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `Settings` to `typing`, `test_default_on.py`, `composition.py`, `test_run_issue.py`, `test_publisher_revision.py`, `test_coding_agent.py`, `PriceTable`, `test_image_identity.py`, `attachments.py`, `S3ArtifactStore`, `AttemptStatus`, `test_usage_dynamo.py`, `safety.py`, `tests/conftest.py`, `test_pipeline_floci.py`, `publisher.py`, `test_lambda_handler.py`, `json`, `pipeline.py`, `GitHub setup (personal access token)`, `deploy_webhook_lambda_floci.py`, `test_model_fallback.py`, `test_resolver_tls.py`, `test_checkpointer_dynamo.py`, `test_settings.py`, `test_agent_tools.py`, `test_slice4_config.py`, `test_browser_release.py`, `build_attachment_collector`, `argparse`, `AwsClients`, `test_reference_hosts.py`, `test_jira_webhook_simulator.py`, `test_browser_e2e_offline.py`, `test_release_enforcement.py`, `test_errors.py`, `GateStatus`, `test_agent_integration.py`, `ArtifactScope`, `test_branch_format.py`, `test_operations.py`, `GitHubTokenAuth`, `test_table_schema.py`, `test_pipeline.py`, `logging.py`, `config.py`, `test_verify_cli.py`, `test_token.py`, `test_private_policy.py`, `worker_app`, `test_aws_terraform.py`, `AI Code Change Agent: Low-Level Design`, `test_checkpointer.py`, `destinations.py`, `test_llm_provider.py`, `test_bedrock_proxy.py`, `test_execution_adapters.py`, `test_composition_wires_one_auth_object_and_least_privilege`, `stores.py`, `test_webhook_ingress_policy.py`, `test_portable_paths.py`, `test_webhook_items.py`, `env_contract.py`, `test_settings_docs.py`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Table` (e.g. with `DynamoChangeUnitOfWork` and `DynamoJiraReportStore`) actually correct?**
  _`Table` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `pathlib` be split into smaller, more focused modules?**
  _Cohesion score 0.02064676616915423 - nodes in this community are weakly interconnected._
- **Why does `CodeChangeAttempt` connect `uuid` to `typing`, `steps.py`, `CheckStatus`, `Reporter`, `workspaces/models.py`, `keys.py`, `CodeChangeRequest`, `CodeChangeSteps`, `ParentStatus`, `AttemptStatus`, `test_usage_dynamo.py`, `test_multirepo.py`, `revision.py`, `test_workspace_reaper.py`, `Path`, `Coordinator`, `usage_store.py`, `TaskOption`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Are the 186 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 186 INFERRED edges - model-reasoned connections that need verification._
- **Should `manifests.py` be split into smaller, more focused modules?**
  _Cohesion score 0.029364078544406414 - nodes in this community are weakly interconnected._