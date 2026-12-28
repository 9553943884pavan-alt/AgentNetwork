# Testing and evidence

## How to interpret the numbers

Each row describes a separate run. The PostgreSQL runs include shared backend tests. Do not add their totals.

| Evidence | Result | Provenance |
| --- | --- | --- |
| [Colab v5](COLAB_V5_SUMMARY.md) | 18/18 agentic, 15/15 security, 10 gates passed | Reported by the matching exported summaries. No notebook execution during import. |
| [Early console summary](local_test_results.txt) | 20 passed | Historical output only. No exact revision or database recorded. |
| Original backend baseline | 22 passed on SQLite and 22 on PostgreSQL | Executed before the expanded regression suite. |
| [Reliability validation](IMPLEMENTATION_STATUS.md) | SQLite 32 passed. PostgreSQL 38 passed and 1 opt-in skip. With live Stop enabled, 39 passed. | Earlier isolated Docker Desktop runs with PostgreSQL 16.16 and FastAPI TestClient. |
| [Activation](IMPLEMENTATION_STATUS.md) | 38 passed and 1 live Stop skip. One additional live HTTP task completed. | Earlier rebuilt application image and separate end-to-end smoke test. |
| Repository import, 2026-12-28 | **32 passed, 0 failed** in `tests/test_backend.py`. One Starlette TestClient deprecation warning. | Fresh Windows Python 3.12.10 environment, SQLite and controlled model responses. PostgreSQL and live calls were deliberately left idle. |
| Clean staged export, 2026-12-28 | **32 passed, 7 skipped, 0 failed** with the same warning. | Full pytest discovery without the local `.env`. Six PostgreSQL-only cases and the live Stop case skipped. |

The clean export generated an OpenAPI schema with 17 paths and 18 operations. Alembic reported the code head as `0001_initial`. Compose configuration validation succeeded using freshly generated test settings. These import checks did not start containers, connect to the running database or submit a live task.

## Local simulator

From the repository root in PowerShell, use a new shell with no test database or live opt-in variables set. The application reads local settings at import. Keep private configuration out of logs.

```powershell
py -3.12 -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -e ".[test]"
& $python -m pytest -q tests/test_backend.py
```

The [sample](../examples/placement-demo.csv) must match `demo_csv()` byte for byte. The independent calculations should agree on 500 raw, 480 valid and 20 excluded rows. All identifiers are synthetic. Keep LF line endings.

For individual security checks, run these selectors with the same interpreter.

```powershell
& $python -m pytest -q tests/test_backend.py::test_register_agent_ed25519_and_replay
& $python -m pytest -q tests/test_backend.py::test_fake_review_no_score_change
& $python -m pytest -q tests/test_backend.py::test_bad_work_rejected_and_atlas_fallback
& $python -m pytest -q tests/test_backend.py::test_verdict_rechecks_delegation_and_evidence
```

## PostgreSQL integration

Use a disposable PostgreSQL database. Supply `TEST_POSTGRES_URL` privately in the process environment with the `postgresql+psycopg` driver. Keep it separate from the running application database. The role must be able to create schemas. [The fixture](../tests/conftest.py) creates a random schema per test, sets its search path, seeds fictional records and drops that schema during teardown. It creates tables from model metadata. Alembic deployment is checked separately.

```powershell
if (-not $env:TEST_POSTGRES_URL) { throw 'Dedicated test database required' }
if ($env:RUN_LIVE_STOP -eq '1') { throw 'Disable live calls for this run' }
& $python -m pytest -q
```

The [process tests](../tests/test_postgres.py) race account creation and idempotent submissions, submit six tasks under six owners, synchronize three workers and kill a separate worker during a decision. Verify one attempt per successful task, 12 unique actions, contiguous events, one verdict, three receipts and matching counter changes. SQLite alone cannot exercise PostgreSQL row locks.

## Optional live checks

With the dedicated PostgreSQL URL configured and a Groq key supplied privately, the following test makes a real, potentially billable verifier request. It stops the task after sending the request body and checks that the late response has no scoring effect.

```powershell
$env:RUN_LIVE_STOP = '1'
try {
    & $python -m pytest -q tests/test_postgres.py::test_stop_during_live_groq_verdict
} finally {
    Remove-Item Env:RUN_LIVE_STOP -ErrorAction SilentlyContinue
}
```

For a full service smoke test, follow the [README](../README.md). Check `/health`, `/ready`, the worker mode and `alembic current` against `alembic heads`. Submit one fresh idempotency key and reuse it for network retries. Inspect the ordered events and the final report. Confirm the actual model on all actions, distinct Analyst and Verifier owners, matching oracle and verifier verdicts and one receipt for each accepted role. This changes persistent task and reputation records. Never use a real user CSV for smoke tests.

## Frontend MVP · 28 Dec 2026

- The production build, ESLint and strict TypeScript passed. Node passed five unit and contract checks. The final Chromium run passed all 12 Playwright cases with no skips. Earlier runs caught ambiguous test locators and a module-mode mismatch during setup. The full suite was rerun after correction.
- Browser tests used a separate FastAPI server, TaskWorker and temporary SQLite database in SIMULATOR mode. They covered both input paths, verification and receipts, mobile Stop, unauthorized access, duplicate submission, real Ed25519 proof and three operator-only scenario runs. They also exercised loading, offline evidence, retry and empty search.
- Automated axe checks covered marketplace, graph, list and result views. Marketplace overflow checks covered widths 320, 390, 640, 768, 1280 and 1600. These checks do not establish full WCAG conformance or cross-browser compatibility.
- Independent backend reruns passed 32 SQLite checks and 38 tests on a separate temporary PostgreSQL 16 container. The opt-in Groq Stop test was skipped. Both runs emitted the existing Starlette TestClient warning. No new paid inference or migration was performed.

## PR #1 review · 28 Dec 2026

The final production build, ESLint and strict TypeScript checks passed. Node passed 5/5 checks and Chromium passed 15/15 [Playwright cases](../frontend/tests/browser.spec.ts) in one run. Earlier runs caught a session initialization race in the test, an ambiguous alert selector, a page setup timeout and an expiry issue with the browser clock eight hours ahead. The UI now uses the server's remaining duration for its timer.

| Review | Observed result |
| --- | --- |
| Authorization | Guest upload, registration and lab requests denied. Developer CSV and offline proof succeeded under the developer role. A normal Next server configured as operator returned guest. Role claims in headers, JSON and query parameters did not grant access. |
| Defense Lab | The dedicated loopback server rejected changed Host and forwarding headers with 403. Unknown scenario rejected. All three fixed simulator regressions ran successfully. This requires a trusted local machine. |
| Session boundaries | A different session could not read task events or results, stop the task or challenge another owner's agent. The directory and selection event omitted the other developer's pending identity. |
| Expiry and restart | Simulated eight-hour expiry, reload and cookie loss passed. In a separate manual process check, restarting Next during a simulator task returned 401 for the previous cookie. The new owner had empty history and received 404 for the old task. |
| Execution | Real FastAPI and TaskWorker with disposable SQLite and SIMULATOR completed sample and uploaded analyses. Mobile Human Stop reached CANCELLED. Poll counts stayed fixed beyond a two-second interval after completion and cancellation. |
| Evidence | Demo score and recording labels were visible. The result displayed both PASS verdicts and three receipt IDs. Keyboard copy matched the displayed ID. A missing clipboard prompted manual copy. No detailed receipt verification is available. |
| Accessibility | Keyboard navigation, six viewport widths, mobile menu and graph list passed. Selected desktop and mobile views passed automated axe checks. Other browsers and a full WCAG audit remain untested. |

Backend reruns passed 32 SQLite tests and 38 tests with isolated PostgreSQL 16. The paid Groq test was skipped. Both runs emitted the existing Starlette TestClient deprecation warning. The running Compose services were left in place.

See [reproduction steps](../frontend/README.md) and screenshots from the review run.

[Marketplace](screenshots/marketplace.png) · [Mobile](screenshots/mobile.png) · [Network](screenshots/network.png) · [Mission Control](screenshots/mission.png) · [Results](screenshots/results.png) · [Defense Lab](screenshots/defense.png)
