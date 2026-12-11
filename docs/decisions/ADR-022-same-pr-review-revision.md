# ADR-022: Same-PR review revisions triggered by a Jira comment

> 2026-12-10: the command is now `/revise <feedback>`; `/acca revise` is not recognised.

Status: accepted (2026-12-04); revision budget policy changed 2026-12-08 ([slots](#revision-slots-2026-12-08)). Amends ADR-016 (webhook ingress: a second, comment event) and the publisher's
create-only rule of ADR-019/ADR-021 (one fast-forward ref update). Binding rulings: R4-R12 of the review-feedback task.
Details: [SETUP-JIRA-WEBHOOK.md](../SETUP-JIRA-WEBHOOK.md#review-revisions-revise),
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
  requires the pull request open (not merged), the branch equal to the recorded delivery branch (never the default
  branch; the name need not match the current `GIT_BRANCH_FORMAT`) and the remote head equal to the expected head; otherwise `pr_head_changed` (or `revision_pr_closed`)
  and nothing is written. GitHub refuses a non-fast-forward with 422 when `force` is false. The owner's PAT is
  re-validated live first. No force push, no history rewrite, no merge, no second pull request. A retry finds its own
  commit on the branch and reconciles. Validation failure means no push.
- **Budget and concurrency.** `AGENT_MAX_REVIEW_REVISIONS` (default 3, 1..10) per pull request, held durably as
  `REQ#<rid>/REVSLOT#<n>` slots claimed conditionally; a slot is consumed only when the agent starts
  ([below](#revision-slots-2026-12-08)). Reaching the limit is `REVISION_LIMIT_REACHED` (reported, PR untouched).
  Any other active attempt, or a slot held by another unfinished revision, refuses the revision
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

## Revision slots (2026-12-08)

Replaces "a claimed slot is spent": a refusal, a dead job or a preparation failure used up the budget without any
model run. **A slot is consumed only when the agent actually starts.**

- **Lifecycle.** *Reserved*: claimed (slot `state="reserved"`) after the comment, authorisation and PR checks.
  *Started*: immediately before the first `agent.plan`/`agent.implement`, one transaction sets the slot to
  `started` and the record's `agent_started_at` (set once). *Released*: one transaction deletes a still-reserved
  slot and sets the record's `slot_released_at` (and `reason`). A started slot is never released. A released number
  can be claimed again; starting a re-claimed slot removes the record's old `slot_released_at`.
- **Release happens** on a refusal after the claim, a dead job, and any undelivered attempt that ended before an
  agent ran (dependency policy, workspace, baseline). Release comes before the record's terminal
  transition; if it fails the record stays non-terminal and the step is retried. The next claim also releases
  reservations left by finished revisions. The failure report says "No revision slot was used."
- **Revalidation** of the comment (present, same author, still reporter or assignee, not restricted, not edited,
  same parsed feedback as stored) happens before the claim, before every `agent.plan` and `agent.implement`
  (repair cycles included) and before the push; the PR is checked at the same points. A refusal before an agent
  run ends the attempt with its code and no model call.
- **Jira REST failures.** 404/403: `revision_comment_unavailable`. Temporary errors retry the job (nothing is
  consumed or released); when retries run out the revision is ended and an unstarted reservation released.
  Other errors, and a comment without `created`/`updated` (`jira_response_invalid`), fail: never treated as unchanged.
- **Reason codes** (stable; on the record and the attempt). New: `revision_reservation_lost` (the revision no longer
  holds its slot when the agent is about to start) and `revision_check_unavailable` (no revalidation wired: fail
  closed before the agent and before the push).
- **Concurrency and idempotency.** One owner per slot number (conditional put); start and release are conditional
  transactions over record and slot, so exactly one wins and both are safe to repeat. A redelivered or overlapping
  run of the same job reuses its own reservation, adopts its own attempt (including one created just before a
  crash), and does not refuse or release what a live run holds.
- **JSM internal notes** (comment property `sd.public.comment` with `internal: true`, or malformed properties) count
  as restricted: `revision_comment_restricted`.
- **Known limitations.** Slots claimed before this change have no `state` and stay consumed. Drain old workers before
  deploying: an old worker would run the agent without marking the slot started, so it could be released afterwards.
  An edit after the agent started stops the attempt but the slot stays consumed, as does a crash between the start
  mark and the model call.

## Consequences

- The request's status projection follows the revision attempt (a COMPLETED Story shows PLANNING again while a
  revision runs).
- A human push to the pull request branch stops further revisions until a person decides (AWAITING_HUMAN_INTERVENTION).
- A revision whose agent started spends its slot whatever happens next; one that ends before that gives it back.
  A reservation whose owner never finished blocks further revisions until an operator ends that record
  (OPERATIONS-RUNBOOK section 8).
- Accepted risk: a retry after a confirmed-lost push and a human push on top reports `pr_head_changed` with wording
  that ACCA's commit may already be on the branch (no ancestry check).
- LIVE_ENVIRONMENT_UNVERIFIED: the real Jira `comment_created` payload (ADF body, issue fields present), the JSM
  `sd.public.comment` property from `expand=properties`, real GitHub
  PATCH-ref semantics with a fine-grained PAT, and `comment_deleted` Secondary deliveries.
