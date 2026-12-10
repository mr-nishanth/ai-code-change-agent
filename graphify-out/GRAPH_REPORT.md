# Graph Report - ai-code-change-agent

## Corpus Check
- 670 files · ~637,364 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 17 file(s) not represented in the graph (top: (none) 10, .in 2, .fixture 2)

## Summary
- 14214 nodes · 48036 edges · 389 communities (310 shown, 79 thin omitted)
- Extraction: 84% EXTRACTED · 16% INFERRED · 0% AMBIGUOUS · INFERRED: 7913 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- CheckStatus
- validation/test_runner.py
- PriceTable
- DependencyPolicyError
- workspaces/models.py
- CodeChangeSteps
- dynamodb/errors.py
- composition.py
- typing
- test_coding_agent.py
- ArtifactKind
- test_workspace_limits.py
- receive.py
- ArtifactScope
- attachments.py
- Coordinator
- FileChange
- Table
- test_pipeline_floci.py
- os
- MemoryChanges
- pathlib
- runtime.py
- test_agent_tools.py
- revision.py
- DynamoSqsJobQueue
- test_multirepo.py
- Settings
- Outcome
- ProcessResult
- DockerWorkspaceRuntime
- test_session.py
- CodeChangeAttempt
- BaselineError
- BrowserSession
- dataclasses
- test_outcome_classification.py
- Job
- usage_store.py
- DockerSandbox
- test_result_capture.py
- test_browser_e2e_local.py
- inventory.py
- httpx
- ConfigurationError
- pydantic
- test_lambda_handler.py
- test_login_adapter.py
- run_launcher
- test_linux_sandbox_acceptance_script.py
- test_dependency_preparer.py
- live_resolver.py
- publisher.py
- test_dependency_inventory.py
- browser/test_evidence.py
- test_slice5_security_fixes.py
- test_baseline_reader.py
- make_rig
- steps.py
- ReferenceRefusedError
- deploy_webhook_lambda_floci.py
- ParentStatus
- test_operations.py
- keys.py
- Worker
- session.py
- change_store.py
- test_credentials.py
- ImplementationPlan
- test_resolver_tls_docker.py
- metadata_verifier.py
- test_lambda_package.py
- Any
- datetime
- jira/errors.py
- json
- ArtifactMeta
- test_run_issue.py
- test_workflow.py
- re
- CommentJira
- test_source_coverage.py
- prompts.py
- StepResult
- test_collector_hardening.py
- test_publisher_unit.py
- run_issue.py
- DestinationPolicy
- test_browser_e2e_offline.py
- pytest
- test_story_and_reporting.py
- docker/dependencies.py
- release_manifest.py
- fake_github.py
- JiraIssue
- RepositorySelectionError
- delivered
- operations.py
- test_pytest_env.py
- test_revision_slots.py
- test_dead_jobs.py
- LocalFilesystemArtifactStore
- targets.py
- repositories.py
- mapper.py
- StoryAttachment
- argparse
- rules.py
- test_review_fixes.py
- test_transient_step_errors.py
- test_revision_dynamo.py
- test_queue_stubbed.py
- make_client
- multirepo.py
- test_execution_adapters.py
- test_preflight.py
- FakeGitHub
- test_dependency_selection.py
- test_result_capture_fix_wave2.py
- test_llm_provider.py
- FakeDriver
- cli/mappings.py
- test_intake_resolution.py
- test_delivery_and_report_retry.py
- test_proxy.py
- source_coverage.py
- test_portable_paths.py
- DurableJiraReporter
- pipeline.py
- test_task_options_rules.py
- find_secrets
- AI Code Change Agent: Low-Level Design
- aws_lambda_function.webhook
- test_proxy_ready_gate.py
- test_delivery_evidence.py
- test_workflow_browser.py
- test_change_store_dynamo.py
- test_makefile.py
- test_settings.py
- AttemptStatus
- test_linux_sandbox_acceptance.py
- test_aws_clients.py
- tools.py
- score.py
- test_resolver_tls.py
- test_live_repository_check.py
- MemStore
- test_reference_search.py
- test_browser_release.py
- json_response
- Rig
- browser_tools.py
- Snapshot
- JobFailedError
- browser_proxy.py
- FakeContext
- safety.py
- test_execution_release_candidate.py
- test_slice4_config.py
- test_reference_hosts.py
- dynamo.py
- unit/test_composition.py
- test_graphify_hook.py
- test_checkpointer_dynamo.py
- test_jira_webhook_simulator.py
- test_errors.py
- browser/runner.py
- test_agent_integration.py
- test_jira_attachments.py
- execution_references.py
- acca_pytest_launcher.py
- graphify-validation.yml
- test_model_fallback.py
- test_local_status.py
- PlaywrightDriver
- dynamodb/__init__.py
- test_bedrock_proxy.py
- test_execution_image.py
- test_delivery_eligibility.py
- task_options_rules.py
- jira.py
- test_checkpointer.py
- to_rich_text
- test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job
- test_env_scripts.py
- environment
- Approval
- execution-image-release.yml
- GateStatus
- queue.py
- test_repair_cycles.py
- local_status.py
- Duplex
- ast
- test_paths_fs_policy.py
- main.py
- acceptance/report.py
- headers
- ResolverEgress
- test_stored_target.py
- search_docs
- test_execution_references.py
- DynamoDB data model, job model and checkpointer
- logging.py
- test_teardown_shield.py
- _env.sh
- browser/ports.py
- MemoryReportStore
- lambda_handler.py
- s3.py
- test_verify_cli.py
- test_change_retry.py
- ApprovalGate
- test_private_policy.py
- test_rules_and_decision.py
- doctor.py
- test_pipeline.py
- Path
- test_architecture.py
- Local end-to-end run: one real Jira issue, one command
- urllib_parse
- test_sandbox_cleanup.py
- test_report_attachment_section.py
- Page
- test_workspace_limits_docker.py
- test_login_runner.py
- JobRetryableError
- RunnerError
- TaskOption
- test_settings_docs.py
- check_execution_image.py
- credentials.py
- parse_task_options
- Operations runbook: local commands and troubleshooting
- publish
- test_commit_identity.py
- test_webhook_ingress_policy.py
- logged_in_driver
- S2138: dynamic browser access (architecture)
- with
- with
- floci
- cost_ledger.py
- RepositoryAccessError
- test_e2e_support.py
- test_workspace_reaper_dynamo.py
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- linux-sandbox-acceptance.yml
- test_composition_floci.py
- Ctx
- test_command_policy.py
- AI Code Change Agent: High-Level Design
- Getting started: setup and run
- test_tool_call_and_tool_result_round_trip_are_recorded_as_bedrock_floci
- steps
- Result
- test_crash_recovery.py
- test_pdf_pages.py
- test_boundaries.py
- support/revisions.py
- ._generate
- Architecture decisions (owner-approved 2026-11-25)
- Configuration (environment contract)
- capacity.py
- Code graph (Graphify)
- Multi-repository issues
- test_a_file_that_grew_after_its_size_was_checked_is_refused
- test_table_schema.py
- local/main.tf
- host_name_addresses
- tests/conftest.py
- test_mappings_cli.py
- test_issue_targets.py
- RepositoryTarget
- Docker debugging
- browser-image-release.yml
- protocol.py
- ._check_login_targets
- egress_proxy.py
- acceptance/test_runner.py
- Browser
- test_task_options_snapshot.py
- test_usage_items.py
- Automated Jira-to-draft-PR pipeline
- GitHub setup (personal access token)
- _snap
- Architecture
- docker/__init__.py
- test_profile_templates.py
- _blocked_lines
- build_fallback_model
- How the project works (end to end)
- Jira webhook setup
- _settings
- AI Code Change Agent
- transient.py
- test_both_phases_receive_the_validated_attachments_downloaded_once
- AWS deployment readiness
- .handle
- FakeSandboxes
- test_session_deny_args.py
- test_check_image_present_reads_the_result_protocol_label
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-015: DynamoDB, SQS and S3 as the application's persistence
- ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API
- ADR-017: Jira Story attachments as multimodal agent input
- ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- ADR-024: Platform-owned test result capture
- StaticProfiles
- test_destination_ranges.py
- test_an_overtaken_last_attempt_resumes_the_recorded_attempt
- reference_sources.yaml
- Architecture documentation
- ADR-019: Live PAT repository resolution
- ADR-020: Repository registry removed
- ADR-022: Same-PR review revisions triggered by a Jira comment
- S2114 deployment readiness report
- model_supports_attachments
- Tracker
- ADR-013: Multi-repository Stories by parent/child fan-out
- local/.terraform.lock.hcl
- webhook-ingress/.terraform.lock.hcl
- install-uv-macos.sh
- seccomp_profile.NOTICE.md
- sample_service/README.md
- ai-code-change-agent

## God Nodes (most connected - your core abstractions)
1. `Table` - 257 edges
2. `Settings` - 249 edges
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
- `8. Security architecture` --references--> `search_docs()`  [INFERRED]
  docs/architecture/HLD.md → src/ai_code_change_agent/agents/coding/tools.py

## Import Cycles
- None detected.

## Communities (389 total, 79 thin omitted)

### Community 0 - "CheckStatus"
Cohesion: 0.03
Nodes (117): 7.4.2 Outcomes and aggregation, 7.4.7 Jira task options and unvalidated delivery, Decision, redact_text(), build_pull_request(), not_validated_line(), _option_labels(), pull_request_title() (+109 more)

### Community 1 - "validation/test_runner.py"
Cohesion: 0.02
Nodes (79): 7.4.5 Platform test result capture, Behaviour before this ADR (C2), storable_text(), CommandBlockedError, ApprovedCommand, authorise_command(), CommandKind, CommandRule (+71 more)

### Community 2 - "PriceTable"
Cohesion: 0.03
Nodes (66): 6.6 Cost ledger and budget, Capture, Persistence and idempotency, bedrock_base_model(), CallCost, _from_doc(), ModelPricing, PriceTable (+58 more)

### Community 3 - "DependencyPolicyError"
Cohesion: 0.04
Nodes (70): DirEntry, _agreeing(), _apply_constraints(), CategorizedDependencies, _dir_entry(), _discover(), _evaluate_marker(), _has_runtime_requirements() (+62 more)

### Community 4 - "workspaces/models.py"
Cohesion: 0.03
Nodes (49): Future worker deployment (proposed, not implemented), 7.8 Execution adapters, ChangeLimits, CleanupResult, ResultCapture, TreeEntry, TreeManifest, WorkspaceHandle (+41 more)

### Community 5 - "CodeChangeSteps"
Cohesion: 0.04
Nodes (32): 6.1 LangGraph workflow graph, 6.2 Steps (`orchestration/steps.py`), 6.7 Tracing, 6. Agent orchestration, load_verified(), sha256_hex(), store_model(), StoredArtifact (+24 more)

### Community 6 - "dynamodb/errors.py"
Cohesion: 0.03
Nodes (32): 4.1 Tables, 4.2 Index usage, 4.4 Conditional writes, `row_version` and transactions, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, Classified (+24 more)

### Community 7 - "composition.py"
Cohesion: 0.03
Nodes (60): 15. Known code findings, 2.2 Worker (`worker_app`, `composition.py:517-664`), main(), open_change_service(), _default_store(), _browser_image(), _browser_manifest(), build_artifact_service() (+52 more)

### Community 8 - "typing"
Cohesion: 0.03
Nodes (42): _part_size(), request_bytes(), request_size(), task_message(), StoryAttachmentNote, count_tokens(), media_block(), summarization_token_counter() (+34 more)

### Community 9 - "test_coding_agent.py"
Cohesion: 0.06
Nodes (66): AgentRunError, CodingAgent, CodingAgentConfig, transient_cause(), test_the_deep_agent_plans_and_implements_inside_the_real_sandbox(), png(), call(), ScriptedChatModel (+58 more)

### Community 10 - "ArtifactKind"
Cohesion: 0.04
Nodes (40): ArtifactError, ArtifactIntegrityError, ArtifactNotFoundError, ArtifactRedactionError, ArtifactSecretError, ArtifactStorageError, ArtifactTooLargeError, ArtifactKind (+32 more)

### Community 11 - "test_workspace_limits.py"
Cohesion: 0.04
Nodes (49): evaluate(), _key(), LimitBreach, measure(), _SpaceArbiter, WorkspaceMonitor, WorkspaceQuota, _open_fds() (+41 more)

### Community 12 - "receive.py"
Cohesion: 0.05
Nodes (66): 3.1 Webhook verification (Lambda), adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor, CommentEvent, _CommentEvent (+58 more)

### Community 13 - "ArtifactScope"
Cohesion: 0.05
Nodes (53): recorded_prs(), ArtifactScope, ScopedArtifacts, ArtifactService, AttachmentBundle, AttachmentCollector, _list(), _records() (+45 more)

### Community 14 - "attachments.py"
Cohesion: 0.04
Nodes (74): media_tokens(), AttachmentInput, _note(), Budget, Candidate, check_content(), check_metadata(), context_budget_reason() (+66 more)

### Community 15 - "Coordinator"
Cohesion: 0.04
Nodes (21): 5.6 Job kinds, 8.5 Dead jobs: every DEAD path runs the job kind's hook, blocked_by_validation(), clarification_detail(), _blocked_report(), ChildContext, Coordinator, parent_report_id() (+13 more)

### Community 16 - "FileChange"
Cohesion: 0.06
Nodes (79): Platform test result capture (ADR-024), ChangeOp, FileChange, _names_changed_file(), ChangesetDocument, ChangesetFile, Decision, _docker() (+71 more)

### Community 17 - "Table"
Cohesion: 0.05
Nodes (72): _system_random(), Table, acli(), cli(), cli_env(), _env(), _job(), test_changes_approve_is_hash_bound_and_sends_the_resume_job() (+64 more)

### Community 18 - "test_pipeline_floci.py"
Cohesion: 0.05
Nodes (56): docker(), Resources, KillOnFirstCall, main(), all_s3_objects(), assert_token_never_stored(), change_items(), child_implementation_script() (+48 more)

### Community 19 - "os"
Cohesion: 0.04
Nodes (52): _is_regular_file(), dead(), docker_client_env(), egress_hosts(), pid_alive(), check_image_present(), _image_missing(), _requirements() (+44 more)

### Community 20 - "MemoryChanges"
Cohesion: 0.06
Nodes (46): IntakeHandler, MemoryChanges, live_resolver(), RepositoryJira, FakeMappings, authority(), test_a_table_writer_cannot_forge_replace_or_reuse_an_approval(), test_revocation_expiry_and_a_disallowed_actor_fail_closed() (+38 more)

### Community 21 - "pathlib"
Cohesion: 0.04
Nodes (38): 7.7 Workspace limits, meta.json and the reaper, _exact(), wrapper(), _has_exact_case(), InvalidChangeError, ProtectedPathError, UnsafePathError, UnsupportedEntryError (+30 more)

### Community 22 - "runtime.py"
Cohesion: 0.05
Nodes (49): current_claim(), JobLease, AttemptGetter, AttemptStatusReader, Clock, decide(), Evidence, LeaseState (+41 more)

### Community 23 - "test_agent_tools.py"
Cohesion: 0.05
Nodes (74): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+66 more)

### Community 24 - "revision.py"
Cohesion: 0.05
Nodes (18): 6.2.1 Review revision job (`code_change.revise`, ADR-022), CommentReader, PullRequestReader, RevisionConflictError, RevisionStore, can_transition(), newest_delivered(), predecessors() (+10 more)

### Community 25 - "DynamoSqsJobQueue"
Cohesion: 0.05
Nodes (28): decode_json(), decode_timestamp(), encode_epoch_seconds(), encode_json(), encode_timestamp(), new_job(), NewJob, _code() (+20 more)

### Community 26 - "test_multirepo.py"
Cohesion: 0.07
Nodes (75): 11.5 Multi-repository parent and child, ArtifactIntegrityError, MultiRepoBlockedError, ChildStatus, ReportState, CommentResult, declare(), artifact_service() (+67 more)

### Community 27 - "Settings"
Cohesion: 0.03
Nodes (25): 2.3 Configuration loading, 2. Composition, _configured(), _settings_for_run(), credentials_are_dummy(), build_attachment_collector(), _create_checkout_storage_parent(), _local_endpoint() (+17 more)

### Community 28 - "Outcome"
Cohesion: 0.06
Nodes (50): 3.2 Dedupe and enqueue (one transaction), 3. Jira intake, DeliveryIdReused, Outcome, PersistenceError, ReceivedDelivery, _comment_taken(), _CommentTaken (+42 more)

### Community 29 - "ProcessResult"
Cohesion: 0.07
Nodes (68): ProcessResult, answer(), honest_response(), _launcher(), launcher_module(), payload(), FakeRunner, fill() (+60 more)

### Community 30 - "DockerWorkspaceRuntime"
Cohesion: 0.06
Nodes (30): OwnershipReader, ReapPolicy, DockerWorkspaceRuntime, finish(), kill(), kill(), _empty_directory(), _lexists() (+22 more)

### Community 31 - "test_session.py"
Cohesion: 0.06
Nodes (66): secret_variants(), BrowserSessionError, test_a_network_listing_failure_fails_the_session_closed(), test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash(), test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy(), test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails(), test_session_ids_are_96_bits_and_tmpfs_is_nodev(), test_the_session_passes_only_this_jobs_targets_to_the_proxy_container() (+58 more)

### Community 32 - "CodeChangeAttempt"
Cohesion: 0.05
Nodes (24): CodeChangeService, retry_concurrent(), wrapper(), retry_delay(), RetryingService, ActiveAttemptError, ApprovalRequiredError, ChangeError (+16 more)

### Community 33 - "BaselineError"
Cohesion: 0.06
Nodes (29): BaselineReaders, ProviderRepository, RepositoryBaselineReader, VerifiedBaseline, BaselineError, BaselineFile, TargetBaselineProvider, VerifiedBaselineSource (+21 more)

### Community 34 - "BrowserSession"
Cohesion: 0.07
Nodes (57): BrowserCommandError, BrowserSession, _finish(), _labels(), _ro_mount(), bodies(), login(), _requirements() (+49 more)

### Community 35 - "dataclasses"
Cohesion: 0.06
Nodes (53): CommandStatus, WorkspaceStatus, test_exceeding_the_memory_limit_kills_the_command_not_the_host(), created(), ListBaseline, make_runtime(), spec(), test_a_bundle_under_the_root_is_mounted_read_only_for_validation() (+45 more)

### Community 36 - "test_outcome_classification.py"
Cohesion: 0.06
Nodes (74): CommandResult, _artifacts(), chk(), classify_captured(), classify_run(), _input(), _old_report(), _pytest_result() (+66 more)

### Community 37 - "Job"
Cohesion: 0.06
Nodes (49): Job, BeatScriptQueue, _dead(), HangingBeatQueue, job(), MemoryQueue, _ok(), _retry() (+41 more)

### Community 38 - "usage_store.py"
Cohesion: 0.05
Nodes (41): AttemptPointers, decode_decimal(), decode_int(), decode_uuid(), encode_decimal(), CorruptItemError, DocumentTooLargeError, _opt_str() (+33 more)

### Community 39 - "DockerSandbox"
Cohesion: 0.04
Nodes (25): WorkspaceRuntimeError, ContainerLimits, _mkdir_or_disk(), workspace_root_label(), DockerSandbox, _run_capped(), sandbox_run_argv(), SandboxLimits (+17 more)

### Community 40 - "test_result_capture.py"
Cohesion: 0.06
Nodes (69): ChangeFocus, extract_frame(), output(), _remove_frames(), _strip_partial_header(), verify_run(), focus(), frame() (+61 more)

### Community 41 - "test_browser_e2e_local.py"
Cohesion: 0.07
Nodes (46): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), _requirements(), rig_with(), run_agent() (+38 more)

### Community 42 - "inventory.py"
Cohesion: 0.06
Nodes (24): compact_inventory(), ExcludedPath, _Facts, failed_inventory(), InventoryNotice, InventoryReader, _join(), load_ini() (+16 more)

### Community 43 - "httpx"
Cohesion: 0.06
Nodes (44): _Budget, classify(), gate_key(), GitHubRateLimitedError, GitHubRequestBudgetError, http_date_epoch(), _int_header(), RateLimit (+36 more)

### Community 44 - "ConfigurationError"
Cohesion: 0.05
Nodes (48): 7.8.1 Sandbox acceptance and execution image identity, Decision, _release_manifest(), require_execution_image(), _require_image_identity(), _require_release_identity(), ConfigurationError, _has_digest() (+40 more)

### Community 45 - "pydantic"
Cohesion: 0.05
Nodes (29): _document(), _load_settings(), run_github(), _text(), _verify(), GitHubAuthError, GitHubTokenAuth, rate_limited() (+21 more)

### Community 46 - "test_lambda_handler.py"
Cohesion: 0.08
Nodes (61): WebhookHandler, http_api_event(), body_bytes(), payload(), InMemoryWebhookRepository, call(), error_code(), _Exploding (+53 more)

### Community 47 - "test_login_adapter.py"
Cohesion: 0.08
Nodes (64): BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession, new_scope(), opened(), Opened (+56 more)

### Community 48 - "run_launcher"
Cohesion: 0.07
Nodes (60): id_hashes(), LauncherRun, run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away() (+52 more)

### Community 49 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (52): _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options(), Profile (+44 more)

### Community 50 - "test_dependency_preparer.py"
Cohesion: 0.08
Nodes (53): PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), value_after(), FakeDocker (+45 more)

### Community 51 - "live_resolver.py"
Cohesion: 0.05
Nodes (30): 3.4 Repository resolution (live, PAT-authorised; no model), check_repositories(), resolve_declared(), RepositoryAccess, named_reference(), plan_dependencies(), Preflight, preflight_repositories() (+22 more)

### Community 52 - "publisher.py"
Cohesion: 0.08
Nodes (24): 8. GitHub integration, DeliveryError, WorkflowError, DeliveryReceipt, DeliveryRequest, DeliveryStep, PullRequestState, tree_hash() (+16 more)

### Community 53 - "test_dependency_inventory.py"
Cohesion: 0.08
Nodes (64): LockfileRecord, ManifestRecord, RepositoryInventory, inventory_repository_tree(), _bytes(), _codes(), _config(), _dump() (+56 more)

### Community 54 - "browser/test_evidence.py"
Cohesion: 0.07
Nodes (53): _check_pixel_stream(), _check_png(), _chunk_length_ok(), EvidenceStoreError, _one_line(), safe_page_url(), safe_title(), ScreenshotInvalidError (+45 more)

### Community 55 - "test_slice5_security_fixes.py"
Cohesion: 0.05
Nodes (47): 14. Slice 2: the browser runtime (implemented and verified on real Docker), test_get_and_head_still_work_while_a_grant_is_open(), driver(), _PlaywrightError, Route, test_a_page_cannot_flood_the_model_with_a_giant_title_or_url(), test_a_popup_is_closed_but_the_main_page_is_not(), test_console_and_page_errors_are_bounded_and_cleared_by_reading() (+39 more)

### Community 56 - "test_baseline_reader.py"
Cohesion: 0.08
Nodes (57): blob_bytes(), commit(), git(), reader_rig(), ReaderRig, add_member(), run(), copy_all() (+49 more)

### Community 57 - "make_rig"
Cohesion: 0.08
Nodes (48): FakeReporter, make_rig(), _container(), durable(), FakePreparer, jira_reports(), kinds(), _patch_baseline_files() (+40 more)

### Community 58 - "steps.py"
Cohesion: 0.05
Nodes (20): canonical_json(), branch_name(), commit_message(), DependencyBundle, DependencyPreparer, inventory_summary(), PythonDependencyToolchain, DependencyToolchain (+12 more)

### Community 59 - "ReferenceRefusedError"
Cohesion: 0.05
Nodes (39): ReferenceDocument, ReferenceRefusedError, address_is_public(), HttpReferenceFetcher, _resolve(), fetcher(), html_to_text(), ok() (+31 more)

### Community 60 - "deploy_webhook_lambda_floci.py"
Cohesion: 0.06
Nodes (38): _code(), delete(), deploy(), DeployError, _ensure_api(), _ensure_function(), _ensure_role(), find_api_ids() (+30 more)

### Community 61 - "ParentStatus"
Cohesion: 0.09
Nodes (33): ParentStatus, decode_enum(), _child(), _child_values(), DynamoMultiRepoStore, _in(), _opt_str(), _parent() (+25 more)

### Community 62 - "test_operations.py"
Cohesion: 0.06
Nodes (33): _ExecutorCostQuery, FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue() (+25 more)

### Community 63 - "keys.py"
Cohesion: 0.08
Nodes (50): 4.3 Entities and key patterns, encode_uuid(), _Refused, active_attempt_guard(), agent_thread(), approval(), approval_prefix(), approval_revocation() (+42 more)

### Community 64 - "Worker"
Cohesion: 0.05
Nodes (12): 8.1 State machine, JobQueue, _cancelled_by(), _code(), _lost(), Worker, test_a_dead_hook_cut_off_by_the_maintenance_budget_counts_as_a_failure(), test_a_job_claimed_after_stop_is_given_back_with_its_attempt() (+4 more)

### Community 65 - "session.py"
Cohesion: 0.06
Nodes (22): 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), Credential, CredentialStore, BrowserEvidenceContext, BrowserEvidenceSink, DockerBrowserProvider, LoginAttempts, _origin() (+14 more)

### Community 66 - "change_store.py"
Cohesion: 0.07
Nodes (28): 5.1 Unit of work, ChangeConflictError, ConcurrentModificationError, _approval(), _attempt(), _attempt_refused(), failure(), DynamoChangeStore (+20 more)

### Community 67 - "test_credentials.py"
Cohesion: 0.11
Nodes (56): load_credentials(), code_of(), doc(), entry(), load_doc(), test_a_directory_instead_of_a_file_is_refused(), test_a_duplicate_host_inside_one_entry_is_refused(), test_a_fifo_is_not_a_regular_file() (+48 more)

### Community 68 - "ImplementationPlan"
Cohesion: 0.05
Nodes (30): 4.7 Checkpoints and S3 offload, 9.4 Configuration (approved), Revision slots (2026-12-08), Compatibility test, Review revisions (ADR-022), AgentRunUsage, _without(), StoryContext (+22 more)

### Community 69 - "test_resolver_tls_docker.py"
Cohesion: 0.06
Nodes (37): _drain(), _feed(), SubprocessRunner, EgressViaTestNetwork, Index, Pki, _preparer(), RecordingRunner (+29 more)

### Community 70 - "metadata_verifier.py"
Cohesion: 0.06
Nodes (31): attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier, published_hashes(), trust_context(), WheelVerification, fetcher() (+23 more)

### Community 71 - "test_lambda_package.py"
Cohesion: 0.06
Nodes (38): application_files(), archive_contents(), build_package(), check_no_secret_names(), collect_site_files(), _install_dependencies(), main(), module_closure() (+30 more)

### Community 72 - "Any"
Cohesion: 0.05
Nodes (29): gh_check(), main(), _Artifacts, healthy(), test_dry_run_prints_the_summary_and_sends_nothing(), test_malformed_key_is_refused_before_anything_else(), _post(), _status_stores() (+21 more)

### Community 73 - "datetime"
Cohesion: 0.05
Nodes (7): AttemptListing, ChangeStore, ChangeUnitOfWork, CodeChangeRequest, MemoryChangeStore, _State, test_an_approval_row_without_caller_identity_still_loads()

### Community 74 - "jira/errors.py"
Cohesion: 0.07
Nodes (21): run(), JiraAuthenticationError, JiraIntegrationError, JiraInvalidIssueReferenceError, JiraIssueNotFoundError, JiraPermissionError, JiraRateLimitError, JiraResponseError (+13 more)

### Community 75 - "json"
Cohesion: 0.08
Nodes (31): docker(), main(), _delete_bucket(), _delete_queues(), _delete_tables(), _describe(), _queue_attributes(), _run() (+23 more)

### Community 76 - "ArtifactMeta"
Cohesion: 0.07
Nodes (9): ArtifactMeta, ArtifactStore, _prefix(), S3Backdoor, TestS3StoreContract, ArtifactBackdoor, ArtifactStoreContract, FailingArtifacts (+1 more)

### Community 77 - "test_run_issue.py"
Cohesion: 0.11
Nodes (42): attachment_preview(), check_environment(), preflight(), test_run_issue_preflight_prints_the_live_fix_without_registering(), _adf(), _denied(), _failed(), _Fleet (+34 more)

### Community 78 - "test_workflow.py"
Cohesion: 0.07
Nodes (33): build_graph(), checked_thread_id(), _config(), WorkflowRunner, test_the_runner_starts_on_one_saver_and_resumes_on_another(), FakeGraph, paused_rig(), resume_job() (+25 more)

### Community 79 - "re"
Cohesion: 0.05
Nodes (33): test_terraform_and_bootstrap_enable_the_same_ttl_attributes(), _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux(), test_the_evidence_is_kept_even_when_a_step_fails() (+25 more)

### Community 80 - "CommentJira"
Cohesion: 0.09
Nodes (34): marker(), report_text(), ReportState, rig(), test_a_permanent_failure_is_recorded_once(), test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), test_cancel_settles_only_a_pending_report() (+26 more)

### Community 81 - "test_source_coverage.py"
Cohesion: 0.12
Nodes (42): coverage(), delete(), mod(), new(), passing(), run(), plan(), test_a_changed_module_imported_by_a_passing_test_passes() (+34 more)

### Community 82 - "prompts.py"
Cohesion: 0.07
Nodes (34): _single_agent_profile(), MultiRepoBrief, _attachments_text(), _browser_block(), _forbids_tests(), implementation_system(), implementation_task(), _multi_repo_block() (+26 more)

### Community 83 - "StepResult"
Cohesion: 0.09
Nodes (9): Nodes, _out(), GateState, StepResult, WorkflowSteps, after(), after_validate(), WorkflowState (+1 more)

### Community 84 - "test_collector_hardening.py"
Cohesion: 0.11
Nodes (38): Failure policy, Reason codes (prompt and Jira report show the code as is), encrypted_pdf(), pdf(), png_of_size(), test_the_memo_keeps_only_digests_and_integers(), artifacts(), att() (+30 more)

### Community 85 - "test_publisher_unit.py"
Cohesion: 0.10
Nodes (43): DeliveryTarget, Fault, publish_rig(), base_request(), NoNetwork, posts(), publisher(), target() (+35 more)

### Community 86 - "run_issue.py"
Cohesion: 0.06
Nodes (28): load_settings(), build_event(), check_story(), describe_response(), printable(), RefusedError, require_loopback(), serialize() (+20 more)

### Community 87 - "DestinationPolicy"
Cohesion: 0.07
Nodes (27): _browser_policy(), canonical_host(), DestinationPolicy, _embedded_ipv4(), endpoint_denials(), is_private(), parse_ip(), parse_legacy_ipv4() (+19 more)

### Community 88 - "test_browser_e2e_offline.py"
Cohesion: 0.09
Nodes (34): image_sha(), passwords(), scope_of(), status(), store(), test_a_cancellation_mid_phase_closes_the_session(), test_a_model_failure_mid_phase_closes_the_session_and_fails_the_attempt(), respond() (+26 more)

### Community 89 - "pytest"
Cohesion: 0.09
Nodes (43): discover_repository_dependencies(), discover_dependencies_from_files(), Colour, test_decimals_are_plain_strings(), test_json_documents_over_300_kb_are_refused_with_a_domain_error(), test_json_is_compact_and_keeps_key_order_and_unicode(), test_malformed_timestamps_are_corrupt(), test_naive_timestamps_are_refused() (+35 more)

### Community 90 - "test_story_and_reporting.py"
Cohesion: 0.07
Nodes (25): 9. Durable Jira reporting, acceptance_criteria(), _adf(), _adf_text(), _classify(), CommentStatus, JiraOutcomeReporter, ReportOutcome (+17 more)

### Community 91 - "docker/dependencies.py"
Cohesion: 0.07
Nodes (15): Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Supply chain, Workspace cleanup is a different mechanism, LockedPackage, DockerDependencyPreparer (+7 more)

### Community 92 - "release_manifest.py"
Cohesion: 0.08
Nodes (29): image_label(), _ImageManifest, _load(), load_release_manifest(), ManifestError, _no_duplicates(), release_image_state(), gone() (+21 more)

### Community 93 - "fake_github.py"
Cohesion: 0.07
Nodes (25): BaselineEntry, DeliveryOutcome, DeliveryPublisher, DeliveryPublishers, publishers(), later_policy(), _no_sleep(), PublishRig (+17 more)

### Community 94 - "JiraIssue"
Cohesion: 0.08
Nodes (22): JiraAttachment, JiraCommentList, JiraCustomField, JiraIssue, JiraProject, JiraRichText, JiraUser, _Model (+14 more)

### Community 95 - "RepositorySelectionError"
Cohesion: 0.08
Nodes (20): normalise_keyword(), parse_declaration(), map_keywords(), MappedRepository, _reference(), RepositoryResolution, _text(), RepositorySelectionError (+12 more)

### Community 96 - "delivered"
Cohesion: 0.10
Nodes (40): delivered(), paused_at_final(), test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused(), test_a_comment_whose_author_differs_from_the_signed_event_is_refused(), test_a_crash_after_the_attempt_started_resumes_it_and_never_starts_another(), test_a_dead_job_after_the_attempt_started_ends_and_reports_it(), test_a_deleted_or_invisible_comment_is_refused() (+32 more)

### Community 97 - "operations.py"
Cohesion: 0.07
Nodes (20): 6.3 Approvals, _actor(), _approver(), ApproverIdentityError, _changes(), _costs(), _hard_exit(), _jobs() (+12 more)

### Community 98 - "test_pytest_env.py"
Cohesion: 0.10
Nodes (36): 7.4.1 Pytest plugins, pytest_env(), _release(), container_env(), launcher_argv(), PythonContainerToolchain, runs_pytest(), install() (+28 more)

### Community 99 - "test_revision_slots.py"
Cohesion: 0.09
Nodes (37): before_start(), start(), _crash_naming_the_attempt(), _overlapped(), _set(), test_a_change_before_the_agent_starts_runs_no_model_and_spends_no_slot(), test_a_crash_before_the_record_names_its_attempt_adopts_that_attempt(), crash() (+29 more)

### Community 100 - "test_dead_jobs.py"
Cohesion: 0.10
Nodes (28): intake_report_id(), attempt_in(), dead(), durable_intake(), FakeChild, FakeCoordinator, FakeStore, FlakyStore (+20 more)

### Community 101 - "LocalFilesystemArtifactStore"
Cohesion: 0.07
Nodes (19): LocalFilesystemArtifactStore, artifacts(), artifacts(), artifacts(), service(), backdoor(), files_of(), FilesystemBackdoor (+11 more)

### Community 102 - "targets.py"
Cohesion: 0.10
Nodes (41): BrowserTarget, _canonical_target_host(), extract_targets(), _label_before(), normalize_url(), NormalizedUrl, Outcome, _rank() (+33 more)

### Community 103 - "repositories.py"
Cohesion: 0.07
Nodes (20): job_grants(), response_message(), _body(), _error(), _forbidden(), GitHubRepositoryClient, _grant_page(), _require_scope() (+12 more)

### Community 104 - "mapper.py"
Cohesion: 0.09
Nodes (36): _full_jitter(), _custom_field(), _internal_note(), _is_option(), map_attachments(), map_comment(), map_issue(), map_project() (+28 more)

### Community 105 - "StoryAttachment"
Cohesion: 0.06
Nodes (18): 6.4 The Deep Agent, Flow, Known live-provider limits (not verified live), Multimodal Jira attachments (design), Not in scope, Provider representation, Security boundaries (unchanged or added), Serialized request size (+10 more)

### Community 106 - "argparse"
Cohesion: 0.09
Nodes (21): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+13 more)

### Community 107 - "rules.py"
Cohesion: 0.07
Nodes (33): 7.1 Image, 7.2 Agent sandbox (one per phase), 7.3 Workspace baseline (no git clone), 7.4.4 Jira wording, 7.4.6 Source coverage, 7.4 Validation, 7.5 Dependency provisioning and egress proxy, 7.6 Cleanup (+25 more)

### Community 108 - "test_review_fixes.py"
Cohesion: 0.09
Nodes (32): _body_length(), parse_request(), big(), Captures, chunk(), crafted_png(), png_code(), post() (+24 more)

### Community 109 - "test_transient_step_errors.py"
Cohesion: 0.09
Nodes (32): TransientStepError, agent_error(), anthropic_status(), at_deliver_github_read(), at_implement_model(), at_implement_store(), at_plan_jira(), at_plan_model() (+24 more)

### Community 110 - "test_revision_dynamo.py"
Cohesion: 0.10
Nodes (29): revision_id_for(), DynamoRevisionStore, _SlotRefused, by_entity(), delivered_attempt(), items(), record(), repo() (+21 more)

### Community 111 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 112 - "make_client"
Cohesion: 0.09
Nodes (28): make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected(), test_non_object_json_rejected() (+20 more)

### Community 113 - "multirepo.py"
Cohesion: 0.06
Nodes (26): 3.3 Intake job (`code_change.intake`), repository_mappings(), declarations_of(), RepositoryMappingReader, resolve_summary(), _clean_ref(), DeclarationError, dependency_order() (+18 more)

### Community 114 - "test_execution_adapters.py"
Cohesion: 0.12
Nodes (28): 7.4.3 Repair eligibility and routing, blocking_reason(), bound_tests(), check(), Counting, engine_run(), FakeChecks, FakeDependencies (+20 more)

### Community 115 - "test_preflight.py"
Cohesion: 0.08
Nodes (25): declarations_for(), test_the_owner_preflight_record_is_stored_without_any_token(), Hub, Changes, durable(), Queue, Reporter, coordinator() (+17 more)

### Community 116 - "FakeGitHub"
Cohesion: 0.11
Nodes (3): Request, MultiHub, FakeGitHub

### Community 117 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (40): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+32 more)

### Community 118 - "test_result_capture_fix_wave2.py"
Cohesion: 0.12
Nodes (37): _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check(), test_a_config_file_or_rootdir_that_differs_from_the_baselines_forces_the_check() (+29 more)

### Community 119 - "test_llm_provider.py"
Cohesion: 0.11
Nodes (31): require_worker_environment(), build_chat_model(), bedrock(), floci_bedrock(), s(), test_an_empty_bedrock_endpoint_means_real_bedrock(), test_anthropic_builds_the_claude_api_model_without_a_network_call(), test_anthropic_retries_rate_limits_within_the_policy() (+23 more)

### Community 120 - "FakeDriver"
Cohesion: 0.14
Nodes (27): FakeDriver, one(), req(), run(), go(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered() (+19 more)

### Community 121 - "cli/mappings.py"
Cohesion: 0.12
Nodes (21): _run(), run_mappings(), RepositoryMapping, DynamoRepositoryMappingStore, MappingExistsError, _MappingKey, MappingNotFoundError, _now() (+13 more)

### Community 122 - "test_intake_resolution.py"
Cohesion: 0.12
Nodes (25): repo_state(), ScriptedAccess, mapping_item(), live_coordinator(), test_children_follow_dependencies_then_the_declared_order(), test_every_child_carries_the_target_the_live_check_authorised(), test_more_repositories_than_the_limit_are_refused_without_extra_requests(), test_one_bad_reference_fails_the_whole_story_before_any_child() (+17 more)

### Community 123 - "test_delivery_and_report_retry.py"
Cohesion: 0.09
Nodes (18): recovery_for(), RetryQueue, worker_for(), automatic_rig(), failing_validation(), FailingReporter, status(), test_a_dead_hook_whose_failure_report_cannot_be_saved_is_listed_again() (+10 more)

### Community 124 - "test_proxy.py"
Cohesion: 0.12
Nodes (28): fetch(), get(), make_proxy(), ok(), start_server(), test_a_connect_timeout_is_a_502_not_a_hang(), test_a_long_one_way_download_is_not_cut_by_the_quiet_client_side(), test_a_name_that_resolves_to_infrastructure_is_refused() (+20 more)

### Community 125 - "source_coverage.py"
Cohesion: 0.08
Nodes (23): _ancestors(), _beside(), classify(), _computed_import(), evaluate(), Evidence, import_targets(), _imports() (+15 more)

### Community 126 - "test_portable_paths.py"
Cohesion: 0.11
Nodes (31): find_repository_root(), ensure_private_root(), _refuse(), storage_root_diagnostic(), checkout(), make_checkout(), notes(), settings() (+23 more)

### Community 127 - "DurableJiraReporter"
Cohesion: 0.07
Nodes (5): 5.7 Dead hooks and maintenance, DurableJiraReporter, JiraReportStore, _Missing, ReportClaim

### Community 128 - "pipeline.py"
Cohesion: 0.10
Nodes (19): AcceptanceCommandError, AcceptanceError, CommandResult, checkbox_state(), document_hashes(), _block(), _cases(), CommandRunner (+11 more)

### Community 129 - "test_task_options_rules.py"
Cohesion: 0.11
Nodes (31): changeset_violations(), is_test_path(), plan_violations(), TaskOptionViolation, _cases(), change(), test_a_long_chain_of_names_stays_fast(), test_a_parser_resource_error_is_a_violation() (+23 more)

### Community 130 - "find_secrets"
Cohesion: 0.07
Nodes (14): find_secrets(), SecretFinding, add_parsers(), _reason(), host_allowed(), _hosts(), normalize_host(), ReferenceSources (+6 more)

### Community 131 - "AI Code Change Agent: Low-Level Design"
Cohesion: 0.06
Nodes (35): 5. Container and runtime architecture, 10. Artifact storage, 11.1 Request lifecycle, 11.2 Job lifecycle (`JobStatus`), 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11. State machines, 12.1 Fields (+27 more)

### Community 132 - "aws_lambda_function.webhook"
Cohesion: 0.10
Nodes (38): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role.webhook, aws_lambda_function.webhook (+30 more)

### Community 133 - "test_proxy_ready_gate.py"
Cohesion: 0.12
Nodes (21): BrowserProxy, HostAddresses, main(), fake_dns(), make(), failing(), started(), test_a_failing_lookup_keeps_the_proxy_refusing() (+13 more)

### Community 134 - "test_delivery_evidence.py"
Cohesion: 0.11
Nodes (32): captured(), honest(), runs_tests(), answer(), on_run(), automatic(), awaiting_final(), kinds() (+24 more)

### Community 135 - "test_workflow_browser.py"
Cohesion: 0.12
Nodes (25): FakeProvider, _Port, rig_for(), status(), test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result(), test_a_labelled_target_gets_one_fresh_session_per_phase_run() (+17 more)

### Community 136 - "test_change_store_dynamo.py"
Cohesion: 0.12
Nodes (27): attempt_at_plan_approval(), calls(), collection(), seed_request(), service(), StepClock, test_a_base_commit_change_is_refused(), test_a_lost_race_on_the_attempt_is_a_concurrent_modification() (+19 more)

### Community 137 - "test_makefile.py"
Cohesion: 0.13
Nodes (30): _cli(), _parsed(), _phony(), _recipe(), _repo_make(), _targets(), test_acceptance_cleans_up_on_any_exit(), test_approval_key_prints_a_new_key_and_writes_nothing() (+22 more)

### Community 138 - "test_settings.py"
Cohesion: 0.11
Nodes (31): s(), test_a_deployed_worker_or_cli_loads_without_the_webhook_keys(), test_a_removed_write_switch_left_in_an_old_env_file_is_ignored(), test_aws_defaults_name_the_local_resources(), test_aws_resource_names_are_validated(), test_aws_settings_use_only_acca_names(), test_configured_github_outside_development_and_test_requires_a_manual_final_gate(), test_cost_settings_are_read_from_the_environment() (+23 more)

### Community 139 - "AttemptStatus"
Cohesion: 0.13
Nodes (25): AttemptStatus, can_transition(), latest_report(), OptionsJira, ran_tests(), rig_with(), run(), test_a_plan_that_would_violate_a_file_option_is_refused_by_the_plan_policy() (+17 more)

### Community 140 - "test_linux_sandbox_acceptance.py"
Cohesion: 0.14
Nodes (26): inspect(), mounts(), networks(), test_the_python_and_browser_runtimes_share_nothing(), Box, box(), _dependency_argv(), _docker() (+18 more)

### Community 141 - "test_aws_clients.py"
Cohesion: 0.10
Nodes (14): 8.2 Flows, AWS services (DynamoDB, SQS, S3), client_config(), heartbeat_config(), capture(), before_send(), local_settings(), _Raw (+6 more)

### Community 143 - "tools.py"
Cohesion: 0.08
Nodes (19): Allowed commands, Dependency preparation (ADR-010), Documentation research (harness side), Execution image, Pytest plugins and validation outcomes, Python execution and documentation research, Sandbox, render() (+11 more)

### Community 144 - "score.py"
Cohesion: 0.13
Nodes (26): _junit(), _terraform(), GateSpec, blocked(), Case, _file_of(), _junit_gate(), parse_junit() (+18 more)

### Community 145 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (26): classify_resolver_failure(), corporate_ca_certificates(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer() (+18 more)

### Community 146 - "test_live_repository_check.py"
Cohesion: 0.10
Nodes (21): WorkflowPreconditionError, ProfileReader, builtin_profile(), pat_auth(), body(), _connect(), _no_sleep(), no_wait_policy() (+13 more)

### Community 147 - "MemStore"
Cohesion: 0.08
Nodes (6): ReportClaim, HandlerChanges, MemStore, Paused, run_dependent_with(), test_a_tampered_contract_fails_the_dependent_before_any_agent_or_workspace()

### Community 148 - "test_reference_search.py"
Cohesion: 0.13
Nodes (23): SearchHit, SearchResult, AnthropicDocumentSearch, FakeMessages, FakeSearcher, provider(), result_block(), test_a_billed_search_error_is_recorded_and_refused_to_the_agent() (+15 more)

### Community 149 - "test_browser_release.py"
Cohesion: 0.16
Nodes (24): BrowserReleaseManifest, load_browser_release_manifest(), _fresh_cache(), _image_of(), _manifest(), Probe, _settings(), _start() (+16 more)

### Community 150 - "json_response"
Cohesion: 0.15
Nodes (31): comment_payload(), comments_page(), json_response(), handler(), handler(), _reader(), test_bad_comment_page_shape(), test_comment_total_cap_marks_truncation() (+23 more)

### Community 151 - "Rig"
Cohesion: 0.14
Nodes (22): Rig, assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), run() (+14 more)

### Community 152 - "browser_tools.py"
Cohesion: 0.12
Nodes (27): 15. Slice 3: agent tools, Story targets and worker wiring (implemented), 7. Agent tools (smallest surface), allowed_origins(), build_browser_tools(), browser_click(), browser_console(), browser_fill(), browser_login() (+19 more)

### Community 153 - "Snapshot"
Cohesion: 0.11
Nodes (22): draft_pr_lines(), final_lines(), Plan, RecordedPr, _run(), Snapshot, summary(), _Child (+14 more)

### Community 154 - "JobFailedError"
Cohesion: 0.09
Nodes (18): JobFailedError, ResumeHandler, CheckpointExpiredError, handler(), test_a_dead_hook_gets_the_code_and_a_failing_one_is_listed_again(), refused(), test_a_failing_on_dead_hook_never_escapes(), refused() (+10 more)

### Community 155 - "browser_proxy.py"
Cohesion: 0.09
Nodes (13): _close(), close_response_head(), default_gateways(), _Flow, forward_head(), is_upgrade(), log(), _pipe() (+5 more)

### Community 156 - "FakeContext"
Cohesion: 0.07
Nodes (7): FakeBrowser, FakeContext, _Loc, _LoginPage, __aenter__(), _targets(), test_a_second_submit_url_with_another_or_state_changing_query_is_refused()

### Community 157 - "safety.py"
Cohesion: 0.15
Nodes (23): GitInfo, _git(), inspect_safety(), _load(), _place(), _primary(), read_git(), Safety (+15 more)

### Community 158 - "test_execution_release_candidate.py"
Cohesion: 0.13
Nodes (21): _browser_runtime(), build_candidate(), CandidateError, _inspect(), main(), _run_chrome(), browser_docker(), docker() (+13 more)

### Community 159 - "test_slice4_config.py"
Cohesion: 0.16
Nodes (25): build_browser_provider(), clean_environment(), settings(), test_a_credentials_file_with_wrong_permissions_stops_start_up(), test_a_credentials_path_with_dotdot_is_refused(), test_a_disabled_browser_builds_nothing_and_never_reads_the_file(), test_a_group_readable_directory_stops_start_up(), test_a_missing_credentials_file_stops_start_up() (+17 more)

### Community 160 - "test_reference_hosts.py"
Cohesion: 0.13
Nodes (28): load_reference_sources(), hop(), _public(), site(), handler(), test_a_chain_of_listed_hosts_is_followed(), test_a_missing_host_file_means_no_trusted_host(), test_agent_urls_cannot_carry_story_or_secret_data() (+20 more)

### Community 161 - "dynamo.py"
Cohesion: 0.10
Nodes (14): _empty_bucket(), pytest_collection_modifyitems(), resources(), _docker(), docker_ready(), pytest_collection_modifyitems(), app_table(), create_job_queues() (+6 more)

### Community 162 - "unit/test_composition.py"
Cohesion: 0.11
Nodes (18): describe(), floci_settings(), stub_tables(), test_a_failing_workspace_reaper_does_not_abort_worker_startup(), test_intake_builds_the_dynamodb_webhook_repository_and_no_sqs_or_s3_client(), test_startup_warns_when_automatic_mode_cannot_approve_final(), test_the_jira_reader_fetches_the_task_options_field_when_configured(), test_the_resume_handler_reports_through_the_cleanup_step_and_knows_the_coordinator() (+10 more)

### Community 163 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 164 - "test_checkpointer_dynamo.py"
Cohesion: 0.11
Nodes (11): _blob_graph(), BlobState, _config(), env(), Env, _payload(), test_checkpoints_expire_after_the_configured_retention(), test_floci_enforces_the_dynamodb_item_size_limit() (+3 more)

### Community 165 - "test_jira_webhook_simulator.py"
Cohesion: 0.16
Nodes (20): fetch_issue(), main(), _issue(), _settings(), test_a_summary_the_worker_would_block_is_refused_before_sending(), test_an_unreadable_mapping_table_sends_nothing(), test_bad_key_or_remote_url_is_refused(), test_dry_run_sends_nothing() (+12 more)

### Community 166 - "test_errors.py"
Cohesion: 0.14
Nodes (24): _default_sleep(), assert_clean(), _Broken, cancelled(), failed(), sleeps(), Sleeps, stubbed() (+16 more)

### Community 167 - "browser/runner.py"
Cohesion: 0.10
Nodes (17): _changes_state(), _error(), _fixed_point(), _handle(), _key_names(), _line(), log(), main() (+9 more)

### Community 168 - "test_agent_integration.py"
Cohesion: 0.10
Nodes (17): AgentPhase, story(), test_a_multi_repository_run_is_told_what_the_other_repositories_are_for(), test_a_single_repository_run_is_told_what_its_repository_is_for(), test_nothing_is_added_without_a_mapping(), build(), captured(), _Session (+9 more)

### Community 169 - "test_jira_attachments.py"
Cohesion: 0.10
Nodes (15): BasicAuthenticator, _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable() (+7 more)

### Community 170 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 171 - "acca_pytest_launcher.py"
Cohesion: 0.10
Nodes (12): encode_frame(), _fail(), _final(), id_hash(), id_key(), ids_digest(), _inside(), main() (+4 more)

### Community 172 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 173 - "test_model_fallback.py"
Cohesion: 0.13
Nodes (17): tool(), anthropic_over_fake_http(), client(), handle(), answer(), down(), note(), plan_answer() (+9 more)

### Community 174 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 176 - "dynamodb/__init__.py"
Cohesion: 0.11
Nodes (6): DynamoChangeUnitOfWork, Clock, SystemClock, DynamoJiraReportStore, _record(), _ts()

### Community 177 - "test_bedrock_proxy.py"
Cohesion: 0.10
Nodes (16): _docker(), _image(), Proxy, proxy(), read_file(), settings(), test_a_stream_is_translated_into_bedrock_events(), test_the_proxy_url_is_loopback_so_nothing_leaves_the_machine() (+8 more)

### Community 178 - "test_execution_image.py"
Cohesion: 0.14
Nodes (21): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_context_is_only_dockerfile_and_requirements() (+13 more)

### Community 179 - "test_delivery_eligibility.py"
Cohesion: 0.20
Nodes (25): _evidence(), passed(), baseline(), refusals(), _runner(), test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(), test_a_legacy_report_is_refused_first_as_missing_evidence(), test_a_legacy_report_without_evidence_is_never_deliverable() (+17 more)

### Community 180 - "task_options_rules.py"
Cohesion: 0.12
Nodes (16): _added_cases(), _argvalues(), _bindings(), _bindings_by_name(), _case_sets(), add(), visit(), _collect() (+8 more)

### Community 181 - "jira.py"
Cohesion: 0.13
Nodes (16): VerificationResult, JiraCloudSignatureVerifier, adf(), sign(), test_altered_body_mismatch(), test_malformed_signature(), test_missing_signature(), test_rejects_short_secret() (+8 more)

### Community 182 - "test_checkpointer.py"
Cohesion: 0.10
Nodes (12): checkpoint_serde(), checkpoint_ttl_seconds(), dynamodb_checkpointer(), use_checkpoint_serde(), _build(), RecordingSaver, test_a_checkpoint_with_an_implementation_plan_round_trips_without_a_warning(), test_the_built_saver_uses_the_allow_listed_serializer_everywhere() (+4 more)

### Community 183 - "to_rich_text"
Cohesion: 0.17
Nodes (24): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State, to_rich_text() (+16 more)

### Community 184 - "test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job"
Cohesion: 0.09
Nodes (13): annotations(), mappings_of(), selected(), _never(), Resolver, target_of(), test_a_blocked_multi_repository_intake_is_reported_once(), get_issue() (+5 more)

### Community 185 - "test_env_scripts.py"
Cohesion: 0.25
Nodes (24): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments(), test_apply_is_idempotent() (+16 more)

### Community 186 - "environment"
Cohesion: 0.07
Nodes (29): name, FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_BIND_ADDRESS, FLOCI_SERVICES_UI_IMAGE, FLOCI_STORAGE_MODE, FLOCI_STORAGE_PERSISTENT_PATH, FLOCI_STORAGE_SERVICES_DYNAMODB_ITEM_LAYOUT (+21 more)

### Community 187 - "Approval"
Cohesion: 0.14
Nodes (7): actor_allowed(), _approval_payload(), ApprovalAuthority, format_timestamp(), _mac(), Approval, test_a_changed_payload_an_expired_seal_and_the_wrong_repository_do_not_verify()

### Community 188 - "execution-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 189 - "GateStatus"
Cohesion: 0.18
Nodes (21): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+13 more)

### Community 190 - "queue.py"
Cohesion: 0.09
Nodes (12): claimed(), JobClaim, JobLeaseReader, JobStatus, backoff_seconds(), _correlation_ids(), _LeaseLost, retry_delay_seconds() (+4 more)

### Community 191 - "test_repair_cycles.py"
Cohesion: 0.20
Nodes (19): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+11 more)

### Community 192 - "local_status.py"
Cohesion: 0.13
Nodes (13): Deployment, ngrok_command(), app_table_name(), _depths(), floci(), idle(), infra(), job_queue_name() (+5 more)

### Community 193 - "Duplex"
Cohesion: 0.08
Nodes (6): Duplex, _ProcessDuplex, Spawner, SubprocessSpawner, test_subprocess_spawner_exchanges_lines_with_a_real_process(), test_no_docker_client_environment_holds_the_token()

### Community 194 - "ast"
Cohesion: 0.11
Nodes (16): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_the_reporter_only_adds_a_comment(), imports() (+8 more)

### Community 195 - "test_paths_fs_policy.py"
Cohesion: 0.12
Nodes (15): DirectoryBaseline, base(), test_a_fifo_in_a_tree_never_blocks_a_read_or_a_write(), test_create_never_overwrites_and_modify_needs_an_existing_file(), test_directory_baseline_refuses_symlinks_and_oversize_trees(), test_directory_baseline_streams_files_and_skips_git(), test_manifest_hashes_files_and_fails_closed_on_special_entries(), test_manifest_limits() (+7 more)

### Community 196 - "main.py"
Cohesion: 0.11
Nodes (12): add_acceptance_parser(), add_github_parser(), build_parser(), main(), add_mappings_parser(), run(), _report(), test_a_blocked_report_exits_1() (+4 more)

### Community 197 - "acceptance/report.py"
Cohesion: 0.15
Nodes (15): GateResult, h2_status(), owner_authorization(), AcceptanceReport, _actual(), build_report(), _focus(), _gate() (+7 more)

### Community 198 - "headers"
Cohesion: 0.25
Nodes (22): RejectionCode, headers(), make(), reject_code(), test_content_type_must_be_json(), test_delivery_id_missing_or_malformed_rejected(), test_duplicate_delivery_is_reported_duplicate(), test_every_issue_type_starts_a_change_request() (+14 more)

### Community 199 - "ResolverEgress"
Cohesion: 0.15
Nodes (10): ResolverEgress, test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files(), Docker, PsDocker, test_a_missing_network_is_created_internal_and_proxy_failure_fails_closed(), test_an_empty_allow_list_is_rejected(), test_an_existing_routable_network_is_never_used(), test_only_proxies_of_dead_local_workers_are_reaped() (+2 more)

### Community 200 - "test_stored_target.py"
Cohesion: 0.17
Nodes (15): RefusingPublisher, run(), test_a_branch_pushed_by_an_earlier_delivery_run_is_still_named(), test_a_failure_after_the_branch_was_pushed_names_the_branch(), test_a_failure_before_any_branch_still_says_no_branch_exists(), test_a_grant_revoked_before_publishing_reaches_no_publisher(), test_a_grant_revoked_before_the_baseline_stops_without_a_workspace(), test_a_missing_write_permission_is_terminal_and_names_the_permission() (+7 more)

### Community 201 - "search_docs"
Cohesion: 0.08
Nodes (22): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants, Amendments (2026-11-25, owner-approved), Worker: research tools, ADR-011: Harness-side reference fetching for the coding agent (+14 more)

### Community 202 - "test_execution_references.py"
Cohesion: 0.17
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 203 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.08
Nodes (25): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification, 11. LLM modes, 12. Where data lives, 13. Cost (+17 more)

### Community 204 - "logging.py"
Cohesion: 0.12
Nodes (12): bind_log_context(), configure_logging(), get_logger(), redact_sensitive(), _scrub(), test_a_token_in_any_logged_value_is_masked(), test_the_logging_pipeline_redacts_after_formatting_the_traceback(), handler() (+4 more)

### Community 205 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 206 - "_env.sh"
Cohesion: 0.15
Nodes (20): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, create_table(), ensure_table(), gsi_layout(), 60-dynamodb.sh script (+12 more)

### Community 207 - "browser/ports.py"
Cohesion: 0.12
Nodes (5): StoryBrowserTarget, BrowserPort, BrowserProvider, browser_for_phase(), with_browser_targets()

### Community 208 - "MemoryReportStore"
Cohesion: 0.10
Nodes (4): ReportRecord, MemoryReportStore, raced(), test_a_refusal_whose_request_got_an_attempt_meanwhile_posts_nothing()

### Community 209 - "lambda_handler.py"
Cohesion: 0.16
Nodes (10): error_body(), result_body(), _event_parts(), _headers(), _method(), _Refused, _request_id(), _response() (+2 more)

### Community 210 - "s3.py"
Cohesion: 0.13
Nodes (11): _error_code(), list_keys(), put_if_absent(), read_bounded(), S3ObjectExists, S3ObjectMissing, S3ObjectTooLarge, S3Unavailable (+3 more)

### Community 211 - "test_verify_cli.py"
Cohesion: 0.17
Nodes (12): hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback(), test_json_output_is_one_document_without_the_token() (+4 more)

### Community 212 - "test_change_retry.py"
Cohesion: 0.13
Nodes (8): MemoryChangeUow, assigned(), LosingRaces, lost(), Sleeps, test_a_lost_race_reruns_start_attempt_in_a_new_unit_of_work(), test_every_mutation_is_retried(), test_retries_are_bounded_and_jittered()

### Community 213 - "ApprovalGate"
Cohesion: 0.18
Nodes (16): ApprovalDecision, ApprovalGate, attempt(), test_a_rejection_may_carry_a_bounded_single_line_reason(), test_a_repair_records_its_evidence_and_later_transitions_keep_it(), test_a_working_attempt_may_end_blocked_and_blocked_is_terminal(), test_agent_usage_adds_up_and_stops_at_a_terminal_attempt(), test_an_approval_for_another_hash_is_refused_and_never_counts() (+8 more)

### Community 214 - "test_private_policy.py"
Cohesion: 0.17
Nodes (17): judged(), parse_policy(), policy_for(), test_a_named_host_cannot_move_to_other_private_addresses_during_the_session(), test_a_private_address_the_issue_does_not_name_is_refused(), test_a_target_of_the_issue_may_resolve_to_any_private_form(), test_a_target_that_also_resolves_publicly_may_not_reach_private_addresses(), test_an_http_target_may_upgrade_to_https_but_not_the_reverse() (+9 more)

### Community 215 - "test_rules_and_decision.py"
Cohesion: 0.18
Nodes (12): python_profile(), _input(), baseline(), outcome_for(), quality_profile(), test_a_docker_crash_while_running_tests_fails_rebuild_integrity(), test_a_failing_test_command_fails_validation_with_its_output(), test_a_stored_report_without_command_reasons_still_loads() (+4 more)

### Community 216 - "doctor.py"
Cohesion: 0.18
Nodes (11): arch_label(), ca_status(), check_docker(), check_uv(), classify_error(), default_run(), find_python(), find_tool() (+3 more)

### Community 217 - "test_pipeline.py"
Cohesion: 0.27
Nodes (14): test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), FakeRunner, git_info(), settings(), test_a_changed_owner_document_blocks_the_run(), test_a_failing_suite_stays_blocked_and_owner_stays_unauthorized(), test_a_green_local_run_approves_only_the_technical_gate() (+6 more)

### Community 218 - "Path"
Cohesion: 0.21
Nodes (17): expired(), paused_children(), resume_job(), test_a_child_resumed_after_approval_completes_and_the_parent_waits_for_the_other(), test_a_child_that_stops_at_the_next_gate_does_not_notify_the_parent(), test_a_duplicate_completion_notification_counts_once(), test_a_duplicate_notification_finishes_a_parent_whose_advance_was_lost(), test_a_late_expired_resume_after_retry_child_never_reports_on_the_story() (+9 more)

### Community 219 - "test_architecture.py"
Cohesion: 0.17
Nodes (14): files(), imports(), test_github_adapters_use_rest_only_and_keep_the_token_out_of_urls_and_processes(), test_github_writes_never_merge_force_or_touch_other_verbs(), test_no_redis_no_static_allowlist_and_no_legacy_names(), test_nothing_imports_a_sql_driver_orm_or_migration_tool(), test_only_the_anthropic_and_bedrock_providers_exist(), test_sdk_imports_are_confined() (+6 more)

### Community 220 - "Local end-to-end run: one real Jira issue, one command"
Cohesion: 0.10
Nodes (21): Approval signing key, Approvals, reports and failed jobs, Command reference, Dry run, then the real run, Duplicates, `.env` settings for a real run, Issue Summary, Jira issues, runs and results (+13 more)

### Community 221 - "urllib_parse"
Cohesion: 0.11
Nodes (3): Handler, _redirect(), Handler

### Community 222 - "test_sandbox_cleanup.py"
Cohesion: 0.17
Nodes (7): _PlantsEntry, _Raises, test_an_agent_created_link_or_special_file_fails_the_attempt_closed(), test_the_sandbox_and_workspace_are_cleaned_when_the_agent_raises(), test_the_sandbox_and_workspace_are_cleaned_when_the_phase_is_cancelled(), _to_implementation(), _workspaces()

### Community 223 - "test_report_attachment_section.py"
Cohesion: 0.21
Nodes (11): AttachmentNote, attachment_report_section(), _shown_type(), _Attachments, _report(), _rig(), test_an_unreadable_manifest_does_not_block_the_report(), test_an_untrusted_mime_type_is_shown_only_as_a_plain_type() (+3 more)

### Community 224 - "Page"
Cohesion: 0.22
Nodes (16): fetch(), comment_page_items(), collect_pages(), Page, _fetcher(), fetch(), test_collects_all_pages(), test_empty_first_page() (+8 more)

### Community 225 - "test_workspace_limits_docker.py"
Cohesion: 0.23
Nodes (13): assert_hardened(), Box, box(), _docker(), docker_ready(), inspect(), make(), sandbox() (+5 more)

### Community 226 - "test_login_runner.py"
Cohesion: 0.17
Nodes (12): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), test_login_arguments_are_validated_and_errors_never_echo_values(), test_no_grant_expired_grant_and_used_grant_mean_read_only() (+4 more)

### Community 227 - "JobRetryableError"
Cohesion: 0.14
Nodes (8): 6.2 Refusal, retry and failure paths, 5.4 Retries and failure, JobRetryableError, DeliveryOutcomeUnknownError, FailureReportError, FlakyQueue, claim(), claim()

### Community 228 - "RunnerError"
Cohesion: 0.12
Nodes (9): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision, _cookie_domain_matches(), _parse_args(), RunnerError, test_a_header_value_is_reduced_to_a_plain_code() (+1 more)

### Community 229 - "TaskOption"
Cohesion: 0.15
Nodes (5): TaskOptions, TaskOption, _options_line(), _report_options(), test_options_combine_and_each_violation_is_reported_once_per_option()

### Community 230 - "test_settings_docs.py"
Cohesion: 0.18
Nodes (14): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_exactly_the_settings_once_each(), test_env_example_marks_exactly_the_secret_settings_as_secret() (+6 more)

### Community 231 - "check_execution_image.py"
Cohesion: 0.21
Nodes (9): build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image(), main(), resolve_image() (+1 more)

### Community 232 - "credentials.py"
Cohesion: 0.18
Nodes (9): CredentialError, _host(), _parse(), _ports(), _text(), valid_host_name(), test_a_parent_directory_others_can_use_is_refused(), test_a_parent_directory_owned_by_someone_else_is_refused() (+1 more)

### Community 233 - "parse_task_options"
Cohesion: 0.25
Nodes (12): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_each_label_is_one_option(), test_free_text_in_the_description_is_never_an_option() (+4 more)

### Community 234 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.11
Nodes (18): 1. Daily commands, 3. How to read a failed issue, 4. Issue attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-issue`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/acca revise`, ADR-022), Commit identity (+10 more)

### Community 235 - "publish"
Cohesion: 0.12
Nodes (18): BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs, publish, verify, reference, contents, packages (+10 more)

### Community 236 - "test_commit_identity.py"
Cohesion: 0.18
Nodes (9): build_delivery_publishers(), commit_identity(), CommitIdentity, settings(), test_an_invalid_identity_email_is_refused_without_echoing_it(), test_an_unusable_identity_name_is_refused(), test_pull_request_creation_without_a_whole_identity_fails_at_composition(), test_the_identity_is_read_and_trimmed() (+1 more)

### Community 237 - "test_webhook_ingress_policy.py"
Cohesion: 0.19
Nodes (11): _actions(), _policy(), _statement(), test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only(), test_dynamodb_is_limited_to_the_intake_partitions(), test_logs_are_limited_to_the_function_log_group(), test_no_other_service_is_granted(), test_policy_has_only_the_dynamodb_and_logs_statements() (+3 more)

### Community 238 - "logged_in_driver"
Cohesion: 0.15
Nodes (7): Cdp, Context, logged_in_driver(), _new_page(), _noop(), test_a_failed_storage_clear_is_a_failed_login_and_replaces_the_context(), test_a_successful_login_clears_storage_of_every_other_origin_before_the_lock_lifts()

### Community 239 - "S2138: dynamic browser access (architecture)"
Cohesion: 0.12
Nodes (17): 10. Downloads and uploads, 11. Events, 12. Limitations (stated up front), 13. Official documentation checked (and what it changed), 16. Security close-out (read-only browsing and denied host addresses), 18. AWS deployment notes (browser), 19. Browser image release identity (implemented; approval pending until a manifest is committed), 1. Goal and non-goals (+9 more)

### Community 240 - "with"
Cohesion: 0.15
Nodes (17): ACCA_IMAGE_PIN_SOURCE, GITHUB_TOKEN, steps, env, id, if, name, run (+9 more)

### Community 241 - "with"
Cohesion: 0.15
Nodes (17): ACCA_IMAGE_PIN_SOURCE, GITHUB_TOKEN, steps, env, id, if, name, run (+9 more)

### Community 242 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 243 - "cost_ledger.py"
Cohesion: 0.22
Nodes (10): CostQuery, AttemptSpec, _dump(), _id(), _rec(), render(), RepoSpec, RequestSpec (+2 more)

### Community 244 - "RepositoryAccessError"
Cohesion: 0.15
Nodes (3): ProviderRepositoryState, RepositoryAccessError, _NoToken

### Community 245 - "test_e2e_support.py"
Cohesion: 0.18
Nodes (7): e2e_ready(), skip_reason(), _docker(), ready(), test_a_live_sandbox_is_a_skip_with_a_reason(), test_everything_ready_means_no_skip(), test_missing_prerequisites_are_skips_with_a_reason()

### Community 246 - "test_workspace_reaper_dynamo.py"
Cohesion: 0.32
Nodes (7): now(), test_a_completed_job_removes_and_an_unreadable_state_skips(), test_a_lease_held_by_another_worker_is_kept(), test_an_active_lease_keeps_and_an_expired_one_removes(), test_an_expired_lease_within_the_grace_is_kept(), World, world()

### Community 247 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (16): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Context, Decision, Hardening and verified behaviour (2026-11-26), Implemented form, Interim change already made (within current C2) (+8 more)

### Community 248 - "linux-sandbox-acceptance.yml"
Cohesion: 0.12
Nodes (15): runs-on, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run, jobs (+7 more)

### Community 249 - "test_composition_floci.py"
Cohesion: 0.21
Nodes (8): _count(), handler(), _items(), _settings(), test_a_signed_webhook_is_one_dynamodb_transaction(), test_the_worker_app_enters_and_exits_cleanly_against_floci(), worker_settings(), post()

### Community 250 - "Ctx"
Cohesion: 0.17
Nodes (6): Ctx, _failing_release(), _refused_start(), start_attempt(), test_a_job_that_dies_between_claim_and_attempt_releases_the_slot(), test_a_refusal_after_the_claim_releases_the_slot()

### Community 251 - "test_command_policy.py"
Cohesion: 0.26
Nodes (13): check(), test_allowed_commands(), test_bad_cwd(), test_cross_family_executables_are_rejected(), test_cwd_ok(), test_denied_commands(), test_empty_argv(), test_environment_is_allow_listed() (+5 more)

### Community 252 - "AI Code Change Agent: High-Level Design"
Cohesion: 0.13
Nodes (15): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 6.1 Approval gates (+7 more)

### Community 253 - "Getting started: setup and run"
Cohesion: 0.13
Nodes (15): 10. Local POC demo on Floci, 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create an issue (+7 more)

### Community 254 - "test_tool_call_and_tool_result_round_trip_are_recorded_as_bedrock_floci"
Cohesion: 0.13
Nodes (11): Bedrock (staging and production), Bedrock through Floci (local only): provider `bedrock-floci`, Limitations, LLM API usage and cost tracking, Pricing, Provider and model, Reports, Runaway-cost guards (any model) (+3 more)

### Community 255 - "steps"
Cohesion: 0.13
Nodes (15): steps, ACCA_IMAGE_PIN_SOURCE, ACCA_REQUIRE_DOCKER, env, if, name, run, uses (+7 more)

### Community 258 - "test_crash_recovery.py"
Cohesion: 0.30
Nodes (8): entries(), recover(), root(), run_worker(), test_a_crash_after_publication_is_reused_after_verification(), test_a_crash_before_publication_leaves_nothing_usable(), test_a_crashed_partial_bundle_never_verifies_as_a_cache_entry(), test_two_worker_processes_prepare_the_same_set_concurrently()

### Community 259 - "test_pdf_pages.py"
Cohesion: 0.17
Nodes (10): objstm_pdf(), zip_bomb_pdf(), _stream_pdf(), test_a_decompression_bomb_is_capped_quickly(), test_a_hidden_101_page_pdf_is_refused_by_the_page_limit(), test_a_neighbouring_outline_count_is_not_read_as_pages(), test_a_page_tree_with_nested_dictionaries_still_counts_and_over_100_is_refused(), test_pages_inside_object_streams_are_counted() (+2 more)

### Community 260 - "test_boundaries.py"
Cohesion: 0.22
Nodes (9): imports(), test_the_agent_package_sees_the_browser_only_through_the_port_and_the_url_rules(), test_the_browser_package_is_confined_to_the_worker_and_the_container(), test_the_code_sandbox_and_the_dependency_proxy_do_not_know_about_the_browser(), test_the_proxy_script_starts_with_only_the_two_mounted_files(), test_the_pure_modules_use_only_the_standard_library(), test_the_runner_starts_with_only_the_two_mounted_files(), test_the_webhook_path_and_the_agent_package_do_not_import_browser_code() (+1 more)

### Community 261 - "support/revisions.py"
Cohesion: 0.14
Nodes (3): FakeComments, FakePullRequests, RecordingReporter

### Community 262 - "._generate"
Cohesion: 0.15
Nodes (3): _bedrock_error(), _generate(), _generate()

### Community 263 - "Architecture decisions (owner-approved 2026-11-25)"
Cohesion: 0.14
Nodes (14): Architecture decisions (owner-approved 2026-11-25), Execution adapters (2026-12-09), Execution sandbox acceptance (2026-12-09), Jira task options and unvalidated delivery (2026-12-09), Local AWS emulator (2026-11-27), Multi-repository, research and cost guards (2026-11-26), Persistence on DynamoDB, SQS and S3 (2026-11-27), Platform test result capture (2026-12-05) (+6 more)

### Community 264 - "Configuration (environment contract)"
Cohesion: 0.14
Nodes (14): Agent loop semantics, Budgets and limits, Common (all processes), Configuration (environment contract), GitHub, Jira REST, Lambda webhook intake, Local only: not settings (+6 more)

### Community 266 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 267 - "Multi-repository issues"
Cohesion: 0.15
Nodes (13): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent issue), Lifecycle (+5 more)

### Community 268 - "test_a_file_that_grew_after_its_size_was_checked_is_refused"
Cohesion: 0.28
Nodes (9): code_of(), entry(), test_a_credentials_file_with_a_second_hard_link_is_refused(), test_a_fifo_without_a_writer_is_refused_at_once_instead_of_hanging(), load(), test_a_file_that_grew_after_its_size_was_checked_is_refused(), test_the_credentials_file_is_opened_through_the_checked_directory(), test_the_loader_refuses_a_credential_value_too_short_to_scrub() (+1 more)

### Community 269 - "test_table_schema.py"
Cohesion: 0.23
Nodes (7): _index_keys(), projections(), schema(), test_both_tables_are_on_demand_standard_class(), test_indexes_are_sparse(), test_no_index_projects_all_attributes(), test_terraform_decodes_the_same_schema_files()

### Community 270 - "local/main.tf"
Cohesion: 0.27
Nodes (9): aws_dynamodb_table.local, aws_s3_bucket.artifacts, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq, Terraform module: infra/terraform/local, local.dynamodb_tables, local.prefix, provider.aws (+1 more)

### Community 271 - "host_name_addresses"
Cohesion: 0.18
Nodes (5): host_name_addresses(), HostLookupError, test_a_host_name_that_does_not_exist_is_skipped(), test_an_unanswered_host_name_lookup_is_a_failure_not_an_empty_answer(), lookup()

### Community 272 - "tests/conftest.py"
Cohesion: 0.24
Nodes (6): _isolated_cwd(), _no_real_github_or_jira(), guarded(), guarded_async(), _refuse_vendors(), settings()

### Community 273 - "test_mappings_cli.py"
Cohesion: 0.44
Nodes (8): listed(), run(), table(), test_a_second_add_fails_and_keeps_the_first(), test_add_list_update_disable_and_enable(), test_an_invalid_keyword_and_an_empty_update_are_refused(), test_an_invalid_repository_is_never_stored(), test_an_unknown_keyword_fails_and_creates_nothing()

### Community 274 - "test_issue_targets.py"
Cohesion: 0.29
Nodes (8): story(), test_a_documentation_link_in_the_environment_field_is_not_a_target(), test_a_url_in_the_environment_field_is_a_target(), test_an_ordinary_international_name_is_still_accepted(), test_every_issue_type_keeps_its_environment_field(), test_targets_of_both_fields_are_merged_and_deduplicated(), test_the_session_is_opened_for_exactly_the_issues_targets(), urls()

### Community 275 - "RepositoryTarget"
Cohesion: 0.25
Nodes (3): Decision, repository_uuid(), RepositoryTarget

### Community 276 - "Docker debugging"
Cohesion: 0.18
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 277 - "browser-image-release.yml"
Cohesion: 0.18
Nodes (10): concurrency, cancel-in-progress, group, defaults, run, name, on, workflow_dispatch (+2 more)

### Community 279 - "._check_login_targets"
Cohesion: 0.27
Nodes (6): _host_of(), _LoginGrant, _origin_of(), _origin_path(), _port_of(), _request_target()

### Community 280 - "egress_proxy.py"
Cohesion: 0.33
Nodes (6): decide(), global_addresses(), handle(), log(), main(), pipe()

### Community 281 - "acceptance/test_runner.py"
Cohesion: 0.22
Nodes (4): test_a_timeout_is_exit_124(), test_apply_push_and_vendor_hosts_are_refused(), test_child_processes_see_no_vendor_credentials(), test_terraform_gate_initialises_each_root_without_a_backend_before_validate()

### Community 282 - "Browser"
Cohesion: 0.18
Nodes (3): Browser, test_a_closed_guard_session_marks_the_runner_crashed(), test_the_guard_is_enabled_for_every_request_before_any_page_opens()

### Community 283 - "test_task_options_snapshot.py"
Cohesion: 0.33
Nodes (7): attempt(), item_of(), test_a_damaged_snapshot_is_a_corrupt_item(), test_a_new_attempt_has_no_snapshot_yet(), test_the_item_round_trips_and_an_old_item_reads_as_not_recorded(), test_the_snapshot_is_recorded_once_in_a_fixed_order(), test_the_snapshot_refuses_unknown_values_and_terminal_attempts()

### Community 284 - "test_usage_items.py"
Cohesion: 0.31
Nodes (5): _key(), _no_sleep(), stubbed(), test_keys_still_unprocessed_after_the_retries_fail(), test_unprocessed_keys_are_sent_again()

### Community 285 - "Automated Jira-to-draft-PR pipeline"
Cohesion: 0.20
Nodes (10): Automated Jira-to-draft-PR pipeline, Automatic policy gates, Configuration (production-like), Failure, retry and idempotency, Flow, Jira reporting, LLM cost, Onboarding a repository (no registration, no redeploy) (+2 more)

### Community 286 - "GitHub setup (personal access token)"
Cohesion: 0.20
Nodes (10): Classic tokens, Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access token), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 287 - "_snap"
Cohesion: 0.24
Nodes (8): _snap(), test_monitor_prints_changes_and_stops_at_a_terminal_state(), no_sleep(), test_monitor_stops_at_the_timeout_and_on_a_refused_intake(), blocked(), planning(), failed(), monitor()

### Community 288 - "Architecture"
Cohesion: 0.22
Nodes (9): Architecture, Attempt states, Components, Components, Flow, Issue attachments, Multi-repository issues and research, State and persistence (+1 more)

### Community 289 - "docker/__init__.py"
Cohesion: 0.28
Nodes (3): test_ordinary_paths_are_not_state_changing(), test_state_changing_paths_are_recognised_after_percent_decoding(), test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them()

### Community 290 - "test_profile_templates.py"
Cohesion: 0.28
Nodes (5): builtin_profile_document(), standard_profile(), test_every_builtin_profile_command_passes_the_platform_command_policy(), test_the_standard_profile_is_valid_and_has_a_test_command(), test_the_test_command_can_be_overridden_and_unknown_toolchains_are_refused()

### Community 291 - "_blocked_lines"
Cohesion: 0.22
Nodes (5): _blocked_lines(), _minimal_failure_text(), _option_lines(), _pull_request_line(), test_the_minimal_report_of_an_exhausted_attempt_names_a_temporary_cause()

### Community 292 - "build_fallback_model"
Cohesion: 0.32
Nodes (6): 6.5 Model providers, build_fallback_model(), settings(), test_an_unpriced_fallback_model_is_refused(), test_no_fallback_model_means_no_fallback(), test_the_fallback_is_built_by_the_same_factory_as_the_primary()

### Community 293 - "How the project works (end to end)"
Cohesion: 0.25
Nodes (8): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository issue, Optional: investigate a website the issue names, Safety in one place, Single-repository issue, Where to go next

### Community 294 - "Jira webhook setup"
Cohesion: 0.25
Nodes (8): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/acca revise`), Verification procedure (local)

### Community 296 - "_settings"
Cohesion: 0.32
Nodes (3): _settings(), test_worker_start_check_is_skipped_without_execution_settings(), test_worker_start_refuses_missing_image_with_actionable_message()

### Community 297 - "AI Code Change Agent"
Cohesion: 0.29
Nodes (7): AI Code Change Agent, Code graph (Graphify), Components, Local AWS emulator (Floci), Quick start, Start here, Webhook ingress (Lambda)

### Community 299 - "test_both_phases_receive_the_validated_attachments_downloaded_once"
Cohesion: 0.33
Nodes (3): _record(), test_both_phases_receive_the_validated_attachments_downloaded_once(), test_without_a_collector_the_story_is_text_only_as_before()

### Community 300 - "AWS deployment readiness"
Cohesion: 0.33
Nodes (6): 1. What is proven locally, 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary)

### Community 303 - "test_session_deny_args.py"
Cohesion: 0.47
Nodes (3): make(), test_a_hostile_value_stays_one_argument(), test_deny_additions_become_flag_value_pairs()

### Community 304 - "test_check_image_present_reads_the_result_protocol_label"
Cohesion: 0.40
Nodes (3): test_check_image_present_never_pulls(), fake_run(), test_check_image_present_reads_the_result_protocol_label()

### Community 305 - "ADR-012: LLM usage and cost ledger"
Cohesion: 0.40
Nodes (4): ADR-012: LLM usage and cost ledger, Consequences, Context, Decision

### Community 306 - "ADR-014: Floci as the local AWS emulator"
Cohesion: 0.40
Nodes (5): ADR-014: Floci as the local AWS emulator, Consequences, Context, Decision, Rejected alternatives

### Community 307 - "ADR-015: DynamoDB, SQS and S3 as the application's persistence"
Cohesion: 0.40
Nodes (5): ADR-015: DynamoDB, SQS and S3 as the application's persistence, Bedrock through Floci: canary (2026-11-27, owner-approved), Consequences, Context, Rejected alternatives

### Community 308 - "ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API"
Cohesion: 0.40
Nodes (5): ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API, Consequences, Context, Decision, Rejected alternatives

### Community 309 - "ADR-017: Jira Story attachments as multimodal agent input"
Cohesion: 0.40
Nodes (5): ADR-017: Jira Story attachments as multimodal agent input, Alternatives rejected, Consequences, Context, Decision

### Community 310 - "ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection"
Cohesion: 0.40
Nodes (5): ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope)

### Community 311 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 312 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.40
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 316 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 317 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 318 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 319 - "ADR-020: Repository registry removed"
Cohesion: 0.50
Nodes (3): ADR-020: Repository registry removed, Consequences, Context

### Community 320 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 321 - "S2114 deployment readiness report"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

### Community 325 - "ADR-013: Multi-repository Stories by parent/child fan-out"
Cohesion: 0.67
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 3960 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **79 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Job` connect `Job` to `composition.py`, `test_change_store_dynamo.py`, `Coordinator`, `Table`, `MemoryChanges`, `revision.py`, `DynamoSqsJobQueue`, `test_multirepo.py`, `JobFailedError`, `live_resolver.py`, `test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job`, `queue.py`, `Worker`, `Tracker`, `test_workflow.py`, `MemoryReportStore`, `Path`, `JobRetryableError`, `test_dead_jobs.py`, `Ctx`, `test_transient_step_errors.py`, `test_preflight.py`, `test_intake_resolution.py`, `test_delivery_and_report_retry.py`?**
  _High betweenness centrality (0.021) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Table` (e.g. with `DynamoChangeUnitOfWork` and `DynamoJiraReportStore`) actually correct?**
  _`Table` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `CheckStatus` be split into smaller, more focused modules?**
  _Cohesion score 0.02903713298791019 - nodes in this community are weakly interconnected._
- **Why does `CodeChangeSteps` connect `CodeChangeSteps` to `CheckStatus`, `validation/test_runner.py`, `DependencyPolicyError`, `workspaces/models.py`, `test_delivery_evidence.py`, `composition.py`, `typing`, `ArtifactKind`, `AttemptStatus`, `ArtifactScope`, `FileChange`, `test_live_repository_check.py`, `MemStore`, `pathlib`, `Rig`, `revision.py`, `test_multirepo.py`, `JobFailedError`, `CodeChangeAttempt`, `unit/test_composition.py`, `test_both_phases_receive_the_validated_attachments_downloaded_once`, `publisher.py`, `make_rig`, `steps.py`, `test_repair_cycles.py`, `session.py`, `ImplementationPlan`, `test_stored_target.py`, `test_workflow.py`, `prompts.py`, `StepResult`, `test_publisher_unit.py`, `ApprovalGate`, `fake_github.py`, `delivered`, `JobRetryableError`, `test_dead_jobs.py`, `TaskOption`, `StoryAttachment`, `parse_task_options`, `test_delivery_and_report_retry.py`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Are the 186 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 186 INFERRED edges - model-reasoned connections that need verification._
- **Should `validation/test_runner.py` be split into smaller, more focused modules?**
  _Cohesion score 0.024086320918900103 - nodes in this community are weakly interconnected._