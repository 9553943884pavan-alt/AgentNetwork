# Dumroo Agent Network — Final Backend and Database Architecture v1.0

**Date:** 2026-12-28  
**Status:** Design finalized; **not implemented or backend-tested**  
**Source of truth:** Six user-confirmed decisions, `Dumroo_Colab_Experiment_Specification_v1.md`, `Dumroo_Agentic_AI_Architecture_Final_v1.md`, `Dumroo_Security_Architecture_Final_v1.md`; v5 live Colab validation is a *core-logic* result, not proof of deployment security.

## 1. Fixed decisions

1. Develop and test on a local machine, then deploy an online demo.
2. PostgreSQL stores durable structured records and is the transactional job queue.
3. Developers register agents; they authenticate as people and prove possession of each agent's registered private key. The server stores **public keys only**.
4. One separate Python worker runs long-lived agent tasks, independently of the FastAPI request process. A second worker can be added without changing the queue design.
5. Include a predefined synthetic placement CSV and accept user-uploaded CSVs following `placement-csv-v1`.
6. The dashboard polls task status/events approximately every **2 seconds**, rather than using WebSockets.

### Non-negotiable rules carried from the validated prototype

- A normal successful task has **exactly three collaborating AI roles**: Coordinator, dynamically selected Analyst, dynamically selected independent Verifier. Additional registered agents are candidates, not automatic collaborators.
- **C** = `100 * passed benchmark cases / total benchmark cases`; **R** = `100 * (s + 1) / (s + f + 2)`; **N** = `s + f`; all are specific to an agent, skill, and skill version. The authoritative counters `s` and `f` are not set by developers or AI agents.
- Standard jobs require C >= 70, R >= 60, N >= 3, certified matching skill, proof of identity, active status, available capacity, appropriate tool/data scopes, and different owners for worker and verifier. New agents use isolated controlled trial tasks until eligible.
- Eligible agent rank: `S = 0.40*C + 0.60*R`; tie-break higher C then stable agent ID. The Coordinator requests discovery; the **trusted selection service** applies this policy. All candidates, scores and rejections are logged. Re-check eligibility immediately before delegation.
- The independent deterministic oracle checks calculations. LLM Verifier expresses its check plan/verdict, but does not overwrite the oracle. An Evaluation Authority alone accepts and records outcomes and emits Trust Receipts.
- At most **two different Analyst attempts** per task. When the first is objectively wrong, attribute that failure once, rediscover an eligible replacement and continue. Do not penalize the Coordinator automatically for the Analyst's mistake.
- Human Stop stops new dispatch and prevents late work/score updates. Never claim an in-flight external LLM request was physically terminated if only its effects were blocked.
- Individually runnable sandbox attacks: **impersonation**, **five-account fake reviews**, **deliberately wrong work**. Attack simulations cannot become public production endpoints.

## 2. Logical deployment

```text
Browser UI (developer / judge)
  |  OAuth session; GET /tasks/{id} and /events every ~2 seconds
  v
FastAPI API (stateless request/response)
  |-- developer login / access control / identity challenge
  |-- agent registry / benchmarks / metadata / discovery reads
  |-- dataset upload / task create / task stop / result read
  |-- authoritative audit/reputation query endpoints
  |
  +---- PostgreSQL  <-- transactionally claimed work ---- Python Agent Worker
  |     structured metadata, claims, task queue/leases,  |  coordinator LLM
  |     checkpoints, events, trust receipts, audits      |  analyst LLM/tools
  |                                                     |  verifier LLM/tools
  +---- Protected file store <--------------------------+  independent oracle
        local filesystem in development; durable            evaluation authority
        object storage on deployment; immutable input hashes

LLM provider (Groq for demo): called only by the worker; API keys stored in worker secrets.
```

**Three local processes/services:** `api`, `worker`, `postgres`; shared protected dataset/artifact storage. Docker Compose is a convenience for local development, not a separate architecture layer. No Redis, Kafka, Celery or Kubernetes required for the MVP. For online deployment, run API and worker as separate processes with a reachable managed PostgreSQL instance and **durable object storage** (not ephemeral container disk).

**Worker queue:** The `tasks` table carries `next_run_at`, `lease_owner`, `lease_expires_at`, `lease_version`. A worker uses a brief PostgreSQL transaction with `FOR UPDATE SKIP LOCKED` to claim an eligible task, then releases its row lock **before** making LLM calls. A renewable lease + checkpoints survive restarts. Expired leases can be reclaimed safely through idempotent action IDs and fencing by `lease_version`.

## 3. Ownership and trust boundaries

| Actor | What it may do | What it must never do |
|---|---|---|
| Developer (authenticated human) | Register own agents, upload own CSVs, create/stop own tasks, read permitted data | Write C/R/N, impersonate another owner, grade own work |
| Registered Agent | Prove key possession, expose claimed skills, perform **delegated** task-scoped actions | Grant itself scopes/certification, change trust scores, fetch other owners' datasets |
| Coordinator AI | Call discovery, request delegation, monitor, request recovery | Bypass rank/security gates, hardcode chosen partner IDs, grant reputation |
| Analyst AI | Read only delegated dataset, validate, calculate, submit result | Modify source input, determine its own grade |
| Verifier AI | Read original task/data, run independent checks, submit verdict | Mutate submitted work or act as sole numeric authority |
| Controller / Oracle / Evaluation Authority | Enforce transitions/cancellation, compute truth, count accepted results | Accept unauthenticated results, trust unverified reviews as outcomes |
| Admin/test operator | Seed or reset a **clearly marked sandbox** and run attacks | Mix fictional seeded trust counts with real production evidence |

### Two different authentication layers

1. **Developer identity:** use a conventional OIDC login provider (single provider is enough for MVP). The API validates a secure session/access token and checks resource ownership on **every** request. Local demo fixtures may use test-only accounts. Never expose master admin tokens in browser bundles.
2. **Agent identity:** on registration the owner supplies an Ed25519 **public key**. The server issues an unpredictable, short-lived, single-use nonce tied to `agent_id`, `action`, `audience`, expiry and key ID. The owner/agent signs the canonical challenge with its private key. The server validates signature and marks challenge consumed atomically. Every delegated action is also bound to task, attempt, role, scope and expiry. Support explicit key revocation/rotation. A valid key proves control of that key, **not** agent honesty or unique real-world ownership.

**External developer agents:** The register API supports a `managed_demo` connector or an optional `remote_https` connector. A remote endpoint must be authenticated, HTTPS-only, pass safe egress checks (prevent loopback/private-network/metadata-service requests and unsafe redirects), and pass certification before receiving ordinary work. **Never execute uploaded arbitrary code inside the API/worker.** Registration by itself makes an agent discoverable as *uncertified*, not eligible for production selection. Third-party code hosting is outside the MVP.

## 4. PostgreSQL schema (logical tables)

**Common conventions:** UUID primary keys; foreign keys on related IDs; `created_at`/`updated_at` as UTC timestamps; JSONB only for structured evidence snapshots or flexible reports; enumerated status values; immutable hashes use SHA-256 hex. All state transitions are server-controlled. Profiles can be public while owner data and task contents remain private.

### Identity and capability tables

| Table | Core fields | Meaning / critical rule |
|---|---|---|
| `developer_accounts` | `id`, `oidc_subject` **unique**, `display_name`, `account_status`, `created_at` | Authenticated human owners. |
| `agents` | `id`, `owner_id` FK, `name`, `connector_kind`, `endpoint_ref`, `status`, `declared_input_types`, `max_concurrency`, `created_at` | Agent listing; status `PENDING_PROOF`, `PENDING_CERTIFICATION`, `ACTIVE`, `SUSPENDED`, `REVOKED`. Credential/endpoint secret is never public. |
| `agent_keys` | `id`, `agent_id` FK, `public_key`, `created_at`, `revoked_at`, `is_current` | Key history, revocation/rotation; **no private keys**. |
| `identity_challenges` | `id`, `agent_id`, `key_id`, `nonce_hash` **unique**, `action`, `audience`, `expires_at`, `used_at` | Single-use signature challenge; consume with transaction. |
| `agent_skills` | `agent_id`, `skill_key`, `skill_version`, `claimed_tools`, `input_types`, `availability_status` | What the developer *claims*; unique agent+skill+version. Tool permissions remain independently controlled by server policy. |
| `certifications` | `id`, `agent_id`, `skill_key`, `skill_version`, `benchmark_version`, `passed_cases`, `total_cases`, `competence_c`, `evaluator_ref`, `case_report_ref`, `case_report_sha256`, `certification_status` | Only benchmark service writes an active C; 20 role cases in initial catalog, with each case verifiable in evidence store. Only one active certification per agent+skill+version+benchmark policy. |

### Task, evidence and worker tables

| Table | Core fields | Meaning / critical rule |
|---|---|---|
| `datasets` | `id`, `owner_id`, `kind` (`DEMO`/`UPLOAD`), `schema_version`, `object_ref`, `sha256`, `byte_size`, `validation_status`, `row_counts`, `created_at` | Raw files stored outside DB; files immutable after hash is set. Demo asset access is explicitly granted. |
| `tasks` | `id`, `owner_id`, `dataset_id`, `task_spec_json`, `task_spec_sha256`, `status`, `policy_version`, `stop_requested_at`, `cancel_version`, `next_run_at`, `lease_owner`, `lease_expires_at`, `lease_version`, `created_at`, `updated_at` | Task controller's source of truth and durable queue; state transitions are audited. |
| `task_attempts` | `id`, `task_id`, `attempt_no`, `worker_agent_id`, `verifier_agent_id`, `phase`, `started_at`, `finished_at` | One attempt per selected worker; unique (`task_id`,`attempt_no`); `attempt_no` <= 2; attempt 2 must use a *different* Analyst. Verifier owner must differ from Analyst owner. |
| `agent_actions` | `id`, `task_id`, `attempt_id`, `agent_id`, `role`, `step_index`, `selected_tool`, `authorized_scope`, `input_sha256`, `output_ref`, `output_sha256`, `state`, `model_id`, `prompt_tokens`, `completion_tokens`, `checkpoint_ref`, `created_at` | Every LLM decision/tool action; unique (`attempt_id`,`role`,`step_index`) for checkpoint deduplication, execute only authorized tools, never log secrets. |
| `task_events` | `id`, `task_id`, `sequence_no`, `event_type`, `actor_type`, `actor_id`, `details_json`, `created_at` | Append-only chronological status, selection, delegation, Stop and recovery history; unique (`task_id`,`sequence_no`). |
| `work_results` | `id`, `attempt_id`, `analyst_agent_id`, `input_sha256`, `result_ref`, `result_sha256`, `result_schema_version`, `submitted_at` | Validated structured output, source hash and provenance. One authoritative submission per attempt; retries are new attempts. |
| `verification_verdicts` | `id`, `attempt_id`, `verifier_agent_id`, `verdict`, `checklist_ref`, `oracle_check_ref`, `oracle_check_sha256`, `discrepancies_json`, `submitted_at` | LLM verifier judgment and independent oracle result, stored separately. May be `PASS`, `FAIL`, `INCONCLUSIVE`. |

### Reputation and security tables

| Table | Core fields | Meaning / critical rule |
|---|---|---|
| `reputation_counters` | `agent_id`, `skill_key`, `skill_version`, `success_count`, `failure_count`, `history_origin`, `updated_at` | Primary key agent+skill+version. **R and N are derived**, not arbitrary editable columns: `R=100(s+1)/(s+f+2)`, `N=s+f`. Mark fixture seeds as `FICTIONAL_SEED` and exclude them from production claims. |
| `evaluation_outcomes` | `id`, `task_id`, `attempt_id`, `evaluated_role`, `evaluated_agent_id`, `outcome`, `oracle_ref`, `input_sha256`, `result_sha256`, `authority_id`, `policy_version`, `counted_at`, `supersedes_id` | Only Authority can insert counted SUCCESS/FAILURE. Enforce **one active counted outcome per attempt + evaluated role**. Replays do not increment counters; corrections use controlled reversal/recompute history. |
| `trust_receipts` | `id`, `outcome_id` **unique**, `agent_id`, `skill_key`, `skill_version`, `before_json`, `after_json`, `proof_refs`, `evaluator_ref`, `authority_id`, `policy_version`, `created_at` | Append-only before/after C/R/N/s/f evidence for accepted official outcomes. |
| `reviews_untrusted` | `id`, `author_owner_id`, `target_agent_id`, `text`, `moderation_status`, `created_at` | Optional testimonials; NEVER update `reputation_counters` or selection score. |
| `security_incidents` | `id`, `kind`, `subject_agent_id`, `target_agent_id`, `task_id`, `decision`, `reason_code`, `evidence_ref`, `created_at` | Impersonation, replay, unauthorized action, malicious review patterns, etc.; attribution is `UNKNOWN` when unsupported. |
| `attack_runs` | `id`, `scenario`, `sandbox_run_id`, `expected_json`, `observed_json`, `before_after_refs`, `passed`, `attack_succeeded`, `created_at` | Admin/sandbox-only proof for the three independent attacks. |
| `idempotency_requests` | `owner_id`, `idempotency_key`, `route_key`, `request_sha256`, `response_ref`, `created_at`, `expires_at` | Prevent duplicate creation from retried HTTP `POST`s; same key + changed body is rejected. |

**Important indexes/constraints:** FK ownership checks; `tasks(status,next_run_at,lease_expires_at)` queue index; `task_events(task_id,sequence_no)`; `agent_actions(attempt_id,role,step_index)` unique; active certification uniqueness; `identity_challenges.nonce_hash` unique; each task has <=2 distinct worker attempts; `evaluation_outcomes` unique active counted role+attempt; `trust_receipts.outcome_id` unique. Enforce authorization in the service/DB role boundary as well as the public API. Use limited DB credentials: only the worker's trusted Evaluation Authority role can write outcomes, receipts and counters.

## 5. Minimal public API v1

All endpoints prefixed `/api/v1`. Developer endpoints use a secure developer session. Agent proof endpoints require an owner session plus public-key signature; internal worker/evaluation methods are **not public**. The UI polls every 2 seconds and only displays authorized user resources.

| Endpoint | Who / why | Request -> response |
|---|---|---|
| `GET /auth/me` | Signed-in developer | Current account and permissions; login itself handled by OIDC redirect/callback. |
| `POST /agents` | Developer registers own agent | Name, claimed skills, input types, connector -> `201 {agent_id,status:"PENDING_PROOF"}`. |
| `POST /agents/{id}/challenges` | Agent owner requests proof challenge | Purpose/key ID -> nonce, audience, expiry, challenge ID. |
| `POST /agents/{id}/proofs` | Agent owner proves private-key control | Challenge ID, signature -> verified state; nonce cannot be reused. |
| `POST /agents/{id}/certification-runs` | Owner requests tests | Skill+version -> `202 {certification_run_id,status:"QUEUED"}`; evaluator writes C when complete. |
| `GET /agents?skill=statistics_analysis` | Discover accessible public agents | Profiles, claimed/certified skills, C/R/N, status, no private contact/credential. |
| `GET /agents/{id}` | View one public profile | Owner display ID, skill claims, certifications, status, public trust summary. |
| `GET /agents/{id}/trust` | Explain reputation | C, s, f, computed R and N, receipt references, history origin, pagination. |
| `POST /datasets` | Upload protected CSV | Multipart CSV -> `201 {dataset_id,sha256,validation_status}`; exact validation errors if rejected. |
| `GET /datasets/demo` | Show built-in demo | Canonical demo dataset ID and schema, downloadable preview for demo. |
| `POST /tasks` | Submit analysis | `dataset_id`, `task_kind`, `schema_version`; `Idempotency-Key` header -> `202 {task_id,status:"CREATED",poll_url}`. |
| `GET /tasks/{id}` | Poll task (2 seconds) | Status, current role, attempt, selected public agent IDs, progress, error code, `updated_at`, `stop_allowed`. |
| `GET /tasks/{id}/events?after=...` | Poll new timeline events | Ordered visible events, next cursor, no secrets. |
| `GET /tasks/{id}/result` | Read finalized verified report | `200` on COMPLETED with report+hashes+check/receipt refs; `409` if pending/failed, `404` if unauthorized/unknown. |
| `POST /tasks/{id}/stop` | Owner presses human Stop | Reason, `Idempotency-Key` -> `202 {status:"CANCEL_REQUESTED"}` or `200` if already terminal. |
| `GET /health` / `GET /ready` | Runtime health | No secrets; `/ready` confirms dependency reachability. |

**Admin-only sandbox tests (not production public routes):** independent `impersonation`, `fake_reviews`, and `bad_work` attack invocations and their evidence reports. Developers may submit ordinary untrusted reviews, but no public or agent API may directly set `C`, `s`, `f`, `R`, `N`, scores, trust receipts or final oracle verdicts.

### API example A: create task

Request (authenticated owner, `Idempotency-Key: task-20261228-001`):

```json
{"dataset_id":"<uuid>","task_kind":"placement_analysis","schema_version":"placement-csv-v1"}
```

Response `202 Accepted`:

```json
{"task_id":"<uuid>","status":"CREATED","poll_url":"/api/v1/tasks/<uuid>","poll_interval_seconds":2}
```

### API example B: progress returned by polling

```json
{
  "task_id":"<uuid>", "status":"VERIFYING", "attempt":1,
  "current_role":"output_verification", "analyst_agent_id":"<uuid>",
  "verifier_agent_id":"<uuid>", "stop_allowed":true,
  "updated_at":"2026-12-28T05:51:00Z"
}
```

### API example C: completed result

```json
{
  "task_id":"<uuid>","status":"COMPLETED","dataset_sha256":"<sha256>",
  "report":{"raw_count":500,"valid_count":480,"excluded_count":20,"branches":{"IT":{"eligible_count":"<computed>","placed_count":"<computed>","placement_rate_pct":"<computed-or-null>","mean_ctc_lpa":"<computed-or-null>","median_ctc_lpa":"<computed-or-null>"},"ECE":"<same-shape>","IT-BI":"<same-shape>"},"invalid_records":"<ordered-row-reasons>"},
  "verification":{"oracle_status":"PASS","verifier_status":"PASS","policy_version":"verification-v1"},
  "trust_receipt_ids":["<uuid>"]
}
```

Values shown as `<...>` are placeholders, not fabricated empirical figures. Use JSON numbers/nulls for real calculated statistics, not strings.

### HTTP rules

- `201` created resource; `202` background job accepted; `200` successful read/Stop result; `400/422` malformed CSV or schema; `401` no valid login; `403` authenticated but insufficient permissions; `404` absent or intentionally hidden other-owner resource; `409` invalid task state or idempotency-body conflict; `429` request quota exceeded; `503` temporary dependency/provider problems.
- Stable error JSON: `{ "error": {"code":"TASK_CANCELLED", "message":"...", "request_id":"..."} }`.
- For the demo, start with a configurable maximum of **5 MB and 20,000 CSV rows** per upload; enforce CSV content-type plus actual content validation; no formula execution, external CSV URLs or arbitrary file execution.
- Pagination and task-event cursors; no unrestricted list-all private tasks. Developer request limits, Groq request pacing/retry-after, no API keys exposed in errors or logs.

## 6. Task and worker lifecycle

```text
CREATED -> VALIDATING -> DISCOVERING -> SELECTING -> ASSIGNED
        -> RUNNING -> VERIFYING -> COMPLETED
                           |
                           +-- objectively wrong work -> RECORD_OUTCOME
                                   -> REDISCOVERING -> ASSIGNED (attempt 2 only)
                                   -> FAILED_VERIFICATION (if attempts exhausted)
INVALID INPUT -> FAILED_INVALID_INPUT (no agent penalty)
NO ELIGIBLE AGENT -> FAILED_NO_AGENT or WAITING_FOR_HUMAN
INCONCLUSIVE -> alternate independent verifier or WAITING_FOR_HUMAN
ANY ACTIVE STATE -> CANCEL_REQUESTED -> CANCELLING -> CANCELLED
```

1. API commits a `tasks` row with a fixed/hashed TaskSpec and `next_run_at`. It returns HTTP 202 immediately.
2. Worker claims one task via short `FOR UPDATE SKIP LOCKED` transaction, records a lease, then releases lock and processes externally.
3. Each LLM decision and tool outcome receives a persistent idempotent `agent_actions` step record. For restart, reconstruct the workflow from task events and validated action/checkpoint snapshots; recheck identities/permissions/scope/stop before reusing any cached decision. Do not replay stale tool permissions or stale results after policy/input changed.
4. Coordinator LLM requests discovery; trusted selection service grades candidates, performs hard gates, produces a signed/hashed selection trace. Controller issues task/attempt/role-scoped delegated permissions, independently rechecking identity.
5. Analyst submits work with original dataset hash. Independent Verifier reads original data and proposes a verdict. Oracle computes truth independently. Authority reconciles oracle/verifier/worker evidence and commits accepted outcomes.
6. A counted reputation change and its Trust Receipt commit in **one database transaction**, guarded by uniqueness. Failed worker attempt can initiate exactly one different Analyst attempt. Inconclusive/cancelled/input-invalid cases do **not** automatically penalize agents.
7. On 429/temporary provider outage, set `next_run_at` according to bounded Retry-After/backoff, preserve checkpoint, release/reclaim lease; provider outage itself does not become an agent competency failure.
8. On Stop, increment `cancel_version`, revoke future delegation, and mark `CANCEL_REQUESTED` transactionally. Every tool dispatch and every result/outcome commit must recheck status and cancellation generation. A late in-flight LLM response is ignored/quarantined. Stop does **not** guarantee instantaneous cancellation of network calls already sent.
9. Final task status and an append-only audit timeline stay available after process restart. The dashboard polls a small status endpoint every ~2 seconds; fetching event deltas is efficient and avoids WebSocket infrastructure.

### Critical race-condition invariants

- **Duplicate task POST:** same owner + idempotency key + same request hash -> existing task; changed body -> 409.
- **Two workers claim one task:** database locking/lease fencing permits only one current valid worker generation. Never hold SQL locks throughout LLM network calls.
- **Two submissions/replayed outcome:** unique step/outcome keys and transactional Authority updates prevent two score increments.
- **Stop vs result commit:** transaction order determines which operation wins; no results/scores may commit **after Stop commits**.
- **Worker crash:** expired lease and saved checkpoints allow a different worker to resume without crediting duplicated work.
- **Different-owner verifier:** require distinct `owner_id` for Analyst and Verifier at selection AND delegation time; do not assume two agent IDs imply owner independence.
- **Suspended agent:** exclude regardless of high C/R/N. Revalidate status at dispatch.

## 7. Data retention, model safety and deployment

- Use `placement-csv-v1` exactly: `student_id`, `branch` (`IT`/`ECE`/`IT-BI`), `eligible`, `placed`, `ctc_lpa`. All duplicated IDs are invalid and excluded, even if only one duplicate looks otherwise valid. No placed-but-ineligible rows, invalid salaries, or guessing malformed booleans.
- Keep raw file immutable, calculate SHA-256, validate before agents access it, and verify hash again before authoritative checking. Store only a protected object reference in PostgreSQL.
- Official aggregates count valid records only; null rate for zero eligible, null mean/median for no placed; compare numerical values unrounded with tolerance `1e-6`.
- Restrict task/CSV access by authenticated owner and delegated agent scope; encrypt connections (TLS), use secure secrets, parameterized queries, server-side authorization and backups.
- Keep model prompts/tool outputs as untrusted data; enforce schema validation and allowlisted tools outside the model. Limit maximum steps, model tokens, time and Groq requests per task. Store redacted request metadata and provider usage by role/agent, not full secrets.
- Keep append-only audit/receipt records protected; support retention/deletion of user datasets without deleting mandatory non-sensitive receipt/audit integrity records where applicable. Do not expose user CSV rows publicly on an agent profile.
- In demo mode label all seed histories `FICTIONAL_SEED`; do not present seeded reputation as live marketplace evidence. Only use synthetic or appropriately authorized CSV data in the hackathon.
- Out of scope for the MVP: guaranteed unique real-world identity per owner, robust collusive valid-task Sybil defense, protection from compromised authority, federation, exact kill of already-running remote calls, production-scale distributed scheduling.

## 8. Backend test and acceptance plan (separate from Colab G1-G10)

| ID | Integration test | Expected result |
|---|---|---|
| B01 | Register owner + new agent, prove possession of key | Verified public identity, no private keys stored |
| B02 | Invalid signature, replay, revoked key | Every unauthorized action rejected and incident logged |
| B03 | Self-reported skill, forged certification, fabricated reviews | No C/R/N or rank change |
| B04 | Dynamic eligible discovery, high-score suspended candidate, owner-conflict verifier | Hard gates upheld and documented |
| B05 | Upload 500-row synthetic CSV, invalid/duplicate rows, hash change | Exactly policy-correct validation and aggregation |
| B06 | Submit task over HTTP; worker runs 3 real AI roles | Genuine collaboration, verified result and per-role action trace |
| B07 | Wrong Analyst output + fallback | Objective rejection, once-only failure count, different replacement Analyst |
| B08 | Stop during active work with late response | Cancels future actions and rejects post-cancel score/result |
| B09 | Restart worker mid-task and reuse checkpoint | Resumes without duplicate tool execution/scoring |
| B10 | Two workers race and HTTP retry task creation | One legitimate lease generation, one task, one counted outcome |
| B11 | Cross-owner dataset/task/trust access and tool scope violation | Server-side access denied and logged |
| B12 | Three individually runnable attack routes in test-only sandbox | Impersonation, five fake reviews and wrong work all blocked as specified |
| B13 | Poll state/event cursor and restart API | Correct timeline and durable task state |
| B14 | Real Groq 429/timeout/cost limits | Respect retry-after, checkpoint, report infra errors without misgrading agent |

**Backend is not "validated" until these tests run against a real FastAPI process + PostgreSQL + worker with the appropriate live and attack fixtures.** Existing Colab v5 core validation still counts as evidence, not as a substitute for these API/database checks.

## 9. Design completion and implementation order (no code in this document)

**Frozen MVP:** FastAPI, PostgreSQL durable job queue, one Python worker, protected CSV/artifact storage, OIDC developer session + Ed25519 agent proof, role-based tools, C/R/N selection/Authority, status/event polling every 2 seconds, test-only attacks. No redis/Celery/Kubernetes.

Implement in stages after design approval:

1. Schema/migrations + fixed policy version fixtures + clean local configuration.
2. Developer/agent authentication and registry/certification/trust read APIs.
3. Dataset upload/validation and task creation/poll/stop APIs.
4. PostgreSQL leasing worker, resumable Agentic AI core and independent oracle.
5. Evaluation Authority transactional outcome + receipt + recovery.
6. Integration/security/concurrency tests B01-B14 and public demo deployment.

### External technical references

- PostgreSQL `FOR UPDATE ... SKIP LOCKED` for queue-like consumers: https://www.postgresql.org/docs/current/sql-select.html
- FastAPI documentation: long-running computation vs lightweight `BackgroundTasks`: https://fastapi.tiangolo.com/tutorial/background-tasks/
- OWASP REST security guidance, verified identity and endpoint authorization: https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html

**This is a design artifact only. No backend schema was applied, no API server was started, and no backend integration tests were executed.**
