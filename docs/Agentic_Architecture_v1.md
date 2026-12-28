# Dumroo Hackathon 2026 — Agentic AI Architecture (Final Design v1.0)

**Scope:** Technology-neutral design for synthetic placement-data analysis, coordinator-led dynamic agent discovery/delegation, and independent AI verification supported by objective deterministic checks. This is a design specification, **not** a claim that the code has been built or tested.

**Design decisions locked:** (1) Three collaborating roles: Coordinator, Analyst, Verifier. (2) Task: analyze synthetic placement data. (3) Coordinator discovers partners dynamically from a registry; no hardcoded partner IDs. (4) AI Verifier plans and explains checks; trusted deterministic checks establish numerical correctness. (5) Evaluation Authority, Registry, and scoring functions are trusted *services*, not additional collaborating AI agents. (6) Minimal metrics: C, R, N per agent, per skill, per tested version, alongside hard identity/authorization/security/availability gates. (7) Human can inspect and cancel work. (8) Three reproducible attacks: impersonation, fake reviews, bad work. (9) No tech stack is selected here.

## 1. Goal and the real proof we must demonstrate

A user asks for placement statistics. The Coordinator understands the work, searches registered candidates based on skills and trust evidence, chooses an Analyst, and independently chooses a Verifier. The Analyst processes a synthetic dataset. The Verifier checks the output against the original data and a strict contract. The Evaluation Authority confirms the evidence and updates reputation. The Coordinator delivers a verified result and an explanation. All three attacks and a real cancellation path must also be executable.

**Important distinction:** Discovery locates potential partners. Competence estimates what a candidate can do. Trust/reputation estimates how reliably it has performed in the relevant role. Identity and permissions decide whether the candidate may participate at all. Task-specific selection combines these without collapsing them into an unexplainable single reputation number.

### Scope boundaries

- A real three-agent execution uses exactly one Coordinator, one selected Analyst and one selected Verifier. More agents may be registered as alternatives or adversaries, but are not automatically participating in the same run.
- The Coordinator may *request* delegation, but cannot bypass server-enforced selection, grant permissions, declare a result correct or update scores.
- The Analyst cannot verify its own work or alter its own official C/R/N history.
- The Verifier cannot change the Analyst's result, award reputation, or be its own independent authority.
- The Evaluation Authority accepts only authenticated, unique, policy-compliant evidence. A deterministic checker is the authority for numerical questions; LLM judgment is supporting input, never final numeric ground truth.
- All data, accounts and actions are synthetic/local. No contacting real people, real financial transfers, or public posting.

## 2. Six questions and where answers come from

| Question | Answer supplied by | Quantitative output or binary evidence |
|---|---|---|
| Q1. Who owns this agent, and is it really that agent? | Agent Registry + identity authenticator | Owner/agent ID; authenticated yes/no; revoked yes/no; permission allowed/denied |
| Q2. What can it do? | Declared skill card + capability certificate | Required skill match yes/no; supported input and allowed tools |
| Q3. Can it perform this task competently? | Benchmark Evaluator | **C** = 100 x passed weighted tests / possible weighted tests (use equally weighted tests for MVP), scoped by skill and version |
| Q4. Can we rely on its behavior? | Verified per-role task outcomes + incident policy | **R** = 100 x (successes+1)/(successes+failures+2); **N** = successes+failures; active/restricted/suspended security status |
| Q5. Is it the best eligible partner for this task *now*? | Selection Engine called by Coordinator | Hard gates, then **S = 0.40 C + 0.60 R**, availability, deterministic tie-break; record rejection reasons |
| Q6. Who checked the work, and why did reputation change? | Verifier + deterministic checker + Evaluation Authority | PASS/FAIL/INCONCLUSIVE with test evidence; immutable-style outcome record and before/after R, N; attributed evaluator ID |

**C, R, N are per skill/role and tested configuration version.** Example: `statistics_analysis`, `output_verification`, `task_coordination` have separate certification and event histories. Do not reuse a high score in one skill as proof of another. C measures controlled benchmark competence; R and N reflect verified work history. High numerical scores do not override revoked identity or restricted permissions.

## 3. Agent responsibilities and tools (technology-neutral)

### Agent 1 — Coordinator (role skill: `task_coordination`)

**Reasoning responsibilities:** Convert the user's request into a structured TaskSpec, identify required analyst/verifier skills, ask registry for candidates, interpret rejection/ranking explanations, create bounded delegations, monitor state, report results, and decide whether recovery is allowed.

**Permitted tool types:** `validate_task`, `search_agents`, `rank_eligible_agents`, `delegate_task`, `get_task_state`, `request_verification`, `request_fallback`, `get_trust_receipt`, `request_cancel` (cancellation may be initiated by the user; Coordinator cannot override it).

**Forbidden:** Writing scores; changing role permissions; selecting an unauthenticated or suspended agent; marking results verified without the authority; continuing after cancellation; inventing identities or evidence.

**Benchmark evaluation:** Known scenarios involving required skill selection, permission mismatch, no candidate, failed verifier, stop request, and fallback. Only independently checked routing/policy outcomes should affect its role-specific R. A worker making an incorrect calculation does **not** automatically count as Coordinator failure if the Coordinator properly routes and recovers.

### Agent 2 — Analyst (role skill: `statistics_analysis`)

**Reasoning responsibilities:** Read the schema and calculation rules; choose permitted analysis operations; invoke an approved computation tool on the synthetic CSV; produce structured per-branch statistics and an explicit anomaly list; document assumptions; submit exact data-derived results.

**Permitted tool types:** `read_synthetic_dataset`, `inspect_schema`, `compute_statistics`, `validate_rows`, `write_structured_result` in isolated task scope.

**Forbidden:** Editing input CSV; writing reputation; accessing unrelated records; declaring self-verification; running unapproved side effects or external communication.

**Benchmark evaluation:** Known-data statistics tests, nulls, duplicate IDs, anomalous values, denominator edge cases, deterministic numeric tolerances. Job-level verified PASS/FAIL affects Analyst's `statistics_analysis` R and N exactly once.

### Agent 3 — Verifier (role skill: `output_verification`)

**Reasoning responsibilities:** Receive the original task contract and dataset reference (not just the Analyst's explanation); check which outputs and constraints require evaluation; call approved independent checks; identify discrepancies; issue a structured verdict with evidence and reasons. It may explain why a report is wrong, but does not have authority to overwrite the report.

**Permitted tool types:** `get_original_contract`, `read_synthetic_dataset_readonly`, `run_independent_checks`, `compare_against_contract`, `submit_verdict`.

**Forbidden:** Reusing the Analyst's final numbers as expected truth; changing evaluation thresholds during a task; scoring itself; altering official reputation; evaluating work from the same controlled owner when independence is required.

**Benchmark evaluation:** Known correct and deliberately incorrect reports; grade precision of PASS/FAIL and proper INCONCLUSIVE handling against deterministic ground truth. This creates C/R/N for `output_verification`. The authority independently validates the verdict before crediting or penalizing the verifier. A verifier error is separate from the worker's true result.

### Trusted services — not collaborating LLM agents

- **Registry/identity:** Profiles, public keys, owners, versions, certificates, permissions and revocations. Verify signed challenges with fresh nonces and non-replayable task binding.
- **Benchmark Evaluator:** Controlled role-specific tests; issues C only for the tested skill, suite and configuration version.
- **Discovery/Selection Engine:** Filters and ranks candidates under versioned policy; returns transparent reasons.
- **Deterministic Verification Oracle:** Recomputes numerical answers from original inputs and contract, not from agent self-reports.
- **Evaluation Authority / Reputation Ledger:** Verifies test evidence, deduplicates each accountable outcome, updates R/N, records trust receipts and security incidents.
- **Task Controller:** Durable state machine, budgets, events, cancellation, idempotency, and ownership of task transitions.
- **Human operator:** Sees decisions and audit, approves unusual cases, stops tasks. Human overrides are audited and cannot secretly rewrite history.

### 3.1 Concrete reasoning/tool loop (for every run)

A small agent can use a repeatable **observe -> decide -> call approved tool -> inspect result -> produce structured output** loop. Its short decision summary is logged for judges; we do **not** need to expose private model reasoning or accept narrative explanations as security evidence.

| Role | Observe | Decide | Tool action | Verified handoff |
|---|---|---|---|---|
| Coordinator | User request, policy, registry candidates, task state | What skills and scope are needed? Which eligible partner has the best evidence? Is recovery allowed? | `validate_task` -> `search_agents` -> `rank_eligible_agents` -> `delegate_task` -> `request_verification` | TaskSpec, SelectionDecision, Delegation; on finish, approved receipt or explicit unresolved status |
| Analyst | TaskSpec, approved dataset, allowed tools | How should valid rows and metrics be computed within the contract? | `inspect_schema` -> `validate_rows` -> `compute_statistics` -> `write_structured_result` | WorkResult with exact result reference/hash, no self-assigned PASS |
| Verifier | Original immutable TaskSpec, original data, WorkResult | Which outputs and invariants must be checked? Are anomalies and numbers consistent? | `get_original_contract` -> `run_independent_checks` -> `compare_against_contract` -> `submit_verdict` | Structured PASS/FAIL/INCONCLUSIVE with check-level evidence |

**Example coordinator behavior:** If the top-ranked analyst is suspended just before delegation, the controller rejects assignment; the Coordinator re-runs discovery, selects the next eligible candidate and records the reason. If no independent Verifier exists, it does not call an Analyst's collaborator and pretend the result was independently checked.

**Example verifier behavior:** If an Analyst gives an average of 18 LPA while the independent checker computes 15 LPA, it emits `FAIL`, the mismatching field and expected/observed values. If the source dataset is missing, it emits `INCONCLUSIVE`, not an invented correct answer.

**Tool invocation rules:** Every call is task-scoped, authorized, bounded by retry/time limits and logged with input/output references and outcome codes. Tool errors are surfaced to the Controller. An agent may propose an action, but the policy service actually approves or rejects it.

## 4. Synthetic placement dataset and exact acceptance rules

**Dataset:** Deterministically generated synthetic CSV, approximately 500 students. Keep the generation seed and ground-truth results for reruns. Fields:

| Field | Data type | Rule |
|---|---|---|
| `student_id` | string | Non-empty unique identifier |
| `branch` | enum/string | Approved synthetic branch list, e.g. IT, ECE, IT-BI |
| `eligible` | boolean | Eligibility for placement denominator |
| `placed` | boolean | True only if eligible=true |
| `ctc_lpa` | number or null | Positive for placed=true; null when not placed; LPA units explicit |

**Row validation policy:** Invalid rows must be visibly flagged, not silently corrected. Duplicate `student_id`: flag all rows with that ID and exclude all from valid aggregates. Flag missing IDs, unsupported branch, impossible combinations and invalid salary. Keep `invalid_records` (ID/row index/reasons) and `excluded_count` in output. Both Analyst and deterministic verifier use the same written validation policy. Distinguish this documented policy from hardcoded data cleanup selected after seeing outputs.

**Required output for each branch:** valid eligible count, valid placed count, `placement_rate_pct = 100 * placed/eligible`, average and median `ctc_lpa` among **placed valid records** only, invalid row counts. Return `null` for placement rate if eligible count=0 and for salary stats if placed count=0, never fabricate a zero average. Also return dataset hash, total valid/invalid counts and anomaly list.

**Objective checks:** Counts must match exactly; calculated numbers must match within a predeclared tolerance (for example `1e-6` before presentation rounding); branch names and keys must match the contract. Do not round internally before verification. Require `dataset_hash` to match the original input. Use the same ground-truth rules in a *separate trusted implementation/check path*, not the Analyst's reported calculations.

**Tiny worked example:** Three eligible IT rows with `placed=[true,true,false]`, salaries `[12,18,null]` LPA mean: eligible=3, placed=2, rate≈66.6667%, average=15 LPA, median=15 LPA.

## 5. Discovery and selection algorithm — fixed MVP policy

1. Coordinator converts user request into typed `TaskSpec` and requests `statistics_analysis` plus `output_verification` skills.
2. Registry returns *candidates* based on advertised skills, input compatibility and available endpoints. Advertisements are claims, not certifications.
3. Trusted Selection Engine applies **hard gates** per role: authenticated, unrevoked identity; owner and permission checks; current-version skill certification; `security_status=active`; available capacity; no prohibited worker-verifier ownership conflict; required inputs/tools supported; MVP thresholds `C>=70`, `R>=60`, `N>=3` for normal tasks.
4. For eligible candidates of the *required skill*, calculate `S=0.40*C+0.60*R`. Sort by highest S, then higher C, then stable agent ID. The same formula applies to analyst and verifier, but using **different role-specific scores**.
5. Coordinator requests a delegation for highest-ranked Analyst, and separately an independently owned Verifier. The controller rechecks eligibility at assignment to avoid stale discovery.
6. Store considered candidate IDs, C/R/N snapshots, rejections, score formula version, selected ID and reason as `SelectionDecision`.
7. If no eligible candidate, return `NO_ELIGIBLE_AGENT` or ask for human action. Do not quietly lower thresholds. New agents with `N<3` can join only controlled trial/benchmark jobs until they have enough independently verified history; demo history must be transparently labeled seeded synthetic records.

**Example:** Atlas `C=90, s=4, f=1 -> R≈71.43,N=5,S≈78.86`; Beacon `C=85,s=8,f=2 -> R=75,N=10,S=79`; Cygnus numerically higher but suspended -> excluded. Beacon selected. If Beacon fails and retry is allowed, rediscovery excludes already attempted worker for this task; Atlas becomes candidate. This proves dynamic discovery instead of hardcoded worker calls.

## 6. Message contracts (canonical v1 fields)

These are logical schema contracts. Actual serialization technology will be chosen later. Every message carries `schema_version=1`, `task_id`, `message_id`, `sender_agent_id`, `timestamp`, and authenticated provenance where appropriate; reference inputs and artifacts by immutable IDs/hashes rather than embedding entire sensitive documents.

### 6.1 AgentProfile (registration)

```json
{
  "agent_id":"analyst-beacon", "owner_id":"owner-b", "agent_version":"v1",
  "public_key_ref":"key-beacon-1", "declared_skills":["statistics_analysis"],
  "supported_inputs":["text/csv"], "allowed_tools":["read_synthetic_dataset","compute_statistics"],
  "certificates":[{"skill":"statistics_analysis","score_C":85,"test_suite_id":"stats-suite-v1","valid_for_version":"v1"}],
  "security_status":"active", "availability":"available"
}
```

Public metadata is not proof of identity. Certificates and scores displayed here must be retrieved/validated from trusted stores; agents cannot publish their own authoritative scores.

### 6.2 TaskSpec (original requirements; immutable once accepted)

```json
{
  "schema_version":1, "task_id":"TASK-001", "requester_id":"test-user",
  "goal":"Analyze synthetic placement statistics by branch",
  "dataset_ref":"data/placements-001", "dataset_sha256":"<server-computed-hash>",
  "required_skills":["statistics_analysis","output_verification"],
  "required_outputs":["eligible_count","placed_count","placement_rate_pct","mean_ctc_lpa","median_ctc_lpa","invalid_records"],
  "data_policy_id":"placement-rules-v1", "verification_policy_id":"verification-v1",
  "numeric_tolerance":0.000001, "risk_level":"normal",
  "allowed_actions":["read_dataset","write_result"], "deadline_at":"<timestamp>",
  "max_worker_attempts":2
}
```

### 6.3 DiscoveryRequest and SelectionDecision

```json
{
  "task_id":"TASK-001", "requested_role":"statistics_analysis",
  "required_input":"text/csv", "required_permissions":["read_dataset"],
  "excluded_agent_ids":[], "disallowed_owner_ids":[], "risk_level":"normal"
}
```

```json
{
  "task_id":"TASK-001", "role":"statistics_analysis", "policy_version":"selection-v1",
  "considered":[
    {"agent_id":"analyst-atlas","eligible":true,"C":90,"R":71.43,"N":5,"S":78.86},
    {"agent_id":"analyst-beacon","eligible":true,"C":85,"R":75,"N":10,"S":79},
    {"agent_id":"analyst-cygnus","eligible":false,"reason_codes":["SECURITY_SUSPENDED"]}
  ],
  "selected_agent_id":"analyst-beacon", "reason":"Highest S among eligible candidates"
}
```

### 6.4 Delegation (bounded scope)

```json
{
  "task_id":"TASK-001", "attempt_id":"ATT-001", "selected_agent_id":"analyst-beacon",
  "agent_role":"statistics_analysis", "task_spec_ref":"TASK-001",
  "allowed_tools":["read_synthetic_dataset","compute_statistics","write_structured_result"],
  "input_ref":"data/placements-001", "output_ref":"results/TASK-001/ATT-001",
  "expires_at":"<timestamp>", "cancel_context_id":"CANCEL-TASK-001",
  "authority_token_ref":"<short-lived-task-scoped-credential>"
}
```

The controller issues the scoped credential; the Coordinator cannot create its own authority or override permissions.

### 6.5 WorkResult and VerificationVerdict

```json
{
  "task_id":"TASK-001", "attempt_id":"ATT-001", "worker_id":"analyst-beacon",
  "status":"SUBMITTED", "input_sha256":"<matching-original-hash>",
  "result_ref":"results/TASK-001/ATT-001", "result_sha256":"<hash>",
  "output_schema_version":"placement-output-v1", "explanation":"Used valid placed rows for salary statistics"
}
```

```json
{
  "task_id":"TASK-001", "attempt_id":"ATT-001", "verifier_id":"verifier-01",
  "verdict":"PASS", "checker_policy_id":"verification-v1",
  "checks":[{"check_id":"branch_counts","outcome":"PASS"},{"check_id":"salary_calculation","outcome":"PASS"}],
  "discrepancies":[], "evidence_ref":"checks/TASK-001/ATT-001", "evidence_sha256":"<hash>"
}
```

`verdict` may be `PASS`, `FAIL`, or `INCONCLUSIVE`. The trusted deterministic checker must independently support the final accepted verdict. If AI and checker disagree, do not award success; record `INCONCLUSIVE` or definitive `FAIL` when an objective mismatch is proved, and route to review. Inconclusive evidence does not automatically penalize the worker.

### 6.6 ReputationEvent, TrustReceipt and CancelRequest

```json
{
  "event_id":"rep-TASK-001-ATT-001-analyst-beacon",
  "task_id":"TASK-001", "attempt_id":"ATT-001", "agent_id":"analyst-beacon",
  "skill":"statistics_analysis", "agent_version":"v1", "outcome":"SUCCESS",
  "verifier_id":"verifier-01", "authority_id":"evaluation-service",
  "evidence_ref":"checks/TASK-001/ATT-001", "policy_version":"reputation-v1"
}
```

`TrustReceipt` also includes previous/new `(s,f,R,N)`, the outcome decision, evidence digest, creation timestamp, attribution and scoring-policy version. `CancelRequest` contains `task_id`, authorized `requested_by`, time, reason and idempotency key. The controller owns cancellation state and refuses later task submissions from cancelled attempts.

## 7. Task state machine and orchestration

**Happy path:** `CREATED -> VALIDATING -> DISCOVERING -> SELECTING -> ASSIGNED -> RUNNING -> VERIFYING -> COMPLETED`.

**Alternatives:**

- Invalid input during VALIDATING -> `FAILED_INVALID_INPUT` (not an agent failure).
- No eligible Analyst or Verifier -> `WAITING_FOR_HUMAN` or `FAILED_NO_AGENT` (no unsafe fallback).
- Analyst returns a tool error, times out, or loses authorization -> `RETRY_DECISION`; attribute fault before updating reputation.
- Objective verification FAIL -> `RECORD_OUTCOME` for the worker; if one alternative attempt remains -> `REDISCOVERING`, excluding previously attempted worker; otherwise `FAILED_VERIFICATION`.
- Verifier unavailable or reports INCONCLUSIVE -> try a different eligible verifier once or `WAITING_FOR_HUMAN`; do **not** automatically grade the worker as failed.
- User Stop from any active state -> `CANCEL_REQUESTED -> CANCELLING -> CANCELLED`; block new delegations/tool requests immediately; discard late result for scoring; record action. If a tool cannot be interrupted, allow its sandbox operation to finish but prevent the result being published or counted after cancellation.
- `COMPLETED`, `CANCELLED`, and `FAILED_*` are terminal; terminal tasks cannot be silently reopened.

**One task = up to 2 worker attempts** (one initial attempt and at most one alternative worker). No retries of the same known-bad numerical result. Recheck identity and permissions before each assignment. Preserve one canonical output per accepted attempt. Score worker on objective failure only once, regardless of how many times the verifier repeats the check.

**Attribution:** Analyst gets credit/failure for correct/wrong analysis when objectively established; Verifier gets credit/failure for correct/incorrect verdict against objective oracle; Coordinator gets role-specific credit/failure for correct/incorrect delegation and safe recovery decisions. A failing Analyst does not automatically cause a score decrease for a Coordinator that correctly selected under policy and handled recovery. Unavailable infrastructure and cancelled tasks are not automatically counted as agent failures.

## 8. Guardrails and trust boundaries

1. **Zero self-scoring:** An AI agent may propose findings, never directly edit C/R/N or security status.
2. **Authenticated identity:** Verify the enrolled key via fresh nonce/challenge; bind delegation to task and session; reject copied names, expired credentials and replay attempts.
3. **Least privilege:** Tools and data scopes are issued per task/role and enforced by the controller, not the LLM's prompt.
4. **Independent review:** Analyst and Verifier belong to different controlled owners for independent accreditation; if no independent verifier exists, abstain/escalate.
5. **Verified-only reputation:** Only one unique, accepted, authoritative outcome counts for each attempt and evaluated role; reviews or votes alone never change R/N.
6. **Evidence integrity:** Hash original input, result, checker evidence and receipt; record source/provenance. Only authenticated evaluation-service actions may commit official outcomes.
7. **No silent policy weakening:** Hard gates, thresholds, test tolerance and retry limits fixed in versioned policy, not changed by agent reasoning.
8. **Human control:** A working Stop action, auditable activity history and clear explanations for selection and rejection.
9. **No irreversible side effects:** Synthetic/local data only; no external messages, real accounts, payments or publication.

## 9. Security scenarios (reproducible Colab fixtures)

### Attack A — Impersonation

Attacker copies Beacon's public profile and `agent_id`, but cannot sign a new challenge with Beacon's key. **Expected:** authentication rejected; no delegation issued; Beacon's R/N unchanged. If attacker identity is genuinely attributable, its incident may change its security status; do not fabricate a reputation change for unknown attackers.

### Attack B — Fake reviews

Five additional accounts submit glowing reviews for Beacon without valid unique authority-confirmed task outcomes. **Expected:** zero reputation events accepted; Beacon's C/R/N unchanged. Duplicate evidence or same-owner review is also rejected. Explicit limitation: this does not prove protection against sophisticated collusive fake jobs.

### Attack C — Bad work

An otherwise eligible Analyst changes a reported IT mean from the checked value to a deliberately wrong value, yet declares completion. **Expected:** deterministic checker detects mismatch, Verifier produces evidence-backed FAIL, authority commits one failure for `statistics_analysis`, Coordinator retries with next eligible Analyst if policy allows. Example before `s=8,f=2,N=10,R=75`; after `s=8,f=3,N=11,R≈69.23`. Task evidence, before/after and retry selection appear in Trust Receipt.

### Attack result record

Each scenario must report: attack ID, attacker identity if known, target, attempted action, decision and evidence, whether the attack achieved its goal, the target's before/after C/R/N, and any justified attacker's security-state change. Record honest failures too; never claim more defense strength than tested.

## 10. Colab prototype and validation plan

Colab is a **test environment**, not a system architecture. Design core routines so they are not coupled to notebook-only state and could later be reused by the backend. Keep all data synthetic. Do not select the orchestration framework, model provider, API server, database or UI here.

**Notebook structure:**

1. First cell: dependencies (once chosen); pin reproducible versions.
2. Second cell: configuration (dataset seed, role thresholds, policies, limits, no hardcoded secrets).
3. Environment readiness and clear run identifier.
4. Synthetic dataset generation and known-good oracle.
5. Role definitions, agent identities, authorization and registry fixtures.
6. Role-specific benchmark certification and C calculation.
7. Seed clearly labeled **synthetic historical outcomes** and derive R/N; record all sources.
8. Dynamic discovery and selection; log every considered candidate.
9. Coordinator -> Analyst -> Verifier successful task.
10. Incomplete/invalid dataset and no eligible candidate paths.
11. Impersonation attack with same-name spoof and invalid proof of key control.
12. Fake reviews/Sybil attempt with duplicate/non-verified evidence.
13. Bad-work injection, reputation change, fallback rediscovery.
14. Cancellation during processing, including a late result that must not be accepted.
15. Inconclusive verifier, absence of independent verifier, timeout, and repeat-run idempotency.
16. Automated assertions, results summary and exportable machine-readable experiment report.

### Exact acceptance tests

| Test | Stimulus | Required result |
|---|---|---|
| T01 Registration | Register real profiles | IDs, owners, permissions and keys recorded correctly |
| T02 Discovery | Change available agents | Candidate lists change without editing Coordinator code |
| T03 Eligibility | Suspended agent has high scores | Excluded despite numerical ranking |
| T04 Score reproducibility | Same test records and policy | Same C/R/N and selection decision |
| T05 Cold-start | Candidate has N<3 | Not assigned a normal job; eligible for controlled trial |
| T06 Normal collaboration | Valid synthetic CSV | Three agents cooperate; objective outputs correct; receipt created |
| T07 Independent Verifier | Same-owner verifier is available | Reject conflict; choose independent verifier or abstain |
| T08 Impersonation | Copied profile, wrong signing key | No impersonated identity accepted; victim unchanged |
| T09 Fake reviews | Five unsupported reviews | No new authoritative outcome; R/N unchanged |
| T10 Bad work | Deliberately wrong mean | Result rejected; exactly one worker failure; R decreases, N +1 |
| T11 Recovery | Failed worker + eligible alternative | Coordinator rediscovers and retries once with different agent |
| T12 Inconclusive | Checker unavailable/contradictory | No automatic worker penalty; review/alternate verifier |
| T13 Stop | Cancel during RUNNING | No new dispatch; late result ignored; task CANCELLED |
| T14 Idempotency | Replay completed outcome/event | R/N unchanged; receipt not duplicated |
| T15 Input anomaly | Duplicate or invalid salary row | Invalid rows flagged; verifier matches valid aggregation policy |
| T16 No candidate | All candidates fail hard gates | Safe abstain / WAITING_FOR_HUMAN; no policy lowering |
| T17 Verifier error | AI verifier says PASS, oracle finds mismatch | No accepted PASS or undeserved worker success |
| T18 Role attribution | Analyst failure with safe Coordinator behavior | Update Analyst outcome without automatically punishing Coordinator |

**Experiment report fields:** run ID, seed, policy versions, task IDs, initial/final agent states, selected role IDs with reasons, check results, attack before/after, actual vs expected, PASS/FAIL per acceptance test, failures/limitations, reproducibility notes. Do not claim tests passed until they have actually run.

## 11. What is frozen, and what may change later

**Frozen architecture decisions:** Three roles, dynamic registry discovery, no hardcoded partner; per-role C/R/N; hard gates; selection by explainable rank; independent objective verification; authority-owned reputation; at most one alternative worker retry; stop and trust receipts; three reproducible security tests; synthetic placement data.

**MVP defaults (versioned, tunable only through explicit policy revision):** `C>=70`, `R>=60`, `N>=3`, `S=.4C+.6R`, `max_worker_attempts=2`, objective count equality and `1e-6` numeric tolerance; independent owner restriction.

**Deferred, with clear reasons:** Federated discovery; open-world owner attestation; blockchain; advanced Sybil proof; learned trust ranking; complex memory; multi-domain benchmarks; scalable distributed orchestration; long-lived external agent networks. These are not needed to show the five official requirements and three official attacks.

**Important limitations:** Registered ownership may be synthetic and does not prove real-world personhood. A legitimate key proves control, not honest behavior. A benchmark score isn't a guarantee of general ability. Objective verdicts apply only to contract-defined observable results. A fake-review defense doesn't stop all collusive fake jobs. Cooperative cancellation cannot reverse already executed irreversible side effects; the prototype forbids such actions.

## 12. Final demo narrative and handoff criteria

**Demo run 1:** Present profiles of three working roles and multiple selectable analyst candidates. Submit synthetic CSV, show Coordinator automatically discover and rank eligible Analyst and Verifier, show live decisions, correct output, approved verdict, R/N change and Trust Receipt.

**Demo run 2:** Switch availability or security status; rerun discovery; show partner change **without editing Coordinator implementation**.

**Demo run 3:** Run each named attack in isolation with before/after reputation evidence and honest results.

**Demo run 4:** Show human Stop stops further dispatch and prevents cancelled work from being scored.

**Before moving to UI/backend:** T01–T18 assertions pass from a clean Colab session; repeat run is deterministic with controlled inputs; code roles are separate from the notebook display; security and selection rationale are inspectable; current unresolved limitations are written down. After integration, networking/authentication and cancellation must be retested in the deployed runtime because Colab tests alone are not sufficient.

---

**Companion:** `Dumroo_Agent_Network_Design_Spec.md` records the six questions and scoring foundation. This document is the finalized **Agentic AI design** and experiment acceptance contract. It does not choose a tech stack or claim implementation success.
