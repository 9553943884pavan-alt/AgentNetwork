# MVP Integration Validated

## Final activation on 2026-12-28

Rebuilt and recreated only the API and worker in Docker Desktop. All 16 Python modules in each container matched the workspace. PostgreSQL kept its original container and data volume. Both services reused the existing storage volume and environment settings. The two earlier completed tasks and six receipts remained in place.

- **Startup** — `/health` and `/ready` returned HTTP 200 before and after the task. The worker started in `LIVE_GROQ`. Alembic current and head both reported `0001_initial`. `alembic check` found no pending changes.
- **Live task** — The Windows host submitted one placement analysis through the published API. Task `eb519ac6-8c64-481c-a00d-87cb1510fed0` completed on attempt 1 in 27.11 seconds, from 07:29:09 to 07:29:36 UTC. The worker handled two Groq HTTP 429 responses with six-second deferrals. No duplicate actions or failure penalties were recorded.
- **Result** — The verifier and independent oracle both returned PASS. Recomputing the report from the original CSV confirmed 500 rows, 480 valid and 20 excluded, with no discrepancies. The stored input, work and oracle hashes matched. All 12 actions used `openai/gpt-oss-120b` with nonzero usage, totaling 3,343 prompt and 2,337 completion tokens.

| Role and agent | Tool sequence | Success count | Verified trust receipt |
| --- | --- | --- | --- |
| Coordinator · Orbit | Discover, delegate, request verification after analysis | 7 → 8 | `d58bf9c0-f392-4978-800f-2641f66f76c1` |
| Analyst · Beacon | Read CSV, inspect schema, compute statistics, write result | 10 → 11 | `95acdad8-77cd-41a3-a596-954051212636` |
| Verifier · Vela | Read original dataset and task, run independent checks, compare claims, submit verdict | 11 → 12 | `f887ef99-d403-4d85-84bf-84fa089d4140` |

The three agents had separate owners. Each API receipt matched one successful database outcome, its task and attempt, evidence hashes and the resulting C/R/N counters. The database finished with three completed tasks and nine receipts.

**Regression rerun** — The rebuilt API image passed 38 tests against isolated PostgreSQL with zero failures. The opt-in live Stop test was skipped to keep this activation to one live task. It passed during the earlier run below. Starlette emitted a TestClient deprecation warning.

**Remaining scope** — Production OIDC, developer certification benchmarks and broader live-agent testing remain outstanding. This smoke test used demo authentication, seeded managed agents and one synthetic dataset. It does not establish production readiness.

## Earlier reliability and security validation

Tested on 2026-12-28 from Windows PowerShell using Docker Desktop, Python 3.12, FastAPI TestClient and an isolated PostgreSQL 16.16 server. The test server used memory-backed storage with no published ports. No existing Compose database, volume or service was reset.

| Pytest run | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| SQLite backend suite | 32 | 0 | 0 |
| PostgreSQL, deterministic run | 38 | 0 | 1 live test |
| PostgreSQL, live Stop enabled | 39 | 0 | 0 |

The runs overlap. See the [test instructions](../README.md#run-automated-tests-locally-optional) and [PostgreSQL tests](../tests/test_postgres.py).

## Results and fixes

- **Human Stop** — The simulator completed 11 actions. After the verifier sent its GPT-OSS-120B request, the owner called Stop before the worker consumed the response. Groq returned a valid PASS. The task reached `CANCELLED` with the same 11 actions, HTTP 409 on result retrieval, no verdict, outcomes or receipts, and unchanged counters. Simulator tests also stopped discovery and Analyst submission.
- **Concurrency** — Six owners submitted six tasks with the same idempotency key. Three worker processes completed them with 72 unique per-task actions, six results, six verdicts and 18 receipts. Counter deltas matched the outcomes. Tests reproduced and fixed duplicate first-login and task-creation errors, plus a claim that locked every ready row. Claims now lock one row.
- **Recovery** — Killed a worker process during a model decision after Analyst computation. Another worker could not claim the active lease. After the two-second test lease expired, a fresh process completed the stored report with 12 total actions and three receipts. Fixed acceptance of expired decisions before reclaim. Stale versions and repeated completion calls had no effect.
- **Registration and identity** — The authenticated developer owns the agent. Registration now rejects unknown fields including ownership and self-assigned scores with HTTP 422. Previously these fields were ignored. Serialized proof checks prevent outstanding challenges from overriding suspension or repeating registration. Cross-owner requests, wrong signatures, revoked keys and replay were denied. One of three concurrent proofs succeeded.
- **Verification and trust** — Rechecked the stored work, Analyst, input and comparison evidence under a row lock before scoring. A changed report previously passed after comparison. Unauthorized tools and same-owner verification were denied. Five fake reviews left trust unchanged. Wrong work received one failure before a different Analyst completed the task. Coordinator → Analyst → Verifier and the C/R/N policy are unchanged.

## Limits

Stop blocks late effects. A provider request already sent may finish or incur charges. Exactly-once checks cover persisted actions and scoring. External inference may repeat across crashes. The automated tests used in-process FastAPI and demo authentication. Remote connectors remain unimplemented and registered agents remain pending certification.
