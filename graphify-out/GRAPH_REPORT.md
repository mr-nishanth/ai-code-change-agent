# Graph Report - ai-code-change-agent

## Corpus Check
- 671 files · ~639,684 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 17 file(s) not represented in the graph (top: (none) 10, .in 2, .fixture 2)

## Summary
- 14219 nodes · 48082 edges · 381 communities (300 shown, 81 thin omitted)
- Extraction: 83% EXTRACTED · 17% INFERRED · 0% AMBIGUOUS · INFERRED: 7942 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- typing
- orchestration/intake.py
- validation/schemas.py
- DependencyPolicyError
- test_multirepo.py
- workspaces/errors.py
- Table
- test_coding_agent.py
- steps.py
- CodeChangeSteps
- test_slice5_security_fixes.py
- Job
- CodeChangeAttempt
- dynamodb/errors.py
- test_workspace_limits.py
- composition.py
- workspaces/models.py
- DynamoMultiRepoStore
- agent.py
- MemoryChanges
- Outcome
- FileChange
- BaselineError
- test_pipeline_floci.py
- deploy_webhook_lambda_floci.py
- test_agent_tools.py
- test_transient_step_errors.py
- browser/adapter.py
- test_lambda_handler.py
- httpx
- Rejection
- Coordinator
- test_outcome_classification.py
- publisher.py
- subprocess
- test_dependency_preparer.py
- ArtifactScope
- receive.py
- GitHubTokenAuth
- test_linux_sandbox_acceptance_script.py
- test_owner_credentials.py
- make_rig
- test_browser_e2e_local.py
- test_session.py
- Settings
- Worker
- test_dependency_inventory.py
- DockerWorkspaceRuntime
- test_baseline_reader.py
- reaper.py
- test_execution_adapters.py
- ChangeOp
- CheckStatus
- test_login_adapter.py
- test_credentials.py
- run_launcher
- DockerSandbox
- CodeChangeService
- S3ArtifactStore
- keys.py
- ReferenceRefusedError
- pytest
- test_revision_slots.py
- test_operations.py
- DynamoSqsJobQueue
- usage_store.py
- ReviseHandler
- change_store.py
- ListBaseline
- ImplementationPlan
- browser_tools.py
- ArtifactService
- _Scanner
- Any
- json
- attachments.py
- ProcessResult
- DestinationPolicy
- JiraIssue
- test_run_story.py
- AttemptStatus
- publish_rig
- test_review_fixes.py
- test_revision_dynamo.py
- DependencyRequest
- sys
- StoryContext
- delivered
- MetadataVerifier
- AwsClients
- test_browser_e2e_offline.py
- test_source_coverage.py
- StepResult
- test_workspace_reaper.py
- uuid
- cli.py
- os
- BrowserSession
- test_receive_webhook.py
- test_floci_deploy_scripts.py
- s3_artifacts.py
- DockerDependencyPreparer
- make_client
- lambda_handler.py
- shutil
- FakeGitHub
- mapper.py
- test_execution_release_candidate.py
- test_collector_hardening.py
- targets.py
- test_result_capture.py
- .build
- hashlib
- source_coverage.py
- env_contract.py
- test_queue_stubbed.py
- test_portable_paths.py
- test_result_capture_fix_wave2.py
- test_dependency_selection.py
- test_llm_provider.py
- DurableJiraReporter
- pipeline.py
- with
- with
- test_checkpointer_dynamo.py
- recorded_prs
- test_release_manifest.py
- FakeDriver
- test_dead_jobs.py
- test_jira_webhook_simulator.py
- issues.py
- test_publisher_revision.py
- test_proxy.py
- test_pytest_env.py
- aws_lambda_function.webhook
- browser/test_evidence.py
- test_proxy_ready_gate.py
- frame
- test_intake_resolution.py
- test_delivery_evidence.py
- test_workflow_browser.py
- test_dependency_manifests.py
- test_reference_search.py
- search_docs
- ArtifactStore
- test_reference_hosts.py
- PlaywrightDriver
- test_resolver_tls.py
- test_engine_fix_wave.py
- test_live_repository_check.py
- costs/report.py
- CommentJira
- dynamodb/__init__.py
- test_browser_release.py
- BudgetGuard
- test_costs.py
- DynamoRepositoryMappingStore
- score.py
- test_slice4_config.py
- test_release_enforcement.py
- browser_proxy.py
- test_errors.py
- json_response
- test_graphify_hook.py
- WorkflowState
- test_image_identity.py
- test_blocked_validation.py
- test_revision_webhook.py
- test_delivery_eligibility.py
- execution_references.py
- graphify-validation.yml
- test_checkpointer.py
- test_local_status.py
- AttachmentCollector
- CliStores
- linux-sandbox-acceptance.yml
- browser/runner.py
- to_rich_text
- unit/test_composition.py
- test_env_scripts.py
- environment
- CheckKind
- test_resolver_tls_docker.py
- SubprocessRunner
- test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job
- test_scrubbing_variants.py
- test_execution_image.py
- ast
- local_status.py
- GateStatus
- PriceTable
- test_repair_cycles.py
- test_pipeline.py
- MemoryReportStore
- test_change_retry.py
- Duplex
- ResolverEgress
- floci.py
- JobRetryableError
- test_teardown_shield.py
- acceptance/report.py
- _env.sh
- test_boundaries.py
- test_workspace_reaper_dynamo.py
- test_story_and_reporting.py
- test_verify_cli.py
- test_safety.py
- jira_reports.py
- BrowserSessionError
- JiraOutcomeReporter
- test_task_options_workflow.py
- test_table_schema.py
- test_private_policy.py
- test_stored_target.py
- Any
- test_checkpoint_expiry.py
- test_workspace_limits_docker.py
- test_agent_integration.py
- test_architecture.py
- test_execution_references.py
- DynamoDB data model, job model and checkpointer
- LLM API usage and cost tracking
- test_report_attachment_section.py
- RunnerError
- test_dynamo_foundations.py
- test_jira_attachments.py
- test_login_runner.py
- AI Code Change Agent: Low-Level Design
- MemoryRevisionStore
- test_browser_image_release_workflow.py
- test_execution_image_release_workflow.py
- credentials.py
- parse_task_options
- test_browser_login_redirect_docker.py
- Any
- Operations runbook: local commands and troubleshooting
- test_issue_targets.py
- test_webhook_ingress_policy.py
- test_settings_docs.py
- _approver
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- S2138: dynamic browser access (architecture)
- floci
- Result
- acceptance/test_runner.py
- main
- test_command_policy.py
- test_linux_sandbox_workflow.py
- build_parser
- test_tracing.py
- ._generate
- AI Code Change Agent: High-Level Design
- Getting started: setup and run
- _owner_tokens
- Code graph (Graphify)
- Multi-repository Stories
- test_mappings_cli.py
- test_tool_call_and_tool_result_round_trip_are_recorded_as_bedrock_floci
- local/main.tf
- build_attachment_collector
- redact_sensitive
- host_name_addresses
- tests/conftest.py
- Tally
- test_e2e_support.py
- test_workspace_limit_failure.py
- base64
- Docker debugging
- UsageTracker
- container_env
- GitHub setup (personal access tokens)
- TraceRecorder
- Architecture
- Automated Jira-to-draft-PR pipeline
- Local end-to-end run: one real Jira Story, one command
- _Text
- docker/__init__.py
- DeliveryPublishers
- test_workflow_attachments.py
- docker_run
- test_check_image_present_reads_the_result_protocol_label
- _snap
- How the project works (end to end)
- Jira webhook setup
- require_trace_privacy
- execution/browser/__init__.py
- Python execution and documentation research
- access_policy.py
- AI Code Change Agent
- test_paused_attempts_are_not_reported_until_they_finish
- transient.py
- Handler
- _Signals
- .handle
- FakeSandboxes
- AWS deployment readiness
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-015: DynamoDB, SQS and S3 as the application's persistence
- ADR-017: Jira Story attachments as multimodal agent input
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- ADR-024: Platform-owned test result capture
- Throttled
- test_destination_ranges.py
- reference_sources.yaml
- Architecture documentation
- ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence
- ADR-019: Live PAT repository resolution
- ADR-020: Repository registry removed
- ADR-022: Same-PR review revisions triggered by a Jira comment
- S2114 deployment readiness report
- run_mappings
- _in_monitor_thread
- Tracker
- AcceptingStore
- ADR-013: Multi-repository Stories by parent/child fan-out
- _DuplicateKeyError
- FakeReporter
- local/.terraform.lock.hcl
- webhook-ingress/.terraform.lock.hcl
- install-uv-macos.sh
- seccomp_profile.NOTICE.md
- sample_service/README.md
- ai-code-change-agent

## God Nodes (most connected - your core abstractions)
1. `Table` - 257 edges
2. `Settings` - 253 edges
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
- `Browser tools in the agent (S2138 slice 3, security close-out)` --references--> `browser_open()`  [INFERRED]
  docs/SECURITY.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `Optional: investigate a website the Story names` --references--> `browser_login()`  [INFERRED]
  docs/PROJECT-FLOW.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `20. Combined Python + browser boundary review (policy changes)` --references--> `browser_login()`  [INFERRED]
  docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `8. Security architecture` --references--> `search_docs()`  [INFERRED]
  docs/architecture/HLD.md → src/ai_code_change_agent/agents/coding/tools.py

## Import Cycles
- None detected.

## Communities (381 total, 81 thin omitted)

### Community 0 - "typing"
Cohesion: 0.02
Nodes (28): _LeaseLost, _ShutdownCancelled, bind_log_context(), bound_log_context(), configure_logging(), get_logger(), host_allowed(), normalize_host() (+20 more)

### Community 1 - "orchestration/intake.py"
Cohesion: 0.02
Nodes (84): 3.3 Intake job (`code_change.intake`), 3.4 Repository resolution (live, PAT-authorised; no model), 3. Jira intake, Decision, resolve_declared(), RepositoryAccess, _blocked_report(), ReportRetryableError (+76 more)

### Community 2 - "validation/schemas.py"
Cohesion: 0.02
Nodes (77): 7.4.5 Platform test result capture, storable_text(), current_claim(), ApprovedCommand, ResultCapture, authorise_command(), CommandKind, Classification (+69 more)

### Community 3 - "DependencyPolicyError"
Cohesion: 0.03
Nodes (82): compact_inventory(), DirEntry, failed_inventory(), InventoryNotice, InventoryReader, load_ini(), _load_toml(), PythonDeclaration (+74 more)

### Community 4 - "test_multirepo.py"
Cohesion: 0.04
Nodes (100): 11.5 Multi-repository parent and child, MultiRepoBlockedError, ChildStatus, ParentStatus, CommentResult, declare(), artifact_service(), AttemptChanges (+92 more)

### Community 5 - "workspaces/errors.py"
Cohesion: 0.03
Nodes (75): 7.1 Image, 7.2 Agent sandbox (one per phase), 7.3 Workspace baseline (no git clone), 7.4.4 Jira wording, 7.4 Validation, 7.6 Cleanup, 7.7 Workspace limits, meta.json and the reaper, 7. Docker execution (+67 more)

### Community 6 - "Table"
Cohesion: 0.04
Nodes (81): JobStatus, Table, e2e_ready(), _empty_bucket(), pytest_collection_modifyitems(), resources(), skip_reason(), _docker() (+73 more)

### Community 7 - "test_coding_agent.py"
Cohesion: 0.05
Nodes (76): Revision slots (2026-12-08), Review revisions (ADR-022), AgentRunError, CodingAgent, _without(), CodingAgentConfig, StoryAttachment, transient_cause() (+68 more)

### Community 8 - "steps.py"
Cohesion: 0.03
Nodes (67): 7.4.2 Outcomes and aggregation, 7.4.6 Source coverage, 7.4.7 Jira task options and unvalidated delivery, Decision, find_secrets(), SecretFinding, branch_name(), commit_message() (+59 more)

### Community 9 - "CodeChangeSteps"
Cohesion: 0.04
Nodes (31): 6.2 Steps (`orchestration/steps.py`), monitor(), load_verified(), sha256_hex(), store_model(), StoredArtifact, DeliveryManifest, ArtifactIntegrityError (+23 more)

### Community 10 - "test_slice5_security_fixes.py"
Cohesion: 0.03
Nodes (68): 14. Slice 2: the browser runtime (implemented and verified on real Docker), secret_variants(), test_get_and_head_still_work_while_a_grant_is_open(), driver(), _PlaywrightError, Route, test_a_page_cannot_flood_the_model_with_a_giant_title_or_url(), test_a_popup_is_closed_but_the_main_page_is_not() (+60 more)

### Community 11 - "Job"
Cohesion: 0.04
Nodes (64): Job, JobFailedError, ChildHandler, ParentReportHandler, BeatScriptQueue, _dead(), HangingBeatQueue, job() (+56 more)

### Community 12 - "CodeChangeAttempt"
Cohesion: 0.04
Nodes (35): AttemptListing, ChangeStore, ActiveAttemptError, ApprovalRequiredError, ChangeError, ChangeValidationError, InvalidTransitionError, StaleApprovalError (+27 more)

### Community 13 - "dynamodb/errors.py"
Cohesion: 0.03
Nodes (33): 4.1 Tables, 4.2 Index usage, 4.4 Conditional writes, `row_version` and transactions, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, Classified (+25 more)

### Community 14 - "test_workspace_limits.py"
Cohesion: 0.03
Nodes (52): WorkspaceDiskSpaceLowError, WorkspaceFileCountError, kill(), evaluate(), _key(), LimitBreach, measure(), _SpaceArbiter (+44 more)

### Community 15 - "composition.py"
Cohesion: 0.03
Nodes (69): 15. Known code findings, 2.2 Worker (`worker_app`, `composition.py:517-664`), 7.8.1 Sandbox acceptance and execution image identity, main(), CostReporter, JobLeaseReader, _browser_image(), _browser_manifest() (+61 more)

### Community 16 - "workspaces/models.py"
Cohesion: 0.04
Nodes (36): 7.8 Execution adapters, ChangeLimits, CleanupResult, TreeEntry, TreeManifest, WorkspaceSpec, WorkspaceRuntime, CommandPolicy (+28 more)

### Community 17 - "DynamoMultiRepoStore"
Cohesion: 0.06
Nodes (45): snapshot(), Child, Parent, ReportClaim, ReportState, decode_decimal(), decode_enum(), decode_int() (+37 more)

### Community 18 - "agent.py"
Cohesion: 0.03
Nodes (41): _is_bad_request(), _is_request_too_large(), _part_size(), request_bytes(), request_size(), task_message(), tool(), count_tokens() (+33 more)

### Community 19 - "MemoryChanges"
Cohesion: 0.06
Nodes (51): IntakeHandler, MemoryChanges, live_resolver(), RepositoryJira, FakeMappings, authority(), test_a_table_writer_cannot_forge_replace_or_reuse_an_approval(), test_revocation_expiry_and_a_disallowed_actor_fail_closed() (+43 more)

### Community 20 - "Outcome"
Cohesion: 0.05
Nodes (52): 3.2 Dedupe and enqueue (one transaction), DeliveryIdReused, Outcome, PersistenceError, ReceivedDelivery, new_job(), NewJob, _comment_taken() (+44 more)

### Community 21 - "FileChange"
Cohesion: 0.06
Nodes (71): Platform test result capture (ADR-024), FileChange, Decision, _docker(), docker_ready(), _left(), new_test_file(), outcome() (+63 more)

### Community 22 - "BaselineError"
Cohesion: 0.05
Nodes (31): BaselineReaders, ProviderRepository, RepositoryBaselineReader, VerifiedBaseline, BaselineError, BaselineFile, BaselineSource, TargetBaselineProvider (+23 more)

### Community 23 - "test_pipeline_floci.py"
Cohesion: 0.05
Nodes (53): docker(), Resources, KillOnFirstCall, main(), all_s3_objects(), assert_token_never_stored(), change_items(), child_implementation_script() (+45 more)

### Community 24 - "deploy_webhook_lambda_floci.py"
Cohesion: 0.05
Nodes (56): application_files(), archive_contents(), build_package(), check_no_secret_names(), collect_site_files(), _install_dependencies(), main(), module_closure() (+48 more)

### Community 25 - "test_agent_tools.py"
Cohesion: 0.05
Nodes (73): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+65 more)

### Community 26 - "test_transient_step_errors.py"
Cohesion: 0.05
Nodes (51): TransientStepError, recovery_for(), RetryQueue, worker_for(), RecordingPublisher, Rig, automatic_rig(), failing_validation() (+43 more)

### Community 27 - "browser/adapter.py"
Cohesion: 0.04
Nodes (28): 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), ScopedArtifacts, CredentialStore, BrowserEvidenceContext, BrowserEvidenceSink, _chunk_length_ok(), _one_line(), safe_page_url() (+20 more)

### Community 28 - "test_lambda_handler.py"
Cohesion: 0.08
Nodes (69): reset(), http_api_event(), body_bytes(), headers(), payload(), InMemoryWebhookRepository, call(), error_code() (+61 more)

### Community 29 - "httpx"
Cohesion: 0.05
Nodes (46): classify(), gate_key(), GitHubRateLimitedError, GitHubRequestPolicy, http_date_epoch(), _int_header(), RateLimit, requests_left() (+38 more)

### Community 30 - "Rejection"
Cohesion: 0.05
Nodes (62): Rejection, encrypted_pdf(), gif(), jpeg(), objstm_pdf(), pdf(), png_of_size(), webp() (+54 more)

### Community 31 - "Coordinator"
Cohesion: 0.05
Nodes (13): 5.6 Job kinds, 8.5 Dead jobs: every DEAD path runs the job kind's hook, ChildContext, Coordinator, parent_report_id(), UpstreamContract, ContractDoc, MultiRepoStore (+5 more)

### Community 32 - "test_outcome_classification.py"
Cohesion: 0.07
Nodes (74): _artifacts(), chk(), classify_captured(), classify_run(), _input(), _old_report(), _pytest_result(), rec() (+66 more)

### Community 33 - "publisher.py"
Cohesion: 0.07
Nodes (24): 8. GitHub integration, DeliveryError, DeliveryOutcome, DeliveryReceipt, DeliveryRequest, DeliveryStep, PullRequestState, tree_hash() (+16 more)

### Community 34 - "subprocess"
Cohesion: 0.04
Nodes (50): default_run(), gh_check(), check_image_present(), _image_missing(), entries(), recover(), root(), run_worker() (+42 more)

### Community 35 - "test_dependency_preparer.py"
Cohesion: 0.07
Nodes (54): WheelVerification, PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), value_after() (+46 more)

### Community 36 - "ArtifactScope"
Cohesion: 0.06
Nodes (23): ArtifactMeta, ArtifactScope, encode_meta(), _prefix(), S3Backdoor, FailingArtifacts, LocalFilesystemArtifactStore, _private_dir() (+15 more)

### Community 37 - "receive.py"
Cohesion: 0.06
Nodes (45): 3.1 Webhook verification (Lambda), adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor, CommentEvent, _CommentEvent (+37 more)

### Community 38 - "GitHubTokenAuth"
Cohesion: 0.04
Nodes (31): ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope), ProviderRepositoryState, RepositoryAccessError, _NoToken (+23 more)

### Community 39 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (52): _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options(), Profile (+44 more)

### Community 40 - "test_owner_credentials.py"
Cohesion: 0.05
Nodes (33): _document(), _load_settings(), run_github(), _text(), _verify(), _verify_owners(), GitHubAuthError, GitHubCredentials (+25 more)

### Community 41 - "make_rig"
Cohesion: 0.08
Nodes (50): ArtifactKind, make_rig(), _container(), answer(), durable(), FakePreparer, jira_reports(), kinds() (+42 more)

### Community 42 - "test_browser_e2e_local.py"
Cohesion: 0.09
Nodes (46): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), _requirements(), rig_with(), run_agent() (+38 more)

### Community 43 - "test_session.py"
Cohesion: 0.07
Nodes (58): test_a_network_listing_failure_fails_the_session_closed(), test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash(), test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy(), test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails(), test_session_ids_are_96_bits_and_tmpfs_is_nodev(), test_the_session_passes_only_this_jobs_targets_to_the_proxy_container(), test_a_cleanup_that_raises_is_logged_by_type_and_still_removes_the_network(), run() (+50 more)

### Community 44 - "Settings"
Cohesion: 0.04
Nodes (26): Agent loop semantics, Budgets and limits, Common (all processes), Configuration (environment contract), GitHub, Jira REST, Lambda webhook intake, LangSmith tracing (worker only) (+18 more)

### Community 45 - "Worker"
Cohesion: 0.05
Nodes (20): 8.1 State machine, 8.3 Outbox evaluated, 8.4 Duplicate safety, 8.6 Jira reports (durable reporting), 8. Job model: DynamoDB state, SQS delivery, transactional outbox, JobQueue, backoff_seconds(), _cancelled_by() (+12 more)

### Community 46 - "test_dependency_inventory.py"
Cohesion: 0.07
Nodes (64): LockfileRecord, ManifestRecord, inventory_repository_tree(), _bytes(), _codes(), _config(), _dump(), _excluded() (+56 more)

### Community 47 - "DockerWorkspaceRuntime"
Cohesion: 0.07
Nodes (31): WorkspaceRuntimeError, CommandResult, CommandStatus, WorkspaceHandle, DockerWorkspaceRuntime, finish(), _ids(), _mkdir_or_disk() (+23 more)

### Community 48 - "test_baseline_reader.py"
Cohesion: 0.08
Nodes (58): single_owner(), blob_bytes(), commit(), git(), reader_rig(), ReaderRig, add_member(), run() (+50 more)

### Community 49 - "reaper.py"
Cohesion: 0.05
Nodes (16): AttemptGetter, AttemptStatusReader, Clock, decide(), Evidence, OwnershipReader, OwnerState, quarantine_removable() (+8 more)

### Community 50 - "test_execution_adapters.py"
Cohesion: 0.08
Nodes (45): python_profile(), make_runtime(), bound_tests(), check(), Counting, engine_run(), FakeChecks, FakeDependencies (+37 more)

### Community 51 - "ChangeOp"
Cohesion: 0.07
Nodes (49): ChangeOp, _added_cases(), _argvalues(), _bindings(), _bindings_by_name(), _case_sets(), add(), visit() (+41 more)

### Community 52 - "CheckStatus"
Cohesion: 0.06
Nodes (44): 7.4.3 Repair eligibility and routing, redact_text(), _check_detail(), error_head(), _failed_commands(), failing_tests(), failure_fingerprint(), is_actionable() (+36 more)

### Community 53 - "test_login_adapter.py"
Cohesion: 0.08
Nodes (59): BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession, new_scope(), opened(), Opened (+51 more)

### Community 54 - "test_credentials.py"
Cohesion: 0.10
Nodes (59): load_credentials(), code_of(), doc(), entry(), load_doc(), test_a_directory_instead_of_a_file_is_refused(), test_a_duplicate_host_inside_one_entry_is_refused(), test_a_fifo_is_not_a_regular_file() (+51 more)

### Community 55 - "run_launcher"
Cohesion: 0.08
Nodes (57): LauncherRun, run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away(), test_a_test_error_is_recorded_as_error() (+49 more)

### Community 56 - "DockerSandbox"
Cohesion: 0.05
Nodes (21): Execution adapters (2026-12-09), DockerSandbox, _run_capped(), sandbox_run_argv(), SandboxLimits, SandboxManager, ContainerToolchain, test_a_bundled_plugin_runs_async_tests_in_validation_and_the_sandbox() (+13 more)

### Community 57 - "CodeChangeService"
Cohesion: 0.06
Nodes (12): ChangeUnitOfWork, CodeChangeService, retry_concurrent(), actor_allowed(), _approval_payload(), ApprovalAuthority, format_timestamp(), _mac() (+4 more)

### Community 58 - "S3ArtifactStore"
Cohesion: 0.05
Nodes (26): S3ArtifactStore, aws(), backdoor(), bucket(), _keys(), store(), test_a_missing_bucket_maps_to_a_fixed_storage_error(), test_a_second_put_under_the_same_id_is_refused_and_keeps_the_original() (+18 more)

### Community 59 - "keys.py"
Cohesion: 0.08
Nodes (50): 4.3 Entities and key patterns, encode_uuid(), _Refused, active_attempt_guard(), agent_thread(), approval(), approval_prefix(), approval_revocation() (+42 more)

### Community 60 - "ReferenceRefusedError"
Cohesion: 0.06
Nodes (37): ReferenceDocument, ReferenceRefusedError, address_is_public(), HttpReferenceFetcher, _resolve(), fetcher(), ok(), test_a_configured_redirect_limit_is_honoured() (+29 more)

### Community 61 - "pytest"
Cohesion: 0.06
Nodes (50): _clients(), _require_floci(), test_bootstrapped_floci_stays_on_loopback_and_round_trips(), _ttl(), test_staging_and_delivery_refuse_to_start_without_a_signing_key(), attempt(), item_of(), test_a_damaged_snapshot_is_a_corrupt_item() (+42 more)

### Community 62 - "test_revision_slots.py"
Cohesion: 0.06
Nodes (45): Ctx, before_start(), start(), _crash_naming_the_attempt(), _failing_release(), _overlapped(), _refused_start(), start_attempt() (+37 more)

### Community 63 - "test_operations.py"
Cohesion: 0.06
Nodes (32): _ExecutorCostQuery, FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue() (+24 more)

### Community 64 - "DynamoSqsJobQueue"
Cohesion: 0.08
Nodes (17): encode_timestamp(), _code(), _Duplicate, DynamoSqsJobQueue, _ids(), _job_id(), job_id_of_message(), _owned_by() (+9 more)

### Community 65 - "usage_store.py"
Cohesion: 0.06
Nodes (35): CostRow, LlmCallRecord, AttemptPointers, encode_decimal(), _AlreadyRecorded, _AttemptInfo, _bool(), _cost_text() (+27 more)

### Community 66 - "ReviseHandler"
Cohesion: 0.07
Nodes (12): 6.2.1 Review revision job (`code_change.revise`, ADR-022), CommentReader, RevisionStore, can_transition(), Revision, RevisionRejection, RevisionStatus, _Refuse (+4 more)

### Community 67 - "change_store.py"
Cohesion: 0.07
Nodes (27): 5.1 Unit of work, ChangeConflictError, ConcurrentModificationError, _approval(), _attempt(), _attempt_refused(), failure(), DynamoChangeStore (+19 more)

### Community 68 - "ListBaseline"
Cohesion: 0.07
Nodes (52): WorkspaceStatus, ContainerLimits, test_exceeding_the_memory_limit_kills_the_command_not_the_host(), baseline(), created(), ListBaseline, spec(), test_a_bundle_under_the_root_is_mounted_read_only_for_validation() (+44 more)

### Community 69 - "ImplementationPlan"
Cohesion: 0.05
Nodes (25): 4.7 Checkpoints and S3 offload, 6.4 The Deep Agent, 9.4 Configuration (approved), AgentRunUsage, ImplementationPlan, ImplementationReport, PlannedChange, Agent (+17 more)

### Community 70 - "browser_tools.py"
Cohesion: 0.07
Nodes (42): 15. Slice 3: agent tools, Story targets and worker wiring (implemented), 7. Agent tools (smallest surface), allowed_origins(), build_browser_tools(), browser_click(), browser_console(), render(), lines() (+34 more)

### Community 71 - "ArtifactService"
Cohesion: 0.08
Nodes (39): ArtifactService, artifacts(), _att(), _Broken, _collector(), _issue(), _Reader, scope() (+31 more)

### Community 72 - "_Scanner"
Cohesion: 0.07
Nodes (14): ExcludedPath, _Facts, _join(), _load_json(), _manifest_root(), _manifest_type(), _parent(), _requirement_names() (+6 more)

### Community 73 - "Any"
Cohesion: 0.05
Nodes (32): main(), send(), story_status(), _Artifacts, healthy(), test_dry_run_prints_the_summary_and_sends_nothing(), test_malformed_key_is_refused_before_anything_else(), _post() (+24 more)

### Community 74 - "json"
Cohesion: 0.07
Nodes (32): 1. What is proven locally, _as_dict(), test_sqs_dead_letter_redrive_and_move_back(), test_sts_identity_and_iam_role_with_inline_policy(), inspect(), mounts(), networks(), test_the_python_and_browser_runtimes_share_nothing() (+24 more)

### Community 75 - "attachments.py"
Cohesion: 0.06
Nodes (34): AttachmentInput, _note(), _check_pixel_stream(), _check_png(), Budget, Candidate, check_content(), check_metadata() (+26 more)

### Community 76 - "ProcessResult"
Cohesion: 0.08
Nodes (39): _drain(), ProcessResult, answer(), honest_response(), _launcher(), launcher_module(), payload(), FakeRunner (+31 more)

### Community 77 - "DestinationPolicy"
Cohesion: 0.07
Nodes (32): _browser_policy(), canonical_host(), DestinationPolicy, _embedded_ipv4(), endpoint_denials(), is_private(), parse_ip(), parse_legacy_ipv4() (+24 more)

### Community 78 - "JiraIssue"
Cohesion: 0.07
Nodes (22): JiraAttachment, JiraComment, JiraCommentList, JiraCustomField, JiraIssue, JiraProject, JiraRichText, JiraUser (+14 more)

### Community 79 - "test_run_story.py"
Cohesion: 0.10
Nodes (44): attachment_preview(), check_environment(), docker_ready(), preflight(), test_run_story_preflight_prints_the_live_fix_without_registering(), _adf(), _denied(), _failed() (+36 more)

### Community 80 - "AttemptStatus"
Cohesion: 0.07
Nodes (36): RevisionLink, AttemptStatus, attempt_at_plan_approval(), calls(), collection(), seed_request(), service(), StepClock (+28 more)

### Community 81 - "publish_rig"
Cohesion: 0.09
Nodes (45): BaselineEntry, DeliveryTarget, PullRequestSpec, Fault, publish_rig(), base_request(), NoNetwork, posts() (+37 more)

### Community 82 - "test_review_fixes.py"
Cohesion: 0.07
Nodes (40): _body_length(), parse_request(), a_sink(), artifacts(), big(), Captures, chunk(), crafted_png() (+32 more)

### Community 83 - "test_revision_dynamo.py"
Cohesion: 0.08
Nodes (34): revision_id_for(), DynamoRevisionStore, _opt_str(), _refused(), _Refused, revision_from_item(), _slot_taken(), _SlotRefused (+26 more)

### Community 84 - "DependencyRequest"
Cohesion: 0.06
Nodes (16): canonical_json(), DependencyBundle, DependencyPreparer, inventory_summary(), PythonDependencyToolchain, DependencyToolchain, ManifestDiscoveryResult, safe_policy_detail() (+8 more)

### Community 85 - "sys"
Cohesion: 0.07
Nodes (28): docker(), main(), build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image() (+20 more)

### Community 86 - "StoryContext"
Cohesion: 0.07
Nodes (37): Flow, MultiRepoBrief, StoryAttachmentNote, StoryContext, _attachments_text(), _browser_block(), _forbids_tests(), implementation_system() (+29 more)

### Community 87 - "delivered"
Cohesion: 0.08
Nodes (42): FakePullRequests, RecordingReporter, delivered(), paused_at_final(), test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused(), test_a_comment_whose_author_differs_from_the_signed_event_is_refused(), test_a_crash_after_the_attempt_started_resumes_it_and_never_starts_another() (+34 more)

### Community 88 - "MetadataVerifier"
Cohesion: 0.07
Nodes (30): attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier, published_hashes(), trust_context(), fetcher(), json_page() (+22 more)

### Community 89 - "AwsClients"
Cohesion: 0.06
Nodes (27): 8.2 Flows, AWS services (DynamoDB, SQS, S3), Decision, credentials_are_dummy(), _default_store(), build_artifact_service(), build_change_service(), build_job_queue() (+19 more)

### Community 90 - "test_browser_e2e_offline.py"
Cohesion: 0.09
Nodes (35): image_sha(), passwords(), scope_of(), status(), store(), test_a_cancellation_mid_phase_closes_the_session(), test_a_model_failure_mid_phase_closes_the_session_and_fails_the_attempt(), respond() (+27 more)

### Community 91 - "test_source_coverage.py"
Cohesion: 0.12
Nodes (41): coverage(), delete(), mod(), new(), passing(), run(), plan(), test_a_changed_module_imported_by_a_passing_test_passes() (+33 more)

### Community 92 - "StepResult"
Cohesion: 0.09
Nodes (27): build_graph(), checked_thread_id(), GateState, StepResult, _config(), WorkflowRunner, test_the_runner_starts_on_one_saver_and_resumes_on_another(), test_the_runner_builds_short_thread_ids() (+19 more)

### Community 93 - "test_workspace_reaper.py"
Cohesion: 0.10
Nodes (34): JobLease, LeaseState, StoreOwnershipReader, Attempts, Clock, Docker, ev(), home() (+26 more)

### Community 94 - "uuid"
Cohesion: 0.08
Nodes (27): Hub, repo(), test_a_rerun_of_the_same_attempt_destroys_the_stale_workspace(), test_the_live_check_uses_each_owners_own_token_and_refuses_an_unknown_owner(), test_every_partition_intake_touches_matches_a_leading_key_prefix(), Changes, coordinator(), credentials() (+19 more)

### Community 95 - "cli.py"
Cohesion: 0.07
Nodes (20): check_repositories(), RefusedError, repository_mappings(), require_loopback(), JiraAuthenticationError, JiraIntegrationError, JiraIssueNotFoundError, JiraPermissionError (+12 more)

### Community 96 - "os"
Cohesion: 0.06
Nodes (26): encode_frame(), _fail(), _final(), id_hash(), id_key(), ids_digest(), _inside(), main() (+18 more)

### Community 97 - "BrowserSession"
Cohesion: 0.14
Nodes (42): BrowserCommandError, BrowserLimits, BrowserSession, connect_via_proxy(), exec_in(), _hits(), _login(), proxy_log() (+34 more)

### Community 98 - "test_receive_webhook.py"
Cohesion: 0.09
Nodes (36): RejectionCode, VerificationResult, JiraCloudSignatureVerifier, sign(), make(), reject_code(), test_content_type_must_be_json(), test_delivery_id_missing_or_malformed_rejected() (+28 more)

### Community 99 - "test_floci_deploy_scripts.py"
Cohesion: 0.07
Nodes (28): DeployError, lambda_environment(), load_settings(), role_policy(), fetch_issue(), comment_payload(), local_url(), main() (+20 more)

### Community 100 - "s3_artifacts.py"
Cohesion: 0.08
Nodes (21): ArtifactError, ArtifactIntegrityError, ArtifactNotFoundError, ArtifactRedactionError, ArtifactSecretError, ArtifactTooLargeError, prepare_for_storage(), decode_meta() (+13 more)

### Community 101 - "DockerDependencyPreparer"
Cohesion: 0.07
Nodes (15): Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Supply chain, Workspace cleanup is a different mechanism, LockedPackage, DockerDependencyPreparer (+7 more)

### Community 102 - "make_client"
Cohesion: 0.08
Nodes (31): jira_reader(), make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected() (+23 more)

### Community 103 - "lambda_handler.py"
Cohesion: 0.07
Nodes (26): 12.2 Cross-field rules (`core/config.py:343-453`), 1.1 Package tree, 1.2 Entry points, 1. Repository and module architecture, 2.1 Webhook Lambda (`ingress`), ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API, Consequences, Context (+18 more)

### Community 104 - "shutil"
Cohesion: 0.08
Nodes (28): egress_hosts(), _delete_bucket(), _delete_queues(), _delete_tables(), _describe(), _queue_attributes(), _run(), _script_env() (+20 more)

### Community 105 - "FakeGitHub"
Cohesion: 0.10
Nodes (5): Request, MultiHub, FakeGitHub, _connect(), _timeout()

### Community 106 - "mapper.py"
Cohesion: 0.09
Nodes (35): _custom_field(), _internal_note(), _is_option(), map_attachments(), map_comment(), map_issue(), map_project(), map_user() (+27 more)

### Community 107 - "test_execution_release_candidate.py"
Cohesion: 0.07
Nodes (25): _browser_runtime(), build_candidate(), CandidateError, _inspect(), main(), _run_chrome(), ErrorCode, image_label() (+17 more)

### Community 108 - "test_collector_hardening.py"
Cohesion: 0.13
Nodes (33): AttachmentBundle, artifacts(), att(), collector(), issue(), limits(), manifest(), Reader (+25 more)

### Community 109 - "targets.py"
Cohesion: 0.10
Nodes (40): BrowserTarget, extract_targets(), _label_before(), normalize_url(), NormalizedUrl, Outcome, _rank(), _redacted() (+32 more)

### Community 110 - "test_result_capture.py"
Cohesion: 0.10
Nodes (41): extract_frame(), output(), _remove_frames(), _strip_partial_header(), node_hash(), _base(), _focus(), _node() (+33 more)

### Community 111 - ".build"
Cohesion: 0.06
Nodes (19): Failure policy, Known live-provider limits (not verified live), Multimodal Jira attachments (design), Not in scope, Provider representation, Reason codes (prompt and Jira report show the code as is), Security boundaries (unchanged or added), Serialized request size (+11 more)

### Community 112 - "hashlib"
Cohesion: 0.07
Nodes (21): 7.5 Dependency provisioning and egress proxy, WorkflowPreconditionError, ProfileReader, CommandSpec, Indexing, Limits, RepositoryProfile, _Strict (+13 more)

### Community 113 - "source_coverage.py"
Cohesion: 0.08
Nodes (25): _python_tree(), _ancestors(), _beside(), classify(), _computed_import(), evaluate(), Evidence, import_targets() (+17 more)

### Community 114 - "env_contract.py"
Cohesion: 0.09
Nodes (21): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+13 more)

### Community 115 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 116 - "test_portable_paths.py"
Cohesion: 0.10
Nodes (35): ArtifactStorageError, find_repository_root(), ensure_private_root(), _refuse(), storage_root_diagnostic(), test_root_must_be_absolute_and_private(), test_root_that_is_a_file_is_refused(), test_root_with_a_symlink_component_is_refused() (+27 more)

### Community 117 - "test_result_capture_fix_wave2.py"
Cohesion: 0.12
Nodes (36): id_hashes(), _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check() (+28 more)

### Community 118 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (40): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+32 more)

### Community 119 - "test_llm_provider.py"
Cohesion: 0.10
Nodes (31): _build(), build_chat_model(), _floci_bedrock(), bedrock(), floci_bedrock(), s(), test_an_empty_bedrock_endpoint_means_real_bedrock(), test_anthropic_builds_the_claude_api_model_without_a_network_call() (+23 more)

### Community 120 - "DurableJiraReporter"
Cohesion: 0.07
Nodes (5): 5.7 Dead hooks and maintenance, DurableJiraReporter, JiraReportStore, _Missing, ReportClaim

### Community 121 - "pipeline.py"
Cohesion: 0.11
Nodes (24): AcceptanceCommandError, AcceptanceError, CommandResult, GitInfo, document_hashes(), _cases(), CommandRunner, _commands() (+16 more)

### Community 122 - "with"
Cohesion: 0.05
Nodes (45): concurrency, cancel-in-progress, group, defaults, run, ACCA_IMAGE_PIN_SOURCE, BUILDX_NO_DEFAULT_ATTESTATIONS, GITHUB_TOKEN (+37 more)

### Community 123 - "with"
Cohesion: 0.05
Nodes (45): concurrency, cancel-in-progress, group, defaults, run, ACCA_IMAGE_PIN_SOURCE, BUILDX_NO_DEFAULT_ATTESTATIONS, GITHUB_TOKEN (+37 more)

### Community 124 - "test_checkpointer_dynamo.py"
Cohesion: 0.08
Nodes (13): after(), after_validate(), _blob_graph(), BlobState, _config(), env(), Env, _payload() (+5 more)

### Community 125 - "recorded_prs"
Cohesion: 0.09
Nodes (28): draft_pr_lines(), final_lines(), Plan, recorded_prs(), RecordedPr, run(), _run(), Snapshot (+20 more)

### Community 126 - "test_release_manifest.py"
Cohesion: 0.10
Nodes (26): _ImageManifest, _load(), load_release_manifest(), ManifestError, _no_duplicates(), release_image_state(), gone(), gone() (+18 more)

### Community 127 - "FakeDriver"
Cohesion: 0.14
Nodes (27): FakeDriver, one(), req(), run(), go(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered() (+19 more)

### Community 128 - "test_dead_jobs.py"
Cohesion: 0.12
Nodes (25): attempt_in(), dead(), durable_intake(), FakeChild, FakeCoordinator, FakeStore, Recorded, recovery() (+17 more)

### Community 129 - "test_jira_webhook_simulator.py"
Cohesion: 0.11
Nodes (25): build_event(), check_story(), describe_response(), main(), printable(), serialize(), signature(), _issue() (+17 more)

### Community 130 - "issues.py"
Cohesion: 0.09
Nodes (20): run(), JiraInvalidIssueReferenceError, read(), JiraCloudIssueReader, fetch(), comment_page_items(), collect_pages(), Page (+12 more)

### Community 131 - "test_publisher_revision.py"
Cohesion: 0.11
Nodes (25): later_policy(), _no_sleep(), PublishRig, commits(), settings(), test_an_invalid_identity_email_is_refused_without_echoing_it(), test_an_unusable_identity_name_is_refused(), test_first_delivery_and_revision_commit_as_the_configured_identity() (+17 more)

### Community 132 - "test_proxy.py"
Cohesion: 0.12
Nodes (26): fetch(), get(), make_proxy(), ok(), start_server(), test_a_connect_timeout_is_a_502_not_a_hang(), test_a_long_one_way_download_is_not_cut_by_the_quiet_client_side(), test_a_redirect_is_a_new_request_and_is_judged_on_its_own() (+18 more)

### Community 133 - "test_pytest_env.py"
Cohesion: 0.14
Nodes (32): 7.4.1 Pytest plugins, pytest_env(), _release(), install(), addopts(), async_project(), container_env(), dist() (+24 more)

### Community 134 - "aws_lambda_function.webhook"
Cohesion: 0.10
Nodes (38): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role.webhook, aws_lambda_function.webhook (+30 more)

### Community 135 - "browser/test_evidence.py"
Cohesion: 0.14
Nodes (36): EvidenceStoreError, validate_screenshot_b64(), b64(), code_of(), kinds_of(), make_sink(), new_scope(), png_with() (+28 more)

### Community 136 - "test_proxy_ready_gate.py"
Cohesion: 0.12
Nodes (21): BrowserProxy, HostAddresses, main(), fake_dns(), make(), failing(), started(), test_a_failing_lookup_keeps_the_proxy_refusing() (+13 more)

### Community 137 - "frame"
Cohesion: 0.13
Nodes (27): attribute(), ChangeFocus, verify_run(), focus(), frame(), _baseline(), _extract(), test_1001_created_tests_and_a_600_character_id_pass() (+19 more)

### Community 138 - "test_intake_resolution.py"
Cohesion: 0.13
Nodes (24): repo_state(), ScriptedAccess, mapping_item(), live_coordinator(), test_children_follow_dependencies_then_the_declared_order(), test_every_child_carries_the_target_the_live_check_authorised(), test_more_repositories_than_the_limit_are_refused_without_extra_requests(), test_one_bad_reference_fails_the_whole_story_before_any_child() (+16 more)

### Community 139 - "test_delivery_evidence.py"
Cohesion: 0.11
Nodes (32): captured(), honest(), runs_tests(), on_run(), run(), automatic(), awaiting_final(), kinds() (+24 more)

### Community 140 - "test_workflow_browser.py"
Cohesion: 0.12
Nodes (25): FakeProvider, _Port, rig_for(), status(), test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result(), test_a_labelled_target_gets_one_fresh_session_per_phase_run() (+17 more)

### Community 141 - "test_dependency_manifests.py"
Cohesion: 0.13
Nodes (35): discover_repository_dependencies(), discover_dependencies_from_files(), _reqs(), test_a_constraint_incompatible_with_a_requirement_is_a_conflict(), test_discover_dependencies_from_files_and_merge(), test_in_memory_mapping_reader_dot_slash_normalization(), test_in_memory_mapping_reader_limits_utf8_and_missing_include(), test_legacy_only_manifests_fail_closed() (+27 more)

### Community 142 - "test_reference_search.py"
Cohesion: 0.11
Nodes (23): SearchHit, SearchResult, AnthropicDocumentSearch, FakeMessages, FakeSearcher, provider(), result_block(), test_a_billed_search_error_is_recorded_and_refused_to_the_agent() (+15 more)

### Community 143 - "search_docs"
Cohesion: 0.05
Nodes (35): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants, Amendments (2026-11-25, owner-approved), Architecture decisions (owner-approved 2026-11-25), Execution sandbox acceptance (2026-12-09) (+27 more)

### Community 145 - "ArtifactStore"
Cohesion: 0.14
Nodes (4): ArtifactStore, ArtifactBackdoor, ArtifactStoreContract, TestFilesystemStoreContract

### Community 146 - "test_reference_hosts.py"
Cohesion: 0.12
Nodes (30): _hosts(), load_reference_sources(), ReferenceSources, hop(), _public(), site(), handler(), test_a_chain_of_listed_hosts_is_followed() (+22 more)

### Community 147 - "PlaywrightDriver"
Cohesion: 0.10
Nodes (4): redact(), PlaywrightDriver, test_a_header_value_is_reduced_to_a_plain_code(), test_the_proxy_refusal_headers_become_clear_errors()

### Community 148 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (26): classify_resolver_failure(), corporate_ca_certificates(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer() (+18 more)

### Community 149 - "test_engine_fix_wave.py"
Cohesion: 0.15
Nodes (27): _hiding(), test_a_change_that_repairs_a_baseline_collection_error_passes(), answer(), test_a_hook_added_to_a_helper_module_is_compared_with_the_baseline(), test_a_module_named_in_pytest_plugins_is_compared_with_the_baseline(), test_a_plain_source_change_still_needs_no_baseline(), _cmd(), collect() (+19 more)

### Community 150 - "test_live_repository_check.py"
Cohesion: 0.10
Nodes (20): valid_token(), pat_auth(), s(), test_a_malformed_token_is_refused_without_echoing_it(), test_a_missing_or_empty_pat_builds_no_github_client_and_has_no_fallback(), test_the_pat_is_loaded_from_settings_as_a_secret(), test_the_token_never_reaches_repr_logs_or_pickles(), body() (+12 more)

### Community 151 - "costs/report.py"
Cohesion: 0.10
Nodes (16): CostQuery, _line(), session_summary(), task_report(), Totals, totals(), cost_of_issue(), AttemptSpec (+8 more)

### Community 152 - "CommentJira"
Cohesion: 0.15
Nodes (26): marker(), report_text(), ReportState, test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), CommentJira, Rig, test_a_200_posts_once_with_the_marker_and_settles_posted(), test_a_429_waits_retry_after_then_posts_after_checking_for_the_marker() (+18 more)

### Community 153 - "dynamodb/__init__.py"
Cohesion: 0.10
Nodes (7): DynamoChangeUnitOfWork, Clock, SystemClock, DynamoJiraReportStore, _record(), _ts(), test_an_empty_queue_with_a_pending_outbox_item_is_not_idle()

### Community 154 - "test_browser_release.py"
Cohesion: 0.16
Nodes (24): BrowserReleaseManifest, load_browser_release_manifest(), _fresh_cache(), _image_of(), _manifest(), Probe, _settings(), _start() (+16 more)

### Community 155 - "BudgetGuard"
Cohesion: 0.10
Nodes (14): 6.6 Cost ledger and budget, Capture, Persistence and idempotency, BudgetExceededError, BudgetGuard, extract_usage(), _int(), ReportedUsage (+6 more)

### Community 156 - "test_costs.py"
Cohesion: 0.13
Nodes (21): anthropic_message(), _error_response(), handler(), MemoryQuery, MemoryStore, result(), _scenario(), test_a_failed_call_without_streamed_usage_is_unknown_and_adds_nothing_known() (+13 more)

### Community 157 - "DynamoRepositoryMappingStore"
Cohesion: 0.16
Nodes (18): RepositoryMapping, DynamoRepositoryMappingStore, MappingExistsError, _MappingKey, MappingNotFoundError, _now(), mapping(), _no_sleep() (+10 more)

### Community 158 - "score.py"
Cohesion: 0.16
Nodes (26): GateResult, GateSpec, _block(), blocked(), Case, _file_of(), _junit_gate(), parse_junit() (+18 more)

### Community 159 - "test_slice4_config.py"
Cohesion: 0.16
Nodes (25): build_browser_provider(), clean_environment(), settings(), test_a_credentials_file_with_wrong_permissions_stops_start_up(), test_a_credentials_path_with_dotdot_is_refused(), test_a_disabled_browser_builds_nothing_and_never_reads_the_file(), test_a_group_readable_directory_stops_start_up(), test_a_missing_credentials_file_stops_start_up() (+17 more)

### Community 160 - "test_release_enforcement.py"
Cohesion: 0.17
Nodes (21): execution_adapters(), ReleaseManifest, test_the_composition_image_map_is_python_only(), _fresh_manifest_cache(), _manifest(), _no_manifest(), Probe, _prod() (+13 more)

### Community 161 - "browser_proxy.py"
Cohesion: 0.09
Nodes (12): _close(), close_response_head(), default_gateways(), _Flow, forward_head(), is_upgrade(), log(), _pipe() (+4 more)

### Community 162 - "test_errors.py"
Cohesion: 0.14
Nodes (25): _default_sleep(), assert_clean(), _Broken, cancelled(), failed(), sleeps(), Sleeps, stubbed() (+17 more)

### Community 163 - "json_response"
Cohesion: 0.17
Nodes (29): comment_payload(), comments_page(), json_response(), _reader(), test_bad_comment_page_shape(), test_comment_total_cap_marks_truncation(), handler(), test_comments_paginate_with_configured_page_size() (+21 more)

### Community 164 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 165 - "WorkflowState"
Cohesion: 0.15
Nodes (8): 6.1 LangGraph workflow graph, 6.5 Model providers, 6.7 Tracing, 6. Agent orchestration, Nodes, _out(), WorkflowSteps, WorkflowState

### Community 166 - "test_image_identity.py"
Cohesion: 0.09
Nodes (18): _has_digest(), image_identity_state(), _parse(), Docker, _settings(), test_a_different_image_id_is_a_mismatch(), test_a_digest_reference_must_be_among_the_local_image_repo_digests(), test_a_matching_image_id_is_verified_by_inspecting_the_id_itself() (+10 more)

### Community 167 - "test_blocked_validation.py"
Cohesion: 0.14
Nodes (19): assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), rig_with(), run() (+11 more)

### Community 168 - "test_revision_webhook.py"
Cohesion: 0.16
Nodes (22): adf(), comment_payload(), policy(), send(), story_known(), test_a_comment_event_without_its_issue_or_comment_is_refused(), test_a_comment_in_another_project_is_out_of_scope(), test_a_comment_on_a_story_without_a_request_is_ignored() (+14 more)

### Community 169 - "test_delivery_eligibility.py"
Cohesion: 0.19
Nodes (26): _evidence(), passed(), baseline(), refusals(), _runner(), test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(), test_a_legacy_report_is_refused_first_as_missing_evidence(), test_a_legacy_report_without_evidence_is_never_deliverable() (+18 more)

### Community 170 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 171 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 172 - "test_checkpointer.py"
Cohesion: 0.10
Nodes (13): checkpoint_serde(), checkpoint_ttl_seconds(), dynamodb_checkpointer(), use_checkpoint_serde(), _build(), _plan(), RecordingSaver, test_a_checkpoint_with_an_implementation_plan_round_trips_without_a_warning() (+5 more)

### Community 173 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 174 - "AttachmentCollector"
Cohesion: 0.11
Nodes (13): AttachmentCollector, _list(), _records(), sha256(), artifacts(), _blob_key(), _blobs(), bucket() (+5 more)

### Community 175 - "CliStores"
Cohesion: 0.12
Nodes (13): 2.3 Configuration loading, 2. Composition, _changes(), _costs(), _jobs(), _line_buffered_output(), _reports(), run() (+5 more)

### Community 176 - "linux-sandbox-acceptance.yml"
Cohesion: 0.06
Nodes (30): runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run (+22 more)

### Community 177 - "browser/runner.py"
Cohesion: 0.11
Nodes (16): _changes_state(), _error(), _fixed_point(), _handle(), _key_names(), _line(), log(), _query_changes_state() (+8 more)

### Community 178 - "to_rich_text"
Cohesion: 0.17
Nodes (24): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State, to_rich_text() (+16 more)

### Community 179 - "unit/test_composition.py"
Cohesion: 0.11
Nodes (14): describe(), floci_settings(), stub_tables(), test_a_failing_workspace_reaper_does_not_abort_worker_startup(), test_intake_builds_the_dynamodb_webhook_repository_and_no_sqs_or_s3_client(), test_startup_warns_when_automatic_mode_cannot_approve_final(), test_the_resume_handler_reports_through_the_cleanup_step_and_knows_the_coordinator(), test_the_worker_reaps_stale_workspaces_once_at_startup() (+6 more)

### Community 180 - "test_env_scripts.py"
Cohesion: 0.25
Nodes (24): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments(), test_apply_is_idempotent() (+16 more)

### Community 181 - "environment"
Cohesion: 0.07
Nodes (29): name, FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_BIND_ADDRESS, FLOCI_SERVICES_UI_IMAGE, FLOCI_STORAGE_MODE, FLOCI_STORAGE_PERSISTENT_PATH, FLOCI_STORAGE_SERVICES_DYNAMODB_ITEM_LAYOUT (+21 more)

### Community 182 - "CheckKind"
Cohesion: 0.22
Nodes (24): CheckKind, _without_source_coverage(), _forged(), manifest_of(), opted_out(), opts(), ran_tests(), refusals() (+16 more)

### Community 183 - "test_resolver_tls_docker.py"
Cohesion: 0.13
Nodes (15): EgressViaTestNetwork, Index, Pki, _preparer(), RecordingRunner, _request(), _requirements(), _run() (+7 more)

### Community 184 - "SubprocessRunner"
Cohesion: 0.12
Nodes (20): SubprocessRunner, _command(), _pairs(), _stdin(), test_a_baseline_collect_only_request_is_marked_in_the_request(), test_a_captured_test_command_runs_through_the_launcher(), test_a_child_that_never_reads_stdin_does_not_hang_the_runner(), test_a_command_that_is_not_pytest_cannot_be_captured() (+12 more)

### Community 185 - "test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job"
Cohesion: 0.10
Nodes (12): mappings_of(), selected(), _never(), Resolver, target_of(), test_a_blocked_multi_repository_intake_is_reported_once(), get_issue(), test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job() (+4 more)

### Community 186 - "test_scrubbing_variants.py"
Cohesion: 0.11
Nodes (12): Browser, Cdp, Context, encoded_forms(), Log, logged_in_driver(), _new_page(), _noop() (+4 more)

### Community 187 - "test_execution_image.py"
Cohesion: 0.16
Nodes (19): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_passes_ca_only_as_secret_when_file_is_readable() (+11 more)

### Community 188 - "ast"
Cohesion: 0.11
Nodes (17): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_public_surface_is_read_only(), test_the_reporter_only_adds_a_comment() (+9 more)

### Community 189 - "local_status.py"
Cohesion: 0.13
Nodes (14): Deployment, ngrok_command(), app_table_name(), _depths(), floci(), idle(), infra(), job_queue_name() (+6 more)

### Community 190 - "GateStatus"
Cohesion: 0.19
Nodes (20): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+12 more)

### Community 191 - "PriceTable"
Cohesion: 0.14
Nodes (10): bedrock_base_model(), CallCost, PriceTable, TokenUsage, test_bedrock_usage_and_ids_are_understood(), test_haiku_long_prompt_pricing_counts_cache_reads_and_writes_in_the_prompt(), test_haiku_standard_pricing_at_the_100k_boundary(), test_input_output_cache_read_and_cache_write_costs_for_haiku() (+2 more)

### Community 192 - "test_repair_cycles.py"
Cohesion: 0.20
Nodes (19): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+11 more)

### Community 193 - "test_pipeline.py"
Cohesion: 0.20
Nodes (16): checkbox_state(), test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), test_decide_has_no_budget_or_owner_parameter(), FakeRunner, git_info(), settings(), test_a_changed_owner_document_blocks_the_run() (+8 more)

### Community 194 - "MemoryReportStore"
Cohesion: 0.10
Nodes (7): ReportRecord, intake_report_id(), MemoryReportStore, FlakyStore, test_a_dead_intake_whose_request_got_an_attempt_meanwhile_cancels_its_report(), raced(), test_a_refusal_whose_request_got_an_attempt_meanwhile_posts_nothing()

### Community 195 - "test_change_retry.py"
Cohesion: 0.13
Nodes (10): MemoryChangeUow, assigned(), LosingRaces, Sleeps, test_a_lost_race_reruns_start_attempt_in_a_new_unit_of_work(), test_every_mutation_is_retried(), test_genuine_conflicts_are_not_retried(), conflicting() (+2 more)

### Community 196 - "Duplex"
Cohesion: 0.09
Nodes (5): Duplex, _ProcessDuplex, Spawner, SubprocessSpawner, test_subprocess_spawner_exchanges_lines_with_a_real_process()

### Community 197 - "ResolverEgress"
Cohesion: 0.15
Nodes (10): ResolverEgress, test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files(), Docker, PsDocker, test_a_missing_network_is_created_internal_and_proxy_failure_fails_closed(), test_an_empty_allow_list_is_rejected(), test_an_existing_routable_network_is_never_used(), test_only_proxies_of_dead_local_workers_are_reaped() (+2 more)

### Community 198 - "floci.py"
Cohesion: 0.12
Nodes (11): _docker(), _image(), proxy(), require_loopback(), wait_until(), _dynamo(), main(), test_loopback_endpoints_are_accepted() (+3 more)

### Community 199 - "JobRetryableError"
Cohesion: 0.10
Nodes (12): 6.1 Approval gates, 6.2 Refusal, retry and failure paths, 6. End-to-end workflow, 5.4 Retries and failure, Failure, retry and idempotency, JobRetryableError, _OvertakenError, DeliveryOutcomeUnknownError (+4 more)

### Community 200 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 201 - "acceptance/report.py"
Cohesion: 0.14
Nodes (14): h2_status(), owner_authorization(), AcceptanceReport, _actual(), build_report(), _focus(), _gate(), _handoff() (+6 more)

### Community 202 - "_env.sh"
Cohesion: 0.15
Nodes (20): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, create_table(), ensure_table(), gsi_layout(), 60-dynamodb.sh script (+12 more)

### Community 203 - "test_boundaries.py"
Cohesion: 0.13
Nodes (16): acceptance_criteria(), Story, story_of(), imports(), story(), test_a_story_without_a_url_is_unchanged(), test_the_agent_package_sees_the_browser_only_through_the_port_and_the_url_rules(), test_the_browser_package_is_confined_to_the_worker_and_the_container() (+8 more)

### Community 204 - "test_workspace_reaper_dynamo.py"
Cohesion: 0.19
Nodes (11): claimed(), JobClaim, ServiceAttemptStatus, now(), test_a_completed_job_removes_and_an_unreadable_state_skips(), test_a_lease_held_by_another_worker_is_kept(), test_an_active_lease_keeps_and_an_expired_one_removes(), test_an_expired_lease_within_the_grace_is_kept() (+3 more)

### Community 205 - "test_story_and_reporting.py"
Cohesion: 0.16
Nodes (15): CommentStatus, ReportOutcome, reporter(), test_a_permanent_comment_failure_is_reported_as_permanent(), test_a_retryable_comment_failure_is_reported_as_failed_not_raised(), test_comment_post_failures_are_classified(), test_comment_post_returns_the_created_comment_id(), test_comment_post_timeout_is_retryable_and_never_retried_inside() (+7 more)

### Community 206 - "test_verify_cli.py"
Cohesion: 0.17
Nodes (12): hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback(), test_json_output_is_one_document_without_the_token() (+4 more)

### Community 207 - "test_safety.py"
Cohesion: 0.21
Nodes (15): inspect_safety(), _load(), _git(), _settings(), test_a_clean_loopback_checkout_may_run(), test_a_developer_profile_is_not_the_session_key(), test_a_dirty_tree_is_local_but_not_a_pass(), test_a_settings_loader_failure_fails_closed() (+7 more)

### Community 208 - "jira_reports.py"
Cohesion: 0.12
Nodes (8): rig(), test_a_permanent_failure_is_recorded_once(), test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_cancel_settles_only_a_pending_report(), test_requeue_refuses_a_cancelled_report(), test_requeue_sends_only_a_permanent_failure_back_to_the_retry_index(), test_transient_rounds_are_retried_from_the_index_and_bounded(), Clock

### Community 209 - "BrowserSessionError"
Cohesion: 0.13
Nodes (4): BrowserSessionError, _finish(), _ro_mount(), test_runner_stderr_is_logged_as_a_size_never_as_text()

### Community 210 - "JiraOutcomeReporter"
Cohesion: 0.12
Nodes (7): _adf(), _adf_text(), _classify(), JiraOutcomeReporter, _retry_after(), jira_reporter(), test_adf_always_has_a_block_node_even_for_blank_text()

### Community 211 - "test_task_options_workflow.py"
Cohesion: 0.23
Nodes (18): latest_report(), OptionsJira, ran_tests(), rig_with(), run(), test_a_plan_that_would_violate_a_file_option_is_refused_by_the_plan_policy(), test_a_revision_asking_to_skip_validation_is_blocked_without_spending_a_slot(), test_a_revision_snapshots_its_own_options() (+10 more)

### Community 212 - "test_table_schema.py"
Cohesion: 0.13
Nodes (12): _index_keys(), projections(), schema(), test_both_tables_are_on_demand_standard_class(), test_no_index_projects_all_attributes(), test_terraform_and_bootstrap_enable_the_same_ttl_attributes(), test_terraform_decodes_the_same_schema_files(), _key() (+4 more)

### Community 213 - "test_private_policy.py"
Cohesion: 0.17
Nodes (17): judged(), parse_policy(), policy_for(), test_a_named_host_cannot_move_to_other_private_addresses_during_the_session(), test_a_private_address_the_issue_does_not_name_is_refused(), test_a_target_of_the_issue_may_resolve_to_any_private_form(), test_a_target_that_also_resolves_publicly_may_not_reach_private_addresses(), test_an_http_target_may_upgrade_to_https_but_not_the_reverse() (+9 more)

### Community 214 - "test_stored_target.py"
Cohesion: 0.18
Nodes (13): RefusingPublisher, run(), test_a_failure_after_the_branch_was_pushed_names_the_branch(), test_a_failure_before_any_branch_still_says_no_branch_exists(), test_a_grant_revoked_before_publishing_reaches_no_publisher(), test_a_grant_revoked_before_the_baseline_stops_without_a_workspace(), test_a_missing_write_permission_is_terminal_and_names_the_permission(), test_a_rate_limited_publish_is_retried_not_failed() (+5 more)

### Community 216 - "test_checkpoint_expiry.py"
Cohesion: 0.16
Nodes (11): CheckpointExpiredError, FakeGraph, paused_rig(), resume_job(), test_a_successful_resume_posts_no_failure_report(), test_an_attempt_waiting_at_a_gate_can_fail(), test_an_expired_checkpoint_is_reported_to_jira_exactly_once(), test_resume_with_a_checkpoint_resumes_the_thread() (+3 more)

### Community 217 - "test_workspace_limits_docker.py"
Cohesion: 0.22
Nodes (13): assert_hardened(), Box, box(), _docker(), docker_ready(), inspect(), make(), sandbox() (+5 more)

### Community 218 - "test_agent_integration.py"
Cohesion: 0.15
Nodes (11): build(), captured(), _Session, settings(), test_browser_is_off_by_default_and_has_no_website_allowlist(), test_browser_tools_are_added_to_the_same_agent_next_to_the_other_tools(), test_implementation_task_carries_the_browser_block_too(), test_invalid_browser_settings_are_refused() (+3 more)

### Community 219 - "test_architecture.py"
Cohesion: 0.17
Nodes (14): files(), imports(), test_github_adapters_use_rest_only_and_keep_the_token_out_of_urls_and_processes(), test_github_writes_never_merge_force_or_touch_other_verbs(), test_no_redis_no_static_allowlist_and_no_legacy_names(), test_nothing_imports_a_sql_driver_orm_or_migration_tool(), test_only_the_anthropic_and_bedrock_providers_exist(), test_sdk_imports_are_confined() (+6 more)

### Community 220 - "test_execution_references.py"
Cohesion: 0.20
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 221 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.10
Nodes (21): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification, 11. LLM modes, 12. Where data lives, 13. Cost (+13 more)

### Community 222 - "LLM API usage and cost tracking"
Cohesion: 0.10
Nodes (14): Bedrock (staging and production), Bedrock through Floci (local only): provider `bedrock-floci`, Compatibility test, Limitations, LLM API usage and cost tracking, Pricing, Provider and model, Reports (+6 more)

### Community 223 - "test_report_attachment_section.py"
Cohesion: 0.21
Nodes (11): AttachmentNote, attachment_report_section(), _shown_type(), _Attachments, _report(), _rig(), test_an_unreadable_manifest_does_not_block_the_report(), test_an_untrusted_mime_type_is_shown_only_as_a_plain_type() (+3 more)

### Community 224 - "RunnerError"
Cohesion: 0.15
Nodes (8): _cookie_domain_matches(), _host_of(), _LoginGrant, _origin_of(), _origin_path(), _port_of(), _request_target(), RunnerError

### Community 225 - "test_dynamo_foundations.py"
Cohesion: 0.19
Nodes (18): count_calls(), item(), test_100_items_commit_and_the_101st_is_refused_before_any_call(), test_a_token_replay_applies_once(), test_cancellation_at_index_2_of_3_writes_nothing(), test_commit_conditions_every_item_a_decision_read(), test_deletes_are_version_or_existence_conditioned(), test_explicit_checks_and_guarded_creates_map_to_their_errors() (+10 more)

### Community 226 - "test_jira_attachments.py"
Cohesion: 0.17
Nodes (11): _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable(), test_download_uses_the_id_path_redirect_false_and_auth() (+3 more)

### Community 227 - "test_login_runner.py"
Cohesion: 0.17
Nodes (12): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), test_login_arguments_are_validated_and_errors_never_echo_values(), test_no_grant_expired_grant_and_used_grant_mean_read_only() (+4 more)

### Community 228 - "AI Code Change Agent: Low-Level Design"
Cohesion: 0.10
Nodes (20): 10. Artifact storage, 11.1 Request lifecycle, 11.2 Job lifecycle (`JobStatus`), 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11. State machines, 12.1 Fields, 12. Configuration reference (+12 more)

### Community 229 - "MemoryRevisionStore"
Cohesion: 0.16
Nodes (3): RevisionConflictError, predecessors(), MemoryRevisionStore

### Community 230 - "test_browser_image_release_workflow.py"
Cohesion: 0.15
Nodes (14): _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux(), test_the_evidence_is_kept_even_when_a_step_fails(), test_the_image_is_built_once_and_only_in_the_publish_job() (+6 more)

### Community 231 - "test_execution_image_release_workflow.py"
Cohesion: 0.15
Nodes (14): _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux(), test_the_evidence_is_kept_even_when_a_step_fails(), test_the_image_is_built_once_and_only_in_the_publish_job() (+6 more)

### Community 232 - "credentials.py"
Cohesion: 0.19
Nodes (8): Credential, CredentialError, _host(), _parse(), _ports(), _text(), test_an_empty_store_resolves_nothing(), test_the_port_argument_defaults_to_443_and_the_host_is_still_checked()

### Community 233 - "parse_task_options"
Cohesion: 0.25
Nodes (12): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_each_label_is_one_option(), test_free_text_in_the_description_is_never_an_option() (+4 more)

### Community 234 - "test_browser_login_redirect_docker.py"
Cohesion: 0.19
Nodes (11): bodies(), login(), _requirements(), test_a_307_or_308_answer_to_the_login_post_never_repeats_the_password(), test_a_get_redirect_chain_to_a_state_changing_path_never_reaches_it(), test_a_redirect_of_the_login_post_to_a_state_changing_path_is_not_followed(), test_a_second_submit_button_with_a_state_changing_query_makes_it_no_login_form(), test_the_plain_login_still_signs_in_with_exactly_one_post() (+3 more)

### Community 235 - "Any"
Cohesion: 0.17
Nodes (4): Future worker deployment (proposed, not implemented), Reporter, Runtime, SandboxStarter

### Community 236 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.11
Nodes (18): 1. Daily commands, 3. How to read a failed Story, 4. Story attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-story`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/acca revise`, ADR-022), Commit identity (+10 more)

### Community 237 - "test_issue_targets.py"
Cohesion: 0.17
Nodes (10): StoryBrowserTarget, with_browser_targets(), story(), test_a_documentation_link_in_the_environment_field_is_not_a_target(), test_a_url_in_the_environment_field_is_a_target(), test_an_ordinary_international_name_is_still_accepted(), test_every_issue_type_keeps_its_environment_field(), test_targets_of_both_fields_are_merged_and_deduplicated() (+2 more)

### Community 238 - "test_webhook_ingress_policy.py"
Cohesion: 0.19
Nodes (11): _actions(), _policy(), _statement(), test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only(), test_dynamodb_is_limited_to_the_intake_partitions(), test_logs_are_limited_to_the_function_log_group(), test_no_other_service_is_granted(), test_policy_has_only_the_dynamodb_and_logs_statements() (+3 more)

### Community 239 - "test_settings_docs.py"
Cohesion: 0.21
Nodes (13): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_exactly_the_settings_once_each(), test_env_example_marks_exactly_the_secret_settings_as_secret() (+5 more)

### Community 240 - "_approver"
Cohesion: 0.15
Nodes (7): 6.3 Approvals, _actor(), _approver(), ApproverIdentityError, caller_arn(), CallerIdentityError, test_floci_sts_get_caller_identity()

### Community 241 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (17): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Behaviour before this ADR (C2), Context, Decision, Hardening and verified behaviour (2026-11-26), Implemented form (+9 more)

### Community 242 - "S2138: dynamic browser access (architecture)"
Cohesion: 0.12
Nodes (17): 10. Downloads and uploads, 11. Events, 12. Limitations (stated up front), 13. Official documentation checked (and what it changed), 16. Security close-out (read-only browsing and denied host addresses), 18. AWS deployment notes (browser), 19. Browser image release identity (implemented; approval pending until a manifest is committed), 1. Goal and non-goals (+9 more)

### Community 243 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 245 - "acceptance/test_runner.py"
Cohesion: 0.14
Nodes (6): _junit(), _terraform(), test_a_timeout_is_exit_124(), test_apply_push_and_vendor_hosts_are_refused(), test_child_processes_see_no_vendor_credentials(), test_terraform_gate_initialises_each_root_without_a_backend_before_validate()

### Community 246 - "main"
Cohesion: 0.19
Nodes (7): run_acceptance(), main(), run(), _report(), test_a_blocked_report_exits_1(), test_acceptance_without_a_command_exits_2(), test_local_exits_0_only_for_technical_approval()

### Community 247 - "test_command_policy.py"
Cohesion: 0.26
Nodes (13): check(), test_allowed_commands(), test_bad_cwd(), test_cross_family_executables_are_rejected(), test_cwd_ok(), test_denied_commands(), test_empty_argv(), test_environment_is_allow_listed() (+5 more)

### Community 248 - "test_linux_sandbox_workflow.py"
Cohesion: 0.12
Nodes (4): test_both_approved_images_are_pulled_by_digest_and_never_built(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_it_runs_on_a_hosted_ubuntu_runner_with_a_timeout(), test_it_touches_no_secret_deployment_or_repository_write_path()

### Community 249 - "build_parser"
Cohesion: 0.13
Nodes (8): add_acceptance_parser(), add_github_parser(), build_parser(), add_mappings_parser(), add_parsers(), _reason(), test_the_json_flag_is_parsed_and_strict_is_gone(), test_the_suggested_verify_command_parses_with_the_real_cli()

### Community 250 - "test_tracing.py"
Cohesion: 0.25
Nodes (9): configure_tracing(), s(), test_agent_based_destination_with_region_and_workspace(), test_both_prefixes_of_every_tracing_name_are_removed(), test_every_other_way_the_sdk_can_turn_tracing_on_is_removed_from_the_environment(), test_incoherent_tracing_configuration_fails_fast(), test_project_based_destination(), test_the_api_key_is_never_rendered() (+1 more)

### Community 251 - "._generate"
Cohesion: 0.15
Nodes (3): _bedrock_error(), _generate(), _generate()

### Community 252 - "AI Code Change Agent: High-Level Design"
Cohesion: 0.14
Nodes (14): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 5. Container and runtime architecture (+6 more)

### Community 253 - "Getting started: setup and run"
Cohesion: 0.14
Nodes (14): 10. Local POC demo on Floci, 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create a Story (+6 more)

### Community 254 - "_owner_tokens"
Cohesion: 0.18
Nodes (4): _local_endpoint(), _owner_tokens(), _unique_pairs(), valid_github_token()

### Community 255 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 256 - "Multi-repository Stories"
Cohesion: 0.15
Nodes (13): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent Story), Lifecycle (+5 more)

### Community 257 - "test_mappings_cli.py"
Cohesion: 0.40
Nodes (8): listed(), run(), table(), test_a_second_add_fails_and_keeps_the_first(), test_add_list_update_disable_and_enable(), test_an_invalid_keyword_and_an_empty_update_are_refused(), test_an_invalid_repository_is_never_stored(), test_an_unknown_keyword_fails_and_creates_nothing()

### Community 258 - "test_tool_call_and_tool_result_round_trip_are_recorded_as_bedrock_floci"
Cohesion: 0.21
Nodes (6): Proxy, read_file(), settings(), test_a_stream_is_translated_into_bedrock_events(), test_the_proxy_url_is_loopback_so_nothing_leaves_the_machine(), test_tool_call_and_tool_result_round_trip_are_recorded_as_bedrock_floci()

### Community 259 - "local/main.tf"
Cohesion: 0.27
Nodes (9): aws_dynamodb_table.local, aws_s3_bucket.artifacts, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq, Terraform module: infra/terraform/local, local.dynamodb_tables, local.prefix, provider.aws (+1 more)

### Community 260 - "build_attachment_collector"
Cohesion: 0.23
Nodes (7): model_supports_attachments(), build_attachment_collector(), _settings(), test_an_unknown_allowed_type_is_a_configuration_error(), test_disabled_or_without_jira_rest_there_is_no_collector(), test_limits_come_from_settings_and_never_exceed_the_artifact_limit(), test_inference_profile_ids_are_multimodal()

### Community 261 - "redact_sensitive"
Cohesion: 0.21
Nodes (7): redact_sensitive(), _scrub(), test_a_token_in_any_logged_value_is_masked(), test_nested_values_tracebacks_and_underscore_prefixed_tokens_are_masked(), test_every_sensitive_key_family_is_redacted(), test_github_token_and_authorization_log_fields_are_redacted(), test_redacts_sensitive_keys()

### Community 262 - "host_name_addresses"
Cohesion: 0.18
Nodes (5): host_name_addresses(), HostLookupError, test_a_host_name_that_does_not_exist_is_skipped(), test_an_unanswered_host_name_lookup_is_a_failure_not_an_empty_answer(), lookup()

### Community 263 - "tests/conftest.py"
Cohesion: 0.24
Nodes (6): _isolated_cwd(), _no_real_github_or_jira(), guarded(), guarded_async(), _refuse_vendors(), settings()

### Community 265 - "test_e2e_support.py"
Cohesion: 0.26
Nodes (5): _docker(), ready(), test_a_live_sandbox_is_a_skip_with_a_reason(), test_everything_ready_means_no_skip(), test_missing_prerequisites_are_skips_with_a_reason()

### Community 266 - "test_workspace_limit_failure.py"
Cohesion: 0.23
Nodes (6): small(), test_a_breach_during_implementation_cancels_the_agent_and_fails_the_attempt(), test_a_breach_reported_as_the_plan_finishes_never_yields_a_plan(), test_a_validation_command_over_the_entry_cap_fails_without_a_repair(), flood(), test_limit_codes_are_permanent()

### Community 267 - "base64"
Cohesion: 0.29
Nodes (4): BasicAuthenticator, test_basic_header(), test_headers_returns_a_copy(), test_repr_and_str_never_expose_credentials()

### Community 268 - "Docker debugging"
Cohesion: 0.18
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 269 - "UsageTracker"
Cohesion: 0.25
Nodes (5): stage_of(), UsageTracker, usage_tracker(), test_searches_are_charged_to_the_phase_cost_guard_and_stop_further_calls(), test_thread_ids_map_to_stages()

### Community 270 - "container_env"
Cohesion: 0.24
Nodes (4): container_env(), launcher_argv(), PythonContainerToolchain, runs_pytest()

### Community 271 - "GitHub setup (personal access tokens)"
Cohesion: 0.20
Nodes (10): Classic tokens, Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access tokens), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 273 - "Architecture"
Cohesion: 0.22
Nodes (9): Architecture, Attempt states, Components, Components, Flow, Multi-repository Stories and research, State and persistence, Story attachments (+1 more)

### Community 274 - "Automated Jira-to-draft-PR pipeline"
Cohesion: 0.22
Nodes (9): Automated Jira-to-draft-PR pipeline, Automatic policy gates, Configuration (production-like), Flow, Jira reporting, LLM cost, Onboarding a repository (no registration, no redeploy), Several repositories in one Story (+1 more)

### Community 275 - "Local end-to-end run: one real Jira Story, one command"
Cohesion: 0.22
Nodes (9): Duplicates, Known limitations, Local end-to-end run: one real Jira Story, one command, Operations runbook, Review revisions locally, Targets, Test levels, The normal workflow (+1 more)

### Community 276 - "_Text"
Cohesion: 0.22
Nodes (3): _Text, html_to_text(), test_html_is_reduced_to_text_without_scripts()

### Community 277 - "docker/__init__.py"
Cohesion: 0.28
Nodes (3): test_ordinary_paths_are_not_state_changing(), test_state_changing_paths_are_recognised_after_percent_decoding(), test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them()

### Community 278 - "DeliveryPublishers"
Cohesion: 0.28
Nodes (3): DeliveryPublisher, DeliveryPublishers, publishers()

### Community 279 - "test_workflow_attachments.py"
Cohesion: 0.31
Nodes (3): _record(), test_both_phases_receive_the_validated_attachments_downloaded_once(), test_without_a_collector_the_story_is_text_only_as_before()

### Community 280 - "docker_run"
Cohesion: 0.36
Nodes (6): docker_run(), normalise(), sandbox_argv(), test_golden_sandbox_argv(), test_golden_validation_container_argv(), test_golden_validation_container_argv_with_a_bundle()

### Community 281 - "test_check_image_present_reads_the_result_protocol_label"
Cohesion: 0.25
Nodes (5): test_build_context_is_only_dockerfile_and_requirements(), test_check_image_present_never_pulls(), fake_run(), test_check_image_present_reads_the_result_protocol_label(), test_dockerfiles_use_ca_secret_only_for_the_install_step()

### Community 282 - "_snap"
Cohesion: 0.28
Nodes (7): _snap(), test_monitor_prints_changes_and_stops_at_a_terminal_state(), no_sleep(), test_monitor_stops_at_the_timeout_and_on_a_refused_intake(), blocked(), planning(), monitor()

### Community 283 - "How the project works (end to end)"
Cohesion: 0.25
Nodes (8): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository Story, Optional: investigate a website the Story names, Safety in one place, Single-repository Story, Where to go next

### Community 284 - "Jira webhook setup"
Cohesion: 0.25
Nodes (8): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/acca revise`), Verification procedure (local)

### Community 285 - "require_trace_privacy"
Cohesion: 0.36
Nodes (5): require_trace_privacy(), _settings(), test_development_keeps_the_warning_only(), test_hidden_traces_or_no_tracing_start_fine(), test_tracing_a_browser_in_staging_or_production_needs_both_hide_flags()

### Community 286 - "execution/browser/__init__.py"
Cohesion: 0.32
Nodes (3): make(), test_a_hostile_value_stays_one_argument(), test_deny_additions_become_flag_value_pairs()

### Community 287 - "Python execution and documentation research"
Cohesion: 0.29
Nodes (7): Allowed commands, Dependency preparation (ADR-010), Documentation research (harness side), Execution image, Pytest plugins and validation outcomes, Python execution and documentation research, Sandbox

### Community 289 - "AI Code Change Agent"
Cohesion: 0.29
Nodes (7): AI Code Change Agent, Code graph (Graphify), Components, Local AWS emulator (Floci), Quick start, Start here, Webhook ingress (Lambda)

### Community 296 - "AWS deployment readiness"
Cohesion: 0.40
Nodes (5): 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary)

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

### Community 301 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 302 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.40
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 305 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 306 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 307 - "ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence"
Cohesion: 0.50
Nodes (4): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision

### Community 308 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 309 - "ADR-020: Repository registry removed"
Cohesion: 0.50
Nodes (3): ADR-020: Repository registry removed, Consequences, Context

### Community 310 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 311 - "S2114 deployment readiness report"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

### Community 313 - "_in_monitor_thread"
Cohesion: 0.67
Nodes (3): _in_monitor_thread(), body(), settle()

### Community 317 - "ADR-013: Multi-repository Stories by parent/child fan-out"
Cohesion: 0.67
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 3958 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **81 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `CodeChangeSteps` connect `CodeChangeSteps` to `test_dead_jobs.py`, `validation/schemas.py`, `DependencyPolicyError`, `test_multirepo.py`, `workspaces/errors.py`, `test_coding_agent.py`, `steps.py`, `Job`, `CodeChangeAttempt`, `test_delivery_evidence.py`, `composition.py`, `workspaces/models.py`, `FileChange`, `test_workflow_attachments.py`, `test_transient_step_errors.py`, `browser/adapter.py`, `publisher.py`, `ArtifactScope`, `test_blocked_validation.py`, `make_rig`, `unit/test_composition.py`, `CheckStatus`, `CheckKind`, `test_repair_cycles.py`, `ReviseHandler`, `ImplementationPlan`, `JobRetryableError`, `publish_rig`, `test_task_options_workflow.py`, `DependencyRequest`, `StoryContext`, `delivered`, `test_checkpoint_expiry.py`, `test_stored_target.py`, `StepResult`, `s3_artifacts.py`, `MemoryRevisionStore`, `parse_task_options`, `hashlib`?**
  _High betweenness centrality (0.036) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Table` (e.g. with `DynamoChangeUnitOfWork` and `DynamoJiraReportStore`) actually correct?**
  _`Table` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `typing` be split into smaller, more focused modules?**
  _Cohesion score 0.02408172136492067 - nodes in this community are weakly interconnected._
- **Why does `Settings` connect `Settings` to `typing`, `test_jira_webhook_simulator.py`, `orchestration/intake.py`, `test_tool_call_and_tool_result_round_trip_are_recorded_as_bedrock_floci`, `build_attachment_collector`, `test_publisher_revision.py`, `Table`, `tests/conftest.py`, `test_coding_agent.py`, `GitHub setup (personal access tokens)`, `composition.py`, `test_reference_hosts.py`, `test_resolver_tls.py`, `Outcome`, `test_live_repository_check.py`, `test_pipeline_floci.py`, `deploy_webhook_lambda_floci.py`, `dynamodb/__init__.py`, `test_agent_tools.py`, `test_browser_release.py`, `test_lambda_handler.py`, `require_trace_privacy`, `Rejection`, `test_slice4_config.py`, `test_release_enforcement.py`, `test_errors.py`, `test_image_identity.py`, `GitHubTokenAuth`, `test_owner_credentials.py`, `test_checkpointer.py`, `CliStores`, `test_execution_adapters.py`, `unit/test_composition.py`, `CodeChangeService`, `S3ArtifactStore`, `pytest`, `GateStatus`, `test_operations.py`, `test_pipeline.py`, `Any`, `DestinationPolicy`, `test_verify_cli.py`, `test_run_story.py`, `test_safety.py`, `test_table_schema.py`, `test_private_policy.py`, `AwsClients`, `test_agent_integration.py`, `test_browser_e2e_offline.py`, `cli.py`, `test_floci_deploy_scripts.py`, `lambda_handler.py`, `test_webhook_ingress_policy.py`, `test_settings_docs.py`, `_approver`, `env_contract.py`, `test_portable_paths.py`, `test_llm_provider.py`, `pipeline.py`, `test_tracing.py`, `test_checkpointer_dynamo.py`, `_owner_tokens`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Are the 188 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 188 INFERRED edges - model-reasoned connections that need verification._
- **Should `orchestration/intake.py` be split into smaller, more focused modules?**
  _Cohesion score 0.023003312476996687 - nodes in this community are weakly interconnected._