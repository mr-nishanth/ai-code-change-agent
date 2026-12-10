# Graph Report - ai-code-change-agent

## Corpus Check
- 678 files · ~643,854 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 17 file(s) not represented in the graph (top: (none) 10, .in 2, .fixture 2)

## Summary
- 14351 nodes · 48588 edges · 372 communities (295 shown, 77 thin omitted)
- Extraction: 84% EXTRACTED · 16% INFERRED · 0% AMBIGUOUS · INFERRED: 7987 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- composition.py
- CheckStatus
- Job
- test_multirepo.py
- dataclasses
- json
- RepositorySelectionError
- CodeChangeAttempt
- ProcessResult
- validation/schemas.py
- AttemptStatus
- steps.py
- DependencyPolicyError
- test_coding_agent.py
- typing
- ImplementationPlan
- test_owner_credentials.py
- dynamodb/__init__.py
- MemoryChanges
- FileChange
- revision.py
- test_agent_tools.py
- Table
- test_login_adapter.py
- DynamoUnitOfWork
- test_session.py
- changes/models.py
- test_transient_step_errors.py
- png
- unique_name
- receive.py
- Outcome
- keys.py
- test_outcome_classification.py
- test_slice5_security_fixes.py
- httpx
- ArtifactService
- main.py
- ReferenceRefusedError
- inventory.py
- subprocess
- test_result_capture.py
- agent.py
- ParentStatus
- test_dependency_preparer.py
- browser/test_evidence.py
- test_linux_sandbox_acceptance_script.py
- targets.py
- PlaywrightDriver
- run_launcher
- make_rig
- test_browser_e2e_offline.py
- re
- S3ArtifactStore
- test_dependency_inventory.py
- BrowserSession
- DynamoSqsJobQueue
- test_credentials.py
- CodeChangeService
- test_browser_e2e_local.py
- JiraIssue
- test_operations.py
- test_revision_slots.py
- test_floci_containers.py
- test_baseline_reader.py
- test_rules_and_decision.py
- DestinationPolicy
- jira/errors.py
- StoryContext
- change_store.py
- publisher.py
- BaselineError
- ArtifactKind
- test_lambda_handler.py
- test_workflow.py
- metadata_verifier.py
- repositories.py
- publish_rig
- DependencyRequest
- ArtifactScope
- delivered
- test_lambda_package.py
- test_usage_dynamo.py
- usage.py
- attachments.py
- operations.py
- PriceTable
- test_pytest_env.py
- DockerDependencyPreparer
- pytest
- test_proxy_ready_gate.py
- tools.py
- browser_tools.py
- LocalFilesystemArtifactStore
- ArtifactMeta
- test_dead_jobs.py
- DockerWorkspaceRuntime
- Rejection
- test_publisher_revision.py
- make_client
- test_agent_integration.py
- StepResult
- test_result_capture_fix_wave2.py
- test_reference_search.py
- env_contract.py
- Any
- test_reference_hosts.py
- browser_proxy.py
- test_queue_stubbed.py
- test_a_multi_repository_story_in_manual_mode_completes_its_parent_once
- test_dependency_selection.py
- source_coverage.py
- test_execution_adapters.py
- test_resolver_tls_docker.py
- test_llm_provider.py
- test_revision_dynamo.py
- costs/report.py
- run
- FakeDriver
- ChangeConflictError
- test_checkpointer_dynamo.py
- ChangeStore
- mapper.py
- test_proxy.py
- aws_lambda_function.webhook
- test_workflow_browser.py
- test_costs.py
- README.md
- test_run_story.py
- CommentJira
- test_portable_paths.py
- test_linux_sandbox_acceptance.py
- FakeGitHub
- test_review_fixes.py
- test_aws_clients.py
- ScopedArtifacts
- json_response
- safety.py
- test_owner_preflight.py
- test_resolver_tls.py
- TaskOption
- FakeContext
- test_workspace_limits.py
- test_delivery_evidence.py
- lambda_handler.py
- FakeAgent
- test_execution_release_candidate.py
- ResolverEgress
- test_slice4_config.py
- test_blocked_validation.py
- test_graphify_hook.py
- test_settings.py
- to_rich_text
- test_change_store_dynamo.py
- test_jira_webhook_simulator.py
- test_pipeline_floci.py
- test_workspace_reaper.py
- execution_references.py
- graphify-validation.yml
- browser/runner.py
- test_local_status.py
- browser/adapter.py
- test_release_enforcement.py
- test_execution_image.py
- test_delivery_eligibility.py
- _env.sh
- reaper.py
- test_env_scripts.py
- test_change_retry.py
- test_release_manifest.py
- test_revision_webhook.py
- test_repair_cycles.py
- execution-image-release.yml
- environment
- GateStatus
- campaign_store.py
- reports.py
- test_image_identity.py
- test_stored_target.py
- ast
- test_docker_workspace.py
- jira.py
- test_task_options_rules.py
- support/crash_worker.py
- WorkspaceMonitor
- test_pipeline.py
- Duplex
- InMemoryWebhookRepository
- logging.py
- test_paths_fs_policy.py
- test_browser_release.py
- pipeline.py
- test_teardown_shield.py
- test_the_whole_pipeline_survives_a_crash_a_lost_message_and_a_large_checkpoint
- test_receive_webhook.py
- test_story_and_reporting.py
- JiraOutcomeReporter
- ._execute
- test_private_policy.py
- test_verify_cli.py
- test_live_repository_check.py
- test_task_options_workflow.py
- ManifestError
- LimitBreach
- test_table_schema.py
- doctor.py
- StoreOwnershipReader
- workspace_monitor.py
- test_workspace_limits_docker.py
- test_architecture.py
- test_execution_references.py
- DockerSandbox
- _case_sets
- DynamoDB data model, job model and checkpointer
- test_score.py
- model.py
- MemoryReportStore
- Page
- test_jira_attachments.py
- test_login_runner.py
- build_cost_reporter
- acceptance/report.py
- costs/test_campaign_budget.py
- test_workspace_reaper_dynamo.py
- test_webhook_ingress_policy.py
- test_browser_login_redirect_docker.py
- test_checkpointer.py
- Architecture decisions (owner-approved 2026-11-25)
- check_execution_image.py
- score.py
- test_report_attachment_section.py
- TargetBaselineProvider
- DeliveryPublishers
- RepositoryAccessError
- Operations runbook: local commands and troubleshooting
- publish
- parse_task_options
- test_bedrock_proxy.py
- test_settings_docs.py
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- with
- with
- floci
- Result
- logged_in_driver
- .prepare
- AI Code Change Agent: High-Level Design
- DeliveryOutcomeUnknownError
- linux-sandbox-acceptance.yml
- local/main.tf
- test_jira_report_dynamo.py
- test_command_policy.py
- steps
- story_status
- ._generate
- Getting started: setup and run
- Code graph (Graphify)
- Multi-repository Stories
- _SpaceArbiter
- send
- test_tracing.py
- test_sandbox_docker.py
- test_an_unexpected_error_in_a_scan_fails_closed
- resolve_declared
- socket
- test_trace_and_log_privacy.py
- Tally
- Docker debugging
- browser-image-release.yml
- Browser
- AI Code Change Agent: Low-Level Design
- Automated Jira-to-draft-PR pipeline
- GitHub setup (personal access tokens)
- scripts/__init__.py
- TraceRecorder
- _snap
- Architecture
- Local end-to-end run: one real Jira Story, one command
- How the project works (end to end)
- Jira webhook setup
- _settings
- AGENTS.md
- random
- AI Code Change Agent
- measure_tree
- tests/conftest.py
- MultiHub
- Handler
- test_a_validation_command_over_the_entry_cap_fails_without_a_repair
- .handle
- main
- test_check_image_present_reads_the_result_protocol_label
- AWS deployment readiness
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-015: DynamoDB, SQS and S3 as the application's persistence
- ADR-017: Jira Story attachments as multimodal agent input
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- ADR-024: Platform-owned test result capture
- apigw.py
- Docker
- reference_sources.yaml
- Architecture documentation
- ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence
- ADR-019: Live PAT repository resolution
- ADR-022: Same-PR review revisions triggered by a Jira comment
- S2114 deployment readiness report
- test_snapshot_reads_the_parent_of_a_multi_repository_request
- ADR-013: Multi-repository Stories by parent/child fan-out
- networks
- volumes
- local/.terraform.lock.hcl
- webhook-ingress/.terraform.lock.hcl
- install-uv-macos.sh
- seccomp_profile.NOTICE.md
- sample_service/README.md
- ai-code-change-agent

## God Nodes (most connected - your core abstractions)
1. `Table` - 262 edges
2. `Settings` - 255 edges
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
- `Browser tools in the agent (S2138 slice 3, security close-out)` --references--> `browser_open()`  [INFERRED]
  docs/SECURITY.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `Optional: investigate a website the Story names` --references--> `browser_login()`  [INFERRED]
  docs/PROJECT-FLOW.md → src/ai_code_change_agent/agents/coding/browser_tools.py
- `8. Security architecture` --references--> `search_docs()`  [INFERRED]
  docs/architecture/HLD.md → src/ai_code_change_agent/agents/coding/tools.py
- `12.1 Fields` --references--> `search_docs()`  [INFERRED]
  docs/architecture/LLD.md → src/ai_code_change_agent/agents/coding/tools.py

## Import Cycles
- None detected.

## Communities (372 total, 77 thin omitted)

### Community 0 - "composition.py"
Cohesion: 0.02
Nodes (102): 7.8.1 Sandbox acceptance and execution image identity, Agent loop semantics, Budgets and limits, Common (all processes), Configuration (environment contract), GitHub, Jira REST, Lambda webhook intake (+94 more)

### Community 1 - "CheckStatus"
Cohesion: 0.02
Nodes (142): 7.4.2 Outcomes and aggregation, 7.4.3 Repair eligibility and routing, 7.4.4 Jira wording, 7.4.7 Jira task options and unvalidated delivery, Decision, find_secrets(), redact_text(), SecretFinding (+134 more)

### Community 2 - "Job"
Cohesion: 0.02
Nodes (92): 11.2 Job lifecycle (`JobStatus`), 8.1 State machine, 8.3 Outbox evaluated, 8.4 Duplicate safety, 8.6 Jira reports (durable reporting), 8. Job model: DynamoDB state, SQS delivery, transactional outbox, claimed(), Job (+84 more)

### Community 3 - "test_multirepo.py"
Cohesion: 0.03
Nodes (133): ArtifactIntegrityError, ChildStatus, CommentResult, declare(), mappings_of(), repo_state(), ScriptedAccess, selected() (+125 more)

### Community 4 - "dataclasses"
Cohesion: 0.02
Nodes (109): 7.8 Execution adapters, CommandStatus, WorkspaceStatus, authorise_command(), CommandKind, CommandPolicy, bad(), CommandRule (+101 more)

### Community 5 - "json"
Cohesion: 0.03
Nodes (81): docker(), main(), _code(), delete(), deploy(), DeployError, Deployment, _ensure_api() (+73 more)

### Community 6 - "RepositorySelectionError"
Cohesion: 0.03
Nodes (74): 3.3 Intake job (`code_change.intake`), 3.4 Repository resolution (live, PAT-authorised; no model), 3. Jira intake, ADR-020: Repository registry removed, Consequences, Context, Decision, check_repositories() (+66 more)

### Community 7 - "CodeChangeAttempt"
Cohesion: 0.03
Nodes (39): 6.2 Steps (`orchestration/steps.py`), load_verified(), sha256_hex(), store_model(), StoredArtifact, DeliveryManifest, WorkflowPreconditionError, BaselineEntry (+31 more)

### Community 8 - "ProcessResult"
Cohesion: 0.04
Nodes (117): ProcessResult, answer(), honest_response(), _launcher(), launcher_module(), payload(), FakeRunner, runs_tests() (+109 more)

### Community 9 - "validation/schemas.py"
Cohesion: 0.03
Nodes (67): 7.4.5 Platform test result capture, current_claim(), ApprovedCommand, ResultCapture, _ids(), Classification, classify(), _code() (+59 more)

### Community 10 - "AttemptStatus"
Cohesion: 0.03
Nodes (28): 5.6 Job kinds, 8.5 Dead jobs: every DEAD path runs the job kind's hook, _blocked_report(), ChildContext, Coordinator, MultiRepoBlockedError, parent_report_id(), report_marker() (+20 more)

### Community 11 - "steps.py"
Cohesion: 0.03
Nodes (37): Future worker deployment (proposed, not implemented), branch_name(), commit_message(), ChangeLimits, CleanupResult, TreeEntry, TreeManifest, WorkspaceHandle (+29 more)

### Community 12 - "DependencyPolicyError"
Cohesion: 0.04
Nodes (70): DirEntry, setup_cfg_declares_dependencies(), _agreeing(), _apply_constraints(), CategorizedDependencies, _dir_entry(), _directory_tree(), _discover() (+62 more)

### Community 13 - "test_coding_agent.py"
Cohesion: 0.05
Nodes (74): main(), AgentRunError, CodingAgent, CodingAgentConfig, StoryAttachment, transient_cause(), call(), ScriptedChatModel (+66 more)

### Community 14 - "typing"
Cohesion: 0.03
Nodes (36): encode_frame(), _fail(), id_hash(), id_key(), ids_digest(), _inside(), main(), node_hash() (+28 more)

### Community 15 - "ImplementationPlan"
Cohesion: 0.03
Nodes (53): 4.7 Checkpoints and S3 offload, 7.4.6 Source coverage, 7.4 Validation, 9.4 Configuration (approved), Compatibility test, 2. Failure: `validation_failed` with `plan_scope: outside the approved plan: <test file>`, _as_list(), ImplementationPlan (+45 more)

### Community 16 - "test_owner_credentials.py"
Cohesion: 0.04
Nodes (45): _document(), run_github(), _text(), _verify(), _verify_owners(), build_github_credentials(), valid_github_token(), GitHubAuthError (+37 more)

### Community 17 - "dynamodb/__init__.py"
Cohesion: 0.04
Nodes (36): Clock, SystemClock, decode_decimal(), decode_enum(), decode_int(), decode_json(), decode_timestamp(), encode_decimal() (+28 more)

### Community 18 - "MemoryChanges"
Cohesion: 0.06
Nodes (49): RepositoryMappingReader, resolve_summary(), IntakeHandler, test_a_refused_intake_leaves_the_request_item_blocked(), MemoryChanges, live_resolver(), RepositoryJira, FakeMappings (+41 more)

### Community 19 - "FileChange"
Cohesion: 0.06
Nodes (75): Platform test result capture (ADR-024), ChangeOp, FileChange, _names_changed_file(), Decision, _docker(), docker_ready(), _left() (+67 more)

### Community 20 - "revision.py"
Cohesion: 0.05
Nodes (18): 6.2.1 Review revision job (`code_change.revise`, ADR-022), CommentReader, PullRequestReader, RevisionConflictError, RevisionStore, can_transition(), newest_delivered(), Revision (+10 more)

### Community 21 - "test_agent_tools.py"
Cohesion: 0.05
Nodes (74): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+66 more)

### Community 22 - "Table"
Cohesion: 0.06
Nodes (62): Table, count_calls(), item(), test_100_items_commit_and_the_101st_is_refused_before_any_call(), test_a_token_replay_applies_once(), test_cancellation_at_index_2_of_3_writes_nothing(), test_commit_conditions_every_item_a_decision_read(), test_deletes_are_version_or_existence_conditioned() (+54 more)

### Community 23 - "test_login_adapter.py"
Cohesion: 0.06
Nodes (70): 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), Credential, BrowserEvidenceContext, BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession (+62 more)

### Community 24 - "DynamoUnitOfWork"
Cohesion: 0.04
Nodes (25): 4.1 Tables, 4.2 Index usage, 4.4 Conditional writes, `row_version` and transactions, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, resolve_failure() (+17 more)

### Community 25 - "test_session.py"
Cohesion: 0.06
Nodes (67): words(), secret_variants(), BrowserSessionError, test_a_network_listing_failure_fails_the_session_closed(), test_deeply_nested_runner_output_is_an_invalid_response_not_a_crash(), test_every_docker_network_gateway_and_the_owner_cidrs_reach_the_proxy(), test_more_than_the_inspect_chunk_of_networks_is_covered_and_a_huge_count_fails(), test_session_ids_are_96_bits_and_tmpfs_is_nodev() (+59 more)

### Community 26 - "changes/models.py"
Cohesion: 0.05
Nodes (36): RetryingService, actor_allowed(), _approval_payload(), ApprovalAuthority, format_timestamp(), _mac(), ActiveAttemptError, ApprovalRequiredError (+28 more)

### Community 27 - "test_transient_step_errors.py"
Cohesion: 0.05
Nodes (51): TransientStepError, recovery_for(), RetryQueue, worker_for(), Rig, automatic_rig(), failing_validation(), FailingReporter (+43 more)

### Community 28 - "png"
Cohesion: 0.04
Nodes (45): task_message(), tool(), count_tokens(), summarization_token_counter(), jpeg(), objstm_pdf(), pdf(), png() (+37 more)

### Community 29 - "unique_name"
Cohesion: 0.04
Nodes (42): e2e_ready(), _empty_bucket(), pytest_collection_modifyitems(), resources(), Resources, skip_reason(), pytest_collection_modifyitems(), _count() (+34 more)

### Community 30 - "receive.py"
Cohesion: 0.05
Nodes (50): 12.2 Cross-field rules (`core/config.py:343-453`), 2.1 Webhook Lambda (`ingress`), 3.1 Webhook verification (Lambda), adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor (+42 more)

### Community 31 - "Outcome"
Cohesion: 0.06
Nodes (49): 3.2 Dedupe and enqueue (one transaction), DeliveryIdReused, Outcome, PersistenceError, ProcessingStatus, ReceivedDelivery, _comment_taken(), _CommentTaken (+41 more)

### Community 32 - "keys.py"
Cohesion: 0.06
Nodes (59): 4.3 Entities and key patterns, approval_delete_statements(), delete_item_permitted(), encode_uuid(), DynamoJiraReportStore, _Refused, active_attempt_guard(), agent_thread() (+51 more)

### Community 33 - "test_outcome_classification.py"
Cohesion: 0.06
Nodes (73): CommandResult, _artifacts(), classify_captured(), classify_run(), _input(), _old_report(), _pytest_result(), rec() (+65 more)

### Community 34 - "test_slice5_security_fixes.py"
Cohesion: 0.04
Nodes (56): 14. Slice 2: the browser runtime (implemented and verified on real Docker), test_get_and_head_still_work_while_a_grant_is_open(), driver(), _PlaywrightError, Route, test_a_page_cannot_flood_the_model_with_a_giant_title_or_url(), test_a_popup_is_closed_but_the_main_page_is_not(), test_console_and_page_errors_are_bounded_and_cleared_by_reading() (+48 more)

### Community 35 - "httpx"
Cohesion: 0.06
Nodes (43): _Budget, classify(), gate_key(), GitHubRateLimitedError, GitHubRequestPolicy, _int_header(), RateLimit, request_budget() (+35 more)

### Community 36 - "ArtifactService"
Cohesion: 0.06
Nodes (50): ArtifactService, AttachmentCollector, artifacts(), aws(), _blob_key(), _blobs(), bucket(), _issue() (+42 more)

### Community 37 - "main.py"
Cohesion: 0.06
Nodes (42): add_acceptance_parser(), run_acceptance(), add_github_parser(), build_parser(), main(), add_mappings_parser(), _run(), run_mappings() (+34 more)

### Community 38 - "ReferenceRefusedError"
Cohesion: 0.05
Nodes (40): ReferenceDocument, ReferenceRefusedError, address_is_public(), html_to_text(), HttpReferenceFetcher, _resolve(), _Text, fetcher() (+32 more)

### Community 39 - "inventory.py"
Cohesion: 0.06
Nodes (25): compact_inventory(), ExcludedPath, _Facts, failed_inventory(), InventoryNotice, InventoryReader, _join(), load_ini() (+17 more)

### Community 40 - "subprocess"
Cohesion: 0.04
Nodes (48): docker_ready(), _run(), worker_running(), check_image_present(), _docker(), docker_ready(), runtime_image(), _requirements() (+40 more)

### Community 41 - "test_result_capture.py"
Cohesion: 0.07
Nodes (67): extract_frame(), output(), _remove_frames(), _strip_partial_header(), verify_run(), focus(), frame(), _base() (+59 more)

### Community 42 - "agent.py"
Cohesion: 0.04
Nodes (28): 6.4 The Deep Agent, Failure policy, Flow, Known live-provider limits (not verified live), Multimodal Jira attachments (design), Not in scope, Provider representation, Reason codes (prompt and Jira report show the code as is) (+20 more)

### Community 43 - "ParentStatus"
Cohesion: 0.08
Nodes (39): 11.1 Request lifecycle, 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11.5 Multi-repository parent and child, 11. State machines, ParentStatus, ReportClaim, ReportState (+31 more)

### Community 44 - "test_dependency_preparer.py"
Cohesion: 0.07
Nodes (52): PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), value_after(), FakeDocker (+44 more)

### Community 45 - "browser/test_evidence.py"
Cohesion: 0.07
Nodes (56): BrowserEvidenceSink, _check_pixel_stream(), _check_png(), _chunk_length_ok(), EvidenceStoreError, _one_line(), safe_page_url(), safe_title() (+48 more)

### Community 46 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (52): _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options(), Profile (+44 more)

### Community 47 - "targets.py"
Cohesion: 0.06
Nodes (57): StoryBrowserTarget, BrowserProvider, valid_host_name(), BrowserTarget, _canonical_target_host(), extract_targets(), _label_before(), normalize_url() (+49 more)

### Community 48 - "PlaywrightDriver"
Cohesion: 0.05
Nodes (12): redact(), _changes_state(), _host_of(), log(), _origin_of(), _origin_path(), PlaywrightDriver, _port_of() (+4 more)

### Community 49 - "run_launcher"
Cohesion: 0.07
Nodes (60): LauncherRun, node_hash(), run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away() (+52 more)

### Community 50 - "make_rig"
Cohesion: 0.08
Nodes (50): FakeReporter, make_rig(), _container(), durable(), FakePreparer, jira_reports(), kinds(), _patch_baseline_files() (+42 more)

### Community 51 - "test_browser_e2e_offline.py"
Cohesion: 0.06
Nodes (39): anthropic_over_fake_http(), client(), handle(), FakeSession, image_sha(), OfflineProvider, passwords(), scope_of() (+31 more)

### Community 52 - "re"
Cohesion: 0.04
Nodes (49): test_terraform_and_bootstrap_enable_the_same_ttl_attributes(), test_terraform_decodes_the_same_schema_files(), _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux() (+41 more)

### Community 53 - "S3ArtifactStore"
Cohesion: 0.06
Nodes (27): S3ArtifactStore, S3StorageError, aws(), backdoor(), bucket(), _keys(), store(), test_a_missing_bucket_maps_to_a_fixed_storage_error() (+19 more)

### Community 54 - "test_dependency_inventory.py"
Cohesion: 0.08
Nodes (62): inventory_repository_tree(), _bytes(), _codes(), _config(), _dump(), _excluded(), inventory_dependency_files(), _lock() (+54 more)

### Community 55 - "BrowserSession"
Cohesion: 0.09
Nodes (44): BrowserCommandError, BrowserSession, _finish(), _ro_mount(), connect_via_proxy(), exec_in(), _hits(), _login() (+36 more)

### Community 56 - "DynamoSqsJobQueue"
Cohesion: 0.07
Nodes (19): _code(), _Duplicate, DynamoSqsJobQueue, _ids(), _job_id(), _owned_by(), _seconds_until(), _Stale (+11 more)

### Community 57 - "test_credentials.py"
Cohesion: 0.10
Nodes (59): load_credentials(), code_of(), doc(), entry(), load_doc(), test_a_directory_instead_of_a_file_is_refused(), test_a_duplicate_host_inside_one_entry_is_refused(), test_a_fifo_is_not_a_regular_file() (+51 more)

### Community 58 - "CodeChangeService"
Cohesion: 0.07
Nodes (21): ChangeUnitOfWork, CodeChangeService, retry_concurrent(), ChangeNotFoundError, CodeChangeRequest, test_agent_threads_are_indexed_once_in_run_order(), test_recent_attempts_come_newest_first_from_gsi2(), authority() (+13 more)

### Community 59 - "test_browser_e2e_local.py"
Cohesion: 0.09
Nodes (45): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), _requirements(), rig_with(), run_agent() (+37 more)

### Community 60 - "JiraIssue"
Cohesion: 0.06
Nodes (28): JiraAttachment, JiraComment, JiraCommentList, JiraCustomField, JiraIssue, JiraProject, JiraRichText, JiraUser (+20 more)

### Community 61 - "test_operations.py"
Cohesion: 0.06
Nodes (33): _ExecutorCostQuery, FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue() (+25 more)

### Community 62 - "test_revision_slots.py"
Cohesion: 0.06
Nodes (45): Ctx, before_start(), start(), _crash_naming_the_attempt(), _failing_release(), _overlapped(), _refused_start(), start_attempt() (+37 more)

### Community 63 - "test_floci_containers.py"
Cohesion: 0.06
Nodes (42): 1. What is proven locally, _delete_bucket(), _delete_queues(), _delete_tables(), _describe(), _queue_attributes(), _run(), _script_env() (+34 more)

### Community 64 - "test_baseline_reader.py"
Cohesion: 0.09
Nodes (56): blob_bytes(), git(), reader_rig(), ReaderRig, add_member(), run(), copy_all(), run() (+48 more)

### Community 65 - "test_rules_and_decision.py"
Cohesion: 0.05
Nodes (37): 7.1 Image, 7.2 Agent sandbox (one per phase), 7.3 Workspace baseline (no git clone), 7.5 Dependency provisioning and egress proxy, 7.6 Cleanup, 7. Docker execution, ProfileReader, CommandSpec (+29 more)

### Community 66 - "DestinationPolicy"
Cohesion: 0.06
Nodes (34): CredentialError, _host(), _parse(), _ports(), _text(), _browser_policy(), canonical_host(), DestinationPolicy (+26 more)

### Community 67 - "jira/errors.py"
Cohesion: 0.06
Nodes (21): run(), JiraAuthenticationError, JiraIntegrationError, JiraInvalidIssueReferenceError, JiraIssueNotFoundError, JiraPermissionError, JiraRateLimitError, JiraResponseError (+13 more)

### Community 68 - "StoryContext"
Cohesion: 0.06
Nodes (44): _without(), MultiRepoBrief, StoryAttachmentNote, StoryContext, _attachments_text(), _browser_block(), _forbids_tests(), implementation_system() (+36 more)

### Community 69 - "change_store.py"
Cohesion: 0.07
Nodes (26): _approval(), _attempt(), DynamoChangeStore, _encode_target(), _listing(), _opt_int(), _opt_str(), _opt_uuid() (+18 more)

### Community 70 - "publisher.py"
Cohesion: 0.09
Nodes (22): 8. GitHub integration, DeliveryError, DeliveryReceipt, DeliveryRequest, DeliveryStep, PullRequestState, tree_hash(), blob_sha() (+14 more)

### Community 71 - "BaselineError"
Cohesion: 0.07
Nodes (22): ProviderRepository, VerifiedBaseline, BaselineError, BaselineFile, VerifiedBaselineSource, valid_default_branch(), _Entry, _forbidden_code() (+14 more)

### Community 72 - "ArtifactKind"
Cohesion: 0.06
Nodes (24): ArtifactError, ArtifactIntegrityError, ArtifactNotFoundError, ArtifactRedactionError, ArtifactSecretError, ArtifactTooLargeError, ArtifactKind, prepare_for_storage() (+16 more)

### Community 73 - "test_lambda_handler.py"
Cohesion: 0.12
Nodes (53): reset(), http_api_event(), body_bytes(), headers(), payload(), call(), error_code(), _malformed() (+45 more)

### Community 74 - "test_workflow.py"
Cohesion: 0.07
Nodes (38): 6.1 LangGraph workflow graph, 6.5 Model providers, 6.7 Tracing, 6. Agent orchestration, build_graph(), checked_thread_id(), CheckpointExpiredError, _config() (+30 more)

### Community 75 - "metadata_verifier.py"
Cohesion: 0.06
Nodes (31): attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier, published_hashes(), trust_context(), WheelVerification, fetcher() (+23 more)

### Community 76 - "repositories.py"
Cohesion: 0.05
Nodes (28): ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope), CredentialProvider, GitHubRequestBudgetError, http_date_epoch() (+20 more)

### Community 77 - "publish_rig"
Cohesion: 0.09
Nodes (47): DeliveryTarget, PullRequestSpec, Fault, publish_rig(), base_request(), NoNetwork, posts(), publisher() (+39 more)

### Community 78 - "DependencyRequest"
Cohesion: 0.06
Nodes (20): canonical_json(), DependencyBundle, DependencyPreparer, inventory_summary(), PythonDependencyToolchain, DependencyToolchain, ManifestDiscoveryResult, merge_dependency_requests() (+12 more)

### Community 79 - "ArtifactScope"
Cohesion: 0.11
Nodes (34): ArtifactScope, FailingArtifacts, artifacts(), att(), collector(), issue(), limits(), manifest() (+26 more)

### Community 80 - "delivered"
Cohesion: 0.08
Nodes (43): FakePullRequests, RecordingReporter, delivered(), paused_at_final(), RevisionAgent, test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused(), test_a_comment_whose_author_differs_from_the_signed_event_is_refused() (+35 more)

### Community 81 - "test_lambda_package.py"
Cohesion: 0.07
Nodes (37): application_files(), archive_contents(), build_package(), check_no_secret_names(), collect_site_files(), _install_dependencies(), main(), module_closure() (+29 more)

### Community 82 - "test_usage_dynamo.py"
Cohesion: 0.07
Nodes (29): AttemptPointers, DynamoChangeUnitOfWork, _AlreadyRecorded, _AttemptInfo, _bool(), DynamoUsageStore, _Joins, _opt_str() (+21 more)

### Community 83 - "usage.py"
Cohesion: 0.07
Nodes (22): 2.2 Worker (`worker_app`, `composition.py:517-664`), 6.6 Cost ledger and budget, Capture, Persistence and idempotency, BudgetExceededError, BudgetGuard, extract_usage(), _int() (+14 more)

### Community 84 - "attachments.py"
Cohesion: 0.07
Nodes (31): media_tokens(), _note(), Budget, Candidate, check_content(), check_metadata(), context_budget_reason(), _dictionary_top_level() (+23 more)

### Community 85 - "operations.py"
Cohesion: 0.06
Nodes (23): 6.3 Approvals, _actor(), add_parsers(), _approver(), ApproverIdentityError, _changes(), _costs(), _hard_exit() (+15 more)

### Community 86 - "PriceTable"
Cohesion: 0.07
Nodes (19): Pricing, CampaignLedger, maximum_call_usd(), bedrock_base_model(), CallCost, _from_doc(), ModelPricing, PriceTable (+11 more)

### Community 87 - "test_pytest_env.py"
Cohesion: 0.09
Nodes (36): 7.4.1 Pytest plugins, pytest_env(), _release(), container_env(), launcher_argv(), PythonContainerToolchain, runs_pytest(), install() (+28 more)

### Community 88 - "DockerDependencyPreparer"
Cohesion: 0.07
Nodes (15): Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Supply chain, Workspace cleanup is a different mechanism, LockedPackage, _reap_dependency_orphans() (+7 more)

### Community 89 - "pytest"
Cohesion: 0.09
Nodes (43): discover_dependencies_from_files(), discover_repository_dependencies(), Colour, test_decimals_are_plain_strings(), test_json_documents_over_300_kb_are_refused_with_a_domain_error(), test_json_is_compact_and_keeps_key_order_and_unicode(), test_malformed_timestamps_are_corrupt(), test_naive_timestamps_are_refused() (+35 more)

### Community 90 - "test_proxy_ready_gate.py"
Cohesion: 0.08
Nodes (26): BrowserProxy, host_name_addresses(), HostAddresses, HostLookupError, fake_dns(), make_proxy(), make(), failing() (+18 more)

### Community 91 - "tools.py"
Cohesion: 0.05
Nodes (32): Amendments (2026-11-25, owner-approved), Multi-repository, research and cost guards (2026-11-26), Worker: research tools, ADR-011: Harness-side reference fetching for the coding agent, Alternatives, Context, Decision, Security implications (+24 more)

### Community 92 - "browser_tools.py"
Cohesion: 0.07
Nodes (43): 10. Downloads and uploads, 11. Events, 12. Limitations (stated up front), 13. Official documentation checked (and what it changed), 15. Slice 3: agent tools, Story targets and worker wiring (implemented), 16. Security close-out (read-only browsing and denied host addresses), 18. AWS deployment notes (browser), 1. Goal and non-goals (+35 more)

### Community 93 - "LocalFilesystemArtifactStore"
Cohesion: 0.08
Nodes (21): ArtifactStorageError, LocalFilesystemArtifactStore, _private_dir(), _read_file(), _write_new(), artifacts(), artifacts(), backdoor() (+13 more)

### Community 94 - "ArtifactMeta"
Cohesion: 0.09
Nodes (8): ArtifactMeta, ArtifactStore, _prefix(), S3Backdoor, TestS3StoreContract, ArtifactBackdoor, ArtifactStoreContract, FailingOn

### Community 95 - "test_dead_jobs.py"
Cohesion: 0.09
Nodes (29): DurableJiraReporter, attempt_in(), dead(), durable_intake(), FakeChild, FakeCoordinator, FakeStore, FlakyStore (+21 more)

### Community 96 - "DockerWorkspaceRuntime"
Cohesion: 0.09
Nodes (8): OwnershipReader, ReapPolicy, DockerWorkspaceRuntime, _lexists(), _uuid_or_none(), _workspace_dirs(), test_check_ready_sees_the_image(), test_a_refused_workspace_root_names_the_setting_in_the_diagnostic()

### Community 97 - "Rejection"
Cohesion: 0.09
Nodes (40): Rejection, gif(), _cand(), _cand(), _check(), _limits(), test_8000_pixels_per_side_is_the_inclusive_limit(), test_a_truncated_or_pointerless_pdf_is_corrupt() (+32 more)

### Community 98 - "test_publisher_revision.py"
Cohesion: 0.09
Nodes (31): DeliveryOutcome, commit_identity(), CommitIdentity, later_policy(), _no_sleep(), pat_auth(), PublishRig, commits() (+23 more)

### Community 99 - "make_client"
Cohesion: 0.09
Nodes (30): make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected(), test_non_object_json_rejected() (+22 more)

### Community 100 - "test_agent_integration.py"
Cohesion: 0.06
Nodes (17): Revision slots (2026-12-08), Review revisions (ADR-022), _single_agent_profile(), AgentPhase, BrowserPort, test_agent_is_built_without_a_checkpointer_and_the_signature_has_none(), build(), captured() (+9 more)

### Community 101 - "StepResult"
Cohesion: 0.12
Nodes (7): Nodes, _out(), GateState, StepResult, WorkflowSteps, WorkflowState, ScriptedSteps

### Community 102 - "test_result_capture_fix_wave2.py"
Cohesion: 0.11
Nodes (38): id_hashes(), _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check() (+30 more)

### Community 103 - "test_reference_search.py"
Cohesion: 0.09
Nodes (26): SearchHit, SearchResult, url_refusal(), AnthropicDocumentSearch, _fetchable(), _secondary(), FakeMessages, FakeSearcher (+18 more)

### Community 104 - "env_contract.py"
Cohesion: 0.09
Nodes (21): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+13 more)

### Community 105 - "Any"
Cohesion: 0.08
Nodes (28): check_environment(), main(), _Artifacts, _failed(), healthy(), _healthy_client(), test_a_running_worker_is_reused(), test_an_unreadable_stored_state_still_prints_the_run_result() (+20 more)

### Community 106 - "test_reference_hosts.py"
Cohesion: 0.09
Nodes (34): host_allowed(), _hosts(), load_reference_sources(), normalize_host(), ReferenceSources, test_compose_pins_the_console_to_loopback(), hop(), _public() (+26 more)

### Community 107 - "browser_proxy.py"
Cohesion: 0.07
Nodes (23): _body_length(), _close(), close_response_head(), default_gateways(), _Flow, forward_head(), is_upgrade(), log() (+15 more)

### Community 108 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 109 - "test_a_multi_repository_story_in_manual_mode_completes_its_parent_once"
Cohesion: 0.06
Nodes (30): cli(), deliver_twice(), depth(), running_worker(), small_planning_script(), test_a_crashed_last_attempt_ends_dead_terminal_and_reported_once_despite_jira_failures(), pending_report(), posted() (+22 more)

### Community 110 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (40): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+32 more)

### Community 111 - "source_coverage.py"
Cohesion: 0.08
Nodes (23): _ancestors(), _beside(), classify(), _computed_import(), evaluate(), Evidence, import_targets(), _imports() (+15 more)

### Community 112 - "test_execution_adapters.py"
Cohesion: 0.13
Nodes (29): Execution adapters (2026-12-09), validation_engine(), ExecutionAdapter, python_profile(), bound_tests(), check(), Counting, engine_run() (+21 more)

### Community 113 - "test_resolver_tls_docker.py"
Cohesion: 0.08
Nodes (24): acli(), cli(), cli_env(), _env(), _job(), test_changes_approve_is_hash_bound_and_sends_the_resume_job(), test_costs_by_attempt_and_issue_from_the_dynamodb_ledger(), test_reports_and_the_dlq_are_observable_from_the_cli() (+16 more)

### Community 114 - "test_llm_provider.py"
Cohesion: 0.10
Nodes (31): _build(), build_chat_model(), _floci_bedrock(), bedrock(), floci_bedrock(), s(), test_an_empty_bedrock_endpoint_means_real_bedrock(), test_anthropic_builds_the_claude_api_model_without_a_network_call() (+23 more)

### Community 115 - "test_revision_dynamo.py"
Cohesion: 0.11
Nodes (26): predecessors(), revision_id_for(), DynamoRevisionStore, _SlotRefused, by_entity(), items(), record(), repo() (+18 more)

### Community 116 - "costs/report.py"
Cohesion: 0.09
Nodes (20): CostQuery, CostRow, _line(), session_summary(), task_report(), Totals, totals(), CostReporter (+12 more)

### Community 117 - "run"
Cohesion: 0.09
Nodes (26): draft_pr_lines(), final_lines(), monitor(), Plan, recorded_prs(), RecordedPr, run(), Snapshot (+18 more)

### Community 118 - "FakeDriver"
Cohesion: 0.14
Nodes (26): FakeDriver, one(), req(), run(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered(), test_driver_errors_keep_their_code() (+18 more)

### Community 119 - "ChangeConflictError"
Cohesion: 0.11
Nodes (31): 5.1 Unit of work, ChangeConflictError, ConcurrentModificationError, _attempt_refused(), failure(), duplicate(), conflicting(), conflict() (+23 more)

### Community 120 - "test_checkpointer_dynamo.py"
Cohesion: 0.08
Nodes (13): after(), after_validate(), _blob_graph(), BlobState, _config(), env(), Env, _payload() (+5 more)

### Community 121 - "ChangeStore"
Cohesion: 0.07
Nodes (3): AttemptListing, ChangeStore, MemoryChangeStore

### Community 122 - "mapper.py"
Cohesion: 0.11
Nodes (32): _custom_field(), _internal_note(), _is_option(), map_attachments(), map_comment(), map_issue(), map_project(), map_user() (+24 more)

### Community 123 - "test_proxy.py"
Cohesion: 0.13
Nodes (27): fetch(), get(), ok(), start_server(), test_a_connect_timeout_is_a_502_not_a_hang(), test_a_long_one_way_download_is_not_cut_by_the_quiet_client_side(), test_a_name_that_resolves_to_infrastructure_is_refused(), test_a_redirect_is_a_new_request_and_is_judged_on_its_own() (+19 more)

### Community 124 - "aws_lambda_function.webhook"
Cohesion: 0.10
Nodes (38): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role.webhook, aws_lambda_function.webhook (+30 more)

### Community 125 - "test_workflow_browser.py"
Cohesion: 0.12
Nodes (25): FakeProvider, _Port, rig_for(), status(), test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result(), test_a_labelled_target_gets_one_fresh_session_per_phase_run() (+17 more)

### Community 126 - "test_costs.py"
Cohesion: 0.11
Nodes (23): AcceptingStore, anthropic_message(), _error_response(), handler(), MemoryQuery, MemoryStore, result(), _scenario() (+15 more)

### Community 128 - "test_run_story.py"
Cohesion: 0.18
Nodes (32): preflight(), test_run_story_preflight_prints_the_live_fix_without_registering(), _adf(), _denied(), _Fleet, _fleet_stores(), _Github, _raw() (+24 more)

### Community 129 - "CommentJira"
Cohesion: 0.13
Nodes (27): marker(), report_text(), ReportState, test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), CommentJira, Rig, test_a_200_posts_once_with_the_marker_and_settles_posted() (+19 more)

### Community 130 - "test_portable_paths.py"
Cohesion: 0.12
Nodes (30): find_repository_root(), ensure_private_root(), checkout(), make_checkout(), notes(), settings(), test_a_dangling_var_symlink_is_not_replaced(), test_a_fresh_clone_gets_a_private_var_and_a_usable_workspace_root() (+22 more)

### Community 131 - "test_linux_sandbox_acceptance.py"
Cohesion: 0.14
Nodes (27): inspect(), mounts(), networks(), test_the_python_and_browser_runtimes_share_nothing(), Box, box(), _dependency_argv(), _docker() (+19 more)

### Community 133 - "test_review_fixes.py"
Cohesion: 0.11
Nodes (26): artifacts(), big(), Captures, chunk(), crafted_png(), png_code(), start_upstream(), test_a_bit_depth_the_colour_type_does_not_allow_is_refused() (+18 more)

### Community 134 - "test_aws_clients.py"
Cohesion: 0.10
Nodes (14): 8.2 Flows, AWS services (DynamoDB, SQS, S3), client_config(), heartbeat_config(), capture(), before_send(), local_settings(), _Raw (+6 more)

### Community 135 - "ScopedArtifacts"
Cohesion: 0.06
Nodes (13): 15. Known code findings, ScopedArtifacts, AttachmentInput, _list(), model_supports_attachments(), _records(), JiraAttachmentReader, build_attachment_collector() (+5 more)

### Community 136 - "json_response"
Cohesion: 0.15
Nodes (30): comment_payload(), comments_page(), json_response(), user(), _reader(), test_bad_comment_page_shape(), test_comment_total_cap_marks_truncation(), handler() (+22 more)

### Community 137 - "safety.py"
Cohesion: 0.13
Nodes (24): AcceptanceError, GitInfo, credentials_are_dummy(), _git(), inspect_safety(), _load(), _place(), _primary() (+16 more)

### Community 138 - "test_owner_preflight.py"
Cohesion: 0.12
Nodes (20): declarations_for(), safe_detail(), test_the_owner_preflight_record_is_stored_without_any_token(), Hub, repo(), test_the_live_check_uses_each_owners_own_token_and_refuses_an_unknown_owner(), durable(), coordinator() (+12 more)

### Community 139 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (26): classify_resolver_failure(), corporate_ca_certificates(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer() (+18 more)

### Community 140 - "TaskOption"
Cohesion: 0.11
Nodes (18): TaskOptions, TaskOption, _added_cases(), changeset_violations(), _collect(), _new_tests(), _parse(), plan_violations() (+10 more)

### Community 141 - "FakeContext"
Cohesion: 0.07
Nodes (7): FakeBrowser, FakeContext, _Loc, _LoginPage, __aenter__(), _targets(), test_the_grant_is_for_the_exact_url_query_included()

### Community 142 - "test_workspace_limits.py"
Cohesion: 0.11
Nodes (23): _open_fds(), _sandbox(), _swap_on_open(), test_a_crash_mid_write_leaves_no_partial_file(), test_a_directory_replaced_by_a_file_mid_scan_is_skipped(), test_a_directory_swapped_for_a_symlink_mid_scan_is_never_followed(), test_a_failing_kill_still_stops_the_phase(), test_a_phase_that_finishes_cleanly_returns_its_result() (+15 more)

### Community 143 - "test_delivery_evidence.py"
Cohesion: 0.15
Nodes (26): captured(), honest(), automatic(), awaiting_final(), kinds(), _legacy(), on_test(), _other_attempt() (+18 more)

### Community 144 - "lambda_handler.py"
Cohesion: 0.10
Nodes (20): 1.1 Package tree, 1.2 Entry points, 1. Repository and module architecture, ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API, Consequences, Context, Decision, Rejected alternatives (+12 more)

### Community 145 - "FakeAgent"
Cohesion: 0.11
Nodes (14): FakeAgent, _implement(), _Reports, _summary(), test_blocked_with_changes_still_goes_to_validation(), test_blocked_without_changes_fails_before_validation(), test_implemented_without_changes_is_not_called_blocked(), _PlantsEntry (+6 more)

### Community 146 - "test_execution_release_candidate.py"
Cohesion: 0.13
Nodes (21): _browser_runtime(), build_candidate(), CandidateError, _inspect(), main(), _run_chrome(), browser_docker(), docker() (+13 more)

### Community 147 - "ResolverEgress"
Cohesion: 0.10
Nodes (13): ResolverEgress, test_ordinary_paths_are_not_state_changing(), test_state_changing_paths_are_recognised_after_percent_decoding(), test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them(), test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files(), Docker, PsDocker, test_a_missing_network_is_created_internal_and_proxy_failure_fails_closed() (+5 more)

### Community 148 - "test_slice4_config.py"
Cohesion: 0.16
Nodes (25): build_browser_provider(), clean_environment(), settings(), test_a_credentials_file_with_wrong_permissions_stops_start_up(), test_a_credentials_path_with_dotdot_is_refused(), test_a_disabled_browser_builds_nothing_and_never_reads_the_file(), test_a_group_readable_directory_stops_start_up(), test_a_missing_credentials_file_stops_start_up() (+17 more)

### Community 149 - "test_blocked_validation.py"
Cohesion: 0.14
Nodes (20): assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), rig_with(), run() (+12 more)

### Community 150 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 151 - "test_settings.py"
Cohesion: 0.14
Nodes (28): s(), test_a_deployed_worker_or_cli_loads_without_the_webhook_keys(), test_aws_defaults_name_the_local_resources(), test_aws_resource_names_are_validated(), test_aws_settings_use_only_acca_names(), test_cost_settings_are_read_from_the_environment(), test_cost_settings_default_to_the_documented_values(), test_cost_settings_out_of_bounds_fail_fast() (+20 more)

### Community 152 - "to_rich_text"
Cohesion: 0.15
Nodes (25): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State, to_rich_text() (+17 more)

### Community 153 - "test_change_store_dynamo.py"
Cohesion: 0.16
Nodes (24): attempt_at_plan_approval(), calls(), collection(), seed_request(), service(), StepClock, test_a_base_commit_change_is_refused(), test_a_lost_race_on_the_attempt_is_a_concurrent_modification() (+16 more)

### Community 154 - "test_jira_webhook_simulator.py"
Cohesion: 0.15
Nodes (19): fetch_issue(), _issue(), _settings(), test_a_summary_the_worker_would_block_is_refused_before_sending(), test_an_unreadable_mapping_table_sends_nothing(), test_bad_key_or_remote_url_is_refused(), test_dry_run_sends_nothing(), test_duplicate_delivery_is_reported_distinctly() (+11 more)

### Community 155 - "test_pipeline_floci.py"
Cohesion: 0.12
Nodes (16): docker(), child_implementation_script(), _fresh_cli_settings(), rig(), sandboxes_of(), build_world(), dump(), implementation_script() (+8 more)

### Community 156 - "test_workspace_reaper.py"
Cohesion: 0.21
Nodes (22): Clock, home(), Ownership, runtime(), test_a_directory_vanishing_mid_scan_never_stops_the_pass(), test_a_failed_claimed_deletion_is_quarantined_with_its_attempt_and_releasable(), test_a_new_run_of_the_attempt_kills_and_confirms_before_deleting(), test_a_running_container_without_meta_is_kept() (+14 more)

### Community 157 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 158 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 159 - "browser/runner.py"
Cohesion: 0.10
Nodes (18): _cookie_domain_matches(), _error(), _fixed_point(), _handle(), _key_names(), _line(), _LoginGrant, main() (+10 more)

### Community 160 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 161 - "browser/adapter.py"
Cohesion: 0.09
Nodes (9): CredentialStore, DockerBrowserProvider, LoginAttempts, SessionPort, BrowserLimits, make(), test_a_hostile_value_stays_one_argument(), test_deny_additions_become_flag_value_pairs() (+1 more)

### Community 162 - "test_release_enforcement.py"
Cohesion: 0.19
Nodes (19): ReleaseManifest, _fresh_manifest_cache(), _manifest(), _no_manifest(), Probe, _prod(), _start(), test_a_local_image_that_is_not_the_approved_artifact_is_refused() (+11 more)

### Community 163 - "test_execution_image.py"
Cohesion: 0.14
Nodes (21): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_context_is_only_dockerfile_and_requirements() (+13 more)

### Community 164 - "test_delivery_eligibility.py"
Cohesion: 0.20
Nodes (25): _evidence(), passed(), baseline(), refusals(), _runner(), test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(), test_a_legacy_report_is_refused_first_as_missing_evidence(), test_a_legacy_report_without_evidence_is_never_deliverable() (+17 more)

### Community 165 - "_env.sh"
Cohesion: 0.12
Nodes (23): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, 30-ecr.sh script, 40-secrets.sh script, 50-logs.sh script, create_table() (+15 more)

### Community 166 - "reaper.py"
Cohesion: 0.11
Nodes (14): AttemptGetter, AttemptStatusReader, Clock, decide(), Evidence, LeaseState, OwnerState, quarantine_removable() (+6 more)

### Community 167 - "test_env_scripts.py"
Cohesion: 0.25
Nodes (24): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments(), test_apply_is_idempotent() (+16 more)

### Community 168 - "test_change_retry.py"
Cohesion: 0.10
Nodes (10): MemoryChangeUow, _State, assigned(), LosingRaces, lost(), Sleeps, test_a_lost_race_reruns_start_attempt_in_a_new_unit_of_work(), test_every_mutation_is_retried() (+2 more)

### Community 169 - "test_release_manifest.py"
Cohesion: 0.18
Nodes (19): load_release_manifest(), Docker, _load(), _state(), test_a_different_image_id_is_a_mismatch(), test_a_missing_image_is_missing_and_other_docker_failures_fail_closed(), test_a_missing_manifest_is_refused(), test_a_valid_manifest_names_the_immutable_reference() (+11 more)

### Community 170 - "test_revision_webhook.py"
Cohesion: 0.19
Nodes (21): adf(), comment_payload(), policy(), send(), story_known(), test_a_comment_event_without_its_issue_or_comment_is_refused(), test_a_comment_in_another_project_is_out_of_scope(), test_a_comment_on_a_story_without_a_request_is_ignored() (+13 more)

### Community 171 - "test_repair_cycles.py"
Cohesion: 0.19
Nodes (20): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+12 more)

### Community 172 - "execution-image-release.yml"
Cohesion: 0.07
Nodes (28): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs (+20 more)

### Community 173 - "environment"
Cohesion: 0.07
Nodes (29): FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_ECR_URI_STYLE, FLOCI_SERVICES_ECS_IMAGE_PULL_BEHAVIOR, FLOCI_SERVICES_RDS_ENDPOINT_HOST, FLOCI_SERVICES_RDS_PROXY_BASE_PORT, FLOCI_SERVICES_RDS_PROXY_MAX_PORT, FLOCI_SERVICES_UI_BIND_ADDRESS (+21 more)

### Community 174 - "GateStatus"
Cohesion: 0.18
Nodes (21): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+13 more)

### Community 175 - "campaign_store.py"
Cohesion: 0.17
Nodes (12): CampaignAccountingError, CampaignBudgetExceededError, MemoryCampaignLedger, _AlreadySettled, DynamoCampaignLedger, _HoldExists, _OverBudget, _stored_int() (+4 more)

### Community 176 - "reports.py"
Cohesion: 0.09
Nodes (3): JiraReportStore, _Missing, ReportClaim

### Community 177 - "test_image_identity.py"
Cohesion: 0.10
Nodes (14): _has_digest(), image_identity_state(), _parse(), Docker, test_a_different_image_id_is_a_mismatch(), test_a_digest_reference_must_be_among_the_local_image_repo_digests(), test_a_matching_image_id_is_verified_by_inspecting_the_id_itself(), test_a_null_repo_digest_list_is_an_empty_list_not_a_mismatch_for_an_id_pin() (+6 more)

### Community 178 - "test_stored_target.py"
Cohesion: 0.14
Nodes (16): StubReader, RefusingPublisher, RevocableReader, run(), test_a_failure_after_the_branch_was_pushed_names_the_branch(), test_a_failure_before_any_branch_still_says_no_branch_exists(), test_a_grant_revoked_before_publishing_reaches_no_publisher(), test_a_grant_revoked_before_the_baseline_stops_without_a_workspace() (+8 more)

### Community 179 - "ast"
Cohesion: 0.11
Nodes (16): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_the_reporter_only_adds_a_comment(), imports() (+8 more)

### Community 180 - "test_docker_workspace.py"
Cohesion: 0.20
Nodes (19): _docker(), docker_ready(), leftovers(), make(), probe(), rt(), sample(), test_attempts_cannot_see_each_others_workspaces() (+11 more)

### Community 181 - "jira.py"
Cohesion: 0.14
Nodes (15): VerificationResult, JiraCloudSignatureVerifier, sign(), test_altered_body_mismatch(), test_malformed_signature(), test_missing_signature(), test_rejects_short_secret(), test_unicode_payload_over_exact_utf8_bytes() (+7 more)

### Community 182 - "test_task_options_rules.py"
Cohesion: 0.14
Nodes (21): is_test_path(), _cases(), change(), test_a_long_chain_of_names_stays_fast(), test_a_parser_resource_error_is_a_violation(), test_a_rename_into_or_out_of_a_test_path_is_a_test_file_change(), test_a_test_file_too_deep_to_parse_is_a_violation(), test_an_attribute_alias_is_a_new_test() (+13 more)

### Community 183 - "support/crash_worker.py"
Cohesion: 0.15
Nodes (16): entries(), recover(), root(), run_worker(), test_a_crash_after_publication_is_reused_after_verification(), test_a_crash_before_publication_leaves_nothing_usable(), test_a_crashed_partial_bundle_never_verifies_as_a_cache_entry(), test_two_worker_processes_prepare_the_same_set_concurrently() (+8 more)

### Community 184 - "WorkspaceMonitor"
Cohesion: 0.10
Nodes (8): 7.7 Workspace limits, meta.json and the reaper, WorkspaceMonitor, test_low_free_space_stops_only_the_growing_workspace(), monitor(), test_low_free_space_without_a_growing_workspace_stops_nobody(), test_rapid_growth_during_a_command_is_killed_within_about_one_interval(), kill(), test_the_monitor_uses_an_injected_clock_and_measurement()

### Community 185 - "test_pipeline.py"
Cohesion: 0.19
Nodes (16): h2_status(), test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), FakeRunner, git_info(), settings(), test_a_changed_owner_document_blocks_the_run(), test_a_failing_suite_stays_blocked_and_owner_stays_unauthorized() (+8 more)

### Community 186 - "Duplex"
Cohesion: 0.08
Nodes (5): Duplex, _ProcessDuplex, Spawner, SubprocessSpawner, test_subprocess_spawner_exchanges_lines_with_a_real_process()

### Community 187 - "InMemoryWebhookRepository"
Cohesion: 0.14
Nodes (16): WebhookHandler, InMemoryWebhookRepository, _Exploding, handler(), json_logging(), _LoopRecordingRepository, repo(), service() (+8 more)

### Community 188 - "logging.py"
Cohesion: 0.12
Nodes (13): bind_log_context(), configure_logging(), get_logger(), redact_sensitive(), _scrub(), test_a_token_in_any_logged_value_is_masked(), test_nested_values_tracebacks_and_underscore_prefixed_tokens_are_masked(), test_the_logging_pipeline_redacts_after_formatting_the_traceback() (+5 more)

### Community 189 - "test_paths_fs_policy.py"
Cohesion: 0.13
Nodes (15): DirectoryBaseline, base(), test_a_fifo_in_a_tree_never_blocks_a_read_or_a_write(), test_create_never_overwrites_and_modify_needs_an_existing_file(), test_directory_baseline_refuses_symlinks_and_oversize_trees(), test_directory_baseline_streams_files_and_skips_git(), test_manifest_hashes_files_and_fails_closed_on_special_entries(), test_manifest_limits() (+7 more)

### Community 190 - "test_browser_release.py"
Cohesion: 0.25
Nodes (17): _fresh_cache(), _image_of(), _manifest(), Probe, _settings(), _start(), test_a_local_image_that_is_not_the_approved_artifact_is_refused(), test_a_manifest_edited_after_start_does_not_change_what_runs() (+9 more)

### Community 191 - "pipeline.py"
Cohesion: 0.18
Nodes (13): CommandResult, checkbox_state(), document_hashes(), _cases(), CommandRunner, _commands(), _ensure_work(), _failed() (+5 more)

### Community 192 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 193 - "test_the_whole_pipeline_survives_a_crash_a_lost_message_and_a_large_checkpoint"
Cohesion: 0.15
Nodes (12): build_change_service(), all_s3_objects(), assert_token_never_stored(), change_items(), refused_at_intake(), Rig, scan(), stored_target() (+4 more)

### Community 194 - "test_receive_webhook.py"
Cohesion: 0.21
Nodes (21): RejectionCode, make(), reject_code(), test_content_type_must_be_json(), test_delivery_id_missing_or_malformed_rejected(), test_duplicate_delivery_is_reported_duplicate(), test_every_issue_type_starts_a_change_request(), test_header_names_are_case_insensitive() (+13 more)

### Community 195 - "test_story_and_reporting.py"
Cohesion: 0.16
Nodes (15): CommentStatus, ReportOutcome, reporter(), test_a_permanent_comment_failure_is_reported_as_permanent(), test_a_retryable_comment_failure_is_reported_as_failed_not_raised(), test_comment_post_failures_are_classified(), test_comment_post_returns_the_created_comment_id(), test_comment_post_timeout_is_retryable_and_never_retried_inside() (+7 more)

### Community 196 - "JiraOutcomeReporter"
Cohesion: 0.12
Nodes (7): 9. Durable Jira reporting, _adf(), _adf_text(), _classify(), JiraOutcomeReporter, _retry_after(), test_adf_always_has_a_block_node_even_for_blank_text()

### Community 197 - "._execute"
Cohesion: 0.11
Nodes (6): WorkspaceRuntimeError, finish(), kill(), _image_missing(), _mkdir_or_disk(), workspace_root_label()

### Community 198 - "test_private_policy.py"
Cohesion: 0.16
Nodes (17): test_every_resolved_address_is_checked_so_a_mixed_answer_is_refused(), judged(), policy_for(), test_a_named_host_cannot_move_to_other_private_addresses_during_the_session(), test_a_private_address_the_issue_does_not_name_is_refused(), test_a_target_of_the_issue_may_resolve_to_any_private_form(), test_a_target_that_also_resolves_publicly_may_not_reach_private_addresses(), test_an_http_target_may_upgrade_to_https_but_not_the_reverse() (+9 more)

### Community 199 - "test_verify_cli.py"
Cohesion: 0.18
Nodes (12): hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback(), test_json_output_is_one_document_without_the_token() (+4 more)

### Community 200 - "test_live_repository_check.py"
Cohesion: 0.16
Nodes (15): body(), _connect(), _no_sleep(), no_wait_policy(), resolve(), rig(), test_a_granted_python_repository_resolves_to_its_canonical_target(), test_a_malformed_provider_id_or_branch_is_unexpected() (+7 more)

### Community 201 - "test_task_options_workflow.py"
Cohesion: 0.23
Nodes (18): latest_report(), OptionsJira, ran_tests(), rig_with(), run(), test_a_plan_that_would_violate_a_file_option_is_refused_by_the_plan_policy(), test_a_revision_asking_to_skip_validation_is_blocked_without_spending_a_slot(), test_a_revision_snapshots_its_own_options() (+10 more)

### Community 202 - "ManifestError"
Cohesion: 0.13
Nodes (13): _load(), load_browser_release_manifest(), ManifestError, _no_duplicates(), test_a_missing_browser_manifest_is_refused(), test_a_valid_browser_manifest_names_the_reference_and_the_runtime_versions(), test_every_browser_manifest_field_is_validated(), test_the_two_profiles_never_load_each_others_manifest() (+5 more)

### Community 203 - "LimitBreach"
Cohesion: 0.12
Nodes (7): kill(), _in_monitor_thread(), body(), settle(), LimitBreach, test_a_breach_reported_as_the_plan_finishes_never_yields_a_plan(), plan_then_breach()

### Community 204 - "test_table_schema.py"
Cohesion: 0.14
Nodes (11): _index_keys(), projections(), schema(), test_both_tables_are_on_demand_standard_class(), test_indexes_are_sparse(), test_no_index_projects_all_attributes(), _key(), _no_sleep() (+3 more)

### Community 205 - "doctor.py"
Cohesion: 0.18
Nodes (11): arch_label(), ca_status(), check_docker(), check_uv(), classify_error(), default_run(), find_python(), find_tool() (+3 more)

### Community 206 - "StoreOwnershipReader"
Cohesion: 0.13
Nodes (9): JobLease, JobLeaseReader, StoreOwnershipReader, build_workspace_reaper(), workspace_reap_policy(), Attempts, Leases, test_the_store_reader_compares_lease_expiry_itself() (+1 more)

### Community 207 - "workspace_monitor.py"
Cohesion: 0.16
Nodes (11): WorkspaceDiskSpaceLowError, WorkspaceFileCountError, WorkspaceLimitError, evaluate(), measure(), WorkspaceQuota, TreeUsage, test_bytes_are_blocks_on_disk_and_below_at_above_the_limit() (+3 more)

### Community 208 - "test_workspace_limits_docker.py"
Cohesion: 0.22
Nodes (13): assert_hardened(), Box, box(), _docker(), docker_ready(), inspect(), make(), sandbox() (+5 more)

### Community 209 - "test_architecture.py"
Cohesion: 0.17
Nodes (14): files(), imports(), test_github_adapters_use_rest_only_and_keep_the_token_out_of_urls_and_processes(), test_github_writes_never_merge_force_or_touch_other_verbs(), test_no_redis_no_static_allowlist_and_no_legacy_names(), test_nothing_imports_a_sql_driver_orm_or_migration_tool(), test_only_the_anthropic_and_bedrock_providers_exist(), test_sdk_imports_are_confined() (+6 more)

### Community 210 - "test_execution_references.py"
Cohesion: 0.20
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 212 - "_case_sets"
Cohesion: 0.13
Nodes (11): _argvalues(), _bindings(), _bindings_by_name(), _case_sets(), add(), visit(), visit(), _count() (+3 more)

### Community 213 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.10
Nodes (21): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification, 11. LLM modes, 12. Where data lives, 13. Cost (+13 more)

### Community 214 - "test_score.py"
Cohesion: 0.22
Nodes (15): _file_of(), parse_junit(), score_suite(), _status(), test_a_failure_and_an_error_are_recorded(), test_a_nonzero_exit_without_a_coverage_explanation_fails_the_suite(), test_a_parse_error_fails_every_junit_gate(), test_a_skip_fails_the_gate() (+7 more)

### Community 215 - "model.py"
Cohesion: 0.15
Nodes (8): AcceptanceCommandError, guard_argv(), SubprocessRunner, test_a_timeout_is_exit_124(), test_apply_push_and_vendor_hosts_are_refused(), test_catalog_commands_are_allowed_and_do_not_apply(), test_child_processes_keep_vendor_writes_off(), test_terraform_gate_initialises_each_root_without_a_backend_before_validate()

### Community 217 - "Page"
Cohesion: 0.22
Nodes (16): fetch(), comment_page_items(), collect_pages(), Page, _fetcher(), fetch(), test_collects_all_pages(), test_empty_first_page() (+8 more)

### Community 218 - "test_jira_attachments.py"
Cohesion: 0.17
Nodes (11): _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable(), test_download_uses_the_id_path_redirect_false_and_auth() (+3 more)

### Community 219 - "test_login_runner.py"
Cohesion: 0.17
Nodes (12): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), test_login_arguments_are_validated_and_errors_never_echo_values(), test_no_grant_expired_grant_and_used_grant_mean_read_only() (+4 more)

### Community 220 - "build_cost_reporter"
Cohesion: 0.10
Nodes (11): Bedrock (staging and production), Bedrock through Floci (local only): provider `bedrock-floci`, Limitations, LLM API usage and cost tracking, Provider and model, Reports, Runaway-cost guards (any model), Verified run: KAN-7, 2026-11-25 (+3 more)

### Community 221 - "acceptance/report.py"
Cohesion: 0.19
Nodes (13): owner_authorization(), AcceptanceReport, _actual(), build_report(), _focus(), _gate(), _handoff(), _matrix() (+5 more)

### Community 222 - "costs/test_campaign_budget.py"
Cohesion: 0.22
Nodes (14): CampaignGuard, ledger(), test_a_call_that_does_not_fit_is_refused_and_spends_nothing(), test_a_priced_call_refunds_the_unused_reservation(), test_a_store_failure_refuses_the_call(), authorize(), settle(), test_concurrent_reservations_stop_at_the_ceiling() (+6 more)

### Community 223 - "test_workspace_reaper_dynamo.py"
Cohesion: 0.25
Nodes (8): ServiceAttemptStatus, now(), test_a_completed_job_removes_and_an_unreadable_state_skips(), test_a_lease_held_by_another_worker_is_kept(), test_an_active_lease_keeps_and_an_expired_one_removes(), test_an_expired_lease_within_the_grace_is_kept(), World, world()

### Community 224 - "test_webhook_ingress_policy.py"
Cohesion: 0.16
Nodes (12): _actions(), _policy(), _statement(), test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only(), test_dynamodb_is_limited_to_the_intake_partitions(), test_every_partition_intake_touches_matches_a_leading_key_prefix(), test_logs_are_limited_to_the_function_log_group(), test_no_other_service_is_granted() (+4 more)

### Community 225 - "test_browser_login_redirect_docker.py"
Cohesion: 0.19
Nodes (10): bodies(), login(), _requirements(), test_a_307_or_308_answer_to_the_login_post_never_repeats_the_password(), test_a_get_redirect_chain_to_a_state_changing_path_never_reaches_it(), test_a_redirect_of_the_login_post_to_a_state_changing_path_is_not_followed(), test_a_second_submit_button_with_a_state_changing_query_makes_it_no_login_form(), test_the_plain_login_still_signs_in_with_exactly_one_post() (+2 more)

### Community 226 - "test_checkpointer.py"
Cohesion: 0.18
Nodes (9): _build(), RecordingSaver, test_a_checkpoint_with_an_implementation_plan_round_trips_without_a_warning(), test_the_built_saver_uses_the_allow_listed_serializer_everywhere(), test_the_checkpoint_ttl_follows_acca_checkpoint_ttl_days(), test_the_local_saver_uses_the_app_session_and_the_floci_endpoint_for_s3(), test_the_runner_builds_short_thread_ids(), test_without_an_override_s3_offload_has_no_endpoint() (+1 more)

### Community 227 - "Architecture decisions (owner-approved 2026-11-25)"
Cohesion: 0.10
Nodes (19): Architecture decisions (owner-approved 2026-11-25), Execution sandbox acceptance (2026-12-09), Jira task options and unvalidated delivery (2026-12-09), Local AWS emulator (2026-11-27), Persistence on DynamoDB, SQS and S3 (2026-11-27), Platform test result capture (2026-12-05), Review feedback (2026-12-04), SDK finding recorded during implementation (+11 more)

### Community 228 - "check_execution_image.py"
Cohesion: 0.21
Nodes (9): build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image(), main(), resolve_image() (+1 more)

### Community 229 - "score.py"
Cohesion: 0.24
Nodes (13): _junit(), _terraform(), GateResult, GateSpec, _block(), blocked(), Case, _junit_gate() (+5 more)

### Community 230 - "test_report_attachment_section.py"
Cohesion: 0.25
Nodes (10): AttachmentBundle, AttachmentNote, _Attachments, _report(), _rig(), test_an_unreadable_manifest_does_not_block_the_report(), test_an_untrusted_mime_type_is_shown_only_as_a_plain_type(), test_the_attachment_section_starts_on_its_own_line() (+2 more)

### Community 231 - "TargetBaselineProvider"
Cohesion: 0.19
Nodes (5): BaselineReaders, RepositoryBaselineReader, TargetBaselineProvider, build_baseline_provider(), baselines()

### Community 232 - "DeliveryPublishers"
Cohesion: 0.14
Nodes (8): DeliveryPublisher, DeliveryPublishers, build_delivery_publishers(), settings(), test_composition_passes_the_reference_limits_and_ranking_hosts_through(), test_composition_wires_one_auth_object_and_least_privilege(), test_composition_without_configuration_fails_fast_or_stays_disabled(), test_the_worker_settings_default_to_the_automated_pipeline()

### Community 233 - "RepositoryAccessError"
Cohesion: 0.15
Nodes (3): ProviderRepositoryState, RepositoryAccessError, _NoToken

### Community 234 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.11
Nodes (18): 1. Daily commands, 3. How to read a failed Story, 4. Story attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-story`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/acca revise`, ADR-022), Commit identity (+10 more)

### Community 235 - "publish"
Cohesion: 0.12
Nodes (18): BUILDX_NO_DEFAULT_ATTESTATIONS, REFERENCE, jobs, publish, verify, reference, contents, packages (+10 more)

### Community 236 - "parse_task_options"
Cohesion: 0.26
Nodes (11): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_each_label_is_one_option(), test_missing_null_or_empty_is_no_option() (+3 more)

### Community 237 - "test_bedrock_proxy.py"
Cohesion: 0.20
Nodes (9): _docker(), _image(), Proxy, proxy(), read_file(), settings(), test_a_stream_is_translated_into_bedrock_events(), test_the_proxy_url_is_loopback_so_nothing_leaves_the_machine() (+1 more)

### Community 238 - "test_settings_docs.py"
Cohesion: 0.21
Nodes (13): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_exactly_the_settings_once_each(), test_env_example_marks_exactly_the_secret_settings_as_secret() (+5 more)

### Community 239 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (17): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Behaviour before this ADR (C2), Context, Decision, Hardening and verified behaviour (2026-11-26), Implemented form (+9 more)

### Community 240 - "with"
Cohesion: 0.15
Nodes (17): ACCA_IMAGE_PIN_SOURCE, GITHUB_TOKEN, steps, env, id, if, name, run (+9 more)

### Community 241 - "with"
Cohesion: 0.15
Nodes (17): ACCA_IMAGE_PIN_SOURCE, GITHUB_TOKEN, steps, env, id, if, name, run (+9 more)

### Community 242 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 243 - "Result"
Cohesion: 0.27
Nodes (3): BrowserDriver, _dispatch(), _parse_args()

### Community 244 - "logged_in_driver"
Cohesion: 0.16
Nodes (7): Cdp, Context, logged_in_driver(), _new_page(), _noop(), test_a_failed_storage_clear_is_a_failed_login_and_replaces_the_context(), test_a_successful_login_clears_storage_of_every_other_origin_before_the_lock_lifts()

### Community 245 - ".prepare"
Cohesion: 0.13
Nodes (3): _final(), 5.7 Dead hooks and maintenance, when()

### Community 246 - "AI Code Change Agent: High-Level Design"
Cohesion: 0.12
Nodes (16): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 5. Container and runtime architecture (+8 more)

### Community 247 - "DeliveryOutcomeUnknownError"
Cohesion: 0.14
Nodes (10): 6.2 Refusal, retry and failure paths, 5.1 Queue and message format, 5.2 Relay, 5.3 Claim, lease and heartbeat, 5.4 Retries and failure, 5.5 DLQ, 5.8 Graceful shutdown, 5. Queue and worker (+2 more)

### Community 248 - "linux-sandbox-acceptance.yml"
Cohesion: 0.12
Nodes (15): runs-on, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run, jobs (+7 more)

### Community 249 - "local/main.tf"
Cohesion: 0.22
Nodes (13): aws_cloudwatch_log_group.local, aws_dynamodb_table.local, aws_ecr_repository.smoke, aws_s3_bucket.local, aws_secretsmanager_secret.dummy, aws_secretsmanager_secret_version.dummy, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq (+5 more)

### Community 250 - "test_jira_report_dynamo.py"
Cohesion: 0.18
Nodes (7): rig(), test_a_permanent_failure_is_recorded_once(), test_cancel_settles_only_a_pending_report(), test_requeue_refuses_a_cancelled_report(), test_requeue_sends_only_a_permanent_failure_back_to_the_retry_index(), test_transient_rounds_are_retried_from_the_index_and_bounded(), Clock

### Community 251 - "test_command_policy.py"
Cohesion: 0.26
Nodes (13): check(), test_allowed_commands(), test_bad_cwd(), test_cross_family_executables_are_rejected(), test_cwd_ok(), test_denied_commands(), test_empty_argv(), test_environment_is_allow_listed() (+5 more)

### Community 252 - "steps"
Cohesion: 0.13
Nodes (15): steps, ACCA_IMAGE_PIN_SOURCE, ACCA_REQUIRE_DOCKER, env, if, name, run, uses (+7 more)

### Community 253 - "story_status"
Cohesion: 0.16
Nodes (6): story_status(), _status_stores(), _StatusTable, test_story_status_reads_job_attempt_and_report_from_dynamodb(), test_story_status_shows_the_parent_and_every_child(), test_story_status_without_a_report_or_request()

### Community 254 - "._generate"
Cohesion: 0.15
Nodes (3): _bedrock_error(), _generate(), _generate()

### Community 255 - "Getting started: setup and run"
Cohesion: 0.14
Nodes (14): 10. Local POC demo on Floci, 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create a Story (+6 more)

### Community 256 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 257 - "Multi-repository Stories"
Cohesion: 0.15
Nodes (13): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent Story), Lifecycle (+5 more)

### Community 258 - "_SpaceArbiter"
Cohesion: 0.19
Nodes (3): _key(), _SpaceArbiter, test_one_floor_stop_at_a_time_until_its_workspace_is_destroyed()

### Community 259 - "send"
Cohesion: 0.19
Nodes (6): build_event(), attachment_preview(), send(), _post(), test_send_fails_on_anything_but_accepted(), test_send_signs_the_exact_body_and_accepts_200_or_202()

### Community 260 - "test_tracing.py"
Cohesion: 0.29
Nodes (9): configure_tracing(), s(), test_agent_based_destination_with_region_and_workspace(), test_both_prefixes_of_every_tracing_name_are_removed(), test_every_other_way_the_sdk_can_turn_tracing_on_is_removed_from_the_environment(), test_incoherent_tracing_configuration_fails_fast(), test_project_based_destination(), test_the_api_key_is_never_rendered() (+1 more)

### Community 261 - "test_sandbox_docker.py"
Cohesion: 0.26
Nodes (8): box(), _docker(), docker_ready(), leftovers(), start(), test_the_deep_agent_plans_and_implements_inside_the_real_sandbox(), test_the_planning_sandbox_cannot_change_the_workspace(), test_the_sandbox_is_isolated_and_bounded()

### Community 262 - "test_an_unexpected_error_in_a_scan_fails_closed"
Cohesion: 0.15
Nodes (7): broken(), noop(), test_a_stalled_scan_is_a_breach(), test_an_unexpected_error_in_a_scan_fails_closed(), test_scans_run_on_daemon_threads(), spy(), test_the_monitor_still_breaches_with_the_default_executor_saturated()

### Community 263 - "resolve_declared"
Cohesion: 0.18
Nodes (5): resolve_declared(), start_worker(), StopRun, build_live_repository_resolver(), refused()

### Community 264 - "socket"
Cohesion: 0.30
Nodes (6): decide(), global_addresses(), handle(), log(), main(), pipe()

### Community 265 - "test_trace_and_log_privacy.py"
Cohesion: 0.26
Nodes (6): require_trace_privacy(), _settings(), test_development_keeps_the_warning_only(), test_hidden_traces_or_no_tracing_start_fine(), test_runner_stderr_is_logged_as_a_size_never_as_text(), test_tracing_a_browser_in_staging_or_production_needs_both_hide_flags()

### Community 267 - "Docker debugging"
Cohesion: 0.18
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 268 - "browser-image-release.yml"
Cohesion: 0.18
Nodes (10): concurrency, cancel-in-progress, group, defaults, run, name, on, workflow_dispatch (+2 more)

### Community 269 - "Browser"
Cohesion: 0.18
Nodes (3): Browser, test_a_closed_guard_session_marks_the_runner_crashed(), test_the_guard_is_enabled_for_every_request_before_any_page_opens()

### Community 270 - "AI Code Change Agent: Low-Level Design"
Cohesion: 0.20
Nodes (10): 10. Artifact storage, 12.1 Fields, 12. Configuration reference, 13. CLI reference, 14. Observability, 16. Deferred items, 2.3 Configuration loading, 2. Composition (+2 more)

### Community 271 - "Automated Jira-to-draft-PR pipeline"
Cohesion: 0.20
Nodes (10): Automated Jira-to-draft-PR pipeline, Automatic policy gates, Configuration (production-like), Failure, retry and idempotency, Flow, Jira reporting, LLM cost, Onboarding a repository (no registration, no redeploy) (+2 more)

### Community 272 - "GitHub setup (personal access tokens)"
Cohesion: 0.20
Nodes (10): Classic tokens, Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access tokens), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 275 - "_snap"
Cohesion: 0.24
Nodes (8): _snap(), test_monitor_prints_changes_and_stops_at_a_terminal_state(), no_sleep(), test_monitor_stops_at_the_timeout_and_on_a_refused_intake(), blocked(), planning(), failed(), monitor()

### Community 276 - "Architecture"
Cohesion: 0.22
Nodes (9): Architecture, Attempt states, Components, Components, Flow, Multi-repository Stories and research, State and persistence, Story attachments (+1 more)

### Community 277 - "Local end-to-end run: one real Jira Story, one command"
Cohesion: 0.22
Nodes (9): Duplicates, Known limitations, Local end-to-end run: one real Jira Story, one command, Operations runbook, Review revisions locally, Targets, Test levels, The normal workflow (+1 more)

### Community 278 - "How the project works (end to end)"
Cohesion: 0.25
Nodes (8): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository Story, Optional: investigate a website the Story names, Safety in one place, Single-repository Story, Where to go next

### Community 279 - "Jira webhook setup"
Cohesion: 0.25
Nodes (8): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/acca revise`), Verification procedure (local)

### Community 280 - "_settings"
Cohesion: 0.32
Nodes (3): _settings(), test_worker_start_check_is_skipped_without_execution_settings(), test_worker_start_refuses_missing_image_with_actionable_message()

### Community 281 - "AGENTS.md"
Cohesion: 0.29
Nodes (5): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants

### Community 282 - "random"
Cohesion: 0.29
Nodes (5): wrapper(), retry_delay(), _full_jitter(), _system_random(), test_default_jitter_is_bounded()

### Community 283 - "AI Code Change Agent"
Cohesion: 0.29
Nodes (7): AI Code Change Agent, Code graph (Graphify), Components, Local AWS emulator (Floci), Quick start, Start here, Webhook ingress (Lambda)

### Community 284 - "measure_tree"
Cohesion: 0.38
Nodes (4): _disk_bytes(), measure_tree(), scan(), _open_subdir()

### Community 288 - "test_a_validation_command_over_the_entry_cap_fails_without_a_repair"
Cohesion: 0.33
Nodes (4): small(), test_a_breach_during_implementation_cancels_the_agent_and_fails_the_attempt(), test_a_validation_command_over_the_entry_cap_fails_without_a_repair(), flood()

### Community 291 - "test_check_image_present_reads_the_result_protocol_label"
Cohesion: 0.40
Nodes (3): test_check_image_present_never_pulls(), fake_run(), test_check_image_present_reads_the_result_protocol_label()

### Community 292 - "AWS deployment readiness"
Cohesion: 0.40
Nodes (5): 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary)

### Community 293 - "ADR-012: LLM usage and cost ledger"
Cohesion: 0.40
Nodes (4): ADR-012: LLM usage and cost ledger, Consequences, Context, Decision

### Community 294 - "ADR-014: Floci as the local AWS emulator"
Cohesion: 0.40
Nodes (5): ADR-014: Floci as the local AWS emulator, Consequences, Context, Decision, Rejected alternatives

### Community 295 - "ADR-015: DynamoDB, SQS and S3 as the application's persistence"
Cohesion: 0.40
Nodes (5): ADR-015: DynamoDB, SQS and S3 as the application's persistence, Bedrock through Floci: canary (2026-11-27, owner-approved), Consequences, Context, Rejected alternatives

### Community 296 - "ADR-017: Jira Story attachments as multimodal agent input"
Cohesion: 0.40
Nodes (5): ADR-017: Jira Story attachments as multimodal agent input, Alternatives rejected, Consequences, Context, Decision

### Community 297 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 298 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.40
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 301 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 302 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 303 - "ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence"
Cohesion: 0.50
Nodes (4): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision

### Community 304 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 305 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 306 - "S2114 deployment readiness report"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

### Community 308 - "ADR-013: Multi-repository Stories by parent/child fan-out"
Cohesion: 0.67
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

### Community 309 - "networks"
Cohesion: 0.67
Nodes (3): name, networks, acca-floci

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 3987 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **77 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `composition.py` to `test_run_story.py`, `test_portable_paths.py`, `send`, `test_tracing.py`, `json`, `RepositorySelectionError`, `resolve_declared`, `ScopedArtifacts`, `safety.py`, `test_trace_and_log_privacy.py`, `test_resolver_tls.py`, `test_aws_clients.py`, `test_coding_agent.py`, `AI Code Change Agent: Low-Level Design`, `GitHub setup (personal access tokens)`, `test_owner_credentials.py`, `lambda_handler.py`, `test_slice4_config.py`, `test_agent_tools.py`, `test_settings.py`, `_settings`, `test_jira_webhook_simulator.py`, `test_pipeline_floci.py`, `tests/conftest.py`, `receive.py`, `unique_name`, `Outcome`, `test_release_enforcement.py`, `ArtifactService`, `main.py`, `GateStatus`, `test_browser_e2e_offline.py`, `S3ArtifactStore`, `test_pipeline.py`, `InMemoryWebhookRepository`, `test_operations.py`, `test_browser_release.py`, `pipeline.py`, `test_the_whole_pipeline_survives_a_crash_a_lost_message_and_a_large_checkpoint`, `DestinationPolicy`, `test_private_policy.py`, `test_verify_cli.py`, `test_lambda_handler.py`, `repositories.py`, `test_table_schema.py`, `StoreOwnershipReader`, `operations.py`, `tools.py`, `build_cost_reporter`, `costs/test_campaign_budget.py`, `test_webhook_ingress_policy.py`, `Rejection`, `test_publisher_revision.py`, `test_checkpointer.py`, `test_agent_integration.py`, `env_contract.py`, `Any`, `DeliveryPublishers`, `test_reference_hosts.py`, `test_a_multi_repository_story_in_manual_mode_completes_its_parent_once`, `test_bedrock_proxy.py`, `test_settings_docs.py`, `test_execution_adapters.py`, `test_llm_provider.py`, `costs/report.py`, `ChangeConflictError`, `test_checkpointer_dynamo.py`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Are the 19 inferred relationships involving `Table` (e.g. with `DynamoCampaignLedger` and `DynamoChangeUnitOfWork`) actually correct?**
  _`Table` has 19 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `composition.py` be split into smaller, more focused modules?**
  _Cohesion score 0.017454786792765888 - nodes in this community are weakly interconnected._
- **Why does `CodeChangeSteps` connect `CodeChangeAttempt` to `composition.py`, `CheckStatus`, `Job`, `test_multirepo.py`, `dataclasses`, `validation/schemas.py`, `AttemptStatus`, `steps.py`, `TaskOption`, `test_coding_agent.py`, `DependencyPolicyError`, `ImplementationPlan`, `test_delivery_evidence.py`, `FileChange`, `revision.py`, `test_blocked_validation.py`, `test_login_adapter.py`, `changes/models.py`, `test_transient_step_errors.py`, `test_repair_cycles.py`, `make_rig`, `test_stored_target.py`, `JiraIssue`, `test_rules_and_decision.py`, `StoryContext`, `publisher.py`, `ArtifactKind`, `test_task_options_workflow.py`, `test_workflow.py`, `publish_rig`, `DependencyRequest`, `ArtifactScope`, `workspace_monitor.py`, `delivered`, `test_dead_jobs.py`, `test_publisher_revision.py`, `StepResult`, `parse_task_options`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Are the 189 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 189 INFERRED edges - model-reasoned connections that need verification._
- **Should `CheckStatus` be split into smaller, more focused modules?**
  _Cohesion score 0.023396094839609485 - nodes in this community are weakly interconnected._