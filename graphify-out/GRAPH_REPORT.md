# Graph Report - ai-code-change-agent

## Corpus Check
- 689 files · ~643,963 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 22 file(s) not represented in the graph (top: (none) 11, .tftpl 3, .example 2)

## Summary
- 14411 nodes · 48464 edges · 395 communities (314 shown, 81 thin omitted)
- Extraction: 84% EXTRACTED · 16% INFERRED · 0% AMBIGUOUS · INFERRED: 7889 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- DockerWorkspaceRuntime
- CodeChangeAttempt
- dataclasses
- CheckStatus
- test_multirepo.py
- test_coding_agent.py
- Table
- MemoryChanges
- DependencyPolicyError
- Job
- Coordinator
- test_slice5_security_fixes.py
- test_run_issue.py
- ListBaseline
- validation/test_runner.py
- FileChange
- uuid
- Outcome
- test_pipeline_floci.py
- workflow.py
- test_agent_tools.py
- steps.py
- test_lambda_handler.py
- fake_github.py
- Rejection
- deploy_webhook_lambda_floci.py
- publisher.py
- test_execution_adapters.py
- test_session.py
- agent.py
- typing
- AwsClients
- DependencyRequest
- receive.py
- BaselineError
- test_transient_step_errors.py
- test_browser_e2e_local.py
- inventory.py
- make_rig
- metadata_verifier.py
- test_linux_sandbox_acceptance_script.py
- ArtifactKind
- test_dependency_preparer.py
- test_outcome_classification.py
- DynamoSqsJobQueue
- worker_app
- test_workspace_limits_docker.py
- test_login_adapter.py
- test_baseline_reader.py
- re
- ImplementationPlan
- live_resolver.py
- worker.py
- keys.py
- ReviseHandler
- ArtifactScope
- test_dependency_inventory.py
- Settings
- browser/test_evidence.py
- test_revision_slots.py
- test_operations.py
- DockerSandbox
- AttemptStatus
- publish_rig
- test_credentials.py
- test_source_coverage.py
- RepositorySelectionError
- find_secrets
- test_lambda_package.py
- ParentStatus
- BrowserSession
- github/http.py
- artifacts/models.py
- DynamoUnitOfWork
- ChangeConflictError
- ProcessResult
- change_store.py
- test_workspace_reaper.py
- delivered
- test_checkpointer_dynamo.py
- run_issue.py
- os
- DestinationPolicy
- subprocess
- test_browser_e2e_offline.py
- test_review_fixes.py
- StepResult
- test_workspace_limits.py
- jira/models.py
- table.py
- usage.py
- attachments.py
- run_launcher
- test_story_and_reporting.py
- workspaces/errors.py
- test_receive_webhook.py
- cli.py
- jira/errors.py
- ArtifactMeta
- json
- CommentJira
- JiraIssue
- test_llm_provider.py
- test_collector_hardening.py
- argparse
- python_checks.py
- stores.py
- release_manifest.py
- test_result_capture.py
- test_dependency_selection.py
- sandbox.py
- 2.2 Worker (`worker_app`, `composition.py:517-664`)
- test_rate_limits.py
- test_queue_stubbed.py
- make_client
- LocalFilesystemArtifactStore
- test_preflight.py
- test_reference_fetcher.py
- BrowserEvidenceContext
- aws_lambda_function.webhook
- test_publisher_revision.py
- FakeGitHub
- test_intake_resolution.py
- CodeChangeRequest
- test_result_capture_fix_wave2.py
- test_stored_target.py
- FakeDriver
- test_agent_integration.py
- usage_store.py
- test_pytest_env.py
- composition.py
- source_coverage.py
- PlaywrightDriver
- Result
- PriceTable
- test_proxy_ready_gate.py
- test_proxy.py
- DurableJiraReporter
- CommandPolicy
- test_portable_paths.py
- search.py
- test_dependency_manifests.py
- test_makefile.py
- pipeline.py
- test_image_identity.py
- test_costs.py
- aws_local_test.py
- json_response
- lambda_handler.py
- browser_tools.py
- test_execution_image.py
- test_engine_fix_wave.py
- safety.py
- CliStores
- test_branch_format.py
- test_resolver_tls.py
- test_blocked_validation.py
- contextlib
- result_frames.py
- test_revision_dynamo.py
- test_execution_release_candidate.py
- test_slice4_config.py
- test_release_enforcement.py
- browser_proxy.py
- test_delivery_evidence.py
- test_graphify_hook.py
- test_browser_release.py
- test_workflow_browser.py
- test_settings.py
- pathlib
- test_delivery_without_tests.py
- test_jira_attachments.py
- execution_references.py
- test_env_scripts.py
- graphify-validation.yml
- test_pipeline.py
- browser/runner.py
- test_local_status.py
- RepositoryAccessError
- map_issue
- test_usage_dynamo.py
- search_docs
- acca_pytest_launcher.py
- to_rich_text
- frame
- test_revision_webhook.py
- test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job
- test_delivery_eligibility.py
- environment
- MemoryReportStore
- WorkspaceMonitor
- test_resolver_tls_docker.py
- browser-image-release.yml
- execution-image-release.yml
- httpx
- GateStatus
- destinations.py
- fetcher.py
- JobFailedError
- RepositoryInventory
- test_change_retry.py
- Duplex
- test_repair_cycles.py
- test_jira_architecture.py
- pytest
- tools.py
- test_paths_fs_policy.py
- local_status.py
- extract_targets
- test_teardown_shield.py
- _env.sh
- browser.py
- targets.py
- test_verify_cli.py
- ResumeHandler
- ResolverEgress
- test_reference_search.py
- test_report_attachment_section.py
- test_private_policy.py
- aws_instance.worker
- ReferenceRefusedError
- support/crash_worker.py
- test_architecture.py
- test_execution_references.py
- Local end-to-end run: one real Jira issue, one command
- data.tf
- doctor.py
- test_bedrock_proxy.py
- test_browser_login_redirect_docker.py
- test_login_runner.py
- logged_in_driver
- test_aws_terraform.py
- test_score.py
- test_aws_clients.py
- _approver
- module.webhook
- check_execution_image.py
- test_reference_hosts.py
- acceptance/report.py
- parse_task_options
- Page
- support/revisions.py
- DynamoDB data model, job model and checkpointer
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- with
- with
- floci
- test_dependency_bundle_docker.py
- test_settings_docs.py
- .sqs
- build_cost_reporter
- Operations runbook: local commands and troubleshooting
- S2138: dynamic browser access (architecture)
- linux-sandbox-acceptance.yml
- test_command_policy.py
- steps
- aws/variables.tf
- test_crash_recovery.py
- test_boundaries.py
- ._generate
- AI Code Change Agent: High-Level Design
- Getting started: setup and run
- test_worker_crash_dynamo.py
- capacity.py
- test_workspace_reaper_dynamo.py
- test_table_schema.py
- Advanced: the default is fine
- build_reference_tools
- Code graph (Graphify)
- Multi-repository issues
- .execute
- safe_prose
- redact_sensitive
- types
- local/main.tf
- egress_proxy.py
- build_parser
- main
- host_name_addresses
- tests/conftest.py
- test_e2e_support.py
- test_mappings_cli.py
- test_default_on.py
- 5. Queue and worker
- test_story_selection.py
- ._check_login_targets
- container_env
- Automated Jira-to-draft-PR pipeline
- Docker debugging
- GitHub setup (personal access token)
- images
- scripts/__init__.py
- _snap
- .dynamodb_heartbeat
- FakeDependencies
- Deploy ACCA
- Python execution and documentation research
- Jira webhook setup
- AI Code Change Agent
- _Port
- How the project works (end to end)
- sitecustomize.py
- Handler
- Dynamic dependency provisioning
- floci
- .handle
- test_session_deny_args.py
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-017: Jira Story attachments as multimodal agent input
- ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- ADR-024: Platform-owned test result capture
- protocol.py
- test_destination_ranges.py
- outcome_for
- reference_sources.yaml
- Architecture documentation
- 9. LangGraph checkpointer
- ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence
- ADR-019: Live PAT repository resolution
- ADR-020: Repository registry removed
- ADR-022: Same-PR review revisions triggered by a Jira comment
- S2114 deployment readiness report
- _record
- ADR-013: Multi-repository Stories by parent/child fan-out
- provider_override.tf
- aws/.terraform.lock.hcl
- acca-prepare.sh
- webhook-ingress/.terraform.lock.hcl
- local/.terraform.lock.hcl
- load-secret.sh
- install-uv-macos.sh
- seccomp_profile.NOTICE.md
- sample_service/README.md
- test_a_cancelled_browser_call_is_never_turned_into_a_tool_result
- ai-code-change-agent

## God Nodes (most connected - your core abstractions)
1. `Table` - 257 edges
2. `Settings` - 249 edges
3. `ArtifactScope` - 181 edges
4. `FileChange` - 165 edges
5. `DependencyPolicyError` - 156 edges
6. `CodeChangeAttempt` - 149 edges
7. `CodeChangeSteps` - 143 edges
8. `make_rig()` - 141 edges
9. `Job` - 131 edges
10. `ArtifactKind` - 125 edges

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

## Communities (395 total, 81 thin omitted)

### Community 0 - "DockerWorkspaceRuntime"
Cohesion: 0.03
Nodes (51): BaselineFile, ChangeLimits, CleanupResult, CommandStatus, WorkspaceHandle, WorkspaceSpec, BaselineSource, WorkspaceRuntime (+43 more)

### Community 1 - "CodeChangeAttempt"
Cohesion: 0.03
Nodes (42): 6.2 Steps (`orchestration/steps.py`), monitor(), MultiRepoBrief, load_verified(), sha256_hex(), store_model(), DeliveryManifest, WorkflowPreconditionError (+34 more)

### Community 2 - "dataclasses"
Cohesion: 0.03
Nodes (63): Decision, JobLeaseReader, RetryingService, AttemptGetter, AttemptStatusReader, Clock, ServiceAttemptStatus, add_parsers() (+55 more)

### Community 3 - "CheckStatus"
Cohesion: 0.03
Nodes (92): 7.4.2 Outcomes and aggregation, 7.4.3 Repair eligibility and routing, 7.4.7 Tests are opt-in, Decision, _check_detail(), error_head(), _failed_commands(), failing_tests() (+84 more)

### Community 4 - "test_multirepo.py"
Cohesion: 0.04
Nodes (100): ChildStatus, ReportClaim, ReportState, CommentResult, declare(), artifact_service(), AttemptChanges, begin() (+92 more)

### Community 5 - "test_coding_agent.py"
Cohesion: 0.04
Nodes (87): main(), AgentRunError, CodingAgent, tool(), AgentPhase, CodingAgentConfig, StoryAttachment, transient_cause() (+79 more)

### Community 6 - "Table"
Cohesion: 0.04
Nodes (79): JobStatus, Table, e2e_ready(), _empty_bucket(), pytest_collection_modifyitems(), resources(), skip_reason(), pytest_collection_modifyitems() (+71 more)

### Community 7 - "MemoryChanges"
Cohesion: 0.04
Nodes (71): AttemptRecovery, _uuid(), intake_report_id(), IntakeHandler, MemoryChanges, live_resolver(), RepositoryJira, FakeMappings (+63 more)

### Community 8 - "DependencyPolicyError"
Cohesion: 0.04
Nodes (71): DirEntry, setup_cfg_declares_dependencies(), _agreeing(), _apply_constraints(), CategorizedDependencies, _dir_entry(), _discover(), _evaluate_marker() (+63 more)

### Community 9 - "Job"
Cohesion: 0.04
Nodes (65): Job, Worker, BeatScriptQueue, _dead(), FlakyQueue, HangingBeatQueue, job(), MemoryQueue (+57 more)

### Community 10 - "Coordinator"
Cohesion: 0.03
Nodes (30): 5.6 Job kinds, 8.5 Dead jobs: every DEAD path runs the job kind's hook, _blocked_report(), ChildContext, Coordinator, MultiRepoBlockedError, parent_report_id(), ReportRetryableError (+22 more)

### Community 11 - "test_slice5_security_fixes.py"
Cohesion: 0.03
Nodes (63): test_get_and_head_still_work_while_a_grant_is_open(), driver(), _PlaywrightError, Route, test_a_page_cannot_flood_the_model_with_a_giant_title_or_url(), test_a_popup_is_closed_but_the_main_page_is_not(), test_console_and_page_errors_are_bounded_and_cleared_by_reading(), test_only_web_schemes_are_let_through() (+55 more)

### Community 12 - "test_run_issue.py"
Cohesion: 0.04
Nodes (72): attachment_preview(), check_environment(), gh_check(), issue_status(), main(), preflight(), keyword_for(), summary_for() (+64 more)

### Community 13 - "ListBaseline"
Cohesion: 0.04
Nodes (80): WorkspaceStatus, SubprocessRunner, baseline(), box(), _docker(), docker_ready(), leftovers(), start() (+72 more)

### Community 14 - "validation/test_runner.py"
Cohesion: 0.03
Nodes (57): 7.4.5 Platform test result capture, current_claim(), CommandBlockedError, ApprovedCommand, CommandResult, ResultCapture, finish(), Classification (+49 more)

### Community 15 - "FileChange"
Cohesion: 0.06
Nodes (79): Platform test result capture (ADR-024), ChangeOp, FileChange, Decision, touches_test_config(), _docker(), docker_ready(), _left() (+71 more)

### Community 16 - "uuid"
Cohesion: 0.05
Nodes (34): ChangeUnitOfWork, CodeChangeService, retry_concurrent(), wrapper(), retry_delay(), actor_allowed(), _approval_payload(), ApprovalAuthority (+26 more)

### Community 17 - "Outcome"
Cohesion: 0.06
Nodes (58): 3.2 Dedupe and enqueue (one transaction), revision_id_for(), DeliveryIdReused, Outcome, PersistenceError, ProcessingStatus, ReceivedDelivery, _comment_taken() (+50 more)

### Community 18 - "test_pipeline_floci.py"
Cohesion: 0.05
Nodes (55): build_change_service(), docker(), Resources, KillOnFirstCall, main(), all_s3_objects(), assert_token_never_stored(), change_items() (+47 more)

### Community 19 - "workflow.py"
Cohesion: 0.03
Nodes (39): 4.7 Checkpoints and S3 offload, 9.4 Configuration (approved), AgentRunUsage, _as_list(), ImplementationReport, PlannedChange, _requirements(), checkpoint_serde() (+31 more)

### Community 20 - "test_agent_tools.py"
Cohesion: 0.05
Nodes (74): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+66 more)

### Community 21 - "steps.py"
Cohesion: 0.04
Nodes (45): 7.4.6 Source coverage, 7.4 Validation, 2. Failure: `validation_failed` with `plan_scope: outside the approved plan: <test file>`, TaskOptions, TreeEntry, is_protected(), is_test_harness_control(), plan_test_path() (+37 more)

### Community 22 - "test_lambda_handler.py"
Cohesion: 0.07
Nodes (72): reset(), WebhookHandler, http_api_event(), post(), body_bytes(), headers(), payload(), InMemoryWebhookRepository (+64 more)

### Community 23 - "fake_github.py"
Cohesion: 0.04
Nodes (34): _document(), _load_settings(), run_github(), _text(), _verify(), GitHubAuthError, GitHubTokenAuth, rate_limited() (+26 more)

### Community 24 - "Rejection"
Cohesion: 0.04
Nodes (63): Flow, Rejection, encrypted_pdf(), gif(), jpeg(), objstm_pdf(), pdf(), webp() (+55 more)

### Community 25 - "deploy_webhook_lambda_floci.py"
Cohesion: 0.05
Nodes (49): _code(), delete(), deploy(), DeployError, Deployment, _ensure_api(), _ensure_function(), _ensure_role() (+41 more)

### Community 26 - "publisher.py"
Cohesion: 0.06
Nodes (32): 8. GitHub integration, DeliveryError, DeliveryPublisher, DeliveryPublishers, DeliveryReceipt, DeliveryRequest, DeliveryStep, PullRequestState (+24 more)

### Community 27 - "test_execution_adapters.py"
Cohesion: 0.06
Nodes (59): ProfileReader, validation_engine(), RepositoryProfile, builtin_profile(), builtin_profile_document(), standard_profile(), single_toolchain(), dependency_preparation() (+51 more)

### Community 28 - "test_session.py"
Cohesion: 0.06
Nodes (66): secret_variants(), BrowserSessionError, test_a_network_listing_failure_fails_the_session_closed(), test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash(), test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy(), test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails(), test_session_ids_are_96_bits_and_tmpfs_is_nodev(), test_the_session_passes_only_this_jobs_targets_to_the_proxy_container() (+58 more)

### Community 29 - "agent.py"
Cohesion: 0.04
Nodes (32): _part_size(), request_bytes(), request_size(), task_message(), count_tokens(), media_block(), summarization_token_counter(), document_name() (+24 more)

### Community 30 - "typing"
Cohesion: 0.05
Nodes (31): Clock, SystemClock, decode_enum(), decode_int(), decode_json(), decode_timestamp(), encode_epoch_seconds(), encode_json() (+23 more)

### Community 31 - "AwsClients"
Cohesion: 0.04
Nodes (42): Architecture, Attempt states, Components, Components, Flow, Future worker deployment (proposed, not implemented), Issue attachments, Multi-repository issues and research (+34 more)

### Community 32 - "DependencyRequest"
Cohesion: 0.05
Nodes (20): Execution adapters (2026-12-09), DependencyBundle, DependencyPreparer, LockedPackage, PythonDependencyToolchain, DependencyToolchain, _reap_dependency_orphans(), DependencyRequest (+12 more)

### Community 33 - "receive.py"
Cohesion: 0.05
Nodes (49): 12.2 Cross-field rules (`core/config.py:343-453`), 2.1 Webhook Lambda (`ingress`), 3.1 Webhook verification (Lambda), adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor (+41 more)

### Community 34 - "BaselineError"
Cohesion: 0.05
Nodes (27): BaselineReaders, ProviderRepository, RepositoryBaselineReader, VerifiedBaseline, BaselineError, TargetBaselineProvider, VerifiedBaselineSource, build_baseline_provider() (+19 more)

### Community 35 - "test_transient_step_errors.py"
Cohesion: 0.06
Nodes (48): recovery_for(), RetryQueue, worker_for(), Rig, automatic_rig(), failing_validation(), FailingReporter, status() (+40 more)

### Community 36 - "test_browser_e2e_local.py"
Cohesion: 0.08
Nodes (44): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), rig_with(), run_agent(), session_tools() (+36 more)

### Community 37 - "inventory.py"
Cohesion: 0.06
Nodes (20): ExcludedPath, _Facts, InventoryReader, _join(), load_ini(), _load_json(), _load_toml(), _manifest_root() (+12 more)

### Community 38 - "make_rig"
Cohesion: 0.07
Nodes (51): FakeReporter, make_rig(), _container(), durable(), FakePreparer, kinds(), _patch_baseline_files(), plan_with() (+43 more)

### Community 39 - "metadata_verifier.py"
Cohesion: 0.05
Nodes (34): corporate_ca_certificates(), attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier, published_hashes(), trust_context(), WheelVerification (+26 more)

### Community 40 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (52): _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options(), Profile (+44 more)

### Community 41 - "ArtifactKind"
Cohesion: 0.07
Nodes (43): ArtifactKind, ArtifactService, JiraAttachment, test_the_per_attempt_quota_applies_through_the_service(), artifacts(), _att(), _Broken, _collector() (+35 more)

### Community 42 - "test_dependency_preparer.py"
Cohesion: 0.07
Nodes (52): PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), value_after(), FakeDocker (+44 more)

### Community 43 - "test_outcome_classification.py"
Cohesion: 0.07
Nodes (66): _artifacts(), classify_captured(), classify_run(), _input(), _pytest_result(), rec(), _records(), _result() (+58 more)

### Community 44 - "DynamoSqsJobQueue"
Cohesion: 0.07
Nodes (20): encode_timestamp(), _code(), _Duplicate, DynamoSqsJobQueue, _ids(), _job_id(), job_id_of_message(), _owned_by() (+12 more)

### Community 45 - "worker_app"
Cohesion: 0.04
Nodes (41): 15. Known code findings, build_artifact_service(), build_github_policy(), build_job_queue(), build_sandbox_manager(), build_usage_store(), note_manual_final_approval(), require_tables() (+33 more)

### Community 46 - "test_workspace_limits_docker.py"
Cohesion: 0.05
Nodes (35): 7.1 Image, 7.2 Agent sandbox (one per phase), 7.3 Workspace baseline (no git clone), 7.5 Dependency provisioning and egress proxy, 7.6 Cleanup, 7.8 Execution adapters, 7. Docker execution, WorkspaceRuntimeError (+27 more)

### Community 47 - "test_login_adapter.py"
Cohesion: 0.08
Nodes (59): BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession, new_scope(), opened(), Opened (+51 more)

### Community 48 - "test_baseline_reader.py"
Cohesion: 0.08
Nodes (57): blob_bytes(), commit(), git(), reader_rig(), ReaderRig, add_member(), run(), copy_all() (+49 more)

### Community 49 - "re"
Cohesion: 0.04
Nodes (44): _actions(), _policy(), _statement(), test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only(), test_dynamodb_is_limited_to_the_intake_partitions(), test_logs_are_limited_to_the_function_log_group(), test_no_other_service_is_granted(), test_policy_has_only_the_dynamodb_and_logs_statements() (+36 more)

### Community 50 - "ImplementationPlan"
Cohesion: 0.05
Nodes (45): _without(), StoryAttachmentNote, StoryContext, _attachments_text(), _browser_block(), implementation_system(), implementation_task(), _multi_repo_block() (+37 more)

### Community 51 - "live_resolver.py"
Cohesion: 0.05
Nodes (34): 3.3 Intake job (`code_change.intake`), 3. Jira intake, resolve_declared(), RepositoryAccess, named_reference(), plan_dependencies(), Preflight, preflight_repositories() (+26 more)

### Community 52 - "worker.py"
Cohesion: 0.04
Nodes (15): 8.1 State machine, claimed(), JobClaim, JobQueue, backoff_seconds(), _cancelled_by(), _code(), _correlation_ids() (+7 more)

### Community 53 - "keys.py"
Cohesion: 0.08
Nodes (51): 4.3 Entities and key patterns, encode_uuid(), DynamoJiraReportStore, _Refused, active_attempt_guard(), agent_thread(), approval(), approval_prefix() (+43 more)

### Community 54 - "ReviseHandler"
Cohesion: 0.06
Nodes (12): 6.2.1 Review revision job (`code_change.revise`, ADR-022), CommentReader, PullRequestReader, RevisionConflictError, RevisionStore, can_transition(), Revision, RevisionRejection (+4 more)

### Community 55 - "ArtifactScope"
Cohesion: 0.06
Nodes (28): ArtifactScope, ScopedArtifacts, AttachmentBundle, AttachmentCollector, AttachmentInput, _list(), model_supports_attachments(), _note() (+20 more)

### Community 56 - "test_dependency_inventory.py"
Cohesion: 0.08
Nodes (62): LockfileRecord, ManifestRecord, _bytes(), _codes(), _config(), _dump(), _excluded(), inventory_dependency_files() (+54 more)

### Community 57 - "Settings"
Cohesion: 0.05
Nodes (16): Configuration (environment contract), Local only: not settings, Repository mapping and the GitHub token, open_change_service(), build_jira_reporter(), _jira_authenticator(), _create_checkout_storage_parent(), _local_endpoint() (+8 more)

### Community 58 - "browser/test_evidence.py"
Cohesion: 0.07
Nodes (51): _check_pixel_stream(), _check_png(), _chunk_length_ok(), EvidenceStoreError, _one_line(), safe_page_url(), safe_title(), ScreenshotInvalidError (+43 more)

### Community 59 - "test_revision_slots.py"
Cohesion: 0.06
Nodes (45): Ctx, before_start(), start(), _crash_naming_the_attempt(), _failing_release(), _overlapped(), _refused_start(), start_attempt() (+37 more)

### Community 60 - "test_operations.py"
Cohesion: 0.06
Nodes (32): _ExecutorCostQuery, FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue() (+24 more)

### Community 61 - "DockerSandbox"
Cohesion: 0.04
Nodes (26): 6.1 LangGraph workflow graph, 6.4 The Deep Agent, 6.5 Model providers, 6.7 Tracing, 6. Agent orchestration, Compatibility test, Failure policy, Known live-provider limits (not verified live) (+18 more)

### Community 62 - "AttemptStatus"
Cohesion: 0.07
Nodes (51): 11.1 Request lifecycle, 11.2 Job lifecycle (`JobStatus`), 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11.5 Multi-repository parent and child, 11. State machines, AttemptStatus, attempt_at_plan_approval() (+43 more)

### Community 63 - "publish_rig"
Cohesion: 0.08
Nodes (51): BaselineEntry, DeliveryTarget, Fault, publish_rig(), test_a_branch_that_is_not_this_issues_is_never_written(), test_a_request_without_a_real_issue_key_writes_nothing(), test_an_open_pull_request_at_another_commit_is_never_taken_over(), test_the_default_branch_is_never_written_even_if_it_looks_like_ours() (+43 more)

### Community 64 - "test_credentials.py"
Cohesion: 0.11
Nodes (55): load_credentials(), code_of(), doc(), entry(), load_doc(), test_a_directory_instead_of_a_file_is_refused(), test_a_duplicate_host_inside_one_entry_is_refused(), test_a_fifo_is_not_a_regular_file() (+47 more)

### Community 65 - "test_source_coverage.py"
Cohesion: 0.10
Nodes (47): runs_tests(), answer(), on_run(), coverage(), delete(), mod(), new(), passing() (+39 more)

### Community 66 - "RepositorySelectionError"
Cohesion: 0.07
Nodes (23): 3.4 Repository resolution (live, PAT-authorised; no model), normalise_keyword(), parse_declaration(), map_keywords(), MappedRepository, _reference(), RepositoryResolution, _text() (+15 more)

### Community 67 - "find_secrets"
Cohesion: 0.05
Nodes (31): 7.4.4 Jira wording, find_secrets(), redact_text(), SecretFinding, storable_text(), build_pull_request(), _option_labels(), pull_request_title() (+23 more)

### Community 68 - "test_lambda_package.py"
Cohesion: 0.06
Nodes (38): application_files(), archive_contents(), build_package(), check_no_secret_names(), collect_site_files(), _install_dependencies(), main(), module_closure() (+30 more)

### Community 69 - "ParentStatus"
Cohesion: 0.10
Nodes (29): ParentStatus, parent(), _child_values(), DynamoMultiRepoStore, _in(), _Refused, all_items(), child() (+21 more)

### Community 70 - "BrowserSession"
Cohesion: 0.11
Nodes (41): BrowserCommandError, BrowserSession, _finish(), connect_via_proxy(), exec_in(), _hits(), _login(), proxy_log() (+33 more)

### Community 71 - "github/http.py"
Cohesion: 0.05
Nodes (20): _Budget, classify(), gate_key(), GitHubRequestBudgetError, http_date_epoch(), _int_header(), job_grants(), RateLimit (+12 more)

### Community 72 - "artifacts/models.py"
Cohesion: 0.07
Nodes (26): ArtifactError, ArtifactIntegrityError, ArtifactNotFoundError, ArtifactRedactionError, ArtifactSecretError, ArtifactStorageError, ArtifactTooLargeError, prepare_for_storage() (+18 more)

### Community 73 - "DynamoUnitOfWork"
Cohesion: 0.06
Nodes (17): 4.1 Tables, 4.2 Index usage, 4.4 Conditional writes, `row_version` and transactions, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, _and() (+9 more)

### Community 74 - "ChangeConflictError"
Cohesion: 0.08
Nodes (46): 5.1 Unit of work, ChangeConflictError, ConcurrentModificationError, _attempt_refused(), failure(), count_calls(), item(), test_100_items_commit_and_the_101st_is_refused_before_any_call() (+38 more)

### Community 75 - "ProcessResult"
Cohesion: 0.08
Nodes (39): _drain(), ProcessResult, answer(), honest_response(), payload(), FakeRunner, fill(), stubborn() (+31 more)

### Community 76 - "change_store.py"
Cohesion: 0.08
Nodes (20): _approval(), _attempt(), DynamoChangeStore, DynamoChangeUnitOfWork, _encode_target(), _listing(), _opt_int(), _opt_str() (+12 more)

### Community 77 - "test_workspace_reaper.py"
Cohesion: 0.09
Nodes (36): JobLease, LeaseState, OwnerState, quarantine_removable(), StoreOwnershipReader, Attempts, Clock, Docker (+28 more)

### Community 78 - "delivered"
Cohesion: 0.08
Nodes (43): FakePullRequests, RecordingReporter, delivered(), paused_at_final(), test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused(), test_a_comment_whose_author_differs_from_the_signed_event_is_refused(), test_a_crash_after_the_attempt_started_resumes_it_and_never_starts_another() (+35 more)

### Community 79 - "test_checkpointer_dynamo.py"
Cohesion: 0.07
Nodes (23): build_graph(), checked_thread_id(), _config(), WorkflowRunner, _blob_graph(), BlobState, _config(), env() (+15 more)

### Community 80 - "run_issue.py"
Cohesion: 0.07
Nodes (36): build_event(), serialize(), signature(), draft_pr_lines(), final_lines(), Plan, recorded_prs(), RecordedPr (+28 more)

### Community 81 - "os"
Cohesion: 0.06
Nodes (19): target_sites(), DockerBrowserProvider, BrowserLimits, _docker(), _labels(), reap_orphans(), dead(), _remove() (+11 more)

### Community 82 - "DestinationPolicy"
Cohesion: 0.07
Nodes (30): 13. Official documentation checked (and what it changed), _browser_policy(), canonical_host(), DestinationPolicy, _embedded_ipv4(), endpoint_denials(), is_private(), parse_ip() (+22 more)

### Community 83 - "subprocess"
Cohesion: 0.06
Nodes (31): docker(), main(), default_run(), docker_ready(), egress_hosts(), _docker(), docker_ready(), runtime_image() (+23 more)

### Community 84 - "test_browser_e2e_offline.py"
Cohesion: 0.09
Nodes (35): credentials_file(), image_sha(), passwords(), scope_of(), status(), store(), test_a_cancellation_mid_phase_closes_the_session(), test_a_model_failure_mid_phase_closes_the_session_and_fails_the_attempt() (+27 more)

### Community 85 - "test_review_fixes.py"
Cohesion: 0.07
Nodes (37): _body_length(), parse_request(), artifacts(), big(), Captures, chunk(), crafted_png(), png_code() (+29 more)

### Community 86 - "StepResult"
Cohesion: 0.10
Nodes (9): Nodes, _out(), GateState, StepResult, WorkflowSteps, after(), after_validate(), WorkflowState (+1 more)

### Community 87 - "test_workspace_limits.py"
Cohesion: 0.07
Nodes (35): _open_fds(), _sandbox(), _swap_on_open(), test_a_crash_mid_write_leaves_no_partial_file(), test_a_directory_replaced_by_a_file_mid_scan_is_skipped(), test_a_directory_swapped_for_a_symlink_mid_scan_is_never_followed(), test_a_failed_delete_is_quarantined_and_never_reported_clean(), test_a_failing_kill_still_stops_the_phase() (+27 more)

### Community 88 - "jira/models.py"
Cohesion: 0.08
Nodes (25): JiraInvalidIssueReferenceError, JiraResponseError, JiraComment, JiraCommentList, JiraCustomField, JiraProject, JiraUser, _Model (+17 more)

### Community 89 - "table.py"
Cohesion: 0.07
Nodes (13): Classified, classify(), _classify_cancellation(), resolve_failure(), RetryPolicy, terminal_error(), transport_error(), deserialize_item() (+5 more)

### Community 90 - "usage.py"
Cohesion: 0.08
Nodes (19): 6.6 Cost ledger and budget, Capture, Persistence and idempotency, BudgetExceededError, BudgetGuard, extract_usage(), _int(), LlmCallRecord (+11 more)

### Community 91 - "attachments.py"
Cohesion: 0.07
Nodes (29): media_tokens(), Budget, Candidate, check_content(), check_metadata(), context_budget_reason(), _dictionary_top_level(), estimated_tokens() (+21 more)

### Community 92 - "run_launcher"
Cohesion: 0.12
Nodes (42): LauncherRun, run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away(), test_a_test_error_is_recorded_as_error() (+34 more)

### Community 93 - "test_story_and_reporting.py"
Cohesion: 0.07
Nodes (23): 9. Durable Jira reporting, _adf(), _adf_text(), _classify(), CommentStatus, JiraOutcomeReporter, ReportOutcome, _retry_after() (+15 more)

### Community 94 - "workspaces/errors.py"
Cohesion: 0.07
Nodes (23): InvalidChangeError, ProtectedPathError, UnsafePathError, UnsupportedEntryError, WorkspaceError, WorkspaceExistsError, WorkspaceNotFoundError, _chmod_dir_nofollow() (+15 more)

### Community 95 - "test_receive_webhook.py"
Cohesion: 0.10
Nodes (35): RejectionCode, VerificationResult, JiraCloudSignatureVerifier, sign(), make(), reject_code(), test_content_type_must_be_json(), test_delivery_id_missing_or_malformed_rejected() (+27 more)

### Community 96 - "cli.py"
Cohesion: 0.09
Nodes (27): check_repositories(), check_story(), describe_response(), fetch_issue(), main(), printable(), RefusedError, repository_mappings() (+19 more)

### Community 97 - "jira/errors.py"
Cohesion: 0.08
Nodes (16): run(), JiraAuthenticationError, JiraIntegrationError, JiraIssueNotFoundError, JiraPermissionError, JiraRateLimitError, JiraServiceUnavailableError, JiraTimeoutError (+8 more)

### Community 98 - "ArtifactMeta"
Cohesion: 0.10
Nodes (7): ArtifactMeta, ArtifactStore, _prefix(), S3Backdoor, TestS3StoreContract, ArtifactBackdoor, ArtifactStoreContract

### Community 99 - "json"
Cohesion: 0.10
Nodes (35): 1. What is proven locally, 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary), _as_dict(), test_sts_identity_and_iam_role_with_inline_policy() (+27 more)

### Community 100 - "CommentJira"
Cohesion: 0.11
Nodes (33): marker(), report_text(), ReportState, rig(), test_a_permanent_failure_is_recorded_once(), test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), test_cancel_settles_only_a_pending_report() (+25 more)

### Community 101 - "JiraIssue"
Cohesion: 0.07
Nodes (20): JiraIssue, JiraRichText, JiraIssueReader, acceptance_criteria(), Story, story_of(), FakeJira, NoRepositoryJira (+12 more)

### Community 102 - "test_llm_provider.py"
Cohesion: 0.09
Nodes (33): require_worker_environment(), _build(), build_chat_model(), _floci_bedrock(), bedrock(), floci_bedrock(), s(), test_an_empty_bedrock_endpoint_means_real_bedrock() (+25 more)

### Community 103 - "test_collector_hardening.py"
Cohesion: 0.13
Nodes (33): png_of_size(), artifacts(), att(), collector(), issue(), limits(), manifest(), Reader (+25 more)

### Community 104 - "argparse"
Cohesion: 0.09
Nodes (21): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+13 more)

### Community 105 - "python_checks.py"
Cohesion: 0.07
Nodes (13): TreeManifest, ChecksBlocked, ChecksContext, ChecksRun, ValidationToolchain, _default_toolchains(), _baseline_tests(), _Before (+5 more)

### Community 106 - "stores.py"
Cohesion: 0.11
Nodes (23): _default_store(), _run(), run_mappings(), build_repository_mappings(), RepositoryMapping, DynamoRepositoryMappingStore, MappingExistsError, _MappingKey (+15 more)

### Community 107 - "release_manifest.py"
Cohesion: 0.09
Nodes (26): _ImageManifest, _load(), load_release_manifest(), ManifestError, _no_duplicates(), release_image_state(), test_the_committed_browser_manifest_is_valid_digest_pinned_and_matches_the_client(), test_the_committed_manifest_is_valid_and_digest_pinned() (+18 more)

### Community 108 - "test_result_capture.py"
Cohesion: 0.10
Nodes (41): extract_frame(), output(), _remove_frames(), _strip_partial_header(), node_hash(), _base(), _focus(), _node() (+33 more)

### Community 109 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (42): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+34 more)

### Community 110 - "sandbox.py"
Cohesion: 0.07
Nodes (19): 7.7 Workspace limits, meta.json and the reaper, WorkspaceDiskSpaceLowError, WorkspaceFileCountError, WorkspaceLimitError, evaluate(), _key(), LimitBreach, measure() (+11 more)

### Community 111 - "2.2 Worker (`worker_app`, `composition.py:517-664`)"
Cohesion: 0.08
Nodes (22): 2.2 Worker (`worker_app`, `composition.py:517-664`), CostQuery, CostRow, _line(), session_summary(), task_report(), Totals, totals() (+14 more)

### Community 112 - "test_rate_limits.py"
Cohesion: 0.11
Nodes (33): GitHubRateLimitedError, body(), Clock, http_date(), limited(), limited_with(), policy(), read() (+25 more)

### Community 113 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 114 - "make_client"
Cohesion: 0.09
Nodes (30): jira_reader(), make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected() (+22 more)

### Community 115 - "LocalFilesystemArtifactStore"
Cohesion: 0.08
Nodes (18): LocalFilesystemArtifactStore, _write_new(), artifacts(), artifacts(), backdoor(), files_of(), FilesystemBackdoor, root() (+10 more)

### Community 116 - "test_preflight.py"
Cohesion: 0.09
Nodes (24): declarations_for(), test_the_owner_preflight_record_is_stored_without_any_token(), Hub, repo(), test_a_repository_the_token_was_not_given_says_how_to_fix_it(), test_the_one_token_is_sent_for_repositories_of_every_owner_to_the_api_only(), durable(), Queue (+16 more)

### Community 117 - "test_reference_fetcher.py"
Cohesion: 0.08
Nodes (30): fetcher(), html_to_text(), ok(), test_a_configured_redirect_limit_is_honoured(), once(), test_a_configured_url_cap_is_enforced_and_stated_in_the_tool_description(), handler(), test_a_host_resolving_to_public_and_private_addresses_is_refused() (+22 more)

### Community 118 - "BrowserEvidenceContext"
Cohesion: 0.08
Nodes (18): 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), BrowserEvidenceContext, BrowserEvidenceSink, LoginAttempts, _origin(), SessionPort, FakeSession, OfflineProvider (+10 more)

### Community 119 - "aws_lambda_function.webhook"
Cohesion: 0.09
Nodes (43): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role_policy.webhook_secret, aws_iam_role.webhook (+35 more)

### Community 120 - "test_publisher_revision.py"
Cohesion: 0.09
Nodes (27): DeliveryOutcome, commit_identity(), CommitIdentity, PublishRig, test_a_branch_of_any_format_is_delivered_retried_and_revised(), commits(), settings(), test_an_invalid_identity_email_is_refused_without_echoing_it() (+19 more)

### Community 121 - "FakeGitHub"
Cohesion: 0.11
Nodes (3): Request, MultiHub, FakeGitHub

### Community 122 - "test_intake_resolution.py"
Cohesion: 0.11
Nodes (25): repo_state(), ScriptedAccess, mapping_item(), live_coordinator(), test_children_follow_dependencies_then_the_declared_order(), test_every_child_carries_the_target_the_live_check_authorised(), test_more_repositories_than_the_limit_are_refused_without_extra_requests(), test_one_bad_reference_fails_the_whole_story_before_any_child() (+17 more)

### Community 123 - "CodeChangeRequest"
Cohesion: 0.07
Nodes (6): AttemptListing, ChangeStore, CodeChangeRequest, MemoryChangeStore, _State, test_every_partition_intake_touches_matches_a_leading_key_prefix()

### Community 124 - "test_result_capture_fix_wave2.py"
Cohesion: 0.12
Nodes (35): _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check(), test_a_config_file_or_rootdir_that_differs_from_the_baselines_forces_the_check() (+27 more)

### Community 125 - "test_stored_target.py"
Cohesion: 0.08
Nodes (22): StoredArtifact, ArtifactIntegrityError, WorkflowError, StubReader, test_a_permanently_unreadable_failure_detail_falls_back_to_a_minimal_report(), corrupt(), RefusingPublisher, RevocableReader (+14 more)

### Community 126 - "FakeDriver"
Cohesion: 0.14
Nodes (26): FakeDriver, one(), req(), run(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered(), test_driver_errors_keep_their_code() (+18 more)

### Community 127 - "test_agent_integration.py"
Cohesion: 0.07
Nodes (19): Revision slots (2026-12-08), Review revisions (ADR-022), BrowserPort, story(), test_a_multi_repository_run_is_told_what_the_other_repositories_are_for(), test_a_single_repository_run_is_told_what_its_repository_is_for(), test_nothing_is_added_without_a_mapping(), build() (+11 more)

### Community 128 - "usage_store.py"
Cohesion: 0.08
Nodes (20): decode_decimal(), encode_decimal(), _AlreadyRecorded, _AttemptInfo, _bool(), _cost_text(), _Joins, _opt_str() (+12 more)

### Community 129 - "test_pytest_env.py"
Cohesion: 0.13
Nodes (31): 7.4.1 Pytest plugins, pytest_env(), install(), addopts(), async_project(), container_env(), dist(), repo() (+23 more)

### Community 130 - "composition.py"
Cohesion: 0.09
Nodes (27): 7.8.1 Sandbox acceptance and execution image identity, Branch names, Settings you set, 19. Browser image release identity (implemented; approval pending until a manifest is committed), _browser_image(), browser_in_use(), _browser_manifest(), build_dependency_preparer() (+19 more)

### Community 131 - "source_coverage.py"
Cohesion: 0.09
Nodes (22): _ancestors(), _beside(), classify(), _computed_import(), evaluate(), Evidence, import_targets(), _imports() (+14 more)

### Community 132 - "PlaywrightDriver"
Cohesion: 0.09
Nodes (3): _cookie_domain_matches(), log(), PlaywrightDriver

### Community 133 - "Result"
Cohesion: 0.10
Nodes (6): BrowserDriver, _dispatch(), _parse_args(), RunnerError, test_a_header_value_is_reduced_to_a_plain_code(), test_the_proxy_refusal_headers_become_clear_errors()

### Community 134 - "PriceTable"
Cohesion: 0.09
Nodes (16): bedrock_base_model(), CallCost, _from_doc(), ModelPricing, PriceTable, Rates, _rates(), TokenUsage (+8 more)

### Community 135 - "test_proxy_ready_gate.py"
Cohesion: 0.12
Nodes (21): BrowserProxy, HostAddresses, main(), fake_dns(), make(), failing(), started(), test_a_failing_lookup_keeps_the_proxy_refusing() (+13 more)

### Community 136 - "test_proxy.py"
Cohesion: 0.13
Nodes (26): fetch(), get(), make_proxy(), ok(), start_server(), test_a_connect_timeout_is_a_502_not_a_hang(), test_a_long_one_way_download_is_not_cut_by_the_quiet_client_side(), test_a_redirect_is_a_new_request_and_is_judged_on_its_own() (+18 more)

### Community 138 - "DurableJiraReporter"
Cohesion: 0.08
Nodes (4): DurableJiraReporter, JiraReportStore, _Missing, ReportClaim

### Community 139 - "CommandPolicy"
Cohesion: 0.09
Nodes (21): authorise_command(), build_workspace_runtime(), CommandKind, CommandPolicy, bad(), CommandRule, _rule(), ToolchainPolicy (+13 more)

### Community 140 - "test_portable_paths.py"
Cohesion: 0.12
Nodes (30): find_repository_root(), ensure_private_root(), checkout(), make_checkout(), notes(), settings(), test_a_dangling_var_symlink_is_not_replaced(), test_a_fresh_clone_gets_a_private_var_and_a_usable_workspace_root() (+22 more)

### Community 141 - "search.py"
Cohesion: 0.08
Nodes (22): host_allowed(), _hosts(), load_reference_sources(), normalize_host(), ReferenceSources, url_refusal(), _fetchable(), _secondary() (+14 more)

### Community 142 - "test_dependency_manifests.py"
Cohesion: 0.13
Nodes (35): discover_repository_dependencies(), discover_dependencies_from_files(), _reqs(), test_a_constraint_incompatible_with_a_requirement_is_a_conflict(), test_discover_dependencies_from_files_and_merge(), test_in_memory_mapping_reader_dot_slash_normalization(), test_in_memory_mapping_reader_limits_utf8_and_missing_include(), test_legacy_only_manifests_fail_closed() (+27 more)

### Community 143 - "test_makefile.py"
Cohesion: 0.13
Nodes (30): _cli(), _parsed(), _phony(), _recipe(), _repo_make(), _targets(), test_acceptance_cleans_up_on_any_exit(), test_approval_key_prints_a_new_key_and_writes_nothing() (+22 more)

### Community 144 - "pipeline.py"
Cohesion: 0.14
Nodes (26): _junit(), _terraform(), CommandResult, GateResult, GateSpec, document_hashes(), _block(), _cases() (+18 more)

### Community 145 - "test_image_identity.py"
Cohesion: 0.08
Nodes (20): _has_digest(), image_identity_state(), _parse(), docker_client_env(), check_image_present(), Docker, _settings(), test_a_different_image_id_is_a_mismatch() (+12 more)

### Community 146 - "test_costs.py"
Cohesion: 0.11
Nodes (22): AcceptingStore, anthropic_message(), _error_response(), handler(), MemoryQuery, MemoryStore, result(), _scenario() (+14 more)

### Community 147 - "aws_local_test.py"
Cohesion: 0.11
Nodes (17): check(), check_instance(), check_resources(), check_sandbox(), check_webhook_to_worker(), post(), check_worker(), Instance (+9 more)

### Community 148 - "json_response"
Cohesion: 0.15
Nodes (30): comment_payload(), comments_page(), json_response(), user(), _reader(), test_bad_comment_page_shape(), test_comment_total_cap_marks_truncation(), handler() (+22 more)

### Community 149 - "lambda_handler.py"
Cohesion: 0.09
Nodes (22): 5. Container and runtime architecture, 1.1 Package tree, 1.2 Entry points, 1. Repository and module architecture, ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API, Consequences, Context, Decision (+14 more)

### Community 150 - "browser_tools.py"
Cohesion: 0.11
Nodes (29): Optional: investigate a website the issue names, 15. Slice 3: agent tools, Story targets and worker wiring (implemented), 20. Combined Python + browser boundary review (policy changes), 7. Agent tools (smallest surface), allowed_origins(), build_browser_tools(), browser_click(), browser_console() (+21 more)

### Community 151 - "test_execution_image.py"
Cohesion: 0.11
Nodes (24): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_context_is_only_dockerfile_and_requirements() (+16 more)

### Community 152 - "test_engine_fix_wave.py"
Cohesion: 0.15
Nodes (27): _hiding(), test_a_change_that_repairs_a_baseline_collection_error_passes(), answer(), test_a_hook_added_to_a_helper_module_is_compared_with_the_baseline(), test_a_module_named_in_pytest_plugins_is_compared_with_the_baseline(), test_a_plain_source_change_still_needs_no_baseline(), _cmd(), collect() (+19 more)

### Community 153 - "safety.py"
Cohesion: 0.14
Nodes (24): GitInfo, credentials_are_dummy(), _git(), inspect_safety(), _load(), _place(), _primary(), read_git() (+16 more)

### Community 154 - "CliStores"
Cohesion: 0.09
Nodes (22): 10. Artifact storage, 12.1 Fields, 12. Configuration reference, 13. CLI reference, 14. Observability, 16. Deferred items, 2.3 Configuration loading, 2. Composition (+14 more)

### Community 155 - "test_branch_format.py"
Cohesion: 0.11
Nodes (23): branch_name(), checked_branch_format(), _fill(), is_delivery_branch(), _valid_ref(), valid_default_branch(), name(), settings() (+15 more)

### Community 156 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (25): classify_resolver_failure(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer(), _req() (+17 more)

### Community 157 - "test_blocked_validation.py"
Cohesion: 0.13
Nodes (21): assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), run(), rig_with() (+13 more)

### Community 158 - "contextlib"
Cohesion: 0.12
Nodes (19): _reap_browser_orphans(), _feed(), _delete_bucket(), _delete_queues(), _delete_tables(), _describe(), _queue_attributes(), _run() (+11 more)

### Community 159 - "result_frames.py"
Cohesion: 0.11
Nodes (21): id_hashes(), _launcher(), launcher_module(), raw_frame(), test_a_failing_pytest_subtest_fails_its_test(), test_a_failing_unittest_subtest_fails_its_test(), test_a_node_id_over_500_characters_is_hashed(), test_a_path_mode_that_is_not_a_boolean_is_refused() (+13 more)

### Community 160 - "test_revision_dynamo.py"
Cohesion: 0.13
Nodes (17): predecessors(), DynamoRevisionStore, _SlotRefused, items(), record(), repo(), slot(), test_a_concurrent_release_and_start_have_exactly_one_winner() (+9 more)

### Community 161 - "test_execution_release_candidate.py"
Cohesion: 0.13
Nodes (21): _browser_runtime(), build_candidate(), CandidateError, _inspect(), main(), _run_chrome(), browser_docker(), docker() (+13 more)

### Community 162 - "test_slice4_config.py"
Cohesion: 0.16
Nodes (25): build_browser_provider(), clean_environment(), settings(), test_a_credentials_file_with_wrong_permissions_stops_start_up(), test_a_credentials_path_with_dotdot_is_refused(), test_a_disabled_browser_builds_nothing_and_never_reads_the_file(), test_a_group_readable_directory_stops_start_up(), test_a_missing_credentials_file_stops_start_up() (+17 more)

### Community 163 - "test_release_enforcement.py"
Cohesion: 0.17
Nodes (21): execution_adapters(), ReleaseManifest, _fresh_manifest_cache(), _manifest(), _no_manifest(), gone(), Probe, _prod() (+13 more)

### Community 164 - "browser_proxy.py"
Cohesion: 0.09
Nodes (12): _close(), close_response_head(), default_gateways(), _Flow, forward_head(), is_upgrade(), log(), _pipe() (+4 more)

### Community 165 - "test_delivery_evidence.py"
Cohesion: 0.15
Nodes (26): captured(), honest(), automatic(), awaiting_final(), kinds(), _legacy(), on_test(), run() (+18 more)

### Community 166 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 167 - "test_browser_release.py"
Cohesion: 0.18
Nodes (24): load_browser_release_manifest(), _fresh_cache(), _image_of(), _manifest(), Probe, _settings(), _start(), test_a_local_image_that_is_not_the_approved_artifact_is_refused() (+16 more)

### Community 168 - "test_workflow_browser.py"
Cohesion: 0.16
Nodes (24): FakeProvider, rig_for(), status(), test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result(), test_a_labelled_target_gets_one_fresh_session_per_phase_run(), test_a_phase_timeout_still_closes_the_session() (+16 more)

### Community 169 - "test_settings.py"
Cohesion: 0.14
Nodes (27): s(), test_a_deployed_worker_or_cli_loads_without_the_webhook_keys(), test_a_shells_aws_variables_never_configure_the_application(), test_aws_defaults_name_the_local_resources(), test_aws_resource_names_are_validated(), test_configured_github_outside_development_and_test_requires_a_manual_final_gate(), test_cost_settings_are_read_from_the_environment(), test_cost_settings_default_to_the_documented_values() (+19 more)

### Community 170 - "pathlib"
Cohesion: 0.09
Nodes (10): AcceptanceCommandError, AcceptanceError, guard_argv(), SubprocessRunner, run_acceptance(), test_a_timeout_is_exit_124(), test_apply_push_and_vendor_hosts_are_refused(), test_catalog_commands_are_allowed_and_do_not_apply() (+2 more)

### Community 171 - "test_delivery_without_tests.py"
Cohesion: 0.15
Nodes (23): commit_message(), check(), compiled(), compiler(), manifest_of(), refusals(), test_a_changed_test_file_fails_before_anything_runs(), test_a_compile_that_cannot_run_is_blocked_not_passed() (+15 more)

### Community 172 - "test_jira_attachments.py"
Cohesion: 0.10
Nodes (15): BasicAuthenticator, _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable() (+7 more)

### Community 173 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 174 - "test_env_scripts.py"
Cohesion: 0.23
Nodes (25): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_advanced_setting_is_known_and_survives_a_sync(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments() (+17 more)

### Community 175 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 176 - "test_pipeline.py"
Cohesion: 0.16
Nodes (17): checkbox_state(), h2_status(), owner_authorization(), test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), FakeRunner, git_info(), settings() (+9 more)

### Community 177 - "browser/runner.py"
Cohesion: 0.10
Nodes (17): _changes_state(), _error(), _fixed_point(), _handle(), _key_names(), _line(), main(), _query_changes_state() (+9 more)

### Community 178 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 179 - "RepositoryAccessError"
Cohesion: 0.09
Nodes (11): ProviderRepositoryState, RepositoryAccessError, _NoToken, build_github_auth(), build_live_repository_resolver(), read(), settings(), test_a_classic_token_is_accepted() (+3 more)

### Community 180 - "map_issue"
Cohesion: 0.12
Nodes (24): _full_jitter(), map_issue(), adf(), issue_payload(), test_client_refuses_non_api_paths(), test_custom_field_list_members(), test_default_jitter_is_bounded(), test_non_dict_user_and_project_are_none() (+16 more)

### Community 181 - "test_usage_dynamo.py"
Cohesion: 0.14
Nodes (17): AttemptPointers, DynamoUsageStore, test_the_pointer_cache_is_bounded(), all_items(), call(), count_calls(), ledger(), target() (+9 more)

### Community 182 - "search_docs"
Cohesion: 0.07
Nodes (29): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants, Amendments (2026-11-25, owner-approved), Architecture decisions (owner-approved 2026-11-25), Execution sandbox acceptance (2026-12-09) (+21 more)

### Community 183 - "acca_pytest_launcher.py"
Cohesion: 0.10
Nodes (12): encode_frame(), _fail(), _final(), id_hash(), id_key(), ids_digest(), _inside(), main() (+4 more)

### Community 184 - "to_rich_text"
Cohesion: 0.17
Nodes (24): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State, to_rich_text() (+16 more)

### Community 185 - "frame"
Cohesion: 0.19
Nodes (24): verify_run(), focus(), frame(), _baseline(), _extract(), test_1001_created_tests_and_a_600_character_id_pass(), test_a_baseline_frame_keeps_per_file_counts_ids_and_deselection(), test_a_config_change_that_deselects_more_is_blocked() (+16 more)

### Community 186 - "test_revision_webhook.py"
Cohesion: 0.17
Nodes (21): adf(), comment_payload(), policy(), send(), story_known(), test_a_comment_event_without_its_issue_or_comment_is_refused(), test_a_comment_in_another_project_is_out_of_scope(), test_a_comment_on_a_story_without_a_request_is_ignored() (+13 more)

### Community 187 - "test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job"
Cohesion: 0.09
Nodes (13): annotations(), mappings_of(), selected(), _never(), Resolver, target_of(), test_a_blocked_multi_repository_intake_is_reported_once(), get_issue() (+5 more)

### Community 188 - "test_delivery_eligibility.py"
Cohesion: 0.21
Nodes (24): _evidence(), passed(), baseline(), refusals(), _runner(), test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(), test_a_legacy_report_is_refused_first_as_missing_evidence(), test_a_legacy_report_without_evidence_is_never_deliverable() (+16 more)

### Community 189 - "environment"
Cohesion: 0.07
Nodes (29): name, FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_BIND_ADDRESS, FLOCI_SERVICES_UI_IMAGE, FLOCI_STORAGE_MODE, FLOCI_STORAGE_PERSISTENT_PATH, FLOCI_STORAGE_SERVICES_DYNAMODB_ITEM_LAYOUT (+21 more)

### Community 190 - "MemoryReportStore"
Cohesion: 0.09
Nodes (3): ReportRecord, Clock, MemoryReportStore

### Community 191 - "WorkspaceMonitor"
Cohesion: 0.09
Nodes (5): _in_monitor_thread(), body(), settle(), WorkspaceMonitor, test_the_monitor_uses_an_injected_clock_and_measurement()

### Community 192 - "test_resolver_tls_docker.py"
Cohesion: 0.13
Nodes (15): EgressViaTestNetwork, Index, Pki, _preparer(), RecordingRunner, _request(), _requirements(), _run() (+7 more)

### Community 193 - "browser-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 194 - "execution-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 195 - "httpx"
Cohesion: 0.15
Nodes (18): body(), _connect(), _no_sleep(), no_wait_policy(), resolve(), rig(), test_a_granted_python_repository_resolves_to_its_canonical_target(), test_a_malformed_provider_id_or_branch_is_unexpected() (+10 more)

### Community 196 - "GateStatus"
Cohesion: 0.18
Nodes (21): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+13 more)

### Community 197 - "destinations.py"
Cohesion: 0.13
Nodes (11): Credential, CredentialError, CredentialStore, _host(), _parse(), _ports(), _text(), valid_host_name() (+3 more)

### Community 198 - "fetcher.py"
Cohesion: 0.10
Nodes (6): ReferenceDocument, address_is_public(), HttpReferenceFetcher, _resolve(), _Text, test_unresolvable_hosts_are_refused()

### Community 199 - "JobFailedError"
Cohesion: 0.10
Nodes (14): 6.2 Refusal, retry and failure paths, 5.4 Retries and failure, JobFailedError, JobRetryableError, _OvertakenError, DeliveryOutcomeUnknownError, FailureReportError, TransientStepError (+6 more)

### Community 200 - "RepositoryInventory"
Cohesion: 0.12
Nodes (16): canonical_json(), inventory_summary(), compact_inventory(), failed_inventory(), InventoryNotice, RepositoryInventory, _scan(), scan_repository() (+8 more)

### Community 201 - "test_change_retry.py"
Cohesion: 0.11
Nodes (11): MemoryChangeUow, assigned(), LosingRaces, lost(), Sleeps, test_a_lost_race_reruns_start_attempt_in_a_new_unit_of_work(), test_every_mutation_is_retried(), test_genuine_conflicts_are_not_retried() (+3 more)

### Community 202 - "Duplex"
Cohesion: 0.08
Nodes (6): Duplex, _ProcessDuplex, Spawner, SubprocessSpawner, test_subprocess_spawner_exchanges_lines_with_a_real_process(), test_no_docker_client_environment_holds_the_token()

### Community 203 - "test_repair_cycles.py"
Cohesion: 0.20
Nodes (19): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+11 more)

### Community 204 - "test_jira_architecture.py"
Cohesion: 0.11
Nodes (16): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_the_reporter_only_adds_a_comment(), imports() (+8 more)

### Community 205 - "pytest"
Cohesion: 0.11
Nodes (14): _clients(), _require_floci(), test_bootstrapped_floci_stays_on_loopback_and_round_trips(), _ttl(), Colour, test_decimals_are_plain_strings(), test_json_documents_over_300_kb_are_refused_with_a_domain_error(), test_json_is_compact_and_keeps_key_order_and_unicode() (+6 more)

### Community 206 - "tools.py"
Cohesion: 0.13
Nodes (12): build_search_tool(), ReferenceFetcher, ReferenceSearcher, SearchHit, SearchResult, FakeSearcher, test_a_search_error_code_with_a_newline_is_sanitised(), search() (+4 more)

### Community 207 - "test_paths_fs_policy.py"
Cohesion: 0.12
Nodes (16): DirectoryBaseline, base(), test_a_fifo_in_a_tree_never_blocks_a_read_or_a_write(), test_create_never_overwrites_and_modify_needs_an_existing_file(), test_directory_baseline_refuses_symlinks_and_oversize_trees(), test_directory_baseline_streams_files_and_skips_git(), test_manifest_hashes_files_and_fails_closed_on_special_entries(), test_manifest_limits() (+8 more)

### Community 208 - "local_status.py"
Cohesion: 0.13
Nodes (11): app_table_name(), _depths(), floci(), idle(), infra(), job_queue_name(), _outbox(), _outbox_lines() (+3 more)

### Community 209 - "extract_targets"
Cohesion: 0.19
Nodes (23): extract_targets(), Outcome, test_a_name_the_old_idna_rules_would_turn_into_another_domain_is_refused(), test_ambiguous_description_urls_stay_unbrowsed(), test_an_invalid_environment_url_is_rejected(), test_a_configured_field_is_always_a_target(), test_a_labelled_target_wins_over_unlabelled_urls(), test_a_lone_unlabelled_url_is_the_target() (+15 more)

### Community 210 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 211 - "_env.sh"
Cohesion: 0.15
Nodes (20): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, create_table(), ensure_table(), gsi_layout(), 60-dynamodb.sh script (+12 more)

### Community 212 - "browser.py"
Cohesion: 0.12
Nodes (11): StoryBrowserTarget, BrowserProvider, with_browser_targets(), story(), test_a_documentation_link_in_the_environment_field_is_not_a_target(), test_a_url_in_the_environment_field_is_a_target(), test_an_ordinary_international_name_is_still_accepted(), test_every_issue_type_keeps_its_environment_field() (+3 more)

### Community 213 - "targets.py"
Cohesion: 0.14
Nodes (18): BrowserTarget, _canonical_target_host(), _label_before(), normalize_url(), NormalizedUrl, _rank(), _redacted(), RejectedUrl (+10 more)

### Community 214 - "test_verify_cli.py"
Cohesion: 0.17
Nodes (12): hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback(), test_json_output_is_one_document_without_the_token() (+4 more)

### Community 215 - "ResumeHandler"
Cohesion: 0.15
Nodes (12): ResumeHandler, CheckpointExpiredError, FakeGraph, paused_rig(), resume_job(), test_a_successful_resume_posts_no_failure_report(), test_an_attempt_waiting_at_a_gate_can_fail(), test_an_expired_checkpoint_is_reported_to_jira_exactly_once() (+4 more)

### Community 216 - "ResolverEgress"
Cohesion: 0.17
Nodes (10): ResolverEgress, test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files(), Docker, PsDocker, test_a_missing_network_is_created_internal_and_proxy_failure_fails_closed(), test_an_empty_allow_list_is_rejected(), test_an_existing_routable_network_is_never_used(), test_only_proxies_of_dead_local_workers_are_reaped() (+2 more)

### Community 217 - "test_reference_search.py"
Cohesion: 0.20
Nodes (14): AnthropicDocumentSearch, FakeMessages, provider(), result_block(), test_a_billed_search_error_is_recorded_and_refused_to_the_agent(), test_a_search_error_object_is_refused(), test_official_documentation_ranks_before_registries_and_raw_sources(), test_only_https_urls_on_allowed_hosts_are_returned_with_a_timestamp() (+6 more)

### Community 218 - "test_report_attachment_section.py"
Cohesion: 0.19
Nodes (11): AttachmentNote, attachment_report_section(), _shown_type(), _Attachments, _report(), _rig(), test_an_unreadable_manifest_does_not_block_the_report(), test_an_untrusted_mime_type_is_shown_only_as_a_plain_type() (+3 more)

### Community 219 - "test_private_policy.py"
Cohesion: 0.17
Nodes (17): judged(), parse_policy(), policy_for(), test_a_named_host_cannot_move_to_other_private_addresses_during_the_session(), test_a_private_address_the_issue_does_not_name_is_refused(), test_a_target_of_the_issue_may_resolve_to_any_private_form(), test_a_target_that_also_resolves_publicly_may_not_reach_private_addresses(), test_an_http_target_may_upgrade_to_https_but_not_the_reverse() (+9 more)

### Community 220 - "aws_instance.worker"
Cohesion: 0.16
Nodes (21): aws_iam_instance_profile.worker, aws_iam_role_policy_attachment.worker_ssm, aws_iam_role.worker, aws_instance.worker, aws_s3_object.source, aws_security_group.worker, aws_vpc_security_group_egress_rule.worker, data.aws_iam_policy_document.assume_ec2 (+13 more)

### Community 221 - "ReferenceRefusedError"
Cohesion: 0.13
Nodes (11): render(), build_reference_tool(), fetch_reference(), one_line(), safe_code(), safe_media_type(), ReferenceRefusedError, test_one_line_and_safe_code_flatten_untrusted_values() (+3 more)

### Community 222 - "support/crash_worker.py"
Cohesion: 0.15
Nodes (11): die(), install_hooks(), freeze_then_die(), rename(), main(), mounts(), preparer(), Runner (+3 more)

### Community 223 - "test_architecture.py"
Cohesion: 0.17
Nodes (14): files(), imports(), test_github_adapters_use_rest_only_and_keep_the_token_out_of_urls_and_processes(), test_github_writes_never_merge_force_or_touch_other_verbs(), test_no_redis_and_no_static_allowlist(), test_nothing_imports_a_sql_driver_orm_or_migration_tool(), test_only_the_anthropic_and_bedrock_providers_exist(), test_sdk_imports_are_confined() (+6 more)

### Community 224 - "test_execution_references.py"
Cohesion: 0.20
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 225 - "Local end-to-end run: one real Jira issue, one command"
Cohesion: 0.10
Nodes (21): Approval signing key, Approvals, reports and failed jobs, Command reference, Dry run, then the real run, Duplicates, `.env` settings for a real run, Issue Summary, Jira issues, runs and results (+13 more)

### Community 226 - "data.tf"
Cohesion: 0.17
Nodes (20): aws_cloudwatch_metric_alarm.jobs_dlq, aws_dynamodb_table.this, aws_iam_role_policy.worker, aws_s3_bucket_lifecycle_configuration.this, aws_s3_bucket_public_access_block.this, aws_s3_bucket_server_side_encryption_configuration.this, aws_s3_bucket.this, aws_secretsmanager_secret.worker (+12 more)

### Community 227 - "doctor.py"
Cohesion: 0.20
Nodes (10): arch_label(), ca_status(), check_docker(), check_uv(), classify_error(), find_python(), find_tool(), main() (+2 more)

### Community 228 - "test_bedrock_proxy.py"
Cohesion: 0.17
Nodes (10): _docker(), _image(), MemoryStore, Proxy, proxy(), read_file(), settings(), test_a_stream_is_translated_into_bedrock_events() (+2 more)

### Community 229 - "test_browser_login_redirect_docker.py"
Cohesion: 0.16
Nodes (12): _requirements(), bodies(), login(), _requirements(), test_a_307_or_308_answer_to_the_login_post_never_repeats_the_password(), test_a_get_redirect_chain_to_a_state_changing_path_never_reaches_it(), test_a_redirect_of_the_login_post_to_a_state_changing_path_is_not_followed(), test_a_second_submit_button_with_a_state_changing_query_makes_it_no_login_form() (+4 more)

### Community 230 - "test_login_runner.py"
Cohesion: 0.17
Nodes (12): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), test_login_arguments_are_validated_and_errors_never_echo_values(), test_no_grant_expired_grant_and_used_grant_mean_read_only() (+4 more)

### Community 231 - "logged_in_driver"
Cohesion: 0.13
Nodes (8): Browser, Cdp, Context, logged_in_driver(), _new_page(), _noop(), test_a_failed_storage_clear_is_a_failed_login_and_replaces_the_context(), test_a_successful_login_clears_storage_of_every_other_origin_before_the_lock_lifts()

### Community 232 - "test_aws_terraform.py"
Cohesion: 0.16
Nodes (12): allowed(), run_prepare(), setting_names(), statements(), test_artifacts_are_write_once(), test_delete_item_matches_the_application_access_policy(), test_every_environment_variable_the_stack_sets_is_a_setting(), test_no_wildcard_action_resource_or_scan() (+4 more)

### Community 233 - "test_score.py"
Cohesion: 0.24
Nodes (15): _file_of(), parse_junit(), score_suite(), _status(), test_a_failure_and_an_error_are_recorded(), test_a_nonzero_exit_without_a_coverage_explanation_fails_the_suite(), test_a_parse_error_fails_every_junit_gate(), test_a_skip_fails_the_gate() (+7 more)

### Community 234 - "test_aws_clients.py"
Cohesion: 0.15
Nodes (8): capture(), before_send(), local_settings(), _Raw, test_ambient_aws_profile_and_endpoint_are_ignored(), test_deployed_clients_use_real_aws_and_ignore_ambient_endpoints(), test_sts_uses_the_configured_endpoint_and_only_an_arn_is_a_caller(), test_the_lease_renewal_clients_are_bounded_by_the_heartbeat_margin()

### Community 235 - "_approver"
Cohesion: 0.13
Nodes (7): 6.3 Approvals, _actor(), _approver(), ApproverIdentityError, caller_arn(), CallerIdentityError, test_floci_sts_get_caller_identity()

### Community 236 - "module.webhook"
Cohesion: 0.14
Nodes (16): aws_cloudwatch_log_group.worker, aws_secretsmanager_secret.webhook, Terraform module: infra/terraform/aws, module.webhook, output.bucket_name, output.webhook_api_id, output.webhook_function_name, output.webhook_secret_name (+8 more)

### Community 237 - "check_execution_image.py"
Cohesion: 0.21
Nodes (9): build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image(), main(), resolve_image() (+1 more)

### Community 238 - "test_reference_hosts.py"
Cohesion: 0.23
Nodes (15): hop(), _public(), site(), handler(), test_a_chain_of_listed_hosts_is_followed(), test_agent_urls_cannot_carry_story_or_secret_data(), handler(), test_fragments_are_dropped_and_server_redirects_may_carry_a_query() (+7 more)

### Community 239 - "acceptance/report.py"
Cohesion: 0.22
Nodes (12): AcceptanceReport, _actual(), build_report(), _focus(), _gate(), _handoff(), _matrix(), _passed() (+4 more)

### Community 240 - "parse_task_options"
Cohesion: 0.25
Nodes (11): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_free_text_in_the_description_is_never_an_option(), test_missing_null_or_empty_is_no_option_so_no_tests() (+3 more)

### Community 241 - "Page"
Cohesion: 0.26
Nodes (14): collect_pages(), Page, _fetcher(), fetch(), test_collects_all_pages(), test_empty_first_page(), fetch(), test_exact_boundary_is_not_truncated() (+6 more)

### Community 243 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.12
Nodes (17): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification, 11. LLM modes, 12. Where data lives, 13. Cost (+9 more)

### Community 244 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (17): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Behaviour before this ADR (C2), Context, Decision, Hardening and verified behaviour (2026-11-26), Implemented form (+9 more)

### Community 245 - "with"
Cohesion: 0.15
Nodes (17): GITHUB_TOKEN, IMAGE_PIN_SOURCE, steps, env, id, if, name, run (+9 more)

### Community 246 - "with"
Cohesion: 0.15
Nodes (17): GITHUB_TOKEN, IMAGE_PIN_SOURCE, steps, env, id, if, name, run (+9 more)

### Community 247 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 248 - "test_dependency_bundle_docker.py"
Cohesion: 0.21
Nodes (9): validate_requests(), _ok(), preparer(), _requirements(), sandbox(), sandbox_without_bundle(), test_projects_with_very_large_index_pages_are_verified(), test_real_bundle_offline_install_cache_and_tamper_rejection() (+1 more)

### Community 249 - "test_settings_docs.py"
Cohesion: 0.22
Nodes (13): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_a_short_list_of_settings_once_each(), test_env_example_offers_the_optional_settings_commented_out() (+5 more)

### Community 250 - ".sqs"
Cohesion: 0.24
Nodes (4): AWS services (DynamoDB, SQS, S3), client_config(), test_local_clients_use_the_endpoint_region_and_static_credentials(), test_queue_url_is_looked_up_once_by_name()

### Community 251 - "build_cost_reporter"
Cohesion: 0.12
Nodes (10): Bedrock (staging and production), Bedrock through Floci (local only): provider `bedrock-floci`, Limitations, LLM API usage and cost tracking, Pricing, Provider and model, Reports, Runaway-cost guards (any model) (+2 more)

### Community 252 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.12
Nodes (16): 1. Daily commands, 3. How to read a failed issue, 4. Issue attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-issue`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/revise`, ADR-022), Commit identity (+8 more)

### Community 253 - "S2138: dynamic browser access (architecture)"
Cohesion: 0.12
Nodes (16): 10. Downloads and uploads, 11. Events, 12. Limitations (stated up front), 14. Slice 2: the browser runtime (implemented and verified on real Docker), 16. Security close-out (read-only browsing and denied host addresses), 18. AWS deployment notes (browser), 1. Goal and non-goals, 2. Three execution responsibilities (+8 more)

### Community 254 - "linux-sandbox-acceptance.yml"
Cohesion: 0.12
Nodes (15): runs-on, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run, jobs (+7 more)

### Community 255 - "test_command_policy.py"
Cohesion: 0.26
Nodes (13): check(), test_allowed_commands(), test_bad_cwd(), test_cross_family_executables_are_rejected(), test_cwd_ok(), test_denied_commands(), test_empty_argv(), test_environment_is_allow_listed() (+5 more)

### Community 256 - "steps"
Cohesion: 0.13
Nodes (15): steps, IMAGE_PIN_SOURCE, REQUIRE_DOCKER, env, if, name, run, uses (+7 more)

### Community 257 - "aws/variables.tf"
Cohesion: 0.24
Nodes (14): data.aws_vpc.worker, local.worker_environment, var.app_env, var.aws_region, var.browser_enabled, var.checkpoint_ttl_days, var.git_commit_identity_email, var.git_commit_identity_name (+6 more)

### Community 258 - "test_crash_recovery.py"
Cohesion: 0.30
Nodes (8): entries(), recover(), root(), run_worker(), test_a_crash_after_publication_is_reused_after_verification(), test_a_crash_before_publication_leaves_nothing_usable(), test_a_crashed_partial_bundle_never_verifies_as_a_cache_entry(), test_two_worker_processes_prepare_the_same_set_concurrently()

### Community 259 - "test_boundaries.py"
Cohesion: 0.22
Nodes (9): imports(), test_the_agent_package_sees_the_browser_only_through_the_port_and_the_url_rules(), test_the_browser_package_is_confined_to_the_worker_and_the_container(), test_the_code_sandbox_and_the_dependency_proxy_do_not_know_about_the_browser(), test_the_proxy_script_starts_with_only_the_two_mounted_files(), test_the_pure_modules_use_only_the_standard_library(), test_the_runner_starts_with_only_the_two_mounted_files(), test_the_webhook_path_and_the_agent_package_do_not_import_browser_code() (+1 more)

### Community 260 - "._generate"
Cohesion: 0.15
Nodes (3): _bedrock_error(), _generate(), _generate()

### Community 261 - "AI Code Change Agent: High-Level Design"
Cohesion: 0.14
Nodes (14): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 6.1 Approval gates (+6 more)

### Community 262 - "Getting started: setup and run"
Cohesion: 0.14
Nodes (14): 10. Local POC demo on Floci, 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create an issue (+6 more)

### Community 263 - "test_worker_crash_dynamo.py"
Cohesion: 0.21
Nodes (6): _system_random(), _job_id(), make(), test_randomised_kill_and_restart_loses_no_job_and_never_runs_one_twice_at_once(), worker(), Tracker

### Community 265 - "test_workspace_reaper_dynamo.py"
Cohesion: 0.42
Nodes (6): now(), test_a_completed_job_removes_and_an_unreadable_state_skips(), test_a_lease_held_by_another_worker_is_kept(), test_an_active_lease_keeps_and_an_expired_one_removes(), test_an_expired_lease_within_the_grace_is_kept(), World

### Community 266 - "test_table_schema.py"
Cohesion: 0.21
Nodes (8): _index_keys(), projections(), schema(), test_both_tables_are_on_demand_standard_class(), test_indexes_are_sparse(), test_no_index_projects_all_attributes(), test_terraform_and_bootstrap_enable_the_same_ttl_attributes(), test_terraform_decodes_the_same_schema_files()

### Community 267 - "Advanced: the default is fine"
Cohesion: 0.15
Nodes (13): Advanced: the default is fine, Agent loop semantics, Budgets and limits, Common (all processes), GitHub, Jira REST, Lambda webhook intake, Model provider and Deep Agent (+5 more)

### Community 268 - "build_reference_tools"
Cohesion: 0.15
Nodes (7): ADR-011: Harness-side reference fetching for the coding agent, Alternatives, Context, Decision, Security implications, Verification (2026-11-26), build_reference_tools()

### Community 269 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 270 - "Multi-repository issues"
Cohesion: 0.15
Nodes (13): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent issue), Lifecycle (+5 more)

### Community 272 - "safe_prose"
Cohesion: 0.26
Nodes (9): safe_prose(), test_a_dot_inside_a_name_is_not_a_sentence_end(), test_a_long_text_ends_after_its_last_whole_sentence(), test_a_secret_beyond_the_cut_still_withholds_the_whole_text(), test_a_text_that_fits_is_unchanged_apart_from_its_whitespace(), test_one_unbroken_token_is_cut_where_it_must_be(), test_other_sentence_ends_count(), test_the_limit_is_never_exceeded() (+1 more)

### Community 273 - "redact_sensitive"
Cohesion: 0.19
Nodes (7): redact_sensitive(), _scrub(), test_a_token_in_any_logged_value_is_masked(), test_emits_json_without_secret(), test_every_sensitive_key_family_is_redacted(), test_github_token_and_authorization_log_fields_are_redacted(), test_redacts_sensitive_keys()

### Community 274 - "types"
Cohesion: 0.18
Nodes (4): _bundled_plugins(), _pytest11(), _release(), _repository_mentions()

### Community 275 - "local/main.tf"
Cohesion: 0.27
Nodes (9): aws_dynamodb_table.local, aws_s3_bucket.artifacts, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq, Terraform module: infra/terraform/local, local.dynamodb_tables, local.prefix, provider.aws (+1 more)

### Community 276 - "egress_proxy.py"
Cohesion: 0.30
Nodes (6): decide(), global_addresses(), handle(), log(), main(), pipe()

### Community 277 - "build_parser"
Cohesion: 0.17
Nodes (6): add_acceptance_parser(), add_github_parser(), build_parser(), add_mappings_parser(), test_the_json_flag_is_parsed_and_strict_is_gone(), test_the_suggested_verify_command_parses_with_the_real_cli()

### Community 278 - "main"
Cohesion: 0.29
Nodes (6): main(), run(), _report(), test_a_blocked_report_exits_1(), test_acceptance_without_a_command_exits_2(), test_local_exits_0_only_for_technical_approval()

### Community 279 - "host_name_addresses"
Cohesion: 0.18
Nodes (5): host_name_addresses(), HostLookupError, test_a_host_name_that_does_not_exist_is_skipped(), test_an_unanswered_host_name_lookup_is_a_failure_not_an_empty_answer(), lookup()

### Community 280 - "tests/conftest.py"
Cohesion: 0.24
Nodes (6): _isolated_cwd(), _no_real_github_or_jira(), guarded(), guarded_async(), _refuse_vendors(), settings()

### Community 281 - "test_e2e_support.py"
Cohesion: 0.26
Nodes (5): _docker(), ready(), test_a_live_sandbox_is_a_skip_with_a_reason(), test_everything_ready_means_no_skip(), test_missing_prerequisites_are_skips_with_a_reason()

### Community 282 - "test_mappings_cli.py"
Cohesion: 0.44
Nodes (8): listed(), run(), table(), test_a_second_add_fails_and_keeps_the_first(), test_add_list_update_disable_and_enable(), test_an_invalid_keyword_and_an_empty_update_are_refused(), test_an_invalid_repository_is_never_stored(), test_an_unknown_keyword_fails_and_creates_nothing()

### Community 283 - "test_default_on.py"
Cohesion: 0.23
Nodes (4): settings(), test_a_deployment_that_configured_no_browser_image_starts_without_a_browser(), test_an_issue_without_a_website_never_needs_the_browser_image(), test_the_browser_is_on_by_default()

### Community 284 - "5. Queue and worker"
Cohesion: 0.18
Nodes (7): 5.1 Queue and message format, 5.2 Relay, 5.3 Claim, lease and heartbeat, 5.5 DLQ, 5.7 Dead hooks and maintenance, 5.8 Graceful shutdown, 5. Queue and worker

### Community 285 - "test_story_selection.py"
Cohesion: 0.20
Nodes (7): test_a_malformed_value_is_invalid(), test_a_name_that_would_normalise_silently_is_invalid(), test_annotations_and_the_dependency_section_annotate_selected_repositories(), test_description_markers_cannot_augment_the_selection(), test_one_value_is_a_single_repository(), test_parse_reference_tolerates_one_wrapper_for_report_hints(), test_the_test_helper_selects_the_annotated_repositories()

### Community 286 - "._check_login_targets"
Cohesion: 0.27
Nodes (6): _host_of(), _LoginGrant, _origin_of(), _origin_path(), _port_of(), _request_target()

### Community 287 - "container_env"
Cohesion: 0.24
Nodes (4): container_env(), launcher_argv(), PythonContainerToolchain, runs_pytest()

### Community 288 - "Automated Jira-to-draft-PR pipeline"
Cohesion: 0.20
Nodes (10): Automated Jira-to-draft-PR pipeline, Automatic policy gates, Configuration (production-like), Failure, retry and idempotency, Flow, Jira reporting, LLM cost, Onboarding a repository (no registration, no redeploy) (+2 more)

### Community 289 - "Docker debugging"
Cohesion: 0.20
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 290 - "GitHub setup (personal access token)"
Cohesion: 0.20
Nodes (10): Classic tokens, Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access token), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 291 - "images"
Cohesion: 0.20
Nodes (9): defaultDockerImage, images, architecture, creationDate, description, dockerImage, guestRuntime, imageId (+1 more)

### Community 293 - "_snap"
Cohesion: 0.24
Nodes (8): _snap(), test_monitor_prints_changes_and_stops_at_a_terminal_state(), no_sleep(), test_monitor_stops_at_the_timeout_and_on_a_refused_intake(), blocked(), planning(), failed(), monitor()

### Community 294 - ".dynamodb_heartbeat"
Cohesion: 0.25
Nodes (6): 8.2 Flows, 8.3 Outbox evaluated, 8.4 Duplicate safety, 8.6 Jira reports (durable reporting), 8. Job model: DynamoDB state, SQS delivery, transactional outbox, heartbeat_config()

### Community 296 - "Deploy ACCA"
Cohesion: 0.25
Nodes (8): 1. Test the whole stack locally on Floci, 2. What you need for AWS, 3. Apply, 4. Set the secrets, 5. Check, 6. Update and destroy, A real run on the local instance (optional; calls Jira, GitHub and a paid model), Deploy ACCA

### Community 297 - "Python execution and documentation research"
Cohesion: 0.25
Nodes (8): Allowed commands, Dependency preparation (ADR-010), Documentation research (harness side), Execution image, Pytest plugins and validation outcomes, Python execution and documentation research, Sandbox, TODO: other languages

### Community 298 - "Jira webhook setup"
Cohesion: 0.25
Nodes (8): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/revise`), Verification procedure (local)

### Community 299 - "AI Code Change Agent"
Cohesion: 0.25
Nodes (8): AI Code Change Agent, Documentation, End-to-end flow, Features, Opt-in and opt-out, Quick start, Status, Tests are opt-in

### Community 301 - "How the project works (end to end)"
Cohesion: 0.29
Nodes (7): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository issue, Safety in one place, Single-repository issue, Where to go next

### Community 302 - "sitecustomize.py"
Cohesion: 0.33
Nodes (3): _exact(), wrapper(), _has_exact_case()

### Community 304 - "Dynamic dependency provisioning"
Cohesion: 0.33
Nodes (6): Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Supply chain, Workspace cleanup is a different mechanism

### Community 305 - "floci"
Cohesion: 0.33
Nodes (5): FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH, environment, volumes, services, floci

### Community 307 - "test_session_deny_args.py"
Cohesion: 0.47
Nodes (3): make(), test_a_hostile_value_stays_one_argument(), test_deny_additions_become_flag_value_pairs()

### Community 308 - "ADR-012: LLM usage and cost ledger"
Cohesion: 0.40
Nodes (4): ADR-012: LLM usage and cost ledger, Consequences, Context, Decision

### Community 309 - "ADR-014: Floci as the local AWS emulator"
Cohesion: 0.40
Nodes (5): ADR-014: Floci as the local AWS emulator, Consequences, Context, Decision, Rejected alternatives

### Community 310 - "ADR-017: Jira Story attachments as multimodal agent input"
Cohesion: 0.40
Nodes (5): ADR-017: Jira Story attachments as multimodal agent input, Alternatives rejected, Consequences, Context, Decision

### Community 311 - "ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection"
Cohesion: 0.40
Nodes (5): ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope)

### Community 312 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 313 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.40
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 317 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 318 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 319 - "9. LangGraph checkpointer"
Cohesion: 0.50
Nodes (4): 9.1 Options, 9.2 DynamoDBSaver facts (source at tag 1.3.0), 9.3 Verified on Floci (2026-11-27, scratch venv, no project files changed), 9. LangGraph checkpointer

### Community 320 - "ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence"
Cohesion: 0.50
Nodes (4): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision

### Community 321 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 322 - "ADR-020: Repository registry removed"
Cohesion: 0.50
Nodes (3): ADR-020: Repository registry removed, Consequences, Context

### Community 323 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 324 - "S2114 deployment readiness report"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

### Community 327 - "ADR-013: Multi-repository Stories by parent/child fan-out"
Cohesion: 0.67
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 4014 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **81 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `Settings` to `usage_store.py`, `dataclasses`, `composition.py`, `test_coding_agent.py`, `PriceTable`, `Table`, `MemoryChanges`, `test_execution_adapters.py`, `CommandPolicy`, `test_run_issue.py`, `build_reference_tools`, `ListBaseline`, `test_branch_format.py`, `pipeline.py`, `test_image_identity.py`, `test_pipeline_floci.py`, `workflow.py`, `test_agent_tools.py`, `lambda_handler.py`, `test_lambda_handler.py`, `fake_github.py`, `tests/conftest.py`, `safety.py`, `deploy_webhook_lambda_floci.py`, `CliStores`, `publisher.py`, `agent.py`, `Rejection`, `AwsClients`, `test_default_on.py`, `receive.py`, `GitHub setup (personal access token)`, `test_slice4_config.py`, `test_release_enforcement.py`, `test_resolver_tls.py`, `test_browser_release.py`, `test_settings.py`, `worker_app`, `test_pipeline.py`, `re`, `live_resolver.py`, `RepositoryAccessError`, `ArtifactScope`, `test_operations.py`, `DockerSandbox`, `test_portable_paths.py`, `GateStatus`, `search.py`, `ChangeConflictError`, `pytest`, `test_checkpointer_dynamo.py`, `local_status.py`, `DestinationPolicy`, `test_browser_e2e_offline.py`, `test_verify_cli.py`, `Outcome`, `test_private_policy.py`, `cli.py`, `jira/errors.py`, `test_bedrock_proxy.py`, `test_llm_provider.py`, `argparse`, `test_aws_terraform.py`, `stores.py`, `_approver`, `test_aws_clients.py`, `2.2 Worker (`worker_app`, `composition.py:517-664`)`, `test_publisher_revision.py`, `test_settings_docs.py`, `build_cost_reporter`, `test_agent_integration.py`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Table` (e.g. with `DynamoChangeUnitOfWork` and `DynamoJiraReportStore`) actually correct?**
  _`Table` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `DockerWorkspaceRuntime` be split into smaller, more focused modules?**
  _Cohesion score 0.03072430648130515 - nodes in this community are weakly interconnected._
- **Why does `DockerWorkspaceRuntime` connect `DockerWorkspaceRuntime` to `composition.py`, `dataclasses`, `test_coding_agent.py`, `Table`, `DependencyPolicyError`, `test_workspace_reaper_dynamo.py`, `CommandPolicy`, `ListBaseline`, `validation/test_runner.py`, `FileChange`, `steps.py`, `test_execution_adapters.py`, `test_workspace_limits_docker.py`, `WorkspaceMonitor`, `artifacts/models.py`, `test_workspace_reaper.py`, `os`, `json`, `python_checks.py`, `sandbox.py`, `2.2 Worker (`worker_app`, `composition.py:517-664`)`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Are the 187 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 187 INFERRED edges - model-reasoned connections that need verification._
- **Should `CodeChangeAttempt` be split into smaller, more focused modules?**
  _Cohesion score 0.02953261427837699 - nodes in this community are weakly interconnected._