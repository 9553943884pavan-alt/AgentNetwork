# Backend architecture

A user submits a placement CSV and receives a verified report with trust receipts. FastAPI owns the HTTP boundary. A separate worker owns the task lifecycle. The language model selects an available tool while Python implements the tool and enforces its permissions.

```mermaid
flowchart LR
  Client -->|submit, poll, stop| API[FastAPI]
  API -->|tasks and ownership| DB[(PostgreSQL)]
  API -->|CSV| Store[Private local storage]
  Worker -->|lease, checkpoint, events| DB
  Worker -->|read and verify hash| Store
  Worker --> C[Coordinator]
  C -->|delegate| A[Analyst]
  A -->|work result| V[Verifier]
  O[Independent oracle] --> V
  V --> E[Evaluation Authority]
  E -->|outcomes, counters, receipts| DB
```

## Decisions and tradeoffs

| Decision | Reason and consequence |
| --- | --- |
| PostgreSQL queue and records | One transaction commits a step and its evidence. Claiming one ready row with `FOR UPDATE SKIP LOCKED` lets other workers progress. |
| Short transactions around model calls | A slow request releases the task row so Stop can commit. A worker must recheck the lease owner, version, expiry, cancellation generation and current plan before acting. |
| Separate Analyst and Verifier owners | Selection excludes conflicted verifiers. Verification rechecks the owners. The Analyst uses pandas and the independent oracle uses the standard library. |
| Private files plus database references | PostgreSQL stores a UUID object reference and SHA-256. The worker checks the original bytes. A restore needs both `pg_data` and `shared_files`. |
| Polling and an ordered event cursor | Clients can resume with `after` and `next_cursor`. A result stays unavailable until verified completion. |

## Implemented HTTP contract

See [routes and request models](../agentnetwork/api.py) and the running service's [OpenAPI document](http://127.0.0.1:8000/openapi.json). The table uses paths relative to `/api/v1`. Unprefixed `GET /health` reports API mode and `GET /ready` checks database access.

| Method | Paths | Behavior |
| --- | --- | --- |
| GET | `/auth/me`, `/agents`, `/agents/{id}`, `/agents/{id}/trust` | Current developer, authenticated directory, profiles and skill trust |
| POST | `/agents`, `/agents/{id}/challenges`, `/agents/{id}/proofs` | Bind ownership to the signed-in developer. Sign the returned challenge using Ed25519 over [canonical JSON](../agentnetwork/security.py). Successful proof leads to `PENDING_CERTIFICATION`. |
| POST | `/agents/{id}/certification-runs`, `/agents/{id}/reviews` | Certification returns 501. Reviews remain unverified and have no scoring effect. |
| GET / POST | `GET /datasets/demo`, `POST /datasets` | Fetch demo metadata or upload a private CSV as multipart field `file`. |
| POST | `/tasks` | Requires `Idempotency-Key` and `dataset_id`. Defaults to `placement_analysis` and `placement-csv-v1`. Same owner, key and request return the same task. A different valid request with that key returns 409. |
| GET | `/tasks/{id}`, `/tasks/{id}/events`, `/tasks/{id}/result` | Owner-only status, timeline and result. A result includes the report, dataset digest, verification status and receipt IDs. |
| POST | `/tasks/{id}/stop` | The owner may supply a reason. Returns 202 for a cancellation request or 200 if already terminal. |

## Execution and trust

1. [The worker](../agentnetwork/worker.py) validates the dataset. The Coordinator requests discovery and delegates to the selected Analyst and independent Verifier.
2. [Selection](../agentnetwork/trust.py) requires an active, available and certified matching skill with compatible input and a managed connector. For each skill version, `C` is benchmark competence, `R = 100(s+1)/(s+f+2)` and `N = s+f`. Here `s` and `f` count accepted successes and failures. Minimums are 70, 60 and 3 respectively. Rank by `0.40C + 0.60R`, then higher C, then stable agent ID.
3. The Analyst reads and inspects the data, computes statistics and submits a structured report. The Coordinator requests verification. The Verifier checks the original task and data, runs the [independent computation](../agentnetwork/placement.py), compares claims and submits a verdict.
4. Agreement on PASS commits the report, outcomes and receipts. Wrong work confirmed by both checks counts one Analyst failure and allows at most one different Analyst. Disagreement goes to human review. A model response alone cannot award trust.
5. Stop invalidates the outstanding lease. A response arriving after Stop cannot publish work or update counters. The worker can reclaim expired leases using saved checkpoints. External calls may still complete, incur charges or repeat after a crash.

## Design archive

Read the original [agentic design](Agentic_Architecture_v1.md), [security specification](Security_Architecture_v1.md) and [backend and database design](Backend_Architecture_v1_Final.md) for rationale, proposed messages, threat models and acceptance criteria. Their status labels describe the design phase. The [implementation report](IMPLEMENTATION_STATUS.md) records observed behavior. Production database privilege separation, remote executors and certification trials remain future work.
