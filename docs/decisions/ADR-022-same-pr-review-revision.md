# ADR-022: Same-PR review revisions triggered by a Jira comment

Status: accepted (2026-12-04). Amends ADR-016 (webhook ingress: a second, comment event) and the publisher's
create-only rule of ADR-019/ADR-021 (one fast-forward ref update). Binding rulings: R4-R12 of the review-feedback task.
Details: [SETUP-JIRA-WEBHOOK.md](../SETUP-JIRA-WEBHOOK.md#review-revisions-acca-revise),
[SECURITY.md](../SECURITY.md#review-revisions-adr-022), [architecture/LLD.md](../architecture/LLD.md).

## Context

A Story ends with one draft pull request and one Jira comment. Review findings had no way back into the
platform: the only option was a new Story, which opens a second pull request and loses the review context.
The Story's request is permanent (one per Story) and its attempts are terminal and immutable; the publisher only
ever created refs and pull requests.

## Decision

- **Trigger.** A Jira `comment_created` webhook (fixed in code, not configurable) whose text begins with
  `/acca revise <feedback>` (case-insensitive command, feedback required, at most 4000 characters, fixed), on an
  issue of **any type** (Story, Bug, Task, Epic, custom types) that ACCA already has a request for. Ordinary
  comments, invalid commands, `comment_updated` and `comment_deleted` are recorded IGNORED and never executed; a
  processed comment is never re-run.
- **Authorisation (dynamic; ruling R13, 2026-12-04, supersedes R5's account list).** No configured list and no
  Lambda check: the Lambda forwards a valid command only for an issue with a request (the `JIRAISSUE#` guard), which
  bounds spam. The worker re-reads the comment through REST (`GET /rest/api/3/issue/{key}/comment/{id}`), requires
  its author to equal the signed event's, drops the platform account's own comments (`GET /rest/api/3/myself` and
  the report marker), refuses deleted, invisible, visibility-restricted or edited (`updated` != `created`:
  `revision_comment_edited`) comments, and allows the author only if they are the issue's current **reporter or
  assignee** (`GET /rest/api/3/issue/{key}`); anyone else gets one reply, `revision_not_authorized`, naming no
  account, with no model call. It repeats these checks and the pull request check immediately before the push.
  Comment text is never authorisation. Settings removed: `JIRA_REVISION_ALLOWED_ACCOUNT_IDS`,
  `JIRA_REVISION_EVENT`, `JIRA_REVISION_MAX_FEEDBACK_CHARS` and `JIRA_STORY_ISSUE_TYPES` (every issue type is
  accepted; `JIRA_PROJECT_KEYS` scopes). `AGENT_MAX_REVIEW_REVISIONS` is the only revision setting.
- **Idempotency.** The Lambda writes, in one transaction with the delivery item: `JIRACOMMENT#<comment_id>/GUARD`
  (content hash; same id + another body = `COMMENT_CONFLICT`, never re-run), the revision record
  `REQ#<rid>/REV#<revision_id>` (revision id = uuid5 of issue and comment id) and the job `code_change.revise`
  (dedupe key `code_change.revise:<revision_id>`). The per-Story `JIRAISSUE#` guard is only read. The Lambda's IAM
  `dynamodb:LeadingKeys` gains `JIRACOMMENT#*` (Terraform only; not applied).
- **Same pull request, new attempt.** A revision is a NEW attempt created by `start_attempt(revision=...)`, linked to
  the newest COMPLETED attempt that recorded a pull request pointer (`parent_attempt_id`, `revision_id`,
  `revision_number`). Its baseline (`base_commit_sha`) is that pull request's head, verified live (open, same
  branch, same repository, head equal to the recorded head) before the attempt starts. Pointers (`pr_number`,
  `pr_url`, `pr_branch`, `pr_head_sha`; repository = the stored target) are persisted on the attempt at delivery
  (additive fields; older attempts without them cannot be revised: `revision_pr_missing`).
- **The workflow is unchanged.** The revision attempt runs the normal graph: plan, PLAN gate, implementation,
  independent validation with the repair budget, FINAL gate (manual in staging/production with delivery on), delivery,
  report. The feedback reaches the agent only as framed untrusted data appended to the Story; the plan-scope check
  still applies; the selected repository and credentials come only from the original request.
- **Publisher exception (fast-forward only).** `GitHubPublisher.update_existing_branch` writes the commit (parent =
  the recorded head) and `PATCH /repos/{o}/{r}/git/refs/heads/<branch>` with `{"sha": ..., "force": false}`. It
  requires the pull request open (not merged), the branch equal to the recorded `aica/` branch (never the default
  branch) and the remote head equal to the expected head; otherwise `pr_head_changed` (or `revision_pr_closed`)
  and nothing is written. GitHub refuses a non-fast-forward with 422 when `force` is false. The owner's PAT is
  re-validated live first. No force push, no history rewrite, no merge, no second pull request. A retry finds its own
  commit on the branch and reconciles. Validation failure means no push.
- **Budget and concurrency.** `AGENT_MAX_REVIEW_REVISIONS` (default 3, 1..10) per pull request, counted durably by
  `REQ#<rid>/REVSLOT#<n>` slots claimed conditionally; reaching it is `REVISION_LIMIT_REACHED` (reported, PR
  untouched). Any active attempt, or a slot held by an unfinished revision, refuses another
  (`revision_already_running`); the active-attempt guard backs this up.
- **Statuses** live on the revision record, not in the attempt state machine: REVIEW_FEEDBACK_RECEIVED,
  REVISION_QUEUED, REVISION_RUNNING, REVISION_VALIDATING, REVISION_FAILED, REVISION_LIMIT_REACHED, REVISION_DELIVERED,
  AWAITING_HUMAN_INTERVENTION, REVISION_REJECTED(reason); legal transitions in `domain/changes/revisions.py`, every
  write conditional and idempotent.
- **Reporting.** One result comment per revision through the durable reporter (`revision-<id>-result`), or one
  short rejection (`revision-<id>-rejected`) for a refused command (including `revision_not_authorized`); nothing for ordinary comments,
  or the bot. A report never says the feedback was applied unless the pull request update was
  confirmed by a re-read.
- **Scope.** Single-repository Stories only in v1; a multi-repository Story is refused with
  `revision_multirepo_unsupported`. No new agent role, no new service.

## Consequences

- The request's status projection follows the revision attempt (a COMPLETED Story shows PLANNING again while a
  revision runs).
- A human push to the pull request branch stops further revisions until a person decides (AWAITING_HUMAN_INTERVENTION).
- A failed revision spends its slot, as does one refused after its slot was claimed (`revision_parent_stale`, a
  push-time re-check) or whose job died. A slot whose owner never finished blocks further revisions until an operator
  ends that record (OPERATIONS-RUNBOOK section 8).
- Accepted risk: a retry after a confirmed-lost push and a human push on top reports `pr_head_changed` with wording
  that ACCA's commit may already be on the branch (no ancestry check).
- LIVE_ENVIRONMENT_UNVERIFIED: the real Jira `comment_created` payload (ADF body, issue fields present), real GitHub
  PATCH-ref semantics with a fine-grained PAT, and `comment_deleted` Secondary deliveries.
