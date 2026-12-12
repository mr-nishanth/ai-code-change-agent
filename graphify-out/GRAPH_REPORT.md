# Graph Report - ai-code-change-agent

## Corpus Check
- 690 files · ~650,745 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 22 file(s) not represented in the graph (top: (none) 11, .tftpl 3, .example 2)

## Summary
- 14487 nodes · 48803 edges · 383 communities (299 shown, 84 thin omitted)
- Extraction: 84% EXTRACTED · 16% INFERRED · 0% AMBIGUOUS · INFERRED: 7955 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- CheckStatus
- CodeChangeService
- CodeChangeAttempt
- DependencyPolicyError
- composition.py
- test_workspace_limits.py
- test_slice5_security_fixes.py
- test_coding_agent.py
- test_job_queue_dynamo.py
- dynamodb/__init__.py
- test_run_issue.py
- BrowserSession
- typing
- validation/test_runner.py
- RepositorySelectionError
- MemoryChanges
- ArtifactKind
- ListBaseline
- ChildStatus
- json
- agent.py
- DockerWorkspaceRuntime
- FileChange
- Table
- test_agent_tools.py
- GitHubTokenAuth
- steps.py
- ProcessResult
- test_multirepo.py
- publish_rig
- Outcome
- change_store.py
- BaselineError
- publisher.py
- orchestration/intake.py
- test_transient_step_errors.py
- test_dependency_preparer.py
- run_issue.py
- test_browser_e2e_local.py
- Rejection
- collections_abc
- test_result_capture.py
- test_login_adapter.py
- test_outcome_classification.py
- inventory.py
- WorkspaceHandle
- receive.py
- Settings
- datetime
- make_rig
- test_dependency_inventory.py
- DynamoSqsJobQueue
- run_launcher
- deploy_webhook_lambda_floci.py
- metadata_verifier.py
- ReviseHandler
- httpx
- test_linux_sandbox_acceptance_script.py
- ImplementationPlan
- Coordinator
- test_token.py
- StoryContext
- browser/test_evidence.py
- test_credentials.py
- test_source_coverage.py
- targets.py
- .open
- workflow.py
- test_baseline_reader.py
- ApprovalGate
- browser/adapter.py
- DestinationPolicy
- pytest
- test_delivery_evidence.py
- test_browser_e2e_offline.py
- keys.py
- ArtifactService
- re
- operations.py
- test_lambda_handler.py
- CommandPolicy
- test_operations.py
- test_pipeline_floci.py
- os
- docker/dependencies.py
- StepResult
- ValidationReport
- attachments.py
- test_lambda_package.py
- delivered
- changes.py
- DynamoRepositoryMappingStore
- ArtifactScope
- test_revision_slots.py
- test_proxy_ready_gate.py
- test_story_and_reporting.py
- test_llm_provider.py
- usage.py
- test_linux_sandbox_acceptance.py
- jira/errors.py
- PlaywrightDriver
- CommentJira
- make_client
- test_usage_dynamo.py
- costs/report.py
- test_slice4_config.py
- test_result_capture_fix_wave2.py
- test_dependency_selection.py
- fake_github.py
- test_workspace_reaper.py
- test_queue_stubbed.py
- test_collector_hardening.py
- test_architecture.py
- test_revision_dynamo.py
- test_execution_adapters.py
- aws_lambda_function.webhook
- test_browser_release.py
- ._run
- AttemptStatus
- with
- with
- test_release_manifest.py
- SandboxLimits
- mapper.py
- LocalFilesystemArtifactStore
- test_image_identity.py
- Snapshot
- test_proxy.py
- FakeDriver
- test_portable_paths.py
- test_intake_resolution.py
- frame_untrusted
- test_execution_image.py
- test_reference_fetcher.py
- browser_tools.py
- PriceTable
- test_review_fixes.py
- FakeGitHub
- test_worker.py
- test_makefile.py
- InMemoryWebhookRepository
- test_workspace_reaper_dynamo.py
- uuid
- aws_local_test.py
- ArtifactStore
- Child
- test_reference_search.py
- json_response
- browser_proxy.py
- test_costs.py
- reports.py
- .sqs
- score.py
- test_execution_release_candidate.py
- test_resolver_tls.py
- test_release_enforcement.py
- test_settings.py
- DockerSandbox
- safety.py
- test_checkpointer_dynamo.py
- test_graphify_hook.py
- test_model_fallback.py
- browser/runner.py
- test_reference_hosts.py
- test_workflow_browser.py
- ReferenceRefusedError
- test_checkpointer.py
- to_rich_text
- floci.py
- execution_references.py
- RunnerError
- test_env_scripts.py
- graphify-validation.yml
- test_local_status.py
- MemoryReportStore
- test_revision_webhook.py
- linux-sandbox-acceptance.yml
- world.py
- Worker
- complete_plan_scope
- test_delivery_eligibility.py
- environment
- profile.py
- test_docker_workspace.py
- test_resolver_tls_docker.py
- test_repair_cycles.py
- test_aws_terraform.py
- GateStatus
- test_report_attachment_section.py
- RejectionCode
- Duplex
- support/crash_worker.py
- test_delivery_without_tests.py
- search.py
- test_pipeline.py
- ResolverEgress
- jira_report_store.py
- live_repos.py
- MemoryQueue
- lambda_handler.py
- acceptance/report.py
- _SafeRepoReader
- test_verify_cli.py
- body_bytes
- test_teardown_shield.py
- _env.sh
- s3.py
- pipeline.py
- import_targets
- model.py
- test_workspace_limits_docker.py
- DurableJiraReporter
- aws_instance.worker
- Job
- test_login_runner.py
- test_execution_references.py
- Architecture decisions (owner-approved 2026-11-25)
- DynamoDB data model, job model and checkpointer
- JobQueue
- Local end-to-end run: one real Jira issue, one command
- data.tf
- doctor.py
- test_artifact_service.py
- Page
- test_jira_attachments.py
- logged_in_driver
- MemoryRevisionStore
- module.webhook
- check_execution_image.py
- test_private_policy.py
- test_stored_target.py
- test_doctor.py
- parse_task_options
- .run_once
- test_webhook_ingress_policy.py
- test_a_multi_repository_story_in_manual_mode_completes_its_parent_once
- _worker_start
- floci
- local_status.py
- test_settings_docs.py
- ADR-010: Dynamic dependency provisioning by trusted infrastructure
- Operations runbook: local commands and troubleshooting
- S2138: dynamic browser access (architecture)
- main
- JobRetryableError
- aws/variables.tf
- Result
- Getting started: setup and run
- Multi-repository issues
- revision_store.py
- Ctx
- AI Code Change Agent: High-Level Design
- Advanced: the default is fine
- Code graph (Graphify)
- python_toolchain.py
- test_usage_items.py
- local/main.tf
- egress_proxy.py
- measure_tree
- tests/conftest.py
- Tally
- test_e2e_support.py
- test_table_schema.py
- test_worker_crash_dynamo.py
- AI Code Change Agent
- test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down
- test_each_job_runs_inside_its_own_job_context
- Automated Jira-to-draft-PR pipeline
- Docker debugging
- GitHub setup (personal access token)
- images
- BeatScriptQueue
- Architecture
- Jira webhook setup
- docker/__init__.py
- Deploy ACCA
- LLM API usage and cost tracking
- How the project works (end to end)
- story.py
- build_attachment_collector
- _Port
- Security model
- sitecustomize.py
- test_a_job_claimed_after_stop_is_given_back_with_its_attempt
- test_shutdown_cancels_a_long_job_after_the_grace_and_gives_its_lease_back
- AGENTS.md
- AWS deployment readiness
- _Text
- floci
- .handle
- FakeSandboxes
- test_session_deny_args.py
- ADR-012: LLM usage and cost ledger
- ADR-014: Floci as the local AWS emulator
- ADR-015: DynamoDB, SQS and S3 as the application's persistence
- ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API
- ADR-017: Jira Story attachments as multimodal agent input
- ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection
- ADR-023: The Jira Summary's keywords select repositories through a mapping table
- retry_delay_seconds
- protocol.py
- StaticProfiles
- test_a_handler_that_swallows_the_shutdown_cancel_is_never_completed
- test_an_overtaken_last_attempt_resumes_the_recorded_attempt
- reference_sources.yaml
- Architecture documentation
- ADR-019: Live PAT repository resolution
- ADR-020: Repository registry removed
- ADR-022: Same-PR review revisions triggered by a Jira comment
- ADR-024: Platform-owned test result capture
- S2114-DEPLOYMENT-READINESS-REPORT.md
- ADR-013: Multi-repository Stories by parent/child fan-out
- provider_override.tf
- aws/.terraform.lock.hcl
- acca-prepare.sh
- webhook-ingress/.terraform.lock.hcl
- _StopScanError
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

## Communities (383 total, 84 thin omitted)

### Community 0 - "CheckStatus"
Cohesion: 0.02
Nodes (152): 7.4.2 Outcomes and aggregation, 7.4.3 Repair eligibility and routing, 7.4.4 Jira wording, 7.4.6 Source coverage, 7.4 Validation, 7.8 Execution adapters, Decision, 2. Failure: `validation_failed` with `plan_scope: outside the approved plan: <test file>` (+144 more)

### Community 1 - "CodeChangeService"
Cohesion: 0.03
Nodes (61): AttemptListing, ChangeStore, ChangeUnitOfWork, CodeChangeService, retry_concurrent(), wrapper(), retry_delay(), RetryingService (+53 more)

### Community 2 - "CodeChangeAttempt"
Cohesion: 0.03
Nodes (32): 6.2 Steps (`orchestration/steps.py`), 7.4.7 Tests are opt-in, 7.5 Dependency provisioning and egress proxy, MultiRepoBrief, StoryAttachmentNote, WorkflowPreconditionError, BaselineEntry, DeliveryTarget (+24 more)

### Community 3 - "DependencyPolicyError"
Cohesion: 0.04
Nodes (76): DependencyBundle, inventory_summary(), PythonDependencyToolchain, DependencyToolchain, setup_cfg_declares_dependencies(), _agreeing(), _apply_constraints(), CategorizedDependencies (+68 more)

### Community 4 - "composition.py"
Cohesion: 0.03
Nodes (75): 12.2 Cross-field rules (`core/config.py:343-453`), 15. Known code findings, 2.1 Webhook Lambda (`ingress`), 2.2 Worker (`worker_app`, `composition.py:517-664`), 2. Composition, Decision, open_change_service(), DependencyPreparer (+67 more)

### Community 5 - "test_workspace_limits.py"
Cohesion: 0.03
Nodes (51): 7.7 Workspace limits, meta.json and the reaper, _run_capped(), evaluate(), _in_monitor_thread(), body(), settle(), _key(), LimitBreach (+43 more)

### Community 6 - "test_slice5_security_fixes.py"
Cohesion: 0.03
Nodes (67): 14. Slice 2: the browser runtime (implemented and verified on real Docker), secret_variants(), driver(), _PlaywrightError, Route, test_a_page_cannot_flood_the_model_with_a_giant_title_or_url(), test_a_popup_is_closed_but_the_main_page_is_not(), test_console_and_page_errors_are_bounded_and_cleared_by_reading() (+59 more)

### Community 7 - "test_coding_agent.py"
Cohesion: 0.05
Nodes (73): AgentRunError, CodingAgent, CodingAgentConfig, StoryAttachment, _transient(), transient_cause(), is_transient_model_error(), test_the_deep_agent_plans_and_implements_inside_the_real_sandbox() (+65 more)

### Community 8 - "test_job_queue_dynamo.py"
Cohesion: 0.04
Nodes (67): JobStatus, e2e_ready(), _empty_bucket(), pytest_collection_modifyitems(), resources(), skip_reason(), pytest_collection_modifyitems(), _count() (+59 more)

### Community 9 - "dynamodb/__init__.py"
Cohesion: 0.03
Nodes (31): 4.1 Tables, 4.2 Index usage, 4.4 Conditional writes, `row_version` and transactions, 4.5 Idempotency guards, 4.6 Transactional outbox, 4.8 TTL and retention, 4. Persistence, Classified (+23 more)

### Community 10 - "test_run_issue.py"
Cohesion: 0.04
Nodes (72): attachment_preview(), check_environment(), issue_status(), main(), preflight(), test_run_issue_preflight_prints_the_live_fix_without_registering(), _adf(), _Artifacts (+64 more)

### Community 11 - "BrowserSession"
Cohesion: 0.05
Nodes (74): words(), BrowserLimits, BrowserSession, BrowserSessionError, _docker(), _finish(), reap_orphans(), dead() (+66 more)

### Community 12 - "typing"
Cohesion: 0.03
Nodes (34): main(), DotenvFile, empty_is_unset_keys(), Entry, _env_name(), EnvFileError, forbidden_when_deployed(), _markers() (+26 more)

### Community 13 - "validation/test_runner.py"
Cohesion: 0.03
Nodes (55): 7.4.5 Platform test result capture, storable_text(), CommandResult, ResultCapture, Classification, classify(), error_code(), _explain() (+47 more)

### Community 14 - "RepositorySelectionError"
Cohesion: 0.03
Nodes (59): 3.2 Dedupe and enqueue (one transaction), 3.3 Intake job (`code_change.intake`), 3.4 Repository resolution (live, PAT-authorised; no model), 3. Jira intake, _blocked_report(), named_reference(), plan_dependencies(), Preflight (+51 more)

### Community 15 - "MemoryChanges"
Cohesion: 0.05
Nodes (62): JiraIssueNotFoundError, intake_report_id(), IntakeHandler, MemoryChanges, live_resolver(), RepositoryJira, FakeMappings, test_an_expired_checkpoint_fails_the_attempt_and_releases_the_active_guard() (+54 more)

### Community 16 - "ArtifactKind"
Cohesion: 0.04
Nodes (43): recorded_prs(), ArtifactError, ArtifactIntegrityError, ArtifactNotFoundError, ArtifactRedactionError, ArtifactSecretError, ArtifactStorageError, ArtifactTooLargeError (+35 more)

### Community 17 - "ListBaseline"
Cohesion: 0.04
Nodes (79): CommandStatus, WorkspaceStatus, ContainerLimits, test_a_bundled_plugin_runs_async_tests_in_validation_and_the_sandbox(), baseline(), created(), ListBaseline, make_runtime() (+71 more)

### Community 18 - "ChildStatus"
Cohesion: 0.06
Nodes (58): 11.5 Multi-repository parent and child, ChildStatus, Parent, ParentStatus, ReportClaim, ReportState, encode_json(), _child() (+50 more)

### Community 19 - "json"
Cohesion: 0.04
Nodes (57): docker(), main(), docker_ready(), gh_check(), egress_hosts(), _docker(), docker_ready(), _delete_bucket() (+49 more)

### Community 20 - "agent.py"
Cohesion: 0.03
Nodes (41): _part_size(), request_bytes(), request_size(), task_message(), count_tokens(), media_block(), summarization_token_counter(), document_name() (+33 more)

### Community 21 - "DockerWorkspaceRuntime"
Cohesion: 0.04
Nodes (26): current_claim(), WorkspaceRuntimeError, Clock, decide(), Evidence, OwnershipReader, OwnerState, quarantine_removable() (+18 more)

### Community 22 - "FileChange"
Cohesion: 0.06
Nodes (76): Platform test result capture (ADR-024), ChangeOp, FileChange, _names_changed_file(), Decision, _docker(), docker_ready(), _left() (+68 more)

### Community 23 - "Table"
Cohesion: 0.05
Nodes (77): 5.1 Unit of work, ChangeConflictError, ConcurrentModificationError, _attempt_refused(), failure(), Table, attempt_at_plan_approval(), calls() (+69 more)

### Community 24 - "test_agent_tools.py"
Cohesion: 0.05
Nodes (78): FakePort, good_capture(), make(), make_open(), run(), test_a_click_that_leaves_the_story_site_blocks_reading_until_reopened(), test_a_failed_login_is_reported_and_attempts_are_limited(), test_a_failed_navigation_leaves_the_page_untrusted() (+70 more)

### Community 25 - "GitHubTokenAuth"
Cohesion: 0.03
Nodes (33): ProviderRepositoryState, RepositoryAccessError, _NoToken, valid_default_branch(), GitHubTokenAuth, GitHubRequestBudgetError, GitHubRequestPolicy, http_date_epoch() (+25 more)

### Community 26 - "steps.py"
Cohesion: 0.03
Nodes (50): canonical_json(), find_secrets(), SecretFinding, commit_message(), build_pull_request(), _option_labels(), pull_request_title(), _result() (+42 more)

### Community 27 - "ProcessResult"
Cohesion: 0.06
Nodes (71): ProcessResult, python_profile(), captured(), answer(), honest_response(), _launcher(), launcher_module(), payload() (+63 more)

### Community 28 - "test_multirepo.py"
Cohesion: 0.06
Nodes (75): ContractDoc, CommentResult, declare(), artifact_service(), AttemptChanges, begin(), by_key(), entry() (+67 more)

### Community 29 - "publish_rig"
Cohesion: 0.06
Nodes (71): branch_name(), checked_branch_format(), _fill(), is_delivery_branch(), _valid_ref(), Fault, publish_rig(), name() (+63 more)

### Community 30 - "Outcome"
Cohesion: 0.06
Nodes (50): DeliveryIdReused, Outcome, PersistenceError, ReceivedDelivery, new_job(), NewJob, _comment_taken(), _CommentTaken (+42 more)

### Community 31 - "change_store.py"
Cohesion: 0.05
Nodes (36): _approval(), _attempt(), DynamoChangeStore, _encode_target(), _listing(), _opt_int(), _opt_str(), _opt_uuid() (+28 more)

### Community 32 - "BaselineError"
Cohesion: 0.06
Nodes (30): BaselineReaders, ProviderRepository, RepositoryBaselineReader, VerifiedBaseline, BaselineError, BaselineFile, BaselineSource, TargetBaselineProvider (+22 more)

### Community 33 - "publisher.py"
Cohesion: 0.06
Nodes (32): 8. GitHub integration, DeliveryError, DeliveryPublisher, DeliveryPublishers, DeliveryReceipt, DeliveryRequest, DeliveryStep, PullRequestState (+24 more)

### Community 34 - "orchestration/intake.py"
Cohesion: 0.04
Nodes (21): 5.6 Job kinds, JobFailedError, ReportRetryableError, ResolutionRetryableError, MultiRepoStore, story_text(), AttemptRecovery, _uuid() (+13 more)

### Community 35 - "test_transient_step_errors.py"
Cohesion: 0.05
Nodes (51): recovery_for(), RetryQueue, worker_for(), Rig, automatic_rig(), failing_validation(), FailingReporter, status() (+43 more)

### Community 36 - "test_dependency_preparer.py"
Cohesion: 0.07
Nodes (57): PublishedVerifier, StaticEgress, test_every_dependency_container_shares_the_limits_including_the_ca_reader(), test_resolver_and_installer_carry_cpu_nofile_and_fsize_limits(), test_the_dependency_containers_run_by_the_image_id_they_were_keyed_under(), test_the_installer_may_write_files_larger_than_the_wheel_download_cap(), value_after(), FakeDocker (+49 more)

### Community 37 - "run_issue.py"
Cohesion: 0.05
Nodes (46): DeployError, load_settings(), build_event(), check_story(), describe_response(), fetch_issue(), main(), printable() (+38 more)

### Community 38 - "test_browser_e2e_local.py"
Cohesion: 0.07
Nodes (46): tools(), evidence_context(), framed(), non_get(), _nothing_left_behind(), _requirements(), rig_with(), run_agent() (+38 more)

### Community 39 - "Rejection"
Cohesion: 0.05
Nodes (61): Rejection, encrypted_pdf(), gif(), jpeg(), objstm_pdf(), pdf(), png_of_size(), webp() (+53 more)

### Community 40 - "collections_abc"
Cohesion: 0.04
Nodes (29): claimed(), JobClaim, _LeaseLost, _ShutdownCancelled, bind_log_context(), bound_log_context(), get_logger(), redact_sensitive() (+21 more)

### Community 41 - "test_result_capture.py"
Cohesion: 0.07
Nodes (66): extract_frame(), output(), _remove_frames(), _strip_partial_header(), verify_run(), focus(), frame(), _base() (+58 more)

### Community 42 - "test_login_adapter.py"
Cohesion: 0.07
Nodes (65): BrowserToolError, b64(), BrokenArtifacts, corrupted(), FakeSession, new_scope(), opened(), Opened (+57 more)

### Community 43 - "test_outcome_classification.py"
Cohesion: 0.07
Nodes (70): _artifacts(), classify_captured(), classify_run(), _input(), _pytest_result(), rec(), _records(), _result() (+62 more)

### Community 44 - "inventory.py"
Cohesion: 0.06
Nodes (23): compact_inventory(), ExcludedPath, _Facts, failed_inventory(), InventoryNotice, InventoryReader, _join(), load_ini() (+15 more)

### Community 45 - "WorkspaceHandle"
Cohesion: 0.05
Nodes (45): Future worker deployment (proposed, not implemented), 7.1 Image, 7.2 Agent sandbox (one per phase), 7.3 Workspace baseline (no git clone), 7.4.1 Pytest plugins, 7.6 Cleanup, 7. Docker execution, CleanupResult (+37 more)

### Community 46 - "receive.py"
Cohesion: 0.06
Nodes (44): 3.1 Webhook verification (Lambda), adf_text(), _Comment, comment_content_sha256(), comment_event(), _CommentAuthor, CommentEvent, _CommentEvent (+36 more)

### Community 47 - "Settings"
Cohesion: 0.04
Nodes (21): Branch names, Configuration (environment contract), Local only: not settings, Repository mapping and the GitHub token, Settings you set, _configured(), _settings_for_run(), credentials_are_dummy() (+13 more)

### Community 48 - "datetime"
Cohesion: 0.05
Nodes (32): Decision, check_repositories(), resolve_declared(), RepositoryAccess, problem_line(), live_guidance(), _failed(), LiveRepositoryResolver (+24 more)

### Community 49 - "make_rig"
Cohesion: 0.07
Nodes (52): FakeReporter, make_rig(), _container(), durable(), FakePreparer, jira_reports(), kinds(), plan_with() (+44 more)

### Community 50 - "test_dependency_inventory.py"
Cohesion: 0.07
Nodes (65): LockfileRecord, ManifestRecord, inventory_repository_tree(), toml_keys_too_deep(), _bytes(), _codes(), _config(), _dump() (+57 more)

### Community 51 - "DynamoSqsJobQueue"
Cohesion: 0.07
Nodes (19): encode_timestamp(), _code(), _Duplicate, DynamoSqsJobQueue, _ids(), _job_id(), _owned_by(), _seconds_until() (+11 more)

### Community 52 - "run_launcher"
Cohesion: 0.07
Nodes (60): LauncherRun, node_hash(), run_launcher(), frame_of(), test_a_collect_only_configuration_executes_nothing(), test_a_fabricated_summary_after_the_session_is_ignored(), test_a_hookwrapper_rewriting_reports_is_a_known_forgery(), test_a_large_output_cannot_push_the_frame_away() (+52 more)

### Community 53 - "deploy_webhook_lambda_floci.py"
Cohesion: 0.06
Nodes (41): _code(), delete(), deploy(), Deployment, _ensure_api(), _ensure_function(), _ensure_role(), find_api_ids() (+33 more)

### Community 54 - "metadata_verifier.py"
Cohesion: 0.05
Nodes (35): corporate_ca_certificates(), attested_files(), _https_fetch(), _is_tls_failure(), MetadataVerifier, published_hashes(), trust_context(), WheelVerification (+27 more)

### Community 55 - "ReviseHandler"
Cohesion: 0.06
Nodes (13): 6.2.1 Review revision job (`code_change.revise`, ADR-022), CommentReader, PullRequestReader, RevisionStore, can_transition(), predecessors(), Revision, RevisionRejection (+5 more)

### Community 56 - "httpx"
Cohesion: 0.07
Nodes (42): classify(), gate_key(), GitHubRateLimitedError, _int_header(), RateLimit, requests_left(), response_message(), _connect() (+34 more)

### Community 57 - "test_linux_sandbox_acceptance_script.py"
Cohesion: 0.06
Nodes (51): _docker(), engine_facts(), fingerprint(), genuineness_reasons(), image_identity(), main(), _options(), provenance() (+43 more)

### Community 58 - "ImplementationPlan"
Cohesion: 0.05
Nodes (32): 4.7 Checkpoints and S3 offload, 6.4 The Deep Agent, 9.4 Configuration (approved), Compatibility test, AgentRunUsage, _as_list(), ImplementationPlan, ImplementationReport (+24 more)

### Community 59 - "Coordinator"
Cohesion: 0.05
Nodes (29): 8.5 Dead jobs: every DEAD path runs the job kind's hook, load_verified(), sha256_hex(), store_model(), StoredArtifact, DeliveryManifest, ArtifactIntegrityError, WorkflowError (+21 more)

### Community 60 - "test_token.py"
Cohesion: 0.05
Nodes (29): _document(), _load_settings(), run_github(), _text(), _verify(), GitHubAuthError, rate_limited(), valid_token() (+21 more)

### Community 61 - "StoryContext"
Cohesion: 0.05
Nodes (44): AgentPhase, StoryContext, _attachments_text(), _browser_block(), implementation_system(), implementation_task(), _multi_repo_block(), planning_system() (+36 more)

### Community 62 - "browser/test_evidence.py"
Cohesion: 0.07
Nodes (52): _check_pixel_stream(), _check_png(), _chunk_length_ok(), EvidenceStoreError, _one_line(), safe_page_url(), safe_title(), ScreenshotInvalidError (+44 more)

### Community 63 - "test_credentials.py"
Cohesion: 0.10
Nodes (59): load_credentials(), code_of(), doc(), entry(), load_doc(), test_a_directory_instead_of_a_file_is_refused(), test_a_duplicate_host_inside_one_entry_is_refused(), test_a_fifo_is_not_a_regular_file() (+51 more)

### Community 64 - "test_source_coverage.py"
Cohesion: 0.08
Nodes (52): runs_tests(), answer(), on_run(), run(), run(), run_cli(), outcome_for(), answer() (+44 more)

### Community 65 - "targets.py"
Cohesion: 0.06
Nodes (51): StoryBrowserTarget, BrowserProvider, BrowserTarget, extract_targets(), _label_before(), Outcome, _rank(), _redacted() (+43 more)

### Community 66 - ".open"
Cohesion: 0.08
Nodes (52): BrowserCommandError, bodies(), login(), _requirements(), test_a_307_or_308_answer_to_the_login_post_never_repeats_the_password(), test_a_get_redirect_chain_to_a_state_changing_path_never_reaches_it(), test_a_redirect_of_the_login_post_to_a_state_changing_path_is_not_followed(), test_a_second_submit_button_with_a_state_changing_query_makes_it_no_login_form() (+44 more)

### Community 67 - "workflow.py"
Cohesion: 0.06
Nodes (22): JiraAttachment, JiraCommentList, JiraCustomField, JiraIssue, JiraProject, JiraRichText, JiraUser, _Model (+14 more)

### Community 68 - "test_baseline_reader.py"
Cohesion: 0.09
Nodes (55): git(), reader_rig(), ReaderRig, add_member(), run(), copy_all(), run(), fails() (+47 more)

### Community 69 - "ApprovalGate"
Cohesion: 0.07
Nodes (38): 8.3 Outbox evaluated, 8.4 Duplicate safety, 8.6 Jira reports (durable reporting), 8. Job model: DynamoDB state, SQS delivery, transactional outbox, ApprovalGate, build_graph(), checked_thread_id(), _config() (+30 more)

### Community 70 - "browser/adapter.py"
Cohesion: 0.06
Nodes (20): Credential, CredentialError, CredentialStore, _host(), _parse(), _ports(), _text(), BrowserEvidenceContext (+12 more)

### Community 71 - "DestinationPolicy"
Cohesion: 0.06
Nodes (33): 13. Official documentation checked (and what it changed), canonical_host(), DestinationPolicy, _embedded_ipv4(), endpoint_denials(), is_private(), parse_ip(), parse_legacy_ipv4() (+25 more)

### Community 72 - "pytest"
Cohesion: 0.07
Nodes (50): discover_repository_dependencies(), discover_dependencies_from_files(), test_a_refused_workspace_root_names_the_setting_in_the_diagnostic(), Colour, test_decimals_are_plain_strings(), test_json_documents_over_300_kb_are_refused_with_a_domain_error(), test_json_is_compact_and_keeps_key_order_and_unicode(), test_malformed_timestamps_are_corrupt() (+42 more)

### Community 73 - "test_delivery_evidence.py"
Cohesion: 0.08
Nodes (42): honest(), assert_blocked_without_delivery(), bad(), FailingAfterImplementation, implement(), kinds(), on_test(), rig_with() (+34 more)

### Community 74 - "test_browser_e2e_offline.py"
Cohesion: 0.08
Nodes (37): credentials_file(), anthropic_over_fake_http(), image_sha(), passwords(), scope_of(), status(), store(), test_a_cancellation_mid_phase_closes_the_session() (+29 more)

### Community 75 - "keys.py"
Cohesion: 0.10
Nodes (48): 4.3 Entities and key patterns, active_attempt_guard(), agent_thread(), approval(), approval_prefix(), approval_revocation(), approval_revocation_pk(), approval_use() (+40 more)

### Community 76 - "ArtifactService"
Cohesion: 0.09
Nodes (38): ArtifactService, AttachmentCollector, model_supports_attachments(), JiraAttachmentReader, artifacts(), _blob_key(), _blobs(), _issue() (+30 more)

### Community 77 - "re"
Cohesion: 0.05
Nodes (34): test_the_webhook_secret_comes_from_secrets_manager_only(), test_terraform_decodes_the_same_schema_files(), _steps(), test_checkout_does_not_keep_the_token(), test_every_third_party_action_is_pinned_to_a_full_commit_sha(), test_exactly_one_published_digest_is_required(), test_it_deploys_nothing_approves_nothing_and_writes_to_no_repository(), test_it_runs_the_existing_harness_unchanged_and_requires_linux() (+26 more)

### Community 78 - "operations.py"
Cohesion: 0.06
Nodes (26): 2.3 Configuration loading, 6.3 Approvals, repository_mappings(), _actor(), add_parsers(), _approver(), ApproverIdentityError, _changes() (+18 more)

### Community 79 - "test_lambda_handler.py"
Cohesion: 0.11
Nodes (46): http_api_event(), post(), headers(), call(), error_code(), _Exploding, _malformed(), _NoEncode (+38 more)

### Community 80 - "CommandPolicy"
Cohesion: 0.06
Nodes (40): authorise_command(), CommandPolicy, bad(), CommandRule, ToolchainPolicy, Finding, DirectoryBaseline, base() (+32 more)

### Community 81 - "test_operations.py"
Cohesion: 0.08
Nodes (29): FakeChanges, FakeQueue, FakeStores, local(), run(), _Sts, test_a_decision_wakes_the_workflow_through_the_dynamodb_job_queue(), test_a_reason_that_is_empty_multi_line_or_too_long_is_refused() (+21 more)

### Community 82 - "test_pipeline_floci.py"
Cohesion: 0.07
Nodes (31): docker(), all_s3_objects(), assert_token_never_stored(), change_items(), child_implementation_script(), cli(), deliver_twice(), depth() (+23 more)

### Community 83 - "os"
Cohesion: 0.05
Nodes (20): encode_frame(), _fail(), _final(), id_hash(), id_key(), ids_digest(), _inside(), main() (+12 more)

### Community 84 - "docker/dependencies.py"
Cohesion: 0.07
Nodes (18): Implemented form, Container lifecycle, Dynamic dependency provisioning, Failure codes, Flow, Packages that cannot be obtained, Supply chain, When it runs (+10 more)

### Community 85 - "StepResult"
Cohesion: 0.09
Nodes (9): Nodes, _out(), GateState, StepResult, WorkflowSteps, after(), after_validate(), WorkflowState (+1 more)

### Community 86 - "ValidationReport"
Cohesion: 0.07
Nodes (35): redact_text(), RepairEvidence, _check_detail(), error_head(), _failed_commands(), failing_tests(), failure_fingerprint(), is_actionable() (+27 more)

### Community 87 - "attachments.py"
Cohesion: 0.07
Nodes (31): media_tokens(), _note(), Budget, Candidate, check_content(), check_metadata(), context_budget_reason(), _dictionary_top_level() (+23 more)

### Community 88 - "test_lambda_package.py"
Cohesion: 0.07
Nodes (36): application_files(), archive_contents(), build_package(), check_no_secret_names(), collect_site_files(), _install_dependencies(), main(), module_closure() (+28 more)

### Community 89 - "delivered"
Cohesion: 0.09
Nodes (42): delivered(), paused_at_final(), RevisionAgent, test_a_blocked_revision_leaves_the_pull_request_untouched_and_spends_no_repair(), test_a_closed_or_merged_pull_request_is_refused(), test_a_comment_whose_author_differs_from_the_signed_event_is_refused(), test_a_crash_after_the_attempt_started_resumes_it_and_never_starts_another(), test_a_dead_job_after_the_attempt_started_ends_and_reports_it() (+34 more)

### Community 90 - "changes.py"
Cohesion: 0.06
Nodes (17): MemoryChangeStore, MemoryChangeUow, _State, assigned(), LosingRaces, Sleeps, test_a_lost_race_reruns_start_attempt_in_a_new_unit_of_work(), test_every_mutation_is_retried() (+9 more)

### Community 91 - "DynamoRepositoryMappingStore"
Cohesion: 0.09
Nodes (29): _run(), run_mappings(), RepositoryMapping, DynamoRepositoryMappingStore, MappingExistsError, _MappingKey, MappingNotFoundError, _now() (+21 more)

### Community 92 - "ArtifactScope"
Cohesion: 0.07
Nodes (11): ArtifactMeta, ArtifactScope, ScopedArtifacts, _list(), _records(), _prefix(), S3Backdoor, FailingArtifacts (+3 more)

### Community 93 - "test_revision_slots.py"
Cohesion: 0.09
Nodes (40): before_start(), start(), _crash_naming_the_attempt(), _overlapped(), start_attempt(), _set(), test_a_change_before_the_agent_starts_runs_no_model_and_spends_no_slot(), test_a_crash_before_the_record_names_its_attempt_adopts_that_attempt() (+32 more)

### Community 94 - "test_proxy_ready_gate.py"
Cohesion: 0.08
Nodes (27): BrowserProxy, host_name_addresses(), HostAddresses, HostLookupError, main(), fake_dns(), make(), failing() (+19 more)

### Community 95 - "test_story_and_reporting.py"
Cohesion: 0.07
Nodes (23): JiraAuthenticator, _adf(), _adf_text(), _classify(), CommentStatus, JiraOutcomeReporter, ReportOutcome, _retry_after() (+15 more)

### Community 96 - "test_llm_provider.py"
Cohesion: 0.08
Nodes (37): 7.1 Local (development and test), 7.2 Staging and production, 7. Infrastructure, main(), require_worker_environment(), _build(), build_chat_model(), _floci_bedrock() (+29 more)

### Community 97 - "usage.py"
Cohesion: 0.07
Nodes (20): 6.6 Cost ledger and budget, Capture, Persistence and idempotency, Runaway-cost guards (any model), BudgetExceededError, BudgetGuard, extract_usage(), _int() (+12 more)

### Community 98 - "test_linux_sandbox_acceptance.py"
Cohesion: 0.10
Nodes (34): _drain(), SubprocessRunner, inspect(), mounts(), networks(), test_a_browser_failure_leaves_nothing_of_either_runtime_behind(), test_a_python_failure_leaves_no_browser_resources_behind(), test_concurrent_browser_sessions_share_nothing_and_repeats_do_not_accumulate() (+26 more)

### Community 99 - "jira/errors.py"
Cohesion: 0.09
Nodes (16): run(), JiraAuthenticationError, JiraIntegrationError, JiraInvalidIssueReferenceError, JiraPermissionError, JiraRateLimitError, JiraResponseError, JiraServiceUnavailableError (+8 more)

### Community 101 - "CommentJira"
Cohesion: 0.10
Nodes (33): marker(), report_text(), ReportState, rig(), test_a_permanent_failure_is_recorded_once(), test_a_report_is_stored_before_the_post_and_settles_out_of_the_retry_index(), test_a_stale_claim_is_recovered_once_and_concurrent_claims_get_one_winner(), test_cancel_settles_only_a_pending_report() (+25 more)

### Community 102 - "make_client"
Cohesion: 0.08
Nodes (31): jira_reader(), make_client(), _get(), test_backoff_is_capped(), test_connection_error_retried_then_unavailable(), test_logs_never_contain_secrets(), test_malformed_json(), test_non_json_content_type_rejected() (+23 more)

### Community 103 - "test_usage_dynamo.py"
Cohesion: 0.08
Nodes (27): AttemptPointers, _AlreadyRecorded, DynamoUsageStore, acli(), cli(), cli_env(), _env(), _job() (+19 more)

### Community 104 - "costs/report.py"
Cohesion: 0.08
Nodes (22): CostQuery, CostRow, _line(), session_summary(), task_report(), Totals, totals(), CostReporter (+14 more)

### Community 105 - "test_slice4_config.py"
Cohesion: 0.09
Nodes (30): _browser_policy(), build_browser_provider(), settings(), test_a_deployment_that_configured_no_browser_image_starts_without_a_browser(), test_an_issue_without_a_website_never_needs_the_browser_image(), test_the_browser_is_on_by_default(), clean_environment(), settings() (+22 more)

### Community 106 - "test_result_capture_fix_wave2.py"
Cohesion: 0.11
Nodes (38): id_hashes(), _baseline(), _collect(), _extract(), _partial(), test_a_baseline_with_collection_errors_keeps_the_files_that_collected(), test_a_change_that_repairs_a_collection_error_passes(), test_a_changed_plugin_file_or_an_incomplete_plugin_list_forces_the_check() (+30 more)

### Community 107 - "test_dependency_selection.py"
Cohesion: 0.11
Nodes (42): discover(), _names(), _refused(), test_a_conflict_between_requirements_and_pyproject_groups_surfaces(), test_a_dependency_bearing_or_unparseable_setup_cfg_alone_blocks(), test_a_dev_only_requirements_file_keeps_the_pyproject_selection(), test_a_hostile_setup_cfg_line_is_parsed_in_linear_time(), test_a_huge_dotted_key_is_refused_quickly() (+34 more)

### Community 108 - "fake_github.py"
Cohesion: 0.09
Nodes (28): DeliveryOutcome, _no_sleep(), pat_auth(), blob_bytes(), PublishRig, test_a_branch_of_any_format_is_delivered_retried_and_revised(), commits(), settings() (+20 more)

### Community 109 - "test_workspace_reaper.py"
Cohesion: 0.12
Nodes (29): LeaseState, Attempts, Clock, Docker, ev(), home(), Ownership, runtime() (+21 more)

### Community 110 - "test_queue_stubbed.py"
Cohesion: 0.14
Nodes (38): serialize_item(), claimed(), _client(), condition_failed(), FixedClock, job_item(), message(), receive() (+30 more)

### Community 111 - "test_collector_hardening.py"
Cohesion: 0.14
Nodes (32): artifacts(), att(), collector(), issue(), limits(), manifest(), Reader, reasons() (+24 more)

### Community 112 - "test_architecture.py"
Cohesion: 0.07
Nodes (30): _imports(), test_application_depends_only_inward(), test_domain_has_no_http_or_web_imports(), test_httpx_is_a_runtime_dependency(), test_no_http_route_exposes_jira_rest(), test_no_http_write_calls_in_jira_integration(), test_the_reporter_only_adds_a_comment(), files() (+22 more)

### Community 113 - "test_revision_dynamo.py"
Cohesion: 0.11
Nodes (29): revision_id_for(), DynamoRevisionStore, _SlotRefused, by_entity(), delivered_attempt(), items(), record(), repo() (+21 more)

### Community 114 - "test_execution_adapters.py"
Cohesion: 0.13
Nodes (28): bound_tests(), check(), Counting, engine_run(), FakeChecks, FakeDependencies, passed_test(), profile() (+20 more)

### Community 115 - "aws_lambda_function.webhook"
Cohesion: 0.09
Nodes (43): aws_apigatewayv2_api.webhook, aws_apigatewayv2_integration.webhook, aws_apigatewayv2_route.jira, aws_apigatewayv2_stage.default, aws_cloudwatch_log_group.function, aws_iam_role_policy.webhook, aws_iam_role_policy.webhook_secret, aws_iam_role.webhook (+35 more)

### Community 116 - "test_browser_release.py"
Cohesion: 0.11
Nodes (30): _browser_image(), browser_in_use(), _browser_manifest(), _release_enforced(), require_browser_image(), _require_browser_reference(), BrowserReleaseManifest, load_browser_release_manifest() (+22 more)

### Community 117 - "._run"
Cohesion: 0.07
Nodes (18): Failure policy, Flow, Known live-provider limits (not verified live), Multimodal Jira attachments (design), Not in scope, Provider representation, Reason codes (prompt and Jira report show the code as is), Security boundaries (unchanged or added) (+10 more)

### Community 118 - "AttemptStatus"
Cohesion: 0.15
Nodes (34): 11.1 Request lifecycle, 11.2 Job lifecycle (`JobStatus`), 11.3 Attempt lifecycle (`AttemptStatus`), 11.4 Durable Jira report lifecycle (`ReportState`), 11. State machines, AttemptStatus, _patch_baseline_files(), assert_reported_untested() (+26 more)

### Community 119 - "with"
Cohesion: 0.05
Nodes (45): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, GITHUB_TOKEN, IMAGE_PIN_SOURCE (+37 more)

### Community 120 - "with"
Cohesion: 0.05
Nodes (45): concurrency, cancel-in-progress, group, defaults, run, BUILDX_NO_DEFAULT_ATTESTATIONS, GITHUB_TOKEN, IMAGE_PIN_SOURCE (+37 more)

### Community 121 - "test_release_manifest.py"
Cohesion: 0.10
Nodes (27): _load(), load_release_manifest(), ManifestError, _no_duplicates(), release_image_state(), gone(), test_the_committed_browser_manifest_is_valid_digest_pinned_and_matches_the_client(), test_the_committed_manifest_is_valid_and_digest_pinned() (+19 more)

### Community 122 - "SandboxLimits"
Cohesion: 0.08
Nodes (16): sandbox_run_argv(), SandboxLimits, SandboxManager, ContainerToolchain, box(), _docker(), docker_ready(), leftovers() (+8 more)

### Community 123 - "mapper.py"
Cohesion: 0.10
Nodes (34): _full_jitter(), _custom_field(), _internal_note(), _is_option(), map_attachments(), map_comment(), map_issue(), map_project() (+26 more)

### Community 124 - "LocalFilesystemArtifactStore"
Cohesion: 0.09
Nodes (17): LocalFilesystemArtifactStore, artifacts(), artifacts(), artifacts(), backdoor(), files_of(), FilesystemBackdoor, root() (+9 more)

### Community 125 - "test_image_identity.py"
Cohesion: 0.07
Nodes (27): 7.8.1 Sandbox acceptance and execution image identity, require_execution_image(), _require_image_identity(), image_identity_state(), _parse(), Docker, _settings(), test_a_different_image_id_is_a_mismatch() (+19 more)

### Community 126 - "Snapshot"
Cohesion: 0.08
Nodes (29): draft_pr_lines(), final_lines(), Plan, RecordedPr, _run(), Snapshot, summary(), _Child (+21 more)

### Community 127 - "test_proxy.py"
Cohesion: 0.12
Nodes (28): fetch(), get(), make_proxy(), ok(), start_server(), test_a_connect_timeout_is_a_502_not_a_hang(), test_a_long_one_way_download_is_not_cut_by_the_quiet_client_side(), test_a_name_that_resolves_to_infrastructure_is_refused() (+20 more)

### Community 128 - "FakeDriver"
Cohesion: 0.14
Nodes (26): FakeDriver, one(), req(), run(), test_bad_arguments(), test_bad_ids_are_invalid_request_with_null_id(), test_close_ends_the_loop_and_later_requests_are_not_answered(), test_driver_errors_keep_their_code() (+18 more)

### Community 129 - "test_portable_paths.py"
Cohesion: 0.11
Nodes (31): find_repository_root(), ensure_private_root(), _refuse(), storage_root_diagnostic(), checkout(), make_checkout(), notes(), settings() (+23 more)

### Community 130 - "test_intake_resolution.py"
Cohesion: 0.12
Nodes (25): repo_state(), ScriptedAccess, mapping_item(), live_coordinator(), test_children_follow_dependencies_then_the_declared_order(), test_every_child_carries_the_target_the_live_check_authorised(), test_more_repositories_than_the_limit_are_refused_without_extra_requests(), test_one_bad_reference_fails_the_whole_story_before_any_child() (+17 more)

### Community 131 - "frame_untrusted"
Cohesion: 0.08
Nodes (25): Amendments (2026-11-25, owner-approved), Multi-repository, research and cost guards (2026-11-26), ADR-011: Harness-side reference fetching for the coding agent, Alternatives, Context, Decision, Security implications, Verification (2026-11-26) (+17 more)

### Community 133 - "test_execution_image.py"
Cohesion: 0.10
Nodes (24): _dockerfile(), FakeDocker, LabelledDocker, launcher_protocol(), _run(), test_an_image_built_before_the_result_protocol_is_outdated_and_rebuilt(), test_an_image_with_the_current_protocol_is_present_and_not_rebuilt(), test_build_context_is_only_dockerfile_and_requirements() (+16 more)

### Community 134 - "test_reference_fetcher.py"
Cohesion: 0.09
Nodes (27): fetcher(), html_to_text(), ok(), test_a_configured_redirect_limit_is_honoured(), once(), test_a_configured_url_cap_is_enforced_and_stated_in_the_tool_description(), handler(), test_a_host_resolving_to_public_and_private_addresses_is_refused() (+19 more)

### Community 135 - "browser_tools.py"
Cohesion: 0.11
Nodes (29): 15. Slice 3: agent tools, Story targets and worker wiring (implemented), 7. Agent tools (smallest surface), allowed_origins(), build_browser_tools(), browser_click(), browser_console(), browser_fill(), browser_login() (+21 more)

### Community 136 - "PriceTable"
Cohesion: 0.09
Nodes (15): bedrock_base_model(), CallCost, _from_doc(), ModelPricing, PriceTable, Rates, _rates(), TokenUsage (+7 more)

### Community 137 - "test_review_fixes.py"
Cohesion: 0.11
Nodes (27): _body_length(), parse_request(), chunk(), crafted_png(), png_code(), post(), start_upstream(), test_a_bit_depth_the_colour_type_does_not_allow_is_refused() (+19 more)

### Community 139 - "test_worker.py"
Cohesion: 0.10
Nodes (28): _dead(), job(), _ok(), _retry(), _RetryAfter, _slow(), test_a_claimed_job_is_logged_with_its_attempt_and_never_its_payload(), test_a_jira_rate_limit_carries_its_retry_after_into_the_queue() (+20 more)

### Community 140 - "test_makefile.py"
Cohesion: 0.13
Nodes (30): _cli(), _parsed(), _phony(), _recipe(), _repo_make(), _targets(), test_acceptance_cleans_up_on_any_exit(), test_approval_key_prints_a_new_key_and_writes_nothing() (+22 more)

### Community 141 - "InMemoryWebhookRepository"
Cohesion: 0.10
Nodes (28): 1.1 Package tree, 1.2 Entry points, 1. Repository and module architecture, lambda_handler(), reset(), WebhookHandler, InMemoryWebhookRepository, _FailingRepository (+20 more)

### Community 142 - "test_workspace_reaper_dynamo.py"
Cohesion: 0.10
Nodes (15): JobLease, AttemptGetter, AttemptStatusReader, ServiceAttemptStatus, StoreOwnershipReader, now(), test_a_completed_job_removes_and_an_unreadable_state_skips(), test_a_lease_held_by_another_worker_is_kept() (+7 more)

### Community 143 - "uuid"
Cohesion: 0.11
Nodes (22): MultiRepoBlockedError, declarations_for(), keyword_for(), test_an_attempt_needs_a_stored_repository_target(), test_every_partition_intake_touches_matches_a_leading_key_prefix(), Changes, coordinator(), hub() (+14 more)

### Community 144 - "aws_local_test.py"
Cohesion: 0.11
Nodes (17): check(), check_instance(), check_resources(), check_sandbox(), check_webhook_to_worker(), post(), check_worker(), Instance (+9 more)

### Community 145 - "ArtifactStore"
Cohesion: 0.13
Nodes (5): ArtifactStore, TestS3StoreContract, ArtifactBackdoor, ArtifactStoreContract, TestFilesystemStoreContract

### Community 146 - "Child"
Cohesion: 0.09
Nodes (3): Child, HandlerChanges, MemStore

### Community 147 - "test_reference_search.py"
Cohesion: 0.12
Nodes (23): SearchHit, SearchResult, AnthropicDocumentSearch, FakeMessages, FakeSearcher, provider(), result_block(), test_a_billed_search_error_is_recorded_and_refused_to_the_agent() (+15 more)

### Community 148 - "json_response"
Cohesion: 0.15
Nodes (30): comment_payload(), comments_page(), json_response(), user(), _reader(), test_bad_comment_page_shape(), test_comment_total_cap_marks_truncation(), handler() (+22 more)

### Community 149 - "browser_proxy.py"
Cohesion: 0.09
Nodes (13): _close(), close_response_head(), default_gateways(), _Flow, forward_head(), is_upgrade(), log(), _pipe() (+5 more)

### Community 150 - "test_costs.py"
Cohesion: 0.13
Nodes (21): AcceptingStore, anthropic_message(), _error_response(), handler(), MemoryQuery, MemoryStore, result(), _scenario() (+13 more)

### Community 151 - "reports.py"
Cohesion: 0.07
Nodes (10): 5.1 Queue and message format, 5.2 Relay, 5.3 Claim, lease and heartbeat, 5.5 DLQ, 5.7 Dead hooks and maintenance, 5.8 Graceful shutdown, 5. Queue and worker, JiraReportStore (+2 more)

### Community 152 - ".sqs"
Cohesion: 0.10
Nodes (14): 8.2 Flows, AWS services (DynamoDB, SQS, S3), client_config(), heartbeat_config(), capture(), before_send(), local_settings(), _Raw (+6 more)

### Community 153 - "score.py"
Cohesion: 0.14
Nodes (24): _junit(), _terraform(), GateSpec, blocked(), Case, _file_of(), _junit_gate(), parse_junit() (+16 more)

### Community 154 - "test_execution_release_candidate.py"
Cohesion: 0.11
Nodes (22): _browser_runtime(), build_candidate(), CandidateError, _inspect(), main(), _run_chrome(), image_label(), browser_docker() (+14 more)

### Community 155 - "test_resolver_tls.py"
Cohesion: 0.13
Nodes (25): classify_resolver_failure(), ca_file(), _env(), FakeDocker, _mounts(), _pem_certificate(), _preparer(), _req() (+17 more)

### Community 156 - "test_release_enforcement.py"
Cohesion: 0.15
Nodes (20): _ImageManifest, ReleaseManifest, _fresh_manifest_cache(), _manifest(), _no_manifest(), Probe, _prod(), _start() (+12 more)

### Community 157 - "test_settings.py"
Cohesion: 0.13
Nodes (28): s(), test_a_deployed_worker_or_cli_loads_without_the_webhook_keys(), test_a_shells_aws_variables_never_configure_the_application(), test_aws_defaults_name_the_local_resources(), test_aws_resource_names_are_validated(), test_configured_github_outside_development_and_test_requires_a_manual_final_gate(), test_cost_settings_are_read_from_the_environment(), test_cost_settings_default_to_the_documented_values() (+20 more)

### Community 158 - "DockerSandbox"
Cohesion: 0.07
Nodes (10): 6.1 LangGraph workflow graph, 6.5 Model providers, 6.7 Tracing, 6. Agent orchestration, Revision slots (2026-12-08), Review revisions (ADR-022), _single_agent_profile(), _without() (+2 more)

### Community 159 - "safety.py"
Cohesion: 0.15
Nodes (23): GitInfo, _git(), inspect_safety(), _load(), _place(), _primary(), read_git(), Safety (+15 more)

### Community 160 - "test_checkpointer_dynamo.py"
Cohesion: 0.11
Nodes (12): _blob_graph(), BlobState, _config(), env(), Env, _payload(), test_checkpoints_expire_after_the_configured_retention(), test_floci_enforces_the_dynamodb_item_size_limit() (+4 more)

### Community 161 - "test_graphify_hook.py"
Cohesion: 0.20
Nodes (22): repo(), Repo, runs(), test_added_renamed_and_deleted_files_are_reflected(), test_check_fails_when_graphify_fails(), test_check_passes_when_fresh_and_fails_when_stale(), test_commit_all_flag_includes_the_refreshed_graph(), test_commit_without_source_changes_does_not_rebuild() (+14 more)

### Community 162 - "test_model_fallback.py"
Cohesion: 0.13
Nodes (19): tool(), build_fallback_model(), answer(), down(), note(), plan_answer(), provider(), respond() (+11 more)

### Community 163 - "browser/runner.py"
Cohesion: 0.10
Nodes (18): _changes_state(), _error(), _fixed_point(), _handle(), _key_names(), _line(), log(), main() (+10 more)

### Community 164 - "test_reference_hosts.py"
Cohesion: 0.14
Nodes (27): load_reference_sources(), hop(), _public(), site(), handler(), test_a_chain_of_listed_hosts_is_followed(), test_a_missing_host_file_means_no_trusted_host(), test_agent_urls_cannot_carry_story_or_secret_data() (+19 more)

### Community 165 - "test_workflow_browser.py"
Cohesion: 0.16
Nodes (24): FakeProvider, rig_for(), status(), test_a_browser_that_cannot_start_also_hides_the_credential_references(), test_a_browser_that_cannot_start_does_not_fail_the_attempt(), test_a_cleanup_failure_after_the_agent_finished_keeps_the_result(), test_a_labelled_target_gets_one_fresh_session_per_phase_run(), test_a_phase_timeout_still_closes_the_session() (+16 more)

### Community 166 - "ReferenceRefusedError"
Cohesion: 0.09
Nodes (12): ReferenceDocument, ReferenceRefusedError, address_is_public(), HttpReferenceFetcher, _resolve(), test_a_hostile_content_type_is_replaced_and_stays_inside_the_frame(), test_a_refusal_code_with_a_newline_or_spaces_is_sanitised(), fetch() (+4 more)

### Community 167 - "test_checkpointer.py"
Cohesion: 0.09
Nodes (14): checkpoint_serde(), checkpoint_ttl_seconds(), dynamodb_checkpointer(), use_checkpoint_serde(), _build(), RecordingSaver, test_a_checkpoint_with_an_implementation_plan_round_trips_without_a_warning(), test_the_built_saver_uses_the_allow_listed_serializer_everywhere() (+6 more)

### Community 168 - "to_rich_text"
Cohesion: 0.16
Nodes (25): _attr(), _blocks(), _children(), _inline(), _list(), _render(), _State, to_rich_text() (+17 more)

### Community 169 - "floci.py"
Cohesion: 0.10
Nodes (16): _docker(), _image(), MemoryStore, Proxy, proxy(), read_file(), settings(), test_a_stream_is_translated_into_bedrock_events() (+8 more)

### Community 170 - "execution_references.py"
Cohesion: 0.14
Nodes (17): _aliases(), _argument(), _checked(), _dotted(), _hides_failure(), _ignored(), _literal(), _may_not_pass() (+9 more)

### Community 171 - "RunnerError"
Cohesion: 0.09
Nodes (16): ADR-018: Host-bound browser credentials, a single login POST, screenshots the model can see, browser evidence, Consequences, Context, Decision, 17. Slice 4: credentials, screenshots the model can see, browser evidence (implemented), _cookie_domain_matches(), _host_of(), _LoginGrant (+8 more)

### Community 172 - "test_env_scripts.py"
Cohesion: 0.23
Nodes (25): assert_no_values(), files(), run(), test_a_file_that_is_not_utf8_is_reported_by_path_only(), test_an_advanced_setting_is_known_and_survives_a_sync(), test_an_empty_required_key_counts_as_missing(), test_an_unclosed_quote_never_turns_value_lines_into_key_names(), test_apply_backs_up_and_rewrites_with_the_example_comments() (+17 more)

### Community 173 - "graphify-validation.yml"
Cohesion: 0.08
Nodes (30): concurrency, cancel-in-progress, group, if, runs-on, steps, timeout-minutes, jobs (+22 more)

### Community 174 - "test_local_status.py"
Cohesion: 0.16
Nodes (20): main(), _client(), _default_queue_name(), _missing(), _outbox_client(), _queue_stub(), _queue_with(), _Stub (+12 more)

### Community 175 - "MemoryReportStore"
Cohesion: 0.08
Nodes (3): ReportRecord, Clock, MemoryReportStore

### Community 176 - "test_revision_webhook.py"
Cohesion: 0.17
Nodes (22): adf(), comment_payload(), policy(), send(), story_known(), test_a_comment_event_without_its_issue_or_comment_is_refused(), test_a_comment_in_another_project_is_out_of_scope(), test_a_comment_on_a_story_without_a_request_is_ignored() (+14 more)

### Community 177 - "linux-sandbox-acceptance.yml"
Cohesion: 0.06
Nodes (30): runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, defaults, run (+22 more)

### Community 178 - "world.py"
Cohesion: 0.12
Nodes (14): Resources, KillOnFirstCall, main(), rig(), build_world(), dump(), implementation_script(), install() (+6 more)

### Community 179 - "Worker"
Cohesion: 0.12
Nodes (7): _code(), _correlation_ids(), Worker, test_a_dead_hook_cut_off_by_the_maintenance_budget_counts_as_a_failure(), test_shutdown_lets_a_short_job_finish(), test_the_dispatcher_relays_on_its_interval_and_sweeps_on_its_own(), test_the_relay_keeps_dispatching_while_jira_reporting_hangs()

### Community 180 - "complete_plan_scope"
Cohesion: 0.12
Nodes (17): complete_plan_scope(), add(), changeset_violations(), is_test_path(), plan_violations(), TaskOptionViolation, _plan(), _scope() (+9 more)

### Community 181 - "test_delivery_eligibility.py"
Cohesion: 0.21
Nodes (24): _evidence(), passed(), baseline(), refusals(), _runner(), test_a_blocked_source_coverage_check_is_refused_whatever_the_decision(), test_a_legacy_report_is_refused_first_as_missing_evidence(), test_a_legacy_report_without_evidence_is_never_deliverable() (+16 more)

### Community 182 - "environment"
Cohesion: 0.07
Nodes (29): name, FLOCI_DEFAULT_REGION, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_BIND_ADDRESS, FLOCI_SERVICES_UI_IMAGE, FLOCI_STORAGE_MODE, FLOCI_STORAGE_PERSISTENT_PATH, FLOCI_STORAGE_SERVICES_DYNAMODB_ITEM_LAYOUT (+21 more)

### Community 183 - "profile.py"
Cohesion: 0.10
Nodes (13): ProfileReader, CommandSpec, Indexing, Limits, _Strict, builtin_profile(), builtin_profile_document(), standard_profile() (+5 more)

### Community 184 - "test_docker_workspace.py"
Cohesion: 0.19
Nodes (20): _docker(), docker_ready(), leftovers(), make(), probe(), rt(), sample(), test_attempts_cannot_see_each_others_workspaces() (+12 more)

### Community 185 - "test_resolver_tls_docker.py"
Cohesion: 0.13
Nodes (15): EgressViaTestNetwork, Index, Pki, _preparer(), RecordingRunner, _request(), _requirements(), _run() (+7 more)

### Community 186 - "test_repair_cycles.py"
Cohesion: 0.19
Nodes (20): assert_not_delivered(), automatic(), bad(), kinds(), run(), test_a_change_that_passes_first_time_spends_no_repair_cycle(), test_a_failed_run_still_records_its_usage(), implement() (+12 more)

### Community 187 - "test_aws_terraform.py"
Cohesion: 0.11
Nodes (14): approval_delete_statements(), delete_item_permitted(), allowed(), run_prepare(), setting_names(), statements(), test_artifacts_are_write_once(), test_delete_item_matches_the_application_access_policy() (+6 more)

### Community 188 - "GateStatus"
Cohesion: 0.19
Nodes (20): decide(), GateStatus, _filled(), _gate(), _replace(), test_a_blocked_mandatory_gate_is_blocked(), test_a_complete_local_pass_is_approved(), test_a_duplicate_gate_is_incomplete() (+12 more)

### Community 189 - "test_report_attachment_section.py"
Cohesion: 0.15
Nodes (13): AttachmentBundle, AttachmentInput, AttachmentNote, attachment_report_section(), _shown_type(), _Attachments, _report(), _rig() (+5 more)

### Community 190 - "RejectionCode"
Cohesion: 0.17
Nodes (16): RejectionCode, VerificationResult, JiraCloudSignatureVerifier, sign(), test_altered_body_mismatch(), test_malformed_signature(), test_missing_signature(), test_rejects_short_secret() (+8 more)

### Community 191 - "Duplex"
Cohesion: 0.08
Nodes (6): Duplex, _ProcessDuplex, Spawner, SubprocessSpawner, test_subprocess_spawner_exchanges_lines_with_a_real_process(), test_no_docker_client_environment_holds_the_token()

### Community 192 - "support/crash_worker.py"
Cohesion: 0.15
Nodes (16): entries(), recover(), root(), run_worker(), test_a_crash_after_publication_is_reused_after_verification(), test_a_crash_before_publication_leaves_nothing_usable(), test_a_crashed_partial_bundle_never_verifies_as_a_cache_entry(), test_two_worker_processes_prepare_the_same_set_concurrently() (+8 more)

### Community 193 - "test_delivery_without_tests.py"
Cohesion: 0.20
Nodes (21): check(), compiled(), compiler(), manifest_of(), refusals(), test_a_changed_test_file_fails_before_anything_runs(), test_a_compile_that_cannot_run_is_blocked_not_passed(), test_a_failed_or_blocked_report_still_builds_no_pull_request() (+13 more)

### Community 194 - "search.py"
Cohesion: 0.10
Nodes (10): host_allowed(), _hosts(), normalize_host(), ReferenceSources, url_refusal(), _fetchable(), _secondary(), test_compose_pins_the_console_to_loopback() (+2 more)

### Community 195 - "test_pipeline.py"
Cohesion: 0.20
Nodes (16): checkbox_state(), test_a_marked_checkbox_is_still_not_granted_by_the_pipeline(), test_a_passing_report_does_not_authorize_anthropic_github_aws_or_h2(), test_decide_has_no_budget_or_owner_parameter(), FakeRunner, git_info(), settings(), test_a_changed_owner_document_blocks_the_run() (+8 more)

### Community 196 - "ResolverEgress"
Cohesion: 0.15
Nodes (11): ResolverEgress, main(), test_the_resolver_egress_proxy_is_bounded_in_cpu_swap_and_open_files(), Docker, PsDocker, test_a_missing_network_is_created_internal_and_proxy_failure_fails_closed(), test_an_empty_allow_list_is_rejected(), test_an_existing_routable_network_is_never_used() (+3 more)

### Community 197 - "jira_report_store.py"
Cohesion: 0.13
Nodes (8): DynamoChangeUnitOfWork, Clock, SystemClock, encode_epoch_seconds(), DynamoJiraReportStore, _record(), _Refused, _ts()

### Community 198 - "live_repos.py"
Cohesion: 0.11
Nodes (11): annotations(), mappings_of(), selected(), _never(), test_a_blocked_multi_repository_intake_is_reported_once(), get_issue(), test_a_rate_limited_reference_stores_nothing_and_retries_the_intake_job(), get_issue() (+3 more)

### Community 199 - "MemoryQueue"
Cohesion: 0.11
Nodes (6): FlakyQueue, HangingBeatQueue, MemoryQueue, test_a_hung_heartbeat_does_not_delay_a_job_that_finishes_in_time(), quick(), test_worker_shutdown_with_a_hung_heartbeat_stops_cleanly()

### Community 200 - "lambda_handler.py"
Cohesion: 0.15
Nodes (10): error_body(), result_body(), _event_parts(), _headers(), _method(), _Refused, _request_id(), _response() (+2 more)

### Community 201 - "acceptance/report.py"
Cohesion: 0.15
Nodes (15): GateResult, h2_status(), owner_authorization(), AcceptanceReport, _actual(), build_report(), _focus(), _gate() (+7 more)

### Community 202 - "_SafeRepoReader"
Cohesion: 0.11
Nodes (5): DirEntry, _dir_entry(), _SafeRepoReader, _directory_tree(), MappingRepoReader

### Community 203 - "test_verify_cli.py"
Cohesion: 0.16
Nodes (13): commit(), hub(), run(), settings(), test_a_missing_or_invalid_pat_fails_without_echoing_it(), test_a_next_page_on_another_host_is_refused(), test_a_transport_failure_is_sanitised(), test_an_unparseable_next_link_is_a_typed_failure_without_a_traceback() (+5 more)

### Community 204 - "body_bytes"
Cohesion: 0.22
Nodes (22): body_bytes(), payload(), make(), reject_code(), test_content_type_must_be_json(), test_delivery_id_missing_or_malformed_rejected(), test_duplicate_delivery_is_reported_duplicate(), test_every_issue_type_starts_a_change_request() (+14 more)

### Community 205 - "test_teardown_shield.py"
Cohesion: 0.15
Nodes (12): drain_teardowns(), tear_down(), _teardown_done(), Runtime, Sandboxes, test_a_second_cancellation_cannot_interrupt_the_teardown(), test_a_teardown_cut_off_by_cancellation_can_be_awaited_before_the_loop_closes(), test_both_steps_run_in_order() (+4 more)

### Community 206 - "_env.sh"
Cohesion: 0.15
Nodes (20): ensure_queue(), queue_attribute(), 10-sqs.sh script, 20-s3.sh script, create_table(), ensure_table(), gsi_layout(), 60-dynamodb.sh script (+12 more)

### Community 207 - "s3.py"
Cohesion: 0.13
Nodes (11): _error_code(), list_keys(), put_if_absent(), read_bounded(), S3ObjectExists, S3ObjectMissing, S3ObjectTooLarge, S3Unavailable (+3 more)

### Community 208 - "pipeline.py"
Cohesion: 0.20
Nodes (15): AcceptanceError, CommandResult, document_hashes(), _block(), _cases(), CommandRunner, _commands(), _ensure_work() (+7 more)

### Community 209 - "import_targets"
Cohesion: 0.11
Nodes (11): _ancestors(), _beside(), import_targets(), _imports(), _in_test_directory(), _join(), _module(), _package_inits() (+3 more)

### Community 210 - "model.py"
Cohesion: 0.13
Nodes (8): AcceptanceCommandError, guard_argv(), SubprocessRunner, test_a_timeout_is_exit_124(), test_apply_push_and_vendor_hosts_are_refused(), test_catalog_commands_are_allowed_and_do_not_apply(), test_child_processes_see_no_vendor_credentials(), test_terraform_gate_initialises_each_root_without_a_backend_before_validate()

### Community 211 - "test_workspace_limits_docker.py"
Cohesion: 0.20
Nodes (12): assert_hardened(), Box, box(), _docker(), inspect(), make(), sandbox(), test_a_background_process_does_not_survive_its_command() (+4 more)

### Community 212 - "DurableJiraReporter"
Cohesion: 0.12
Nodes (10): 10. Artifact storage, 12.1 Fields, 12. Configuration reference, 13. CLI reference, 14. Observability, 16. Deferred items, 9. Durable Jira reporting, AI Code Change Agent: Low-Level Design (+2 more)

### Community 213 - "aws_instance.worker"
Cohesion: 0.16
Nodes (21): aws_iam_instance_profile.worker, aws_iam_role_policy_attachment.worker_ssm, aws_iam_role.worker, aws_instance.worker, aws_s3_object.source, aws_security_group.worker, aws_vpc_security_group_egress_rule.worker, data.aws_iam_policy_document.assume_ec2 (+13 more)

### Community 214 - "Job"
Cohesion: 0.14
Nodes (4): Job, _cancelled_by(), _lost(), Tracker

### Community 215 - "test_login_runner.py"
Cohesion: 0.16
Nodes (13): granted(), post(), PostRoute, test_a_route_decision_that_raises_is_a_refusal_never_a_hang(), test_a_valid_login_reaches_the_driver_with_the_default_timeout(), test_credentials_are_scrubbed_from_every_output_the_page_can_influence(), test_get_and_head_still_work_while_a_grant_is_open(), test_login_arguments_are_validated_and_errors_never_echo_values() (+5 more)

### Community 216 - "test_execution_references.py"
Cohesion: 0.20
Nodes (18): check(), run(), test_a_deleted_module_still_loaded_by_name_is_blocked(), test_a_hidden_assertion_or_an_aliased_block_is_not_evidence(), test_a_launch_inside_a_test_that_cannot_pass_is_not_evidence(), test_a_literal_dynamic_reference_links_the_module(), test_a_load_whose_failure_is_expected_or_swallowed_is_not_evidence(), test_a_test_helper_that_runs_the_command_counts() (+10 more)

### Community 217 - "Architecture decisions (owner-approved 2026-11-25)"
Cohesion: 0.09
Nodes (21): Architecture decisions (owner-approved 2026-11-25), Execution adapters (2026-12-09), Execution sandbox acceptance (2026-12-09), Local AWS emulator (2026-11-27), Persistence on DynamoDB, SQS and S3 (2026-11-27), Platform test result capture (2026-12-05), Review feedback (2026-12-04), SDK finding recorded during implementation (+13 more)

### Community 218 - "DynamoDB data model, job model and checkpointer"
Cohesion: 0.10
Nodes (21): 10.1 DynamoDB (`docs/services/dynamodb.md` at 2.5.0), 10.2 SQS and S3 (used by the job model and artifact store), 10.3 Bedrock Runtime (`docs/services/bedrock-runtime.md` at 2.5.0), 10.4 Gaps to design and test around, 10. Floci 2.5.0 verification, 11. LLM modes, 12. Where data lives, 13. Cost (+13 more)

### Community 220 - "Local end-to-end run: one real Jira issue, one command"
Cohesion: 0.10
Nodes (21): Approval signing key, Approvals, reports and failed jobs, Command reference, Dry run, then the real run, Duplicates, `.env` settings for a real run, Issue Summary, Jira issues, runs and results (+13 more)

### Community 221 - "data.tf"
Cohesion: 0.17
Nodes (20): aws_cloudwatch_metric_alarm.jobs_dlq, aws_dynamodb_table.this, aws_iam_role_policy.worker, aws_s3_bucket_lifecycle_configuration.this, aws_s3_bucket_public_access_block.this, aws_s3_bucket_server_side_encryption_configuration.this, aws_s3_bucket.this, aws_secretsmanager_secret.worker (+12 more)

### Community 222 - "doctor.py"
Cohesion: 0.19
Nodes (11): arch_label(), ca_status(), check_docker(), check_uv(), classify_error(), default_run(), find_python(), find_tool() (+3 more)

### Community 223 - "test_artifact_service.py"
Cohesion: 0.14
Nodes (11): service(), test_artifacts_that_are_hashed_and_applied_are_refused_never_altered(), test_attachment_bytes_are_stored_verbatim_and_never_decoded(), test_binary_content_cannot_be_scanned_so_it_is_refused(), test_clean_content_is_stored_unchanged(), test_known_secret_shapes_are_found(), test_ordinary_code_and_placeholders_are_not_secrets(), test_reports_and_evidence_are_stored_redacted_with_the_stored_hash() (+3 more)

### Community 224 - "Page"
Cohesion: 0.22
Nodes (16): fetch(), comment_page_items(), collect_pages(), Page, _fetcher(), fetch(), test_collects_all_pages(), test_empty_first_page() (+8 more)

### Community 225 - "test_jira_attachments.py"
Cohesion: 0.17
Nodes (11): _att(), _raw(), _reader(), test_attachment_metadata_is_kept_and_urls_are_dropped(), test_download_errors_map_to_jira_errors(), test_download_refuses_a_non_numeric_id_before_any_request(), test_download_timeouts_are_retried_then_raised_as_retryable(), test_download_uses_the_id_path_redirect_false_and_auth() (+3 more)

### Community 226 - "logged_in_driver"
Cohesion: 0.13
Nodes (8): Browser, Cdp, Context, logged_in_driver(), _new_page(), _noop(), test_a_failed_storage_clear_is_a_failed_login_and_replaces_the_context(), test_a_successful_login_clears_storage_of_every_other_origin_before_the_lock_lifts()

### Community 227 - "MemoryRevisionStore"
Cohesion: 0.16
Nodes (3): RevisionConflictError, FakePullRequests, MemoryRevisionStore

### Community 228 - "module.webhook"
Cohesion: 0.14
Nodes (16): aws_cloudwatch_log_group.worker, aws_secretsmanager_secret.webhook, Terraform module: infra/terraform/aws, module.webhook, output.bucket_name, output.webhook_api_id, output.webhook_function_name, output.webhook_secret_name (+8 more)

### Community 229 - "check_execution_image.py"
Cohesion: 0.21
Nodes (9): build_argv(), ca_file(), _dotenv_value(), expected_protocol(), image_protocol(), inspect_image(), main(), resolve_image() (+1 more)

### Community 230 - "test_private_policy.py"
Cohesion: 0.20
Nodes (15): judged(), parse_policy(), policy_for(), test_a_named_host_cannot_move_to_other_private_addresses_during_the_session(), test_a_target_of_the_issue_may_resolve_to_any_private_form(), test_a_target_that_also_resolves_publicly_may_not_reach_private_addresses(), test_an_http_target_may_upgrade_to_https_but_not_the_reverse(), test_authorisation_is_for_the_host_and_port_only() (+7 more)

### Community 231 - "test_stored_target.py"
Cohesion: 0.22
Nodes (10): RefusingPublisher, run(), test_a_failure_after_the_branch_was_pushed_names_the_branch(), test_a_failure_before_any_branch_still_says_no_branch_exists(), test_a_grant_revoked_before_the_baseline_stops_without_a_workspace(), test_a_missing_write_permission_is_terminal_and_names_the_permission(), test_a_rate_limited_publish_is_retried_not_failed(), test_an_attempt_without_a_stored_target_fails_closed() (+2 more)

### Community 232 - "test_doctor.py"
Cohesion: 0.20
Nodes (13): fake_run(), test_ca_status_reports_names_and_never_contents(), test_classify_error(), test_docker_states(), test_main_explain_and_script_runs_with_plain_python(), test_make_doctor_target_exists_and_python_version_pinned(), test_make_guard_reports_missing_uv_instead_of_make_error(), test_python_found_via_uv_then_path_and_wrong_version_rejected() (+5 more)

### Community 233 - "parse_task_options"
Cohesion: 0.25
Nodes (11): parse_task_options(), TaskOptionError, checkboxes(), issue_with(), test_a_value_that_is_not_an_option_list_is_refused(), test_an_unknown_label_is_a_typed_refusal(), test_free_text_in_the_description_is_never_an_option(), test_missing_null_or_empty_is_no_option_so_no_tests() (+3 more)

### Community 234 - ".run_once"
Cohesion: 0.15
Nodes (10): test_a_dead_hook_gets_the_code_and_a_failing_one_is_listed_again(), refused(), test_a_failing_on_dead_hook_never_escapes(), refused(), test_a_job_that_ends_dead_runs_its_kind_on_dead_hook_once(), on_dead(), refused(), test_a_refusal_the_store_did_not_record_as_dead_runs_no_hook() (+2 more)

### Community 235 - "test_webhook_ingress_policy.py"
Cohesion: 0.19
Nodes (11): _actions(), _policy(), _statement(), test_dynamodb_grants_exactly_the_intake_actions_on_the_table_only(), test_dynamodb_is_limited_to_the_intake_partitions(), test_logs_are_limited_to_the_function_log_group(), test_no_other_service_is_granted(), test_policy_has_only_the_dynamodb_and_logs_statements() (+3 more)

### Community 236 - "test_a_multi_repository_story_in_manual_mode_completes_its_parent_once"
Cohesion: 0.14
Nodes (9): test_a_multi_repository_story_in_manual_mode_completes_its_parent_once(), at_final(), b_ended(), both_at_plan(), parent_reported(), status_of(), tree(), settled() (+1 more)

### Community 237 - "_worker_start"
Cohesion: 0.15
Nodes (8): describe(), stub_tables(), test_a_failing_workspace_reaper_does_not_abort_worker_startup(), test_the_worker_reaps_stale_workspaces_once_at_startup(), reaper(), test_the_worker_takes_its_branch_names_from_git_branch_format(), test_without_the_local_endpoint_composition_cannot_even_get_settings(), _worker_start()

### Community 238 - "floci"
Cohesion: 0.12
Nodes (16): name, name, FLOCI_SERVICES_DOCKER_NETWORK, FLOCI_SERVICES_UI_ENABLED, container_name, environment, networks, ports (+8 more)

### Community 239 - "local_status.py"
Cohesion: 0.22
Nodes (9): app_table_name(), _depths(), floci(), idle(), infra(), job_queue_name(), _outbox(), _outbox_lines() (+1 more)

### Community 240 - "test_settings_docs.py"
Cohesion: 0.22
Nodes (13): configuration_rows(), documented_names(), env_name(), example_blocks(), secret_names(), setting_names(), test_env_example_assigns_a_short_list_of_settings_once_each(), test_env_example_offers_the_optional_settings_commented_out() (+5 more)

### Community 241 - "ADR-010: Dynamic dependency provisioning by trusted infrastructure"
Cohesion: 0.12
Nodes (16): ADR-010: Dynamic dependency provisioning by trusted infrastructure, Alternatives, Amendment: manifest discovery (2026-12-04), Behaviour before this ADR (C2), Context, Decision, Hardening and verified behaviour (2026-11-26), Interim change already made (within current C2) (+8 more)

### Community 242 - "Operations runbook: local commands and troubleshooting"
Cohesion: 0.12
Nodes (16): 1. Daily commands, 3. How to read a failed issue, 4. Issue attachments: skipped files and attachment failures, 5. Why the draft PR line can be empty in `run-issue`, 6. Workspace limits and the workspace reaper, 7. Agent loop: repair cycles, budgets and retries, 8. Review revisions (`/revise`, ADR-022), Commit identity (+8 more)

### Community 243 - "S2138: dynamic browser access (architecture)"
Cohesion: 0.12
Nodes (16): 10. Downloads and uploads, 11. Events, 12. Limitations (stated up front), 16. Security close-out (read-only browsing and denied host addresses), 18. AWS deployment notes (browser), 19. Browser image release identity (implemented; the manifest `release/browser-image.json` is committed), 1. Goal and non-goals, 20. Combined Python + browser boundary review (policy changes) (+8 more)

### Community 244 - "main"
Cohesion: 0.19
Nodes (7): run_acceptance(), main(), run(), _report(), test_a_blocked_report_exits_1(), test_acceptance_without_a_command_exits_2(), test_local_exits_0_only_for_technical_approval()

### Community 245 - "JobRetryableError"
Cohesion: 0.22
Nodes (6): 6.2 Refusal, retry and failure paths, 5.4 Retries and failure, JobRetryableError, DeliveryOutcomeUnknownError, FailureReportError, TransientStepError

### Community 246 - "aws/variables.tf"
Cohesion: 0.24
Nodes (14): data.aws_vpc.worker, local.worker_environment, var.app_env, var.aws_region, var.browser_enabled, var.checkpoint_ttl_days, var.git_commit_identity_email, var.git_commit_identity_name (+6 more)

### Community 248 - "Getting started: setup and run"
Cohesion: 0.14
Nodes (14): 10. Local POC demo on Floci, 1. Prerequisites, 2. Install and configure, 3. Local AWS (Floci), images and the webhook Lambda, 4. Jira webhook, 5. Choose repositories (no registration), 6. Run the worker, 7. Create an issue (+6 more)

### Community 249 - "Multi-repository issues"
Cohesion: 0.14
Nodes (14): Choosing repositories: Summary keywords, Cross-repository contracts, Declaration format, Description annotations (optional), Failure codes, Failures, retries and idempotency, Jira reporting (parent issue), Lifecycle (+6 more)

### Community 250 - "revision_store.py"
Cohesion: 0.26
Nodes (7): _opt_str(), _refused(), _Refused, revision_from_item(), _slot_taken(), _SlotTaken, _str()

### Community 251 - "Ctx"
Cohesion: 0.18
Nodes (4): RecordingReporter, Ctx, _failing_release(), _refused_start()

### Community 252 - "AI Code Change Agent: High-Level Design"
Cohesion: 0.15
Nodes (13): 10. Known limitations, 11. Deferred decisions (not implemented), 12. Last verified, 1. Purpose, 2. Scope, 3. System overview, 4. System context, 5. Container and runtime architecture (+5 more)

### Community 253 - "Advanced: the default is fine"
Cohesion: 0.15
Nodes (13): Advanced: the default is fine, Agent loop semantics, Budgets and limits, Common (all processes), GitHub, Jira REST, Lambda webhook intake, Model provider and Deep Agent (+5 more)

### Community 254 - "Code graph (Graphify)"
Cohesion: 0.15
Nodes (12): Changing the Graphify version, CI validation (opt-in), Code graph (Graphify), Commands, Limits, Merge conflicts, Normal use, Required check (administrators) (+4 more)

### Community 255 - "python_toolchain.py"
Cohesion: 0.23
Nodes (4): container_env(), launcher_argv(), PythonContainerToolchain, runs_pytest()

### Community 256 - "test_usage_items.py"
Cohesion: 0.24
Nodes (8): _call(), _key(), _no_sleep(), stubbed(), test_a_corrupt_item_names_the_attribute_only(), test_items_round_trip_with_sql_column_limits_and_rounding(), test_keys_still_unprocessed_after_the_retries_fail(), test_unprocessed_keys_are_sent_again()

### Community 257 - "local/main.tf"
Cohesion: 0.27
Nodes (9): aws_dynamodb_table.local, aws_s3_bucket.artifacts, aws_sqs_queue.jobs, aws_sqs_queue.jobs_dlq, Terraform module: infra/terraform/local, local.dynamodb_tables, local.prefix, provider.aws (+1 more)

### Community 258 - "egress_proxy.py"
Cohesion: 0.30
Nodes (6): decide(), global_addresses(), handle(), log(), main(), pipe()

### Community 259 - "measure_tree"
Cohesion: 0.20
Nodes (6): _chmod_dir_nofollow(), _disk_bytes(), measure_tree(), scan(), _open_subdir(), _unlock_directories()

### Community 260 - "tests/conftest.py"
Cohesion: 0.24
Nodes (6): _isolated_cwd(), _no_real_github_or_jira(), guarded(), guarded_async(), _refuse_vendors(), settings()

### Community 262 - "test_e2e_support.py"
Cohesion: 0.26
Nodes (5): _docker(), ready(), test_a_live_sandbox_is_a_skip_with_a_reason(), test_everything_ready_means_no_skip(), test_missing_prerequisites_are_skips_with_a_reason()

### Community 263 - "test_table_schema.py"
Cohesion: 0.26
Nodes (7): _index_keys(), projections(), schema(), test_both_tables_are_on_demand_standard_class(), test_indexes_are_sparse(), test_no_index_projects_all_attributes(), test_terraform_and_bootstrap_enable_the_same_ttl_attributes()

### Community 264 - "test_worker_crash_dynamo.py"
Cohesion: 0.29
Nodes (6): _system_random(), _job_id(), make(), test_a_sigkilled_worker_job_is_reclaimed_once_after_its_lease(), test_randomised_kill_and_restart_loses_no_job_and_never_runs_one_twice_at_once(), worker()

### Community 265 - "AI Code Change Agent"
Cohesion: 0.18
Nodes (11): AI Code Change Agent, Documentation, End-to-end flow, Features, Not built yet, Opt-in and opt-out, Pending testing, Quick start (+3 more)

### Community 266 - "test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down"
Cohesion: 0.18
Nodes (3): _ExecutorCostQuery, test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down(), worker_app()

### Community 267 - "test_each_job_runs_inside_its_own_job_context"
Cohesion: 0.18
Nodes (5): test_each_job_runs_inside_its_own_job_context(), handler(), test_every_log_line_of_a_job_carries_its_correlation_ids_and_no_secret(), test_heartbeat_failures_never_escape_into_the_completion_path(), test_run_loop_respects_concurrency_and_stops()

### Community 269 - "Automated Jira-to-draft-PR pipeline"
Cohesion: 0.20
Nodes (10): Automated Jira-to-draft-PR pipeline, Automatic policy gates, Configuration (production-like), Failure, retry and idempotency, Flow, Jira reporting, LLM cost, Onboarding a repository (no registration, no redeploy) (+2 more)

### Community 270 - "Docker debugging"
Cohesion: 0.20
Nodes (10): AWS CLI against Floci (read-only checks), Compose: status and logs, ctop (live resource use), dive (image layers), Docker debugging, Floci web console, lazydocker (terminal UI), Sandboxes and other worker containers: safe filters (+2 more)

### Community 271 - "GitHub setup (personal access token)"
Cohesion: 0.20
Nodes (10): Classic tokens, Create the token, Diagnosing GitHub permission errors, GitHub setup (personal access token), Give it to the worker, How the platform uses the token, Limitations, Live authorisation (how a repository becomes allowed) (+2 more)

### Community 272 - "images"
Cohesion: 0.20
Nodes (9): defaultDockerImage, images, architecture, creationDate, description, dockerImage, guestRuntime, imageId (+1 more)

### Community 273 - "BeatScriptQueue"
Cohesion: 0.22
Nodes (5): BeatScriptQueue, test_a_hung_heartbeat_times_out_before_the_lease_runs_out_and_records_nothing(), slow(), test_inner_timeouts_that_persist_give_up_before_the_lease_expires(), test_persistent_heartbeat_failure_gives_up_before_the_lease_expires()

### Community 274 - "Architecture"
Cohesion: 0.22
Nodes (9): Architecture, Attempt states, Components, Components, Flow, Issue attachments, Multi-repository issues and research, State and persistence (+1 more)

### Community 275 - "Jira webhook setup"
Cohesion: 0.22
Nodes (9): Jira webhook setup, Local POC demo on Floci, Reporting (optional), Repository declaration in the Summary, Request contract, Responses and duplicate behaviour, Review revisions (`/revise`), Task option: Add tests (optional) (+1 more)

### Community 276 - "docker/__init__.py"
Cohesion: 0.28
Nodes (3): test_ordinary_paths_are_not_state_changing(), test_state_changing_paths_are_recognised_after_percent_decoding(), test_the_small_png_chunks_have_fixed_sizes_so_nothing_hides_in_them()

### Community 277 - "Deploy ACCA"
Cohesion: 0.25
Nodes (8): 1. Test the whole stack locally on Floci, 2. What you need for AWS, 3. Apply, 4. Set the secrets, 5. Check, 6. Update and destroy, A real run on the local instance (optional; calls Jira, GitHub and a paid model), Deploy ACCA

### Community 278 - "LLM API usage and cost tracking"
Cohesion: 0.25
Nodes (8): Bedrock (staging and production), Bedrock through Floci (local only): provider `bedrock-floci`, Limitations, LLM API usage and cost tracking, Pricing, Provider and model, Reports, Verified run: KAN-7, 2026-11-25

### Community 279 - "How the project works (end to end)"
Cohesion: 0.25
Nodes (8): Components, How the project works (end to end), Local run from a fresh clone, Multi-repository issue, Optional: investigate a website the issue names, Safety in one place, Single-repository issue, Where to go next

### Community 280 - "story.py"
Cohesion: 0.32
Nodes (5): acceptance_criteria(), Story, story_of(), test_every_issue_type_keeps_its_environment_field(), test_acceptance_criteria_are_read_from_the_marked_section()

### Community 281 - "build_attachment_collector"
Cohesion: 0.39
Nodes (5): build_attachment_collector(), _settings(), test_an_unknown_allowed_type_is_a_configuration_error(), test_disabled_or_without_jira_rest_there_is_no_collector(), test_limits_come_from_settings_and_never_exceed_the_artifact_limit()

### Community 283 - "Security model"
Cohesion: 0.29
Nodes (7): AWS access (IAM), Browser destinations (S2138, in progress), Browser tools in the agent (S2138 slice 3, security close-out), Delivery without tests (the default), Multi-repository, research and cost guards, Repository selection and authorisation, Security model

### Community 284 - "sitecustomize.py"
Cohesion: 0.33
Nodes (3): _exact(), wrapper(), _has_exact_case()

### Community 285 - "test_a_job_claimed_after_stop_is_given_back_with_its_attempt"
Cohesion: 0.29
Nodes (4): test_a_job_claimed_after_stop_is_given_back_with_its_attempt(), claim(), test_only_the_shutdown_cancel_path_bounds_its_refund(), claim()

### Community 287 - "AGENTS.md"
Cohesion: 0.33
Nodes (5): Architecture (fixed), Browser targets, Code graph, Engineering, Security invariants

### Community 288 - "AWS deployment readiness"
Cohesion: 0.33
Nodes (6): 1. What is proven locally, 2. Service-to-component map, 3. What a real deployment still needs (needs approval), 4. Floci gaps to remember, AWS deployment readiness, Cost (summary)

### Community 290 - "floci"
Cohesion: 0.33
Nodes (5): FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH, environment, volumes, services, floci

### Community 293 - "test_session_deny_args.py"
Cohesion: 0.47
Nodes (3): make(), test_a_hostile_value_stays_one_argument(), test_deny_additions_become_flag_value_pairs()

### Community 294 - "ADR-012: LLM usage and cost ledger"
Cohesion: 0.40
Nodes (4): ADR-012: LLM usage and cost ledger, Consequences, Context, Decision

### Community 295 - "ADR-014: Floci as the local AWS emulator"
Cohesion: 0.40
Nodes (5): ADR-014: Floci as the local AWS emulator, Consequences, Context, Decision, Rejected alternatives

### Community 296 - "ADR-015: DynamoDB, SQS and S3 as the application's persistence"
Cohesion: 0.40
Nodes (5): ADR-015: DynamoDB, SQS and S3 as the application's persistence, Bedrock through Floci: canary (2026-11-27, owner-approved), Consequences, Context, Rejected alternatives

### Community 297 - "ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API"
Cohesion: 0.40
Nodes (5): ADR-016: Native Lambda webhook ingress behind an API Gateway HTTP API, Consequences, Context, Decision, Rejected alternatives

### Community 298 - "ADR-017: Jira Story attachments as multimodal agent input"
Cohesion: 0.40
Nodes (5): ADR-017: Jira Story attachments as multimodal agent input, Alternatives rejected, Consequences, Context, Decision

### Community 299 - "ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection"
Cohesion: 0.40
Nodes (5): ADR-021: Owner-scoped credentials and Jira-field-authoritative repository selection, Consequences, Context, Decision, GitHub App (future, out of scope)

### Community 300 - "ADR-023: The Jira Summary's keywords select repositories through a mapping table"
Cohesion: 0.40
Nodes (5): ADR-023: The Jira Summary's keywords select repositories through a mapping table, Consequences, Context, Decision, Relation to ADR-020

### Community 301 - "retry_delay_seconds"
Cohesion: 0.40
Nodes (3): backoff_seconds(), retry_delay_seconds(), test_backoff_is_exponential_and_capped()

### Community 304 - "test_a_handler_that_swallows_the_shutdown_cancel_is_never_completed"
Cohesion: 0.40
Nodes (3): test_a_handler_that_finishes_after_a_heartbeat_timeout_is_not_completed(), test_a_handler_that_swallows_the_shutdown_cancel_is_never_completed(), stubborn()

### Community 306 - "reference_sources.yaml"
Cohesion: 0.50
Nodes (3): allowed_hosts, secondary_hosts, version

### Community 307 - "Architecture documentation"
Cohesion: 0.50
Nodes (4): Architecture documentation, Diagrams, Last verified, Regenerating the diagrams

### Community 308 - "ADR-019: Live PAT repository resolution"
Cohesion: 0.50
Nodes (4): ADR-019: Live PAT repository resolution, Consequences, Context, Decision

### Community 309 - "ADR-020: Repository registry removed"
Cohesion: 0.50
Nodes (3): ADR-020: Repository registry removed, Consequences, Context

### Community 310 - "ADR-022: Same-PR review revisions triggered by a Jira comment"
Cohesion: 0.50
Nodes (4): ADR-022: Same-PR review revisions triggered by a Jira comment, Consequences, Context, Decision

### Community 311 - "ADR-024: Platform-owned test result capture"
Cohesion: 0.50
Nodes (4): ADR-024: Platform-owned test result capture, Consequences, Context, Threat model and what stays open

### Community 312 - "S2114-DEPLOYMENT-READINESS-REPORT.md"
Cohesion: 0.50
Nodes (3): Readiness decision, Remaining blockers, S2114 deployment readiness report

### Community 313 - "ADR-013: Multi-repository Stories by parent/child fan-out"
Cohesion: 0.67
Nodes (3): ADR-013: Multi-repository Stories by parent/child fan-out, Decision, Rejected alternatives

## Knowledge Gaps
- **8 isolated node(s):** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_REGION`, `AWS_CONFIG_FILE` (+3 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 4037 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **84 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Settings` connect `Settings` to `test_usage_items.py`, `test_portable_paths.py`, `composition.py`, `tests/conftest.py`, `test_coding_agent.py`, `test_job_queue_dynamo.py`, `test_run_issue.py`, `test_the_session_cost_summary_runs_before_the_worker_executor_shuts_down`, `typing`, `InMemoryWebhookRepository`, `GitHub setup (personal access token)`, `ArtifactKind`, `Table`, `test_agent_tools.py`, `build_attachment_collector`, `GitHubTokenAuth`, `test_resolver_tls.py`, `test_release_enforcement.py`, `publish_rig`, `Outcome`, `safety.py`, `test_checkpointer_dynamo.py`, `.sqs`, `test_model_fallback.py`, `test_settings.py`, `test_reference_hosts.py`, `run_issue.py`, `test_checkpointer.py`, `Rejection`, `floci.py`, `datetime`, `world.py`, `deploy_webhook_lambda_floci.py`, `test_aws_terraform.py`, `test_token.py`, `GateStatus`, `StoryContext`, `test_pipeline.py`, `DestinationPolicy`, `lambda_handler.py`, `test_browser_e2e_offline.py`, `test_verify_cli.py`, `operations.py`, `pipeline.py`, `test_operations.py`, `test_pipeline_floci.py`, `test_llm_provider.py`, `test_private_policy.py`, `test_slice4_config.py`, `test_webhook_ingress_policy.py`, `fake_github.py`, `_worker_start`, `test_settings_docs.py`, `test_execution_adapters.py`, `test_browser_release.py`, `test_image_identity.py`?**
  _High betweenness centrality (0.025) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Table` (e.g. with `DynamoChangeUnitOfWork` and `DynamoJiraReportStore`) actually correct?**
  _`Table` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION` to the rest of the system?**
  _8 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `CheckStatus` be split into smaller, more focused modules?**
  _Cohesion score 0.01764983482774894 - nodes in this community are weakly interconnected._
- **Why does `CodeChangeAttempt` connect `CodeChangeAttempt` to `CodeChangeService`, `test_workspace_reaper_dynamo.py`, `ChildStatus`, `Child`, `DockerWorkspaceRuntime`, `Table`, `steps.py`, `test_multirepo.py`, `change_store.py`, `datetime`, `ReviseHandler`, `Coordinator`, `ApprovalGate`, `keys.py`, `ValidationReport`, `changes.py`, `test_artifact_service.py`, `test_usage_dynamo.py`, `AttemptStatus`?**
  _High betweenness centrality (0.023) - this node is a cross-community bridge._
- **Are the 187 inferred relationships involving `Settings` (e.g. with `2.3 Configuration loading` and `Configuration (environment contract)`) actually correct?**
  _`Settings` has 187 INFERRED edges - model-reasoned connections that need verification._
- **Should `CodeChangeService` be split into smaller, more focused modules?**
  _Cohesion score 0.027977748691099476 - nodes in this community are weakly interconnected._