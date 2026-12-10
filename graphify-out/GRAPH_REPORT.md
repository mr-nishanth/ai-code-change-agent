# Graph Report - ai-code-change-agent

## Corpus Check
- 672 files · ~643,775 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 17 file(s) not represented in the graph (top: (none) 10, .in 2, .fixture 2)

## Summary
- 14291 nodes · 48322 edges · 420 communities (333 shown, 87 thin omitted)
- Extraction: 83% EXTRACTED · 17% INFERRED · 0% AMBIGUOUS · INFERRED: 7974 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- typing
- pathlib
- CodeChangeAttempt
- CheckKind
- CheckStatus
- validation/test_runner.py
- change_store.py
- json
- DependencyPolicyError
- test_multirepo.py
- test_pipeline_floci.py
- test_slice5_security_fixes.py
- config.py
- test_workspace_limits.py
- test_coding_agent.py
- CodeChangeService
- FileChange
- test_checkpointer_dynamo.py
- DockerWorkspaceRuntime
- Coordinator
- test_credentials.py
- test_result_capture.py
- deploy_webhook_lambda_floci.py
- ProcessResult
- LocalFilesystemArtifactStore
- test_lambda_handler.py
- inventory.py
- Rejection
- test_agent_tools.py
- test_job_queue_dynamo.py
- test_login_adapter.py
- Table
- test_session.py
- Rig
- keys.py
- GitHubTokenAuth
- test_dependency_preparer.py
- make_rig
- httpx
- JobFailedError
- test_linux_sandbox_acceptance_script.py
- ListBaseline
- MemoryChanges
- DynamoSqsJobQueue
- uuid
- test_token_estimate.py
- ParentStatus
- test_dependency_inventory.py
- run_launcher
- test_outcome_classification.py
- receive.py
- test_reference_fetcher.py
- BaselineError
- browser/test_evidence.py
- test_browser_e2e_local.py
- test_baseline_reader.py
- Outcome
- ArtifactKind
- ReviseHandler
- ChangeConflictError
- Settings
- ApprovalGate
- MonkeyPatch
- workspaces/errors.py
- ArtifactScope
- Any
- DestinationPolicy
- CommandPolicy
- test_workspace_reaper.py
- test_owner_preflight.py
- DynamoUnitOfWork
- DockerDependencyPreparer
- test_run_issue.py
- publish_rig
- BrowserSession
- AttachmentCollector
- test_proxy.py
- test_source_coverage.py
- ArtifactMeta
- CodeChangeRequest
- test_jira_webhook_simulator.py
- DeliveryError
- pytest
- test_revision_slots.py
- delivered
- ImplementationPlan
- test_lambda_package.py
- targets.py
- test_pytest_env.py
- test_release_manifest.py
- make_client
- RepositoryProfile
- test_llm_provider.py
- MetadataVerifier
- test_revision_dynamo.py
- ReferenceRefusedError
- test_review_fixes.py
- test_result_capture_fix_wave2.py
- source_coverage.py
- env_contract.py
- JiraIssue
- test_queue_stubbed.py
- CredentialStore
- Job
- test_dependency_selection.py
- .build
- RepositoryTarget
- test_delivery_evidence.py
- planning_task
- with
- with
- TaskOption
- test_execution_adapters.py
- test_multimodal_tool_result.py
- FakeDriver
- s3_artifacts.py
- mapper.py
- JiraResponseError
- frame_untrusted
- DynamoRepositoryMappingStore
- PlaywrightDriver
- ResumeHandler
- aws_lambda_function.webhook
- test_collector.py
- test_execution_image.py
- recorded_prs
- test_blocked_validation.py
- test_makefile.py
- test_settings.py
- score.py
- search_docs
- safety.py
- Worker
- ReportState
- test_release_enforcement.py
- test_reference_search.py
- test_slice4_config.py
- test_resolver_tls.py
- test_browser_image_release_workflow.py
- 2.2 Worker (`worker_app`, `composition.py:517-664`)
- test_browser_release.py
- pipeline.py
- CommentJira
- RepositorySelectionError
- ._call
- json_response
- task_message
- PriceTable
- unit/test_composition.py
- test_image_identity.py
- reaper.py
- test_stored_target.py
- AttemptStatus
- test_intake_resolution.py
- test_graphify_hook.py
- jira/errors.py
- artifacts/service.py
- test_workflow_browser.py
- ConfigurationError
- build_browser_tools
- test_publisher_revision.py
- AttemptPointers
- test_costs.py
- DockerSandbox
- execution_references.py
- graphify-validation.yml
- test_local_status.py
- test_resolver_tls_docker.py
- test_delivery_eligibility.py
- task_options_rules.py
- linux-sandbox-acceptance.yml
- Any
- test_linux_sandbox_acceptance.py
- test_paths_fs_policy.py
- test_env_scripts.py
- environment
- test_execution_release_candidate.py
- WorkflowState
- test_revision_webhook.py
- test_repair_cycles.py
- test_errors.py
- acca_pytest_launcher.py
- lambda_handler
- jira.py
- GateStatus
- test_scrubbing_variants.py
- ResolverEgress
- JiraHttpClient
- BrowserProxy
- HostAddresses
- SubprocessRunner
- ast
- DurableJiraReporter
- JobQueue
- CliStores
- anthropic_over_fake_http
- LlmCallRecord
- _SafeRepoReader
- RepositoryResolution
- Duplex
- FakeGitHub
- test_validation_opt_out.py
- ReportRecord
- JobRetryableError
- test_receive_webhook.py
- test_crash_recovery.py
- test_teardown_shield.py
- test_pipeline.py
- _env.sh
- ._check_login_targets
- .read_repository
- JiraOutcomeReporter
- test_story_and_reporting.py
- test_verify_cli.py
- MemoryQueue
- workflow
- AI Code Change Agent: Low-Level Design
- doctor.py
- test_architecture.py
- test_execution_references.py
- Local end-to-end run: one real Jira issue, one command
- test_issue_targets.py
- build_delivery_publishers
- .run_once
- MemoryRevisionStore
- Box
- test_jira_attachments.py
- test_login_runner.py
- test_private_policy.py
- acceptance/report.py
- MemoryReportStore
- test_browser_login_redirect_docker.py
- test_execution_image_release_workflow.py
- Operations runbook: local commands and troubleshooting
- test_doctor.py
- check_execution_image.py
- acceptance/runner.py
- test_jira_report_dynamo.py
- test_boundaries.py
- parse_task_options
- to_rich_text
- .dynamodb
- Result
- test_settings_docs.py
- floci
- TargetBaselineProvider
- RepositoryAccessError
- test_workspace_reaper_dynamo.py
- DynamoDB data model, job model and checkpointer
- Configuration (environment contract)
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- S2138: dynamic browser access (architecture)
- extract_usage
- idle
- BasicAuthenticator
- Request
- test_an_agent_created_link_or_special_file_fails_the_attempt_closed
- test_command_policy.py
- Getting started: setup and run
- build_cost_reporter
- CostReporter
- ._generate
- preflight_repositories
- browser/runner.py
- UUID
- Ctx
- BeatScriptQueue
- test_table_schema.py
- accepted
- test_plan_test_paths.py
- AI Code Change Agent: High-Level Design
- _approver
- Code graph (Graphify)
- Multi-repository issues
- test_tracing.py
- test_plan_and_implement_hand_the_browser_to_the_tools
- local/main.tf
- main
- gitobj.py
- adf.py
- tests/conftest.py
- Tally
- test_mappings_cli.py
- Any
- Docker debugging
- .execute
- canonical_json
- egress_proxy.py
- workspace_root_label
- test_tool_call_and_tool_result_round_trip_are_recorded_as_bedrock_floci
- test_task_options_snapshot.py
- test_each_job_runs_inside_its_own_job_context
- GitHub setup (personal access tokens)
- build_parser
- _DeliveryExists
- TraceRecorder
- Architecture
- docker/__init__.py
- test_images_and_a_pdf_together_reach_every_turn
- _snap
- How the project works (end to end)
- Jira webhook setup
- TaskOptions
- build_fallback_model
- require_trace_privacy
- ._start
- MultiHub
- test_floci_support.py
- _Port
- test_ambient_aws_profile_and_endpoint_are_ignored
- Python execution and documentation research
- sitecustomize.py
- AI Code Change Agent
- resolve_summary
- CallerIdentityError
- Handler
- test_both_phases_receive_the_validated_attachments_downloaded_once
- test_a_job_claimed_after_stop_is_given_back_with_its_attempt
- AWS deployment readiness
- Rates
- tree_hash
- .sqs
- .handle
- test_the_python_and_browser_runtimes_share_nothing
- FakeSandboxes
- SecretPort
- test_session_deny_args.py
- read
- _FakeApi
- 10. Floci 2.5.0 verification
- 8. Job model: DynamoDB state, SQS delivery, transactional outbox
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-015: DynamoDB, SQS and S3 as the application's persistence
- ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API
- ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- ADR-024: Platform-owned test result capture
- retry_delay_seconds
- test_repository_context_prompt.py
- test_the_port_translates_session_errors_to_fixed_codes_and_closes
- test_a_failed_refresh_never_shrinks_the_known_host_addresses
- test_a_handler_that_swallows_the_shutdown_cancel_is_never_completed
- test_an_overtaken_last_attempt_resumes_the_recorded_attempt
- reference_sources.yaml
- Architecture documentation
- ADR-013-multi-repository-fan-out.md
- ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence
- ADR-019: Live PAT repository resolution
- ADR-022: Same-PR review revisions triggered by a Jira comment
- S2114 deployment readiness report
- JiraRateLimitError
- _in_monitor_thread
- e2e_ready
- Tracker
- bound_log_context
- _Reader
- local/.terraform.lock.hcl
- webhook-ingress/.terraform.lock.hcl
- install-uv-macos.sh
- seccomp_profile.NOTICE.md
- sample_service/README.md
- ai-code-change-agent

## God Nodes (most connected - your core abstractions)
1. `Table` - 257 edges
2. `Settings` - 256 edges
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
- `Optional: investigate a website the issue names` --references--> `browser_login()`  [INFERRED]
  docs/PROJECT-FLOW.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `20. Combined Python + browser boundary review (policy changes)` --references--> `browser_login()`  [INFERRED]
  docs/S2138-DYNAMIC-BROWSER-ARCHITECTURE.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `12.1 Fields` --references--> `search_docs()`  [INFERRED]
  docs/architecture/LLD.md → src/ai_code_change_agent/agents/coding/tools.py

## Import Cycles
- None detected.

## Communities (420 total, 87 thin omitted)

### Community 0 - "typing"
Cohesion: 0.02
Nodes (42): StoryAttachmentNote, StoryBrowserTarget, _as_list(), _requirements(), find_secrets(), SecretFinding, model_supports_attachments(), _utc_now() (+34 more)

### Community 1 - "pathlib"
Cohesion: 0.02
Nodes (70): _install_dependencies(), _uv(), docker(), main(), CandidateError, _inspect(), docker_ready(), gh_check() (+62 more)

### Community 2 - "CodeChangeAttempt"
Cohesion: 0.03
Nodes (41): 6.2 Steps (`orchestration/steps.py`), monitor(), load_verified(), sha256_hex(), store_model(), StoredArtifact, DependencyToolchain, WorkflowPreconditionError (+33 more)

### Community 3 - "CheckKind"
Cohesion: 0.03
Nodes (68): Future worker deployment (proposed, not implemented), ChangeLimits, CleanupResult, TreeManifest, WorkspaceHandle, WorkspaceSpec, BaselineSource, WorkspaceRuntime (+60 more)

### Community 4 - "CheckStatus"
Cohesion: 0.03
Nodes (90): 7.4.1 Pytest plugins, 7.4.2 Outcomes and aggregation, 7.4.3 Repair eligibility and routing, 7.4.4 Jira wording, 7.4.6 Source coverage, 7.4 Validation, Decision, redact_text() (+82 more)

### Community 5 - "validation/test_runner.py"
Cohesion: 0.03
Nodes (75): 7.4.5 Platform test result capture, storable_text(), ApprovedCommand, CommandResult, CommandStatus, ResultCapture, is_test_harness_control(), CommandKind (+67 more)

### Community 6 - "change_store.py"
Cohesion: 0.03
Nodes (50): DynamoChangeUnitOfWork, _task_options(), Clock, SystemClock, decode_decimal(), decode_enum(), decode_int(), decode_json() (+42 more)

### Community 7 - "json"
Cohesion: 0.03
Nodes (53): _part_size(), request_bytes(), _browser_block(), is_protected(), plan_test_path(), validate_relative_path(), build_live_repository_resolver(), redact_sensitive() (+45 more)

### Community 8 - "DependencyPolicyError"
Cohesion: 0.04
Nodes (80): DependencyPreparer, inventory_summary(), PythonDependencyToolchain, failed_inventory(), RepositoryInventory, _scan(), scan_repository(), setup_cfg_declares_dependencies() (+72 more)

### Community 9 - "test_multirepo.py"
Cohesion: 0.05
Nodes (95): MultiRepoBlockedError, ChildStatus, annotations(), declare(), mappings_of(), selected(), artifact_service(), AttemptChanges (+87 more)

### Community 10 - "test_pipeline_floci.py"
Cohesion: 0.03
Nodes (65): build_change_service(), docker(), pytest_collection_modifyitems(), Resources, skip_reason(), KillOnFirstCall, main(), all_s3_objects() (+57 more)

### Community 11 - "test_slice5_security_fixes.py"
Cohesion: 0.03
Nodes (60): 14. Slice 2: the browser runtime (implemented and verified on real Docker), secret_variants(), test_get_and_head_still_work_while_a_grant_is_open(), driver(), _PlaywrightError, Route, test_a_page_cannot_flood_the_model_with_a_giant_title_or_url(), test_a_popup_is_closed_but_the_main_page_is_not() (+52 more)

### Community 12 - "config.py"
Cohesion: 0.03
Nodes (56): 12.2 Cross-field rules (`core/config.py:343-453`), 2.1 Webhook Lambda (`ingress`), open_change_service(), add_mappings_parser(), _default_store(), add_parsers(), _hard_exit(), _reason() (+48 more)

### Community 13 - "test_workspace_limits.py"
Cohesion: 0.03
Nodes (52): WorkspaceDiskSpaceLowError, WorkspaceFileCountError, WorkspaceLimitError, evaluate(), _key(), LimitBreach, measure(), _SpaceArbiter (+44 more)

### Community 14 - "test_coding_agent.py"
Cohesion: 0.06
Nodes (65): main(), AgentRunError, CodingAgent, CodingAgentConfig, _transient(), transient_cause(), png(), call() (+57 more)

### Community 15 - "CodeChangeService"
Cohesion: 0.04
Nodes (38): ChangeUnitOfWork, CodeChangeService, retry_concurrent(), actor_allowed(), _approval_payload(), ApprovalAuthority, format_timestamp(), _mac() (+30 more)

### Community 16 - "FileChange"
Cohesion: 0.06
Nodes (77): Platform test result capture (ADR-024), ChangeOp, FileChange, changeset(), ChangesetDocument, ChangesetFile, Decision, _docker() (+69 more)

### Community 17 - "test_checkpointer_dynamo.py"
Cohesion: 0.03
Nodes (38): Decision, checkpoint_serde(), checkpoint_ttl_seconds(), dynamodb_checkpointer(), use_checkpoint_serde(), build_graph(), checked_thread_id(), GateState (+30 more)

### Community 18 - "DockerWorkspaceRuntime"
Cohesion: 0.05
Nodes (32): authorise_command(), OwnershipReader, ReapPolicy, DockerWorkspaceRuntime, kill(), kill(), _empty_directory(), _ids() (+24 more)

### Community 19 - "Coordinator"
Cohesion: 0.04
Nodes (16): 8.5 Dead jobs: every DEAD path runs the job kind's hook, _blocked_report(), ChildContext, Coordinator, parent_report_id(), UpstreamContract, Child, ContractDoc (+8 more)

### Community 20 - "test_credentials.py"
Cohesion: 0.07
Nodes (74): CredentialError, _host(), load_credentials(), _parse(), _ports(), _text(), code_of(), doc() (+66 more)

### Community 21 - "test_result_capture.py"
Cohesion: 0.06
Nodes (71): attribute(), ChangeFocus, extract_frame(), output(), _remove_frames(), _strip_partial_header(), verify_run(), focus() (+63 more)

### Community 22 - "deploy_webhook_lambda_floci.py"
Cohesion: 0.05
Nodes (50): _code(), delete(), deploy(), DeployError, Deployment, _ensure_api(), _ensure_function(), _ensure_role() (+42 more)

### Community 23 - "ProcessResult"
Cohesion: 0.07
Nodes (64): ProcessResult, honest_response(), launcher_module(), payload(), FakeRunner, test_a_validation_command_growing_past_the_limit_is_killed_by_name(), run(), slow_fill() (+56 more)

### Community 24 - "LocalFilesystemArtifactStore"
Cohesion: 0.05
Nodes (51): ArtifactStorageError, find_repository_root(), ensure_private_root(), _refuse(), storage_root_diagnostic(), LocalFilesystemArtifactStore, _private_dir(), _read_file() (+43 more)

### Community 25 - "test_lambda_handler.py"
Cohesion: 0.08
Nodes (68): reset(), WebhookHandler, test_a_signed_webhook_is_one_dynamodb_transaction(), http_api_event(), body_bytes(), headers(), payload(), call() (+60 more)

### Community 26 - "inventory.py"
Cohesion: 0.05
Nodes (22): compact_inventory(), ExcludedPath, _Facts, InventoryNotice, InventoryReader, _join(), load_ini(), _load_json() (+14 more)

### Community 27 - "Rejection"
Cohesion: 0.05
Nodes (62): AttachmentInput, _note(), Budget, Candidate, check_content(), check_metadata(), context_budget_reason(), fits() (+54 more)

### Community 28 - "test_agent_tools.py"
Cohesion: 0.06
Nodes (70): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+62 more)

### Community 29 - "test_job_queue_dynamo.py"
Cohesion: 0.06
Nodes (48): JobStatus, _empty_bucket(), resources(), worker_settings(), item(), job_id_of(), make(), messages() (+40 more)

### Community 30 - "test_login_adapter.py"
Cohesion: 0.08
Nodes (66): BrowserEvidenceContext, BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession, new_scope(), opened() (+58 more)

### Community 31 - "Table"
Cohesion: 0.06
Nodes (62): Table, attempt_at_plan_approval(), calls(), collection(), seed_request(), service(), StepClock, test_a_base_commit_change_is_refused() (+54 more)

### Community 32 - "test_session.py"
Cohesion: 0.07
Nodes (59): BrowserLimits, BrowserSessionError, test_a_network_listing_failure_fails_the_session_closed(), test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash(), test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy(), test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails(), test_session_ids_are_96_bits_and_tmpfs_is_nodev(), test_the_session_passes_only_this_jobs_targets_to_the_proxy_container() (+51 more)

### Community 33 - "Rig"
Cohesion: 0.05
Nodes (45): StepDependencies, TransientStepError, recovery_for(), RetryQueue, worker_for(), Rig, automatic_rig(), failing_validation() (+37 more)

### Community 34 - "keys.py"
Cohesion: 0.07
Nodes (50): approval_delete_statements(), delete_item_permitted(), encode_uuid(), DynamoJiraReportStore, _Refused, active_attempt_guard(), agent_thread(), approval() (+42 more)

### Community 35 - "GitHubTokenAuth"
Cohesion: 0.05
Nodes (31): _document(), run_github(), _text(), _verify(), _verify_owners(), build_github_credentials(), GitHubAuthError, GitHubCredentials (+23 more)

### Community 36 - "test_dependency_preparer.py"
Cohesion: 0.07
Nodes (54): WheelVerification, PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), value_after() (+46 more)

### Community 37 - "make_rig"
Cohesion: 0.07
Nodes (50): complete_plan_scope(), FakeReporter, make_rig(), _container(), durable(), FakePreparer, jira_reports(), kinds() (+42 more)

### Community 38 - "httpx"
Cohesion: 0.07
Nodes (53): requests_left(), pat_auth(), single_owner(), body(), _connect(), _no_sleep(), no_wait_policy(), resolve() (+45 more)

### Community 39 - "JobFailedError"
Cohesion: 0.08
Nodes (37): JobFailedError, IntakeHandler, test_a_refused_intake_leaves_the_request_item_blocked(), live_resolver(), RepositoryJira, FakeMappings, UnregisteredRepositoryJira, test_a_refusal_whose_request_got_an_attempt_meanwhile_posts_nothing() (+29 more)

### Community 40 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (52): _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options(), Profile (+44 more)

### Community 41 - "ListBaseline"
Cohesion: 0.06
Nodes (54): claimed(), JobClaim, WorkspaceStatus, baseline(), created(), ListBaseline, spec(), test_a_bundle_under_the_root_is_mounted_read_only_for_validation() (+46 more)

### Community 42 - "MemoryChanges"
Cohesion: 0.07
Nodes (37): 5.6 Job kinds, AttemptRecovery, _uuid(), MemoryChanges, assigned(), LosingRaces, Sleeps, test_a_lost_race_reruns_start_attempt_in_a_new_unit_of_work() (+29 more)

### Community 43 - "DynamoSqsJobQueue"
Cohesion: 0.07
Nodes (19): encode_timestamp(), _code(), _Duplicate, DynamoSqsJobQueue, _ids(), _owned_by(), _Stale, _stale() (+11 more)

### Community 44 - "uuid"
Cohesion: 0.06
Nodes (37): _docker(), _image(), proxy(), cli(), _job(), _delete_bucket(), _delete_queues(), _delete_tables() (+29 more)

### Community 45 - "test_token_estimate.py"
Cohesion: 0.04
Nodes (34): count_tokens(), media_block(), media_tokens(), summarization_token_counter(), _dictionary_top_level(), estimated_tokens(), image_size(), image_tokens() (+26 more)

### Community 46 - "ParentStatus"
Cohesion: 0.09
Nodes (35): 11.5 Multi-repository parent and child, ParentStatus, parent(), _child(), _child_values(), DynamoMultiRepoStore, _in(), _opt_str() (+27 more)

### Community 47 - "test_dependency_inventory.py"
Cohesion: 0.08
Nodes (62): LockfileRecord, ManifestRecord, _bytes(), _codes(), _config(), _dump(), _excluded(), inventory_dependency_files() (+54 more)

### Community 48 - "run_launcher"
Cohesion: 0.08
Nodes (57): LauncherRun, run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away(), test_a_test_error_is_recorded_as_error() (+49 more)

### Community 49 - "test_outcome_classification.py"
Cohesion: 0.08
Nodes (63): _artifacts(), chk(), classify_captured(), classify_run(), _old_report(), rec(), _records(), _result() (+55 more)

### Community 50 - "receive.py"
Cohesion: 0.06
Nodes (46): 3.1 Webhook verification (Lambda), 3.3 Intake job (`code_change.intake`), 3. Jira intake, adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor (+38 more)

### Community 51 - "test_reference_fetcher.py"
Cohesion: 0.05
Nodes (35): address_is_public(), HttpReferenceFetcher, _resolve(), _Text, fetcher(), html_to_text(), ok(), test_a_configured_redirect_limit_is_honoured() (+27 more)

### Community 52 - "BaselineError"
Cohesion: 0.07
Nodes (23): ProviderRepository, VerifiedBaseline, BaselineError, BaselineFile, VerifiedBaselineSource, _Entry, _forbidden_code(), GitHubBaselineReader (+15 more)

### Community 53 - "browser/test_evidence.py"
Cohesion: 0.07
Nodes (54): BrowserEvidenceSink, _check_pixel_stream(), _check_png(), _chunk_length_ok(), EvidenceStoreError, _one_line(), safe_page_url(), safe_title() (+46 more)

### Community 54 - "test_browser_e2e_local.py"
Cohesion: 0.09
Nodes (44): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), _requirements(), rig_with(), run_agent() (+36 more)

### Community 55 - "test_baseline_reader.py"
Cohesion: 0.09
Nodes (56): blob_bytes(), git(), reader_rig(), ReaderRig, add_member(), run(), copy_all(), run() (+48 more)

### Community 56 - "Outcome"
Cohesion: 0.09
Nodes (41): 3.2 Dedupe and enqueue (one transaction), DeliveryIdReused, Outcome, PersistenceError, ProcessingStatus, ReceivedDelivery, _comment_taken(), _delivery_exists() (+33 more)

### Community 57 - "ArtifactKind"
Cohesion: 0.06
Nodes (24): ArtifactIntegrityError, ArtifactKind, _mapped(), S3ArtifactStore, S3StorageError, _keys(), test_a_missing_bucket_maps_to_a_fixed_storage_error(), test_a_second_put_under_the_same_id_is_refused_and_keeps_the_original() (+16 more)

### Community 58 - "ReviseHandler"
Cohesion: 0.07
Nodes (11): 6.2.1 Review revision job (`code_change.revise`, ADR-022), CommentReader, PullRequestReader, RevisionStore, can_transition(), Revision, RevisionRejection, RevisionStatus (+3 more)

### Community 59 - "ChangeConflictError"
Cohesion: 0.06
Nodes (29): 5.1 Unit of work, ChangeConflictError, ConcurrentModificationError, _approval(), _attempt(), _attempt_refused(), failure(), DynamoChangeStore (+21 more)

### Community 60 - "Settings"
Cohesion: 0.05
Nodes (16): 6.1 Approval gates, _load_settings(), build_sandbox_manager(), _create_checkout_storage_parent(), _local_endpoint(), repository_root(), resolve_path_setting(), Settings (+8 more)

### Community 61 - "ApprovalGate"
Cohesion: 0.07
Nodes (34): InvalidTransitionError, ApprovalDecision, ApprovalGate, attempt(), test_a_rejection_may_carry_a_bounded_single_line_reason(), test_a_repair_records_its_evidence_and_later_transitions_keep_it(), test_a_working_attempt_may_end_blocked_and_blocked_is_terminal(), test_agent_usage_adds_up_and_stops_at_a_terminal_attempt() (+26 more)

### Community 62 - "MonkeyPatch"
Cohesion: 0.06
Nodes (31): _ExecutorCostQuery, FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue() (+23 more)

### Community 63 - "workspaces/errors.py"
Cohesion: 0.05
Nodes (29): 7.7 Workspace limits, meta.json and the reaper, CommandBlockedError, InvalidChangeError, ProtectedPathError, UnsafePathError, UnsupportedEntryError, WorkspaceError, WorkspaceExistsError (+21 more)

### Community 64 - "ArtifactScope"
Cohesion: 0.11
Nodes (42): ArtifactScope, ArtifactService, encrypted_pdf(), objstm_pdf(), pdf(), artifacts(), att(), collector() (+34 more)

### Community 65 - "Any"
Cohesion: 0.05
Nodes (30): issue_status(), main(), _Artifacts, healthy(), test_dry_run_prints_the_summary_and_sends_nothing(), test_malformed_key_is_refused_before_anything_else(), _post(), _status_stores() (+22 more)

### Community 66 - "DestinationPolicy"
Cohesion: 0.06
Nodes (33): _browser_policy(), canonical_host(), DestinationPolicy, _embedded_ipv4(), endpoint_denials(), is_private(), parse_ip(), parse_legacy_ipv4() (+25 more)

### Community 67 - "CommandPolicy"
Cohesion: 0.06
Nodes (21): 7.8 Execution adapters, WorkspaceRuntimeError, CommandPolicy, bad(), ToolchainPolicy, Finding, _stale_image(), sandbox_run_argv() (+13 more)

### Community 68 - "test_workspace_reaper.py"
Cohesion: 0.08
Nodes (38): JobLease, decide(), Evidence, LeaseState, OwnerState, ReapDecision, Attempts, Clock (+30 more)

### Community 69 - "test_owner_preflight.py"
Cohesion: 0.06
Nodes (34): declarations_of(), DeclarationError, declarations_for(), dependency_order(), safe_detail(), Hub, repo(), test_the_live_check_uses_each_owners_own_token_and_refuses_an_unknown_owner() (+26 more)

### Community 70 - "DynamoUnitOfWork"
Cohesion: 0.06
Nodes (17): 4.1 Tables, 4.2 Index usage, 4.4 Conditional writes, `row_version` and transactions, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, _and() (+9 more)

### Community 71 - "DockerDependencyPreparer"
Cohesion: 0.06
Nodes (16): Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Supply chain, Workspace cleanup is a different mechanism, DependencyBundle, LockedPackage (+8 more)

### Community 72 - "test_run_issue.py"
Cohesion: 0.11
Nodes (43): attachment_preview(), check_environment(), preflight(), test_run_issue_preflight_prints_the_live_fix_without_registering(), _adf(), _denied(), _failed(), _Fleet (+35 more)

### Community 73 - "publish_rig"
Cohesion: 0.09
Nodes (46): DeliveryTarget, Fault, publish_rig(), base_request(), NoNetwork, posts(), publisher(), target() (+38 more)

### Community 74 - "BrowserSession"
Cohesion: 0.11
Nodes (41): BrowserCommandError, BrowserSession, connect_via_proxy(), exec_in(), _hits(), _login(), proxy_log(), _requirements() (+33 more)

### Community 75 - "AttachmentCollector"
Cohesion: 0.06
Nodes (24): ScopedArtifacts, AttachmentBundle, AttachmentCollector, AttachmentNote, _list(), _records(), attachment_report_section(), _shown_type() (+16 more)

### Community 76 - "test_proxy.py"
Cohesion: 0.09
Nodes (37): fake_dns(), fetch(), get(), ok(), started(), test_a_request_before_the_first_lookup_completes_is_refused(), blocked(), test_an_ordinary_destination_works_once_ready() (+29 more)

### Community 77 - "test_source_coverage.py"
Cohesion: 0.11
Nodes (43): coverage(), delete(), mod(), new(), passing(), run(), plan(), test_a_changed_module_imported_by_a_passing_test_passes() (+35 more)

### Community 78 - "ArtifactMeta"
Cohesion: 0.08
Nodes (9): ArtifactMeta, ArtifactStore, _prefix(), S3Backdoor, TestS3StoreContract, ArtifactBackdoor, ArtifactStoreContract, FailingArtifacts (+1 more)

### Community 79 - "CodeChangeRequest"
Cohesion: 0.05
Nodes (8): AttemptListing, ChangeStore, CodeChangeRequest, _listing(), MemoryChangeStore, MemoryChangeUow, _State, lost()

### Community 80 - "test_jira_webhook_simulator.py"
Cohesion: 0.07
Nodes (31): build_event(), check_story(), describe_response(), fetch_issue(), main(), printable(), RefusedError, require_loopback() (+23 more)

### Community 81 - "DeliveryError"
Cohesion: 0.12
Nodes (15): 8. GitHub integration, DeliveryError, DeliveryReceipt, DeliveryRequest, DeliveryStep, PullRequestState, blob_sha(), _Api (+7 more)

### Community 82 - "pytest"
Cohesion: 0.09
Nodes (43): discover_repository_dependencies(), discover_dependencies_from_files(), test_a_refused_workspace_root_names_the_setting_in_the_diagnostic(), Colour, test_decimals_are_plain_strings(), test_json_documents_over_300_kb_are_refused_with_a_domain_error(), test_json_is_compact_and_keeps_key_order_and_unicode(), test_malformed_timestamps_are_corrupt() (+35 more)

### Community 83 - "test_revision_slots.py"
Cohesion: 0.09
Nodes (40): before_start(), start(), _crash_naming_the_attempt(), _overlapped(), start_attempt(), _set(), test_a_change_before_the_agent_starts_runs_no_model_and_spends_no_slot(), test_a_crash_before_the_record_names_its_attempt_adopts_that_attempt() (+32 more)

### Community 84 - "delivered"
Cohesion: 0.09
Nodes (41): FakePullRequests, delivered(), paused_at_final(), test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused(), test_a_comment_whose_author_differs_from_the_signed_event_is_refused(), test_a_crash_after_the_attempt_started_resumes_it_and_never_starts_another(), test_a_dead_job_after_the_attempt_started_ends_and_reports_it() (+33 more)

### Community 85 - "ImplementationPlan"
Cohesion: 0.07
Nodes (25): 4.7 Checkpoints and S3 offload, 9.4 Configuration (approved), AgentRunUsage, StoryContext, ImplementationPlan, ImplementationReport, PlannedChange, Agent (+17 more)

### Community 86 - "test_lambda_package.py"
Cohesion: 0.07
Nodes (34): application_files(), archive_contents(), build_package(), check_no_secret_names(), collect_site_files(), main(), module_closure(), PackageError (+26 more)

### Community 87 - "targets.py"
Cohesion: 0.09
Nodes (42): valid_host_name(), BrowserTarget, _canonical_target_host(), extract_targets(), _label_before(), normalize_url(), NormalizedUrl, Outcome (+34 more)

### Community 88 - "test_pytest_env.py"
Cohesion: 0.10
Nodes (35): pytest_env(), _release(), container_env(), launcher_argv(), PythonContainerToolchain, runs_pytest(), install(), addopts() (+27 more)

### Community 89 - "test_release_manifest.py"
Cohesion: 0.09
Nodes (31): _load(), load_browser_release_manifest(), load_release_manifest(), ManifestError, _no_duplicates(), test_a_missing_browser_manifest_is_refused(), test_a_valid_browser_manifest_names_the_reference_and_the_runtime_versions(), test_every_browser_manifest_field_is_validated() (+23 more)

### Community 90 - "make_client"
Cohesion: 0.08
Nodes (31): jira_reader(), make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected() (+23 more)

### Community 91 - "RepositoryProfile"
Cohesion: 0.06
Nodes (25): 7.1 Image, 7.2 Agent sandbox (one per phase), 7.3 Workspace baseline (no git clone), 7.5 Dependency provisioning and egress proxy, 7.6 Cleanup, 7. Docker execution, Behaviour before this ADR (C2), ProfileReader (+17 more)

### Community 92 - "test_llm_provider.py"
Cohesion: 0.09
Nodes (33): require_worker_environment(), _build(), build_chat_model(), _floci_bedrock(), bedrock(), floci_bedrock(), s(), test_an_empty_bedrock_endpoint_means_real_bedrock() (+25 more)

### Community 93 - "MetadataVerifier"
Cohesion: 0.08
Nodes (28): attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier, published_hashes(), trust_context(), fetcher(), json_page() (+20 more)

### Community 94 - "test_revision_dynamo.py"
Cohesion: 0.10
Nodes (31): 4.3 Entities and key patterns, revision_id_for(), revision(), revision_slot(), DynamoRevisionStore, _SlotRefused, by_entity(), delivered_attempt() (+23 more)

### Community 95 - "ReferenceRefusedError"
Cohesion: 0.09
Nodes (36): ReferenceRefusedError, host_allowed(), _hosts(), load_reference_sources(), normalize_host(), ReferenceSources, test_a_refusal_code_with_a_newline_or_spaces_is_sanitised(), fetch() (+28 more)

### Community 96 - "test_review_fixes.py"
Cohesion: 0.08
Nodes (33): _body_length(), parse_request(), artifacts(), big(), Captures, chunk(), crafted_png(), png_code() (+25 more)

### Community 97 - "test_result_capture_fix_wave2.py"
Cohesion: 0.11
Nodes (38): id_hashes(), _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check() (+30 more)

### Community 98 - "source_coverage.py"
Cohesion: 0.08
Nodes (25): _python_tree(), _ancestors(), _beside(), classify(), _computed_import(), evaluate(), Evidence, import_targets() (+17 more)

### Community 99 - "env_contract.py"
Cohesion: 0.09
Nodes (21): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+13 more)

### Community 100 - "JiraIssue"
Cohesion: 0.08
Nodes (17): JiraAttachment, JiraIssue, JiraProject, JiraRichText, JiraUser, _Model, JiraIssueReader, FakeComments (+9 more)

### Community 101 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 102 - "CredentialStore"
Cohesion: 0.07
Nodes (13): 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), Credential, CredentialStore, DockerBrowserProvider, LoginAttempts, _origin(), SessionPort, FakeSession (+5 more)

### Community 103 - "Job"
Cohesion: 0.10
Nodes (31): Job, _dead(), job(), _ok(), _retry(), _slow(), test_a_claimed_job_is_logged_with_its_attempt_and_never_its_payload(), test_a_jira_rate_limit_carries_its_retry_after_into_the_queue() (+23 more)

### Community 104 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (40): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+32 more)

### Community 105 - ".build"
Cohesion: 0.07
Nodes (22): 6.4 The Deep Agent, 6.5 Model providers, 6.7 Tracing, 6. Agent orchestration, Failure policy, Known live-provider limits (not verified live), Multimodal Jira attachments (design), Not in scope (+14 more)

### Community 106 - "RepositoryTarget"
Cohesion: 0.08
Nodes (19): ADR-020: Repository registry removed, Consequences, Context, Decision, check_repositories(), RepositoryAccess, live_guidance(), _failed() (+11 more)

### Community 107 - "test_delivery_evidence.py"
Cohesion: 0.10
Nodes (36): captured(), answer(), honest(), runs_tests(), answer(), on_run(), run(), automatic() (+28 more)

### Community 108 - "planning_task"
Cohesion: 0.08
Nodes (32): 7.4.7 Jira task options and unvalidated delivery, MultiRepoBrief, _attachments_text(), _forbids_tests(), implementation_system(), implementation_task(), _multi_repo_block(), _options_block() (+24 more)

### Community 109 - "with"
Cohesion: 0.05
Nodes (45): concurrency, cancel-in-progress, group, defaults, run, ACCA_IMAGE_PIN_SOURCE, BUILDX_NO_DEFAULT_ATTESTATIONS, GITHUB_TOKEN (+37 more)

### Community 110 - "with"
Cohesion: 0.05
Nodes (45): concurrency, cancel-in-progress, group, defaults, run, ACCA_IMAGE_PIN_SOURCE, BUILDX_NO_DEFAULT_ATTESTATIONS, GITHUB_TOKEN (+37 more)

### Community 111 - "TaskOption"
Cohesion: 0.11
Nodes (33): TaskOption, changeset_violations(), is_test_path(), plan_violations(), TaskOptionViolation, _cases(), change(), test_a_long_chain_of_names_stays_fast() (+25 more)

### Community 112 - "test_execution_adapters.py"
Cohesion: 0.13
Nodes (29): ChecksBlocked, python_profile(), bound_tests(), check(), Counting, engine_run(), FakeChecks, passed_test() (+21 more)

### Community 113 - "test_multimodal_tool_result.py"
Cohesion: 0.08
Nodes (14): _bedrock(), test_bedrock_converse_request_with_every_image_format_and_a_pdf_passes_validation(), test_bedrock_text_only_request_is_unchanged(), test_inference_profile_ids_are_multimodal(), test_the_converse_validator_rejects_an_invalid_document_block(), _validate(), images_of(), run_plan() (+6 more)

### Community 114 - "FakeDriver"
Cohesion: 0.14
Nodes (26): FakeDriver, one(), req(), run(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered(), test_driver_errors_keep_their_code() (+18 more)

### Community 115 - "s3_artifacts.py"
Cohesion: 0.08
Nodes (19): ArtifactNotFoundError, decode_meta(), encode_meta(), _error_code(), list_keys(), put_if_absent(), read_bounded(), S3ObjectExists (+11 more)

### Community 116 - "mapper.py"
Cohesion: 0.11
Nodes (33): JiraCustomField, _custom_field(), _is_option(), map_attachments(), map_issue(), map_project(), map_user(), _name() (+25 more)

### Community 117 - "JiraResponseError"
Cohesion: 0.10
Nodes (24): Flow, JiraInvalidIssueReferenceError, JiraResponseError, JiraComment, JiraCommentList, JiraCloudIssueReader, fetch(), comment_page_items() (+16 more)

### Community 118 - "frame_untrusted"
Cohesion: 0.07
Nodes (19): render(), lines(), render(), build_reference_tool(), fetch_reference(), build_search_tool(), frame_untrusted(), one_line() (+11 more)

### Community 119 - "DynamoRepositoryMappingStore"
Cohesion: 0.13
Nodes (21): _run(), run_mappings(), RepositoryMapping, DynamoRepositoryMappingStore, MappingExistsError, _MappingKey, MappingNotFoundError, _now() (+13 more)

### Community 120 - "PlaywrightDriver"
Cohesion: 0.09
Nodes (5): redact(), PlaywrightDriver, RunnerError, test_a_header_value_is_reduced_to_a_plain_code(), test_the_proxy_refusal_headers_become_clear_errors()

### Community 121 - "ResumeHandler"
Cohesion: 0.06
Nodes (13): 6.1 LangGraph workflow graph, ChildHandler, intake_report_id(), _not_started(), _record(), _repository_text(), ResumeHandler, _retries_exhausted_text() (+5 more)

### Community 122 - "aws_lambda_function.webhook"
Cohesion: 0.10
Nodes (38): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role.webhook, aws_lambda_function.webhook (+30 more)

### Community 123 - "test_collector.py"
Cohesion: 0.13
Nodes (24): artifacts(), _att(), _Broken, _collector(), _issue(), _Reader, scope(), test_a_blob_that_cannot_be_fetched_again_is_reported_not_retried_forever() (+16 more)

### Community 124 - "test_execution_image.py"
Cohesion: 0.10
Nodes (24): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_context_is_only_dockerfile_and_requirements() (+16 more)

### Community 125 - "recorded_prs"
Cohesion: 0.11
Nodes (25): draft_pr_lines(), final_lines(), Plan, recorded_prs(), RecordedPr, run(), Snapshot, snapshot() (+17 more)

### Community 126 - "test_blocked_validation.py"
Cohesion: 0.11
Nodes (23): DeliveryManifest, assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), rig_with() (+15 more)

### Community 127 - "test_makefile.py"
Cohesion: 0.13
Nodes (30): _cli(), _parsed(), _phony(), _recipe(), _repo_make(), _targets(), test_acceptance_cleans_up_on_any_exit(), test_approval_key_prints_a_new_key_and_writes_nothing() (+22 more)

### Community 128 - "test_settings.py"
Cohesion: 0.11
Nodes (31): s(), test_a_deployed_worker_or_cli_loads_without_the_webhook_keys(), test_a_removed_write_switch_left_in_an_old_env_file_is_ignored(), test_aws_defaults_name_the_local_resources(), test_aws_resource_names_are_validated(), test_aws_settings_use_only_acca_names(), test_configured_github_outside_development_and_test_requires_a_manual_final_gate(), test_cost_settings_are_read_from_the_environment() (+23 more)

### Community 129 - "score.py"
Cohesion: 0.13
Nodes (28): _junit(), _terraform(), GateResult, GateSpec, _block(), blocked(), Case, _file_of() (+20 more)

### Community 130 - "search_docs"
Cohesion: 0.05
Nodes (36): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants, Amendments (2026-11-25, owner-approved), Architecture decisions (owner-approved 2026-11-25), Execution adapters (2026-12-09) (+28 more)

### Community 131 - "safety.py"
Cohesion: 0.13
Nodes (24): GitInfo, credentials_are_dummy(), _git(), inspect_safety(), _load(), _place(), _primary(), read_git() (+16 more)

### Community 132 - "Worker"
Cohesion: 0.11
Nodes (8): _cancelled_by(), _code(), _correlation_ids(), _lost(), Worker, test_a_dead_hook_cut_off_by_the_maintenance_budget_counts_as_a_failure(), test_the_dispatcher_relays_on_its_interval_and_sweeps_on_its_own(), test_worker_shutdown_with_a_hung_heartbeat_stops_cleanly()

### Community 133 - "ReportState"
Cohesion: 0.08
Nodes (24): ReportRetryableError, ResolutionRetryableError, ReportState, parent_report_dead(), CommentResult, ParentReportHandler, finished_parent(), Reporter (+16 more)

### Community 134 - "test_release_enforcement.py"
Cohesion: 0.14
Nodes (22): execution_adapters(), _ImageManifest, ReleaseManifest, test_the_composition_image_map_is_python_only(), _fresh_manifest_cache(), _manifest(), _no_manifest(), Probe (+14 more)

### Community 136 - "test_reference_search.py"
Cohesion: 0.11
Nodes (21): SearchHit, AnthropicDocumentSearch, _secondary(), FakeMessages, FakeSearcher, provider(), result_block(), test_a_billed_search_error_is_recorded_and_refused_to_the_agent() (+13 more)

### Community 137 - "test_slice4_config.py"
Cohesion: 0.14
Nodes (28): build_browser_provider(), settings(), test_browser_is_off_by_default_and_has_no_website_allowlist(), test_owner_additions_reach_the_policy_and_the_provider(), clean_environment(), settings(), test_a_credentials_file_with_wrong_permissions_stops_start_up(), test_a_credentials_path_with_dotdot_is_refused() (+20 more)

### Community 138 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (26): classify_resolver_failure(), corporate_ca_certificates(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer() (+18 more)

### Community 139 - "test_browser_image_release_workflow.py"
Cohesion: 0.07
Nodes (19): test_compose_pins_the_console_to_loopback(), _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux(), test_the_evidence_is_kept_even_when_a_step_fails() (+11 more)

### Community 140 - "2.2 Worker (`worker_app`, `composition.py:517-664`)"
Cohesion: 0.08
Nodes (15): 15. Known code findings, 2.2 Worker (`worker_app`, `composition.py:517-664`), 6.6 Cost ledger and budget, Capture, Persistence and idempotency, Runaway-cost guards (any model), BudgetGuard, stage_of() (+7 more)

### Community 141 - "test_browser_release.py"
Cohesion: 0.15
Nodes (24): 19. Browser image release identity (implemented; approval pending until a manifest is committed), _browser_image(), _browser_manifest(), require_browser_image(), _require_browser_reference(), BrowserReleaseManifest, _fresh_cache(), _image_of() (+16 more)

### Community 142 - "pipeline.py"
Cohesion: 0.12
Nodes (17): AcceptanceCommandError, AcceptanceError, CommandResult, checkbox_state(), document_hashes(), _cases(), CommandRunner, _commands() (+9 more)

### Community 143 - "CommentJira"
Cohesion: 0.14
Nodes (25): marker(), report_text(), ReportState, CommentJira, Rig, test_a_200_posts_once_with_the_marker_and_settles_posted(), test_a_429_waits_retry_after_then_posts_after_checking_for_the_marker(), test_a_comment_by_someone_else_carrying_the_marker_does_not_suppress_the_report() (+17 more)

### Community 144 - "RepositorySelectionError"
Cohesion: 0.09
Nodes (15): reference_key(), normalise_keyword(), parse_declaration(), _reference(), _text(), exact_reference(), parse_reference(), RepositoryReference (+7 more)

### Community 145 - "._call"
Cohesion: 0.11
Nodes (8): resolve_failure(), transport_error(), deserialize_item(), expression_args(), _failure_args(), _single(), on_condition(), on_condition()

### Community 146 - "json_response"
Cohesion: 0.16
Nodes (30): comment_payload(), comments_page(), json_response(), user(), _reader(), test_bad_comment_page_shape(), test_comment_total_cap_marks_truncation(), handler() (+22 more)

### Community 147 - "task_message"
Cohesion: 0.08
Nodes (16): _is_bad_request(), _is_request_too_large(), request_size(), task_message(), StoryAttachment, test_request_size_counts_the_base64_text_and_text_only_is_never_checked(), test_a_story_without_attachments_has_no_attachment_section(), test_attachments_become_image_and_file_blocks_after_the_text() (+8 more)

### Community 148 - "PriceTable"
Cohesion: 0.10
Nodes (13): bedrock_base_model(), CallCost, ModelPricing, PriceTable, TokenUsage, build_price_table(), test_bedrock_usage_and_ids_are_understood(), test_haiku_long_prompt_pricing_counts_cache_reads_and_writes_in_the_prompt() (+5 more)

### Community 149 - "unit/test_composition.py"
Cohesion: 0.10
Nodes (19): note_manual_final_approval(), describe(), floci_settings(), stub_tables(), test_a_failing_workspace_reaper_does_not_abort_worker_startup(), test_every_builder_wires_dynamodb_sqs_and_s3_from_aws_clients(), test_intake_builds_the_dynamodb_webhook_repository_and_no_sqs_or_s3_client(), test_startup_warns_when_automatic_mode_cannot_approve_final() (+11 more)

### Community 150 - "test_image_identity.py"
Cohesion: 0.09
Nodes (20): _has_digest(), image_identity_state(), Docker, _settings(), test_a_different_image_id_is_a_mismatch(), test_a_digest_reference_must_be_among_the_local_image_repo_digests(), test_a_matching_image_id_is_verified_by_inspecting_the_id_itself(), test_a_null_repo_digest_list_is_an_empty_list_not_a_mismatch_for_an_id_pin() (+12 more)

### Community 151 - "reaper.py"
Cohesion: 0.08
Nodes (19): CostQuery, JobLeaseReader, AttemptStatusReader, quarantine_removable(), ServiceAttemptStatus, StoreOwnershipReader, build_coordinator(), build_workspace_reaper() (+11 more)

### Community 152 - "test_stored_target.py"
Cohesion: 0.11
Nodes (23): ArtifactIntegrityError, AutomaticDecisionDoc, DeliveryResultDoc, DependencyLockDoc, JiraReportDoc, StubReader, corrupt(), RefusingPublisher (+15 more)

### Community 153 - "AttemptStatus"
Cohesion: 0.15
Nodes (25): AttemptStatus, latest_report(), OptionsJira, ran_tests(), rig_with(), run(), test_a_plan_that_would_violate_a_file_option_is_refused_by_the_plan_policy(), test_a_revision_asking_to_skip_validation_is_blocked_without_spending_a_slot() (+17 more)

### Community 154 - "test_intake_resolution.py"
Cohesion: 0.15
Nodes (19): repo_state(), ScriptedAccess, mapping_item(), Intake, repositories(), test_a_damaged_stored_snapshot_is_refused_once_and_never_re_resolved(), test_a_duplicate_delivery_reuses_the_attempt(), test_a_multi_repository_story_stores_the_snapshot_after_the_preflight() (+11 more)

### Community 155 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 156 - "jira/errors.py"
Cohesion: 0.08
Nodes (15): JiraAuthenticationError, JiraIntegrationError, JiraIssueNotFoundError, JiraPermissionError, JiraTimeoutError, wrapper(), retry_delay(), build_jira_reader() (+7 more)

### Community 157 - "artifacts/service.py"
Cohesion: 0.10
Nodes (17): ArtifactError, ArtifactRedactionError, ArtifactSecretError, ArtifactTooLargeError, prepare_for_storage(), test_the_per_attempt_quota_applies_through_the_service(), service(), test_artifacts_that_are_hashed_and_applied_are_refused_never_altered() (+9 more)

### Community 158 - "test_workflow_browser.py"
Cohesion: 0.16
Nodes (24): FakeProvider, rig_for(), status(), test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result(), test_a_labelled_target_gets_one_fresh_session_per_phase_run(), test_a_phase_timeout_still_closes_the_session() (+16 more)

### Community 159 - "ConfigurationError"
Cohesion: 0.10
Nodes (22): 7.8.1 Sandbox acceptance and execution image identity, build_dependency_preparer(), commit_identity(), dependency_root(), _image(), _release_enforced(), _release_manifest(), require_execution_image() (+14 more)

### Community 160 - "build_browser_tools"
Cohesion: 0.13
Nodes (27): 15. Slice 3: agent tools, Story targets and worker wiring (implemented), 7. Agent tools (smallest surface), allowed_origins(), build_browser_tools(), browser_click(), browser_console(), browser_fill(), browser_login() (+19 more)

### Community 161 - "test_publisher_revision.py"
Cohesion: 0.14
Nodes (20): DeliveryOutcome, PublishRig, commits(), test_first_delivery_and_revision_commit_as_the_configured_identity(), test_two_repositories_are_committed_as_the_same_identity(), who(), delivered(), revision_request() (+12 more)

### Community 162 - "AttemptPointers"
Cohesion: 0.10
Nodes (18): AttemptPointers, _AlreadyRecorded, DynamoUsageStore, _order(), test_the_pointer_cache_is_bounded(), all_items(), call(), count_calls() (+10 more)

### Community 163 - "test_costs.py"
Cohesion: 0.15
Nodes (19): anthropic_message(), _error_response(), handler(), MemoryQuery, MemoryStore, result(), _scenario(), test_a_failed_call_without_streamed_usage_is_unknown_and_adds_nothing_known() (+11 more)

### Community 164 - "DockerSandbox"
Cohesion: 0.07
Nodes (10): Revision slots (2026-12-08), Compatibility test, Review revisions (ADR-022), _single_agent_profile(), _without(), BrowserPort, DockerSandbox, start() (+2 more)

### Community 165 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 166 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 167 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 168 - "test_resolver_tls_docker.py"
Cohesion: 0.12
Nodes (15): EgressViaTestNetwork, Index, Pki, _preparer(), RecordingRunner, _request(), _requirements(), _run() (+7 more)

### Community 169 - "test_delivery_eligibility.py"
Cohesion: 0.20
Nodes (25): _evidence(), passed(), refusals(), _runner(), test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(), test_a_legacy_report_is_refused_first_as_missing_evidence(), test_a_legacy_report_without_evidence_is_never_deliverable(), test_a_no_tests_option_requires_a_passed_task_options_check() (+17 more)

### Community 170 - "task_options_rules.py"
Cohesion: 0.12
Nodes (16): _added_cases(), _argvalues(), _bindings(), _bindings_by_name(), _case_sets(), add(), visit(), _collect() (+8 more)

### Community 171 - "linux-sandbox-acceptance.yml"
Cohesion: 0.06
Nodes (30): runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run (+22 more)

### Community 172 - "Any"
Cohesion: 0.10
Nodes (11): _error(), _handle(), _line(), log(), run(), _send(), serve(), _stdin_reader() (+3 more)

### Community 173 - "test_linux_sandbox_acceptance.py"
Cohesion: 0.19
Nodes (22): Box, box(), _dependency_argv(), _docker(), finish(), _record(), same_path(), started() (+14 more)

### Community 174 - "test_paths_fs_policy.py"
Cohesion: 0.11
Nodes (19): DirectoryBaseline, base(), cmd(), profile(), test_a_command_id_that_is_not_in_the_profile_is_blocked(), test_a_fifo_in_a_tree_never_blocks_a_read_or_a_write(), test_a_profile_command_becomes_an_approved_command(), test_create_never_overwrites_and_modify_needs_an_existing_file() (+11 more)

### Community 175 - "test_env_scripts.py"
Cohesion: 0.25
Nodes (24): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments(), test_apply_is_idempotent() (+16 more)

### Community 176 - "environment"
Cohesion: 0.07
Nodes (29): name, FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_BIND_ADDRESS, FLOCI_SERVICES_UI_IMAGE, FLOCI_STORAGE_MODE, FLOCI_STORAGE_PERSISTENT_PATH, FLOCI_STORAGE_SERVICES_DYNAMODB_ITEM_LAYOUT (+21 more)

### Community 177 - "test_execution_release_candidate.py"
Cohesion: 0.14
Nodes (19): _browser_runtime(), build_candidate(), main(), _run_chrome(), browser_docker(), docker(), run(), test_a_browser_image_with_another_playwright_version_is_refused() (+11 more)

### Community 178 - "WorkflowState"
Cohesion: 0.19
Nodes (4): Nodes, _out(), WorkflowSteps, WorkflowState

### Community 179 - "test_revision_webhook.py"
Cohesion: 0.19
Nodes (21): adf(), comment_payload(), policy(), send(), story_known(), test_a_comment_event_without_its_issue_or_comment_is_refused(), test_a_comment_in_another_project_is_out_of_scope(), test_a_comment_on_a_story_without_a_request_is_ignored() (+13 more)

### Community 180 - "test_repair_cycles.py"
Cohesion: 0.19
Nodes (20): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+12 more)

### Community 181 - "test_errors.py"
Cohesion: 0.17
Nodes (20): assert_clean(), _Broken, cancelled(), failed(), sleeps(), Sleeps, stubbed(), test_cancellation_for_other_reasons_names_the_reason_only() (+12 more)

### Community 182 - "acca_pytest_launcher.py"
Cohesion: 0.11
Nodes (11): encode_frame(), _fail(), id_hash(), id_key(), ids_digest(), _inside(), main(), node_hash() (+3 more)

### Community 183 - "lambda_handler"
Cohesion: 0.11
Nodes (16): 1.1 Package tree, 1.2 Entry points, 1. Repository and module architecture, WebhookResult, error_body(), result_body(), _event_parts(), _headers() (+8 more)

### Community 184 - "jira.py"
Cohesion: 0.14
Nodes (15): VerificationResult, JiraCloudSignatureVerifier, sign(), test_altered_body_mismatch(), test_malformed_signature(), test_missing_signature(), test_rejects_short_secret(), test_unicode_payload_over_exact_utf8_bytes() (+7 more)

### Community 185 - "GateStatus"
Cohesion: 0.18
Nodes (21): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+13 more)

### Community 186 - "test_scrubbing_variants.py"
Cohesion: 0.11
Nodes (13): _finish(), Cdp, Context, encoded_forms(), Log, logged_in_driver(), _new_page(), _noop() (+5 more)

### Community 187 - "ResolverEgress"
Cohesion: 0.13
Nodes (13): ResolverEgress, preparer(), test_projects_with_very_large_index_pages_are_verified(), test_unavailable_package_and_conflict_fail_closed(), test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files(), Docker, PsDocker, test_a_missing_network_is_created_internal_and_proxy_failure_fails_closed() (+5 more)

### Community 188 - "JiraHttpClient"
Cohesion: 0.12
Nodes (10): ADR-017: Jira Story attachments as multimodal agent input, Alternatives rejected, Consequences, Context, Decision, run(), JiraServiceUnavailableError, JiraHttpClient (+2 more)

### Community 189 - "BrowserProxy"
Cohesion: 0.12
Nodes (11): BrowserProxy, _close(), close_response_head(), _Flow, log(), main(), _pipe(), make_proxy() (+3 more)

### Community 190 - "HostAddresses"
Cohesion: 0.11
Nodes (11): host_name_addresses(), HostAddresses, HostLookupError, failing(), test_a_failing_lookup_keeps_the_proxy_refusing(), test_a_host_name_that_does_not_exist_is_skipped(), test_an_unanswered_host_name_lookup_is_a_failure_not_an_empty_answer(), test_main_reports_ready_only_after_the_host_lookup_completed() (+3 more)

### Community 191 - "SubprocessRunner"
Cohesion: 0.11
Nodes (17): _drain(), _feed(), SubprocessRunner, _pairs(), _stdin(), test_a_baseline_collect_only_request_is_marked_in_the_request(), test_a_captured_test_command_runs_through_the_launcher(), test_a_child_that_never_reads_stdin_does_not_hang_the_runner() (+9 more)

### Community 192 - "ast"
Cohesion: 0.11
Nodes (16): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_the_reporter_only_adds_a_comment(), imports() (+8 more)

### Community 193 - "DurableJiraReporter"
Cohesion: 0.12
Nodes (3): 5.7 Dead hooks and maintenance, DurableJiraReporter, _Missing

### Community 195 - "CliStores"
Cohesion: 0.15
Nodes (10): repository_mappings(), _changes(), _costs(), _jobs(), _line_buffered_output(), _reports(), run(), CliStores (+2 more)

### Community 196 - "anthropic_over_fake_http"
Cohesion: 0.13
Nodes (16): tool(), anthropic_over_fake_http(), client(), handle(), answer(), down(), note(), plan_answer() (+8 more)

### Community 197 - "LlmCallRecord"
Cohesion: 0.11
Nodes (11): CostRow, _line(), session_summary(), task_report(), Totals, totals(), LlmCallRecord, cost_of_issue() (+3 more)

### Community 198 - "_SafeRepoReader"
Cohesion: 0.11
Nodes (7): DirEntry, _dir_entry(), _is_regular_file(), _SafeRepoReader, validate_manifest_relpath(), _directory_tree(), MappingRepoReader

### Community 199 - "RepositoryResolution"
Cohesion: 0.13
Nodes (10): map_keywords(), MappedRepository, RepositoryResolution, _single_repository(), item(), test_an_unknown_keyword_refuses_the_whole_story(), test_one_unusable_mapping_refuses_the_whole_story(), test_repositories_follow_the_declared_order_not_the_stored_order() (+2 more)

### Community 200 - "Duplex"
Cohesion: 0.08
Nodes (5): Duplex, _ProcessDuplex, Spawner, SubprocessSpawner, test_subprocess_spawner_exchanges_lines_with_a_real_process()

### Community 202 - "test_validation_opt_out.py"
Cohesion: 0.23
Nodes (22): _forged(), manifest_of(), opted_out(), opts(), ran_tests(), refusals(), status(), test_a_failed_or_blocked_report_still_builds_no_pull_request() (+14 more)

### Community 203 - "ReportRecord"
Cohesion: 0.08
Nodes (5): _final(), JiraReportStore, ReportRecord, _report_row(), when()

### Community 204 - "JobRetryableError"
Cohesion: 0.10
Nodes (17): 6.2 Refusal, retry and failure paths, 6. End-to-end workflow, 5.4 Retries and failure, Automated Jira-to-draft-PR pipeline, Automatic policy gates, Configuration (production-like), Failure, retry and idempotency, Flow (+9 more)

### Community 205 - "test_receive_webhook.py"
Cohesion: 0.20
Nodes (21): RejectionCode, make(), reject_code(), test_content_type_must_be_json(), test_delivery_id_missing_or_malformed_rejected(), test_duplicate_delivery_is_reported_duplicate(), test_every_issue_type_starts_a_change_request(), test_header_names_are_case_insensitive() (+13 more)

### Community 206 - "test_crash_recovery.py"
Cohesion: 0.15
Nodes (16): entries(), recover(), root(), run_worker(), test_a_crash_after_publication_is_reused_after_verification(), test_a_crash_before_publication_leaves_nothing_usable(), test_a_crashed_partial_bundle_never_verifies_as_a_cache_entry(), test_two_worker_processes_prepare_the_same_set_concurrently() (+8 more)

### Community 207 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 208 - "test_pipeline.py"
Cohesion: 0.22
Nodes (15): h2_status(), test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), FakeRunner, git_info(), settings(), test_a_changed_owner_document_blocks_the_run(), test_a_failing_suite_stays_blocked_and_owner_stays_unauthorized() (+7 more)

### Community 209 - "_env.sh"
Cohesion: 0.15
Nodes (20): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, create_table(), ensure_table(), gsi_layout(), 60-dynamodb.sh script (+12 more)

### Community 210 - "._check_login_targets"
Cohesion: 0.11
Nodes (8): _changes_state(), _cookie_domain_matches(), _host_of(), _LoginGrant, _origin_of(), _origin_path(), _port_of(), _request_target()

### Community 211 - ".read_repository"
Cohesion: 0.13
Nodes (9): _body(), credential(), _error(), _forbidden(), _grant_page(), _require_scope(), _safe_name(), _state() (+1 more)

### Community 212 - "JiraOutcomeReporter"
Cohesion: 0.11
Nodes (7): _adf(), _adf_text(), _classify(), JiraOutcomeReporter, _retry_after(), jira_reporter(), test_adf_always_has_a_block_node_even_for_blank_text()

### Community 213 - "test_story_and_reporting.py"
Cohesion: 0.16
Nodes (15): CommentStatus, ReportOutcome, reporter(), test_a_permanent_comment_failure_is_reported_as_permanent(), test_a_retryable_comment_failure_is_reported_as_failed_not_raised(), test_comment_post_failures_are_classified(), test_comment_post_returns_the_created_comment_id(), test_comment_post_timeout_is_retryable_and_never_retried_inside() (+7 more)

### Community 214 - "test_verify_cli.py"
Cohesion: 0.17
Nodes (12): hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback(), test_json_output_is_one_document_without_the_token() (+4 more)

### Community 215 - "MemoryQueue"
Cohesion: 0.12
Nodes (4): FlakyQueue, HangingBeatQueue, MemoryQueue, test_the_relay_keeps_dispatching_while_jira_reporting_hangs()

### Community 216 - "workflow"
Cohesion: 0.20
Nodes (18): image_sha(), passwords(), scope_of(), status(), store(), test_a_cancellation_mid_phase_closes_the_session(), test_a_model_failure_mid_phase_closes_the_session_and_fails_the_attempt(), respond() (+10 more)

### Community 217 - "AI Code Change Agent: Low-Level Design"
Cohesion: 0.09
Nodes (22): 10. Artifact storage, 11.1 Request lifecycle, 11.2 Job lifecycle (`JobStatus`), 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11. State machines, 12.1 Fields, 12. Configuration reference (+14 more)

### Community 218 - "doctor.py"
Cohesion: 0.18
Nodes (11): arch_label(), ca_status(), check_docker(), check_uv(), classify_error(), default_run(), find_python(), find_tool() (+3 more)

### Community 219 - "test_architecture.py"
Cohesion: 0.17
Nodes (14): files(), imports(), test_github_adapters_use_rest_only_and_keep_the_token_out_of_urls_and_processes(), test_github_writes_never_merge_force_or_touch_other_verbs(), test_no_redis_no_static_allowlist_and_no_legacy_names(), test_nothing_imports_a_sql_driver_orm_or_migration_tool(), test_only_the_anthropic_and_bedrock_providers_exist(), test_sdk_imports_are_confined() (+6 more)

### Community 220 - "test_execution_references.py"
Cohesion: 0.20
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 221 - "Local end-to-end run: one real Jira issue, one command"
Cohesion: 0.10
Nodes (21): Approval signing key, Approvals, reports and failed jobs, Command reference, Dry run, then the real run, Duplicates, `.env` settings for a real run, Issue Summary, Jira issues, runs and results (+13 more)

### Community 222 - "test_issue_targets.py"
Cohesion: 0.14
Nodes (10): BrowserProvider, with_browser_targets(), story(), test_a_documentation_link_in_the_environment_field_is_not_a_target(), test_a_url_in_the_environment_field_is_a_target(), test_an_ordinary_international_name_is_still_accepted(), test_every_issue_type_keeps_its_environment_field(), test_targets_of_both_fields_are_merged_and_deduplicated() (+2 more)

### Community 223 - "build_delivery_publishers"
Cohesion: 0.12
Nodes (9): DeliveryPublisher, DeliveryPublishers, build_delivery_publishers(), publishers(), settings(), test_composition_passes_the_reference_limits_and_ranking_hosts_through(), test_composition_wires_one_auth_object_and_least_privilege(), test_composition_without_configuration_fails_fast_or_stays_disabled() (+1 more)

### Community 224 - ".run_once"
Cohesion: 0.12
Nodes (12): test_a_dead_hook_gets_the_code_and_a_failing_one_is_listed_again(), refused(), test_a_failing_on_dead_hook_never_escapes(), refused(), test_a_hung_heartbeat_does_not_delay_a_job_that_finishes_in_time(), quick(), test_a_job_that_ends_dead_runs_its_kind_on_dead_hook_once(), on_dead() (+4 more)

### Community 225 - "MemoryRevisionStore"
Cohesion: 0.15
Nodes (3): RevisionConflictError, predecessors(), MemoryRevisionStore

### Community 226 - "Box"
Cohesion: 0.18
Nodes (14): build_workspace_runtime(), ContainerLimits, assert_hardened(), Box, box(), _docker(), inspect(), make() (+6 more)

### Community 227 - "test_jira_attachments.py"
Cohesion: 0.17
Nodes (11): _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable(), test_download_uses_the_id_path_redirect_false_and_auth() (+3 more)

### Community 228 - "test_login_runner.py"
Cohesion: 0.17
Nodes (12): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), test_login_arguments_are_validated_and_errors_never_echo_values(), test_no_grant_expired_grant_and_used_grant_mean_read_only() (+4 more)

### Community 229 - "test_private_policy.py"
Cohesion: 0.19
Nodes (17): judged(), parse_policy(), policy_for(), test_a_named_host_cannot_move_to_other_private_addresses_during_the_session(), test_a_private_address_the_issue_does_not_name_is_refused(), test_a_target_of_the_issue_may_resolve_to_any_private_form(), test_a_target_that_also_resolves_publicly_may_not_reach_private_addresses(), test_an_http_target_may_upgrade_to_https_but_not_the_reverse() (+9 more)

### Community 230 - "acceptance/report.py"
Cohesion: 0.19
Nodes (13): owner_authorization(), AcceptanceReport, _actual(), build_report(), _focus(), _gate(), _handoff(), _matrix() (+5 more)

### Community 231 - "MemoryReportStore"
Cohesion: 0.12
Nodes (3): ReportClaim, MemoryReportStore, FlakyStore

### Community 232 - "test_browser_login_redirect_docker.py"
Cohesion: 0.19
Nodes (10): bodies(), login(), _requirements(), test_a_307_or_308_answer_to_the_login_post_never_repeats_the_password(), test_a_get_redirect_chain_to_a_state_changing_path_never_reaches_it(), test_a_redirect_of_the_login_post_to_a_state_changing_path_is_not_followed(), test_a_second_submit_button_with_a_state_changing_query_makes_it_no_login_form(), test_the_plain_login_still_signs_in_with_exactly_one_post() (+2 more)

### Community 233 - "test_execution_image_release_workflow.py"
Cohesion: 0.15
Nodes (14): _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux(), test_the_evidence_is_kept_even_when_a_step_fails(), test_the_image_is_built_once_and_only_in_the_publish_job() (+6 more)

### Community 234 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.11
Nodes (19): 1. Daily commands, 2. Failure: `validation_failed` with `plan_scope: outside the approved plan: <test file>`, 3. How to read a failed issue, 4. Issue attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-issue`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/acca revise`, ADR-022) (+11 more)

### Community 235 - "test_doctor.py"
Cohesion: 0.20
Nodes (12): fake_run(), test_ca_status_reports_names_and_never_contents(), test_classify_error(), test_docker_states(), test_main_explain_and_script_runs_with_plain_python(), test_make_doctor_target_exists_and_python_version_pinned(), test_python_found_via_uv_then_path_and_wrong_version_rejected(), test_run_doctor_exit_codes_and_arch() (+4 more)

### Community 236 - "check_execution_image.py"
Cohesion: 0.21
Nodes (9): build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image(), main(), resolve_image() (+1 more)

### Community 237 - "acceptance/runner.py"
Cohesion: 0.15
Nodes (7): guard_argv(), SubprocessRunner, test_a_timeout_is_exit_124(), test_apply_push_and_vendor_hosts_are_refused(), test_catalog_commands_are_allowed_and_do_not_apply(), test_child_processes_see_no_vendor_credentials(), test_terraform_gate_initialises_each_root_without_a_backend_before_validate()

### Community 238 - "test_jira_report_dynamo.py"
Cohesion: 0.16
Nodes (9): rig(), test_a_permanent_failure_is_recorded_once(), test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), test_cancel_settles_only_a_pending_report(), test_requeue_refuses_a_cancelled_report(), test_requeue_sends_only_a_permanent_failure_back_to_the_retry_index(), test_transient_rounds_are_retried_from_the_index_and_bounded() (+1 more)

### Community 239 - "test_boundaries.py"
Cohesion: 0.16
Nodes (13): acceptance_criteria(), story_of(), imports(), story(), test_a_story_without_a_url_is_unchanged(), test_the_agent_package_sees_the_browser_only_through_the_port_and_the_url_rules(), test_the_browser_package_is_confined_to_the_worker_and_the_container(), test_the_code_sandbox_and_the_dependency_proxy_do_not_know_about_the_browser() (+5 more)

### Community 240 - "parse_task_options"
Cohesion: 0.25
Nodes (12): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_each_label_is_one_option(), test_free_text_in_the_description_is_never_an_option() (+4 more)

### Community 241 - "to_rich_text"
Cohesion: 0.29
Nodes (17): to_rich_text(), _doc(), _p(), _t(), test_depth_limit_does_not_recurse_forever(), test_injection_text_is_plain_data(), test_inline_nodes(), test_lists_code_rule_and_breaks() (+9 more)

### Community 242 - ".dynamodb"
Cohesion: 0.21
Nodes (5): AWS services (DynamoDB, SQS, S3), client_config(), heartbeat_config(), test_local_clients_use_the_endpoint_region_and_static_credentials(), test_the_lease_renewal_clients_are_bounded_by_the_heartbeat_margin()

### Community 243 - "Result"
Cohesion: 0.25
Nodes (3): BrowserDriver, _dispatch(), _parse_args()

### Community 244 - "test_settings_docs.py"
Cohesion: 0.21
Nodes (13): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_exactly_the_settings_once_each(), test_env_example_marks_exactly_the_secret_settings_as_secret() (+5 more)

### Community 245 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 246 - "TargetBaselineProvider"
Cohesion: 0.23
Nodes (5): BaselineReaders, RepositoryBaselineReader, TargetBaselineProvider, build_baseline_provider(), baselines()

### Community 247 - "RepositoryAccessError"
Cohesion: 0.15
Nodes (3): ProviderRepositoryState, RepositoryAccessError, _NoToken

### Community 248 - "test_workspace_reaper_dynamo.py"
Cohesion: 0.32
Nodes (7): now(), test_a_completed_job_removes_and_an_unreadable_state_skips(), test_a_lease_held_by_another_worker_is_kept(), test_an_active_lease_keeps_and_an_expired_one_removes(), test_an_expired_lease_within_the_grace_is_kept(), World, world()

### Community 249 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.12
Nodes (16): 11. LLM modes, 12. Where data lives, 13. Cost, 1. Resources, 2. Why two tables (not one, not ten), 3. Conventions, 4. Entity-to-key mapping (table `acca-app`), 5. Invariants: conditions and transactions (+8 more)

### Community 250 - "Configuration (environment contract)"
Cohesion: 0.12
Nodes (16): Agent loop semantics, Budgets and limits, Common (all processes), Configuration (environment contract), GitHub, Jira REST, Lambda webhook intake, LangSmith tracing (worker only) (+8 more)

### Community 251 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (16): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Context, Decision, Hardening and verified behaviour (2026-11-26), Implemented form, Interim change already made (within current C2) (+8 more)

### Community 252 - "S2138: dynamic browser access (architecture)"
Cohesion: 0.12
Nodes (16): 10. Downloads and uploads, 11. Events, 12. Limitations (stated up front), 13. Official documentation checked (and what it changed), 16. Security close-out (read-only browsing and denied host addresses), 18. AWS deployment notes (browser), 1. Goal and non-goals, 20. Combined Python + browser boundary review (policy changes) (+8 more)

### Community 253 - "extract_usage"
Cohesion: 0.19
Nodes (8): BudgetExceededError, extract_usage(), _int(), ReportedUsage, test_budget_guard_never_treats_an_unpriced_model_as_free(), test_the_phase_cost_budget_stops_the_next_model_call(), test_langchain_normalised_usage_does_not_double_count_cached_tokens(), test_missing_usage_is_reported_as_missing_not_zero()

### Community 254 - "idle"
Cohesion: 0.17
Nodes (9): _depths(), floci(), idle(), infra(), job_queue_name(), _outbox(), _outbox_lines(), queue() (+1 more)

### Community 255 - "BasicAuthenticator"
Cohesion: 0.16
Nodes (6): build_jira_reporter(), _jira_authenticator(), BasicAuthenticator, test_acceptance_can_build_no_publisher_and_no_reporter(), test_basic_header(), test_headers_returns_a_copy()

### Community 256 - "Request"
Cohesion: 0.19
Nodes (3): forward_head(), is_upgrade(), Request

### Community 257 - "test_an_agent_created_link_or_special_file_fails_the_attempt_closed"
Cohesion: 0.19
Nodes (7): _PlantsEntry, _Raises, test_an_agent_created_link_or_special_file_fails_the_attempt_closed(), test_the_sandbox_and_workspace_are_cleaned_when_the_agent_raises(), test_the_sandbox_and_workspace_are_cleaned_when_the_phase_is_cancelled(), _to_implementation(), _workspaces()

### Community 258 - "test_command_policy.py"
Cohesion: 0.26
Nodes (13): check(), test_allowed_commands(), test_bad_cwd(), test_cross_family_executables_are_rejected(), test_cwd_ok(), test_denied_commands(), test_empty_argv(), test_environment_is_allow_listed() (+5 more)

### Community 259 - "Getting started: setup and run"
Cohesion: 0.13
Nodes (15): 10. Local POC demo on Floci, 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create an issue (+7 more)

### Community 260 - "build_cost_reporter"
Cohesion: 0.13
Nodes (9): Bedrock (staging and production), Bedrock through Floci (local only): provider `bedrock-floci`, Limitations, LLM API usage and cost tracking, Pricing, Provider and model, Reports, Verified run: KAN-7, 2026-11-25 (+1 more)

### Community 261 - "CostReporter"
Cohesion: 0.18
Nodes (5): CostReporter, run(), test_failed_task_report_prints_its_accumulated_cost(), status(), test_paused_attempts_are_not_reported_until_they_finish()

### Community 262 - "._generate"
Cohesion: 0.15
Nodes (3): _bedrock_error(), _generate(), _generate()

### Community 263 - "preflight_repositories"
Cohesion: 0.18
Nodes (8): 3.4 Repository resolution (live, PAT-authorised; no model), resolve_declared(), plan_dependencies(), Preflight, preflight_repositories(), problem_line(), _safe_text(), _short()

### Community 264 - "browser/runner.py"
Cohesion: 0.20
Nodes (5): _fixed_point(), _key_names(), _query_changes_state(), _query_pairs(), _words()

### Community 266 - "Ctx"
Cohesion: 0.18
Nodes (4): RecordingReporter, Ctx, _failing_release(), _refused_start()

### Community 267 - "BeatScriptQueue"
Cohesion: 0.15
Nodes (6): BeatScriptQueue, _RetryAfter, test_a_hung_heartbeat_times_out_before_the_lease_runs_out_and_records_nothing(), slow(), test_inner_timeouts_that_persist_give_up_before_the_lease_expires(), test_persistent_heartbeat_failure_gives_up_before_the_lease_expires()

### Community 268 - "test_table_schema.py"
Cohesion: 0.21
Nodes (8): _index_keys(), projections(), schema(), test_both_tables_are_on_demand_standard_class(), test_indexes_are_sparse(), test_no_index_projects_all_attributes(), test_terraform_and_bootstrap_enable_the_same_ttl_attributes(), test_terraform_decodes_the_same_schema_files()

### Community 269 - "accepted"
Cohesion: 0.21
Nodes (9): accepted(), FixedClock, issue_taken(), _no_sleep(), stubbed(), test_a_missing_guard_after_a_cancellation_is_a_persistence_error(), test_duplicate_issue_uses_the_guard_image_without_a_read(), test_duplicate_issue_without_an_old_image_reads_the_guard() (+1 more)

### Community 270 - "test_plan_test_paths.py"
Cohesion: 0.28
Nodes (7): _plan(), _scope(), test_kan57_shape_passes_plan_scope_and_completion(), test_other_layouts(), test_plan_test_path(), test_unnamed_file_and_delete_still_rejected(), test_unusable_entries_allow_nothing()

### Community 271 - "AI Code Change Agent: High-Level Design"
Cohesion: 0.15
Nodes (13): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 5. Container and runtime architecture (+5 more)

### Community 272 - "_approver"
Cohesion: 0.19
Nodes (6): 6.3 Approvals, _actor(), _approver(), ApproverIdentityError, caller_arn(), test_floci_sts_get_caller_identity()

### Community 273 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 274 - "Multi-repository issues"
Cohesion: 0.15
Nodes (13): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent issue), Lifecycle (+5 more)

### Community 275 - "test_tracing.py"
Cohesion: 0.29
Nodes (9): configure_tracing(), s(), test_agent_based_destination_with_region_and_workspace(), test_both_prefixes_of_every_tracing_name_are_removed(), test_every_other_way_the_sdk_can_turn_tracing_on_is_removed_from_the_environment(), test_incoherent_tracing_configuration_fails_fast(), test_project_based_destination(), test_the_api_key_is_never_rendered() (+1 more)

### Community 276 - "test_plan_and_implement_hand_the_browser_to_the_tools"
Cohesion: 0.22
Nodes (6): build(), captured(), test_browser_tools_are_added_to_the_same_agent_next_to_the_other_tools(), test_invalid_browser_settings_are_refused(), test_no_browser_tools_without_a_target_or_without_a_session(), test_plan_and_implement_hand_the_browser_to_the_tools()

### Community 277 - "local/main.tf"
Cohesion: 0.27
Nodes (9): aws_dynamodb_table.local, aws_s3_bucket.artifacts, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq, Terraform module: infra/terraform/local, local.dynamodb_tables, local.prefix, provider.aws (+1 more)

### Community 278 - "main"
Cohesion: 0.29
Nodes (6): main(), run(), _report(), test_a_blocked_report_exits_1(), test_acceptance_without_a_command_exits_2(), test_local_exits_0_only_for_technical_approval()

### Community 279 - "gitobj.py"
Cohesion: 0.27
Nodes (6): commit_sha(), _object(), _tree(), tree_sha(), git(), test_blob_tree_and_commit_ids_match_git()

### Community 280 - "adf.py"
Cohesion: 0.41
Nodes (7): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State

### Community 281 - "tests/conftest.py"
Cohesion: 0.24
Nodes (6): _isolated_cwd(), _no_real_github_or_jira(), guarded(), guarded_async(), _refuse_vendors(), settings()

### Community 283 - "test_mappings_cli.py"
Cohesion: 0.44
Nodes (8): listed(), run(), table(), test_a_second_add_fails_and_keeps_the_first(), test_add_list_update_disable_and_enable(), test_an_invalid_keyword_and_an_empty_update_are_refused(), test_an_invalid_repository_is_never_stored(), test_an_unknown_keyword_fails_and_creates_nothing()

### Community 284 - "Any"
Cohesion: 0.21
Nodes (7): anthropic_blocks(), history(), real_tool_content(), screenshot_tool(), test_a_plain_base64_string_result_is_text_not_an_image(), test_anthropic_adapter_sends_the_screenshot_as_a_base64_image_block(), test_bedrock_adapter_sends_the_screenshot_as_a_png_image_in_the_tool_result()

### Community 285 - "Docker debugging"
Cohesion: 0.18
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 287 - "canonical_json"
Cohesion: 0.22
Nodes (5): canonical_json(), SerializedDependencyRequest, _storable_inventory(), test_a_stored_inventory_is_bounded(), test_an_inventory_the_secret_scanner_refuses_is_withheld()

### Community 288 - "egress_proxy.py"
Cohesion: 0.33
Nodes (6): decide(), global_addresses(), handle(), log(), main(), pipe()

### Community 289 - "workspace_root_label"
Cohesion: 0.27
Nodes (7): workspace_root_label(), docker_run(), normalise(), sandbox_argv(), test_golden_sandbox_argv(), test_golden_validation_container_argv(), test_golden_validation_container_argv_with_a_bundle()

### Community 290 - "test_tool_call_and_tool_result_round_trip_are_recorded_as_bedrock_floci"
Cohesion: 0.25
Nodes (6): Proxy, read_file(), settings(), test_a_stream_is_translated_into_bedrock_events(), test_the_proxy_url_is_loopback_so_nothing_leaves_the_machine(), test_tool_call_and_tool_result_round_trip_are_recorded_as_bedrock_floci()

### Community 291 - "test_task_options_snapshot.py"
Cohesion: 0.33
Nodes (7): attempt(), item_of(), test_a_damaged_snapshot_is_a_corrupt_item(), test_a_new_attempt_has_no_snapshot_yet(), test_the_item_round_trips_and_an_old_item_reads_as_not_recorded(), test_the_snapshot_is_recorded_once_in_a_fixed_order(), test_the_snapshot_refuses_unknown_values_and_terminal_attempts()

### Community 292 - "test_each_job_runs_inside_its_own_job_context"
Cohesion: 0.18
Nodes (5): test_each_job_runs_inside_its_own_job_context(), handler(), test_every_log_line_of_a_job_carries_its_correlation_ids_and_no_secret(), test_heartbeat_failures_never_escape_into_the_completion_path(), test_run_loop_respects_concurrency_and_stops()

### Community 293 - "GitHub setup (personal access tokens)"
Cohesion: 0.20
Nodes (10): Classic tokens, Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access tokens), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 294 - "build_parser"
Cohesion: 0.20
Nodes (5): add_acceptance_parser(), add_github_parser(), build_parser(), test_the_json_flag_is_parsed_and_strict_is_gone(), test_the_suggested_verify_command_parses_with_the_real_cli()

### Community 295 - "_DeliveryExists"
Cohesion: 0.20
Nodes (3): _CommentTaken, _DeliveryExists, _IssueTaken

### Community 297 - "Architecture"
Cohesion: 0.22
Nodes (9): Architecture, Attempt states, Components, Components, Flow, Issue attachments, Multi-repository issues and research, State and persistence (+1 more)

### Community 298 - "docker/__init__.py"
Cohesion: 0.28
Nodes (3): test_ordinary_paths_are_not_state_changing(), test_state_changing_paths_are_recognised_after_percent_decoding(), test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them()

### Community 299 - "test_images_and_a_pdf_together_reach_every_turn"
Cohesion: 0.31
Nodes (5): _attachment(), _blocks(), _model(), test_a_pdf_reaches_the_model_unsummarised_on_every_turn(), test_images_and_a_pdf_together_reach_every_turn()

### Community 300 - "_snap"
Cohesion: 0.28
Nodes (7): _snap(), test_monitor_prints_changes_and_stops_at_a_terminal_state(), no_sleep(), test_monitor_stops_at_the_timeout_and_on_a_refused_intake(), blocked(), planning(), failed()

### Community 301 - "How the project works (end to end)"
Cohesion: 0.25
Nodes (8): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository issue, Optional: investigate a website the issue names, Safety in one place, Single-repository issue, Where to go next

### Community 302 - "Jira webhook setup"
Cohesion: 0.25
Nodes (8): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/acca revise`), Verification procedure (local)

### Community 304 - "build_fallback_model"
Cohesion: 0.32
Nodes (5): build_fallback_model(), settings(), test_an_unpriced_fallback_model_is_refused(), test_no_fallback_model_means_no_fallback(), test_the_fallback_is_built_by_the_same_factory_as_the_primary()

### Community 305 - "require_trace_privacy"
Cohesion: 0.36
Nodes (5): require_trace_privacy(), _settings(), test_development_keeps_the_warning_only(), test_hidden_traces_or_no_tracing_start_fine(), test_tracing_a_browser_in_staging_or_production_needs_both_hide_flags()

### Community 308 - "test_floci_support.py"
Cohesion: 0.36
Nodes (5): require_loopback(), test_loopback_endpoints_are_accepted(), test_non_loopback_endpoints_are_refused(), test_unique_names_differ(), test_wait_until_returns_value_and_times_out()

### Community 310 - "test_ambient_aws_profile_and_endpoint_are_ignored"
Cohesion: 0.29
Nodes (4): capture(), before_send(), _Raw, test_ambient_aws_profile_and_endpoint_are_ignored()

### Community 311 - "Python execution and documentation research"
Cohesion: 0.29
Nodes (7): Allowed commands, Dependency preparation (ADR-010), Documentation research (harness side), Execution image, Pytest plugins and validation outcomes, Python execution and documentation research, Sandbox

### Community 312 - "sitecustomize.py"
Cohesion: 0.33
Nodes (3): _exact(), wrapper(), _has_exact_case()

### Community 313 - "AI Code Change Agent"
Cohesion: 0.29
Nodes (7): AI Code Change Agent, Code graph (Graphify), Components, Local AWS emulator (Floci), Quick start, Start here, Webhook ingress (Lambda)

### Community 314 - "resolve_summary"
Cohesion: 0.33
Nodes (3): RepositoryMappingReader, resolve_summary(), test_a_summary_without_a_declaration_never_falls_back_to_the_description()

### Community 315 - "CallerIdentityError"
Cohesion: 0.29
Nodes (3): CallerIdentityError, local_settings(), test_sts_uses_the_configured_endpoint_and_only_an_arn_is_a_caller()

### Community 317 - "test_both_phases_receive_the_validated_attachments_downloaded_once"
Cohesion: 0.33
Nodes (3): _record(), test_both_phases_receive_the_validated_attachments_downloaded_once(), test_without_a_collector_the_story_is_text_only_as_before()

### Community 318 - "test_a_job_claimed_after_stop_is_given_back_with_its_attempt"
Cohesion: 0.29
Nodes (4): test_a_job_claimed_after_stop_is_given_back_with_its_attempt(), claim(), test_only_the_shutdown_cancel_path_bounds_its_refund(), claim()

### Community 319 - "AWS deployment readiness"
Cohesion: 0.33
Nodes (6): 1. What is proven locally, 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary)

### Community 320 - "Rates"
Cohesion: 0.33
Nodes (3): _from_doc(), Rates, _rates()

### Community 324 - "test_the_python_and_browser_runtimes_share_nothing"
Cohesion: 0.47
Nodes (4): inspect(), mounts(), networks(), test_the_python_and_browser_runtimes_share_nothing()

### Community 327 - "test_session_deny_args.py"
Cohesion: 0.47
Nodes (3): make(), test_a_hostile_value_stays_one_argument(), test_deny_additions_become_flag_value_pairs()

### Community 328 - "read"
Cohesion: 0.40
Nodes (3): read(), test_a_classic_token_with_the_needed_scope_passes(), test_a_classic_token_without_the_needed_scope_is_refused()

### Community 330 - "10. Floci 2.5.0 verification"
Cohesion: 0.40
Nodes (5): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification

### Community 331 - "8. Job model: DynamoDB state, SQS delivery, transactional outbox"
Cohesion: 0.40
Nodes (5): 8.2 Flows, 8.3 Outbox evaluated, 8.4 Duplicate safety, 8.6 Jira reports (durable reporting), 8. Job model: DynamoDB state, SQS delivery, transactional outbox

### Community 332 - "ADR-012: LLM usage and cost ledger"
Cohesion: 0.40
Nodes (4): ADR-012: LLM usage and cost ledger, Consequences, Context, Decision

### Community 333 - "ADR-014: Floci as the local AWS emulator"
Cohesion: 0.40
Nodes (5): ADR-014: Floci as the local AWS emulator, Consequences, Context, Decision, Rejected alternatives

### Community 334 - "ADR-015: DynamoDB, SQS and S3 as the application's persistence"
Cohesion: 0.40
Nodes (5): ADR-015: DynamoDB, SQS and S3 as the application's persistence, Bedrock through Floci: canary (2026-11-27, owner-approved), Consequences, Context, Rejected alternatives

### Community 335 - "ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API"
Cohesion: 0.40
Nodes (5): ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API, Consequences, Context, Decision, Rejected alternatives

### Community 336 - "ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection"
Cohesion: 0.40
Nodes (5): ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope)

### Community 337 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 338 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.40
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 339 - "retry_delay_seconds"
Cohesion: 0.40
Nodes (3): backoff_seconds(), retry_delay_seconds(), test_backoff_is_exponential_and_capped()

### Community 340 - "test_repository_context_prompt.py"
Cohesion: 0.70
Nodes (4): story(), test_a_multi_repository_run_is_told_what_the_other_repositories_are_for(), test_a_single_repository_run_is_told_what_its_repository_is_for(), test_nothing_is_added_without_a_mapping()

### Community 342 - "test_a_failed_refresh_never_shrinks_the_known_host_addresses"
Cohesion: 0.40
Nodes (3): test_a_failed_refresh_never_shrinks_the_known_host_addresses(), test_host_addresses_are_looked_up_once_per_refresh_and_kept(), fake()

### Community 343 - "test_a_handler_that_swallows_the_shutdown_cancel_is_never_completed"
Cohesion: 0.40
Nodes (3): test_a_handler_that_finishes_after_a_heartbeat_timeout_is_not_completed(), test_a_handler_that_swallows_the_shutdown_cancel_is_never_completed(), stubborn()

### Community 345 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 346 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 347 - "ADR-013-multi-repository-fan-out.md"
Cohesion: 0.50
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

### Community 348 - "ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence"
Cohesion: 0.50
Nodes (4): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision

### Community 349 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 350 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 351 - "S2114 deployment readiness report"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

### Community 353 - "_in_monitor_thread"
Cohesion: 0.67
Nodes (3): _in_monitor_thread(), body(), settle()

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 3983 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **87 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `Settings` to `typing`, `test_settings.py`, `safety.py`, `build_cost_reporter`, `change_store.py`, `preflight_repositories`, `json`, `test_slice4_config.py`, `test_pipeline_floci.py`, `test_release_enforcement.py`, `config.py`, `test_browser_release.py`, `pipeline.py`, `2.2 Worker (`worker_app`, `composition.py:517-664`)`, `_approver`, `test_checkpointer_dynamo.py`, `test_coding_agent.py`, `test_tracing.py`, `PriceTable`, `unit/test_composition.py`, `deploy_webhook_lambda_floci.py`, `reaper.py`, `test_image_identity.py`, `test_lambda_handler.py`, `tests/conftest.py`, `Rejection`, `jira/errors.py`, `test_job_queue_dynamo.py`, `test_agent_tools.py`, `ConfigurationError`, `Table`, `LocalFilesystemArtifactStore`, `test_tool_call_and_tool_result_round_trip_are_recorded_as_bedrock_floci`, `GitHubTokenAuth`, `GitHub setup (personal access tokens)`, `uuid`, `build_fallback_model`, `require_trace_privacy`, `test_errors.py`, `test_browser_e2e_local.py`, `test_resolver_tls.py`, `GateStatus`, `ArtifactKind`, `CallerIdentityError`, `MonkeyPatch`, `Any`, `DestinationPolicy`, `CliStores`, `.sqs`, `test_run_issue.py`, `accepted`, `test_jira_webhook_simulator.py`, `test_pipeline.py`, `test_verify_cli.py`, `AI Code Change Agent: Low-Level Design`, `test_llm_provider.py`, `build_delivery_publishers`, `ReferenceRefusedError`, `Box`, `env_contract.py`, `test_private_policy.py`, `RepositoryTarget`, `test_execution_adapters.py`, `test_multimodal_tool_result.py`, `test_settings_docs.py`, `frame_untrusted`, `Configuration (environment contract)`, `idle`, `BasicAuthenticator`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Table` (e.g. with `DynamoChangeUnitOfWork` and `DynamoJiraReportStore`) actually correct?**
  _`Table` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `typing` be split into smaller, more focused modules?**
  _Cohesion score 0.01960352907526787 - nodes in this community are weakly interconnected._
- **Why does `CodeChangeSteps` connect `CodeChangeAttempt` to `typing`, `CheckKind`, `CheckStatus`, `validation/test_runner.py`, `DependencyPolicyError`, `test_multirepo.py`, `config.py`, `test_workspace_limits.py`, `FileChange`, `test_checkpointer_dynamo.py`, `task_message`, `test_stored_target.py`, `AttemptStatus`, `test_login_adapter.py`, `test_publisher_revision.py`, `Rig`, `make_rig`, `JobFailedError`, `MemoryChanges`, `TaskOptions`, `test_repair_cycles.py`, `ArtifactKind`, `ReviseHandler`, `ApprovalGate`, `test_both_phases_receive_the_validated_attachments_downloaded_once`, `ArtifactScope`, `DockerDependencyPreparer`, `publish_rig`, `JobRetryableError`, `DeliveryError`, `delivered`, `ImplementationPlan`, `RepositoryProfile`, `MemoryRevisionStore`, `test_delivery_evidence.py`, `planning_task`, `TaskOption`, `parse_task_options`, `s3_artifacts.py`, `ResumeHandler`, `test_blocked_validation.py`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Are the 191 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 191 INFERRED edges - model-reasoned connections that need verification._
- **Should `pathlib` be split into smaller, more focused modules?**
  _Cohesion score 0.019800489365706758 - nodes in this community are weakly interconnected._