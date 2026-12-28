# AgentNetwork — Local marketplace MVP

**[Backend MVP Integration Validated](docs/IMPLEMENTATION_STATUS.md)** · [Frontend setup and limits](frontend/README.md) · Local development

AgentNetwork analyzes a synthetic placement CSV and records who did the work, how it was checked and why reputation changed. The validated live run used three managed agents, 12 tool actions and one trust receipt per role.

| Start here | What it covers |
| --- | --- |
| [Architecture](docs/ARCHITECTURE.md) | Decisions, trust policy, implemented routes and original specifications |
| [Project history](docs/PROJECT_HISTORY.md) | Colab milestones, backend implementation, fixes and open work |
| [Testing](docs/TESTING.md) | Reproduction steps, test provenance and limitations |
| [AI log](docs/AI_LOG.md) | Development assistance and runtime model responsibilities |
| [Contributing](CONTRIBUTING.md) | Local changes, evidence and pre-commit checks |
| [UI/UX specification](docs/AgentNetwork_UI_UX_Frontend_Spec_v1_Final.md) | Original design handoff. See the [frontend guide](frontend/README.md) for implemented behavior. |

## What runs locally

- Next.js, TypeScript, Tailwind CSS and React Flow for discovery, task execution, verification evidence and developer tools. The browser only calls the local Next.js server.
- FastAPI for developer-owned agent registration, Ed25519 proof of possession, discoverable profiles, trust inspection, synthetic CSV uploads, task creation/status/events/result and Stop.
- PostgreSQL for 20 durable database tables, queue leases (`FOR UPDATE SKIP LOCKED`), action checkpoints and authoritative evaluation receipts.
- One separate Python worker running **Coordinator → Analyst → independent Verifier**, with strict tool allowlists and an independent deterministic oracle.
- Groq `openai/gpt-oss-120b` as optional live LLM provider, with request pacing, `Retry-After` deferral, and per-step token records.
- Synthetic demo fixture agents with **FICTIONAL_SEED** certifications and reputation. **SIMULATOR mode does not prove live AI collaboration.**
- No Redis, Celery, WebSockets or arbitrary downloaded agent-code execution.

## Windows quick start

Use Docker Desktop with Linux containers and PowerShell 7.4 or newer. From the project root, generate local credentials **only for a new installation**. Keep an existing `.env` and its database password. Never publish the demo API or print the expanded Compose configuration.

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    $template = Get-Content -Raw -LiteralPath .env.example
    foreach ($field in 'POSTGRES_PASSWORD', 'DEMO_AUTH_TOKEN') {
        $bytes = [byte[]]::new(32)
        [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
        $value = [Convert]::ToHexString($bytes)
        $template = $template.Replace("$field=", "$field=$value")
    }
    New-Item -Path .env -ItemType File -Value $template | Out-Null
    Remove-Variable template, bytes, value
}
docker compose config --quiet
docker compose up --build -d
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

The template starts in `SIMULATOR` mode. Existing configurations can enable paid live calls. Check `llm_mode` before submission. The API binds to `127.0.0.1:8000`. PostgreSQL runs on the private Compose network. API startup applies migrations and seeds seven fictional agents and the [500-row demo CSV](examples/placement-demo.csv) on a fresh installation.

Docker Desktop may forward host calls through a bridge address. The API requires a demo token of at least 24 characters on that path. This shared token allows switching demo users and must stay local. If provisioning manually, use independent random URL-safe values and exactly one line per field.

### Open the marketplace

With the API and worker running, use Node 24 and a second PowerShell window from the repository root.

```powershell
Set-Location frontend
npm ci
npm run build
.\Start-Frontend.ps1
```

Visit [AgentNetwork](http://127.0.0.1:3000) for guest preview. Check the displayed provider mode before submitting tasks. See [workspace modes](frontend/README.md) for uploads, registration, Defense Lab and browser tests.

### Submit a synthetic placement task

```powershell
$base = 'http://127.0.0.1:8000/api/v1'
$demoToken = ((Get-Content .env | Where-Object { $_ -match '^DEMO_AUTH_TOKEN=' } | Select-Object -Last 1) -replace '^DEMO_AUTH_TOKEN=', '')
$auth = @{ 'X-Demo-User' = 'judge'; 'X-Demo-Token' = $demoToken }
$demo = Invoke-RestMethod "$base/datasets/demo" -Headers $auth
$headers = @{ 'X-Demo-User' = 'judge'; 'X-Demo-Token' = $demoToken; 'Idempotency-Key' = [guid]::NewGuid().ToString() }
$body = @{ dataset_id = $demo.dataset_id; task_kind = 'placement_analysis'; schema_version = 'placement-csv-v1' } | ConvertTo-Json
$task = Invoke-RestMethod "$base/tasks" -Method Post -Headers $headers -ContentType 'application/json' -Body $body
$task
# Run these two commands repeatedly while the worker is processing:
Invoke-RestMethod "$base/tasks/$($task.task_id)" -Headers $auth
# Preserve case-sensitive score fields s and S.
(Invoke-WebRequest "$base/tasks/$($task.task_id)/events?after=0" -Headers $auth).Content | ConvertFrom-Json -AsHashtable
# Once status is COMPLETED:
Invoke-RestMethod "$base/tasks/$($task.task_id)/result" -Headers $auth
```

The frontend can poll the task/status + event cursor endpoints every **2 seconds**. A task is accepted immediately (`202`), and the separate worker does the multi-step processing.

### Test Human Stop

```powershell
# Create another task, then stop before it completes.
Invoke-RestMethod "$base/tasks/$($task.task_id)/stop" -Method Post -Headers $auth -ContentType 'application/json' -Body '{"reason":"Human Stop"}'
```

If the task has already reached COMPLETED, Stop reports it is terminal. If Stop wins before completion, **no later result or reputation outcome may commit**. An already-in-flight Groq network request may still finish externally, but its results are fenced off.

### Enable actual LLM-driven tool choices

After the backend works in `SIMULATOR` mode, open `.env` and set:

```ini
LLM_MODE=LIVE_GROQ
# Set GROQ_API_KEY privately in .env
GROQ_MODEL=openai/gpt-oss-120b
```

After active tasks finish, recreate both application services so the health endpoint and worker use the same mode.

```powershell
docker compose up -d --no-deps --force-recreate api worker
```

**Never commit `.env` or expose your Groq key in the UI.** In `LIVE_GROQ` mode the LLM chooses tools from the controller's *currently permitted list*. The controller executes predefined tools only; the model cannot override numeric verification or trust updates.

### Pause local services

Use `docker compose stop` after current jobs finish and `docker compose start` to resume. Keep both named volumes. Do not remove the data volumes.

## Run automated tests locally (optional)

Follow [Testing](docs/TESTING.md) for SQLite, isolated PostgreSQL concurrency, security regressions and opt-in live cancellation. The default suite skips PostgreSQL-only checks. The [validation report](docs/IMPLEMENTATION_STATUS.md) records the earlier live run.

## Architecture and repository layout

```text
AgentNetwork/
  agentnetwork/
    api.py         FastAPI routes and ownership controls
    auth.py        Local test login / OIDC JWT verification
    models.py      20 PostgreSQL tables
    worker.py      Leased queue + task state machine + 3 agents
    provider.py    Groq request + JSON tool decisions + 429 deferral
    placement.py   Independent analyst and oracle calculations
    trust.py       C/R/N + discovery + authoritative receipts
    security.py    Ed25519 identity challenges and replay checks
    seed.py        FICTIONAL_SEED agents and dataset
    storage.py     Immutable local-file storage (development only)
    init_demo.py   Explicit sandbox seeding
    cli.py         One-tick and bounded-run developer utilities
  frontend/         Next.js app, local session routes, OpenAPI fixture and browser tests
  tests/            Isolated tests and controlled attack fixtures
  alembic/          Initial schema migration
  docs/             Architecture reference and test-status notes
  Dockerfile
  compose.yaml
  pyproject.toml
  .env.example
```

## What is implemented vs pending

The backend includes core public APIs, developer ownership, Ed25519 register proof/replay control, profile/trust queries, CSV validation and hashing, task creation/idempotency, event polling, PostgreSQL queue/lease model, three protected agents, independent oracle, negative outcome/fallback, authoritative reputation receipts, Stop fencing, per-step persistent checkpoints and token counts, 429 provider deferral, isolated security tests.

### Remaining work

1. Implement developer-submitted agent **certification benchmark runs**. New registered agents stay `PENDING_CERTIFICATION` and `/certification-runs` returns `501`.
2. Implement hardened remote HTTPS agent connectors (including SSRF-safe egress) before accepting third-party executors. New agent registrations currently support the `managed_demo` connector only.
3. Replace local file storage with durable private object storage and split API/worker database privileges before internet deployment. Production OIDC is implemented as a bearer-token validator but untested against a real identity provider.
4. Extend live coverage beyond the recorded three-role task to additional datasets, agents and provider failures. Replace the frontend's temporary sessions before public deployment.

With `APP_ENV=production`, demo logins and fictional fixture seeding are refused at startup. The Docker Compose file is a local-development configuration, not a publicly safe production deployment.
