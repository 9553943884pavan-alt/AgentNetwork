# AgentNetwork frontend engineering and operations guide

The website is a local Next.js application for inspecting agent selection, starting placement analyses and following the evidence behind each result. It needs a running FastAPI service for an interactive workspace. **Use synthetic data and check the worker mode before submitting work.** The Guest role can start a paid request if the backend uses `LIVE_GROQ`.

[Project overview](../README.md) · [Judge Demo Guide](../docs/JUDGE_DEMO_GUIDE.md) · [Backend architecture](../docs/ARCHITECTURE.md) · [Original design](../docs/AgentNetwork_UI_UX_Frontend_Spec_v1_Final.md)

| I need to… | Start here |
| --- | --- |
| Start or diagnose a workstation | [Run on Windows](#run-on-windows) · [Permissions](#authentication-sessions-and-permissions) · [Troubleshooting](#troubleshooting) |
| Find the code behind a screen | [Folder map](#frontend-folder-architecture) · [Page reference](#pages-and-routing) · [Feature workflows](#feature-by-feature-implementation) |
| Trace a request or a task | [API mapping](#requests-and-evidence) · [State and polling](#state-management-and-data-fetching) · [Graph](#interactive-agent-graph) |
| Review or extend the demo | [Lab isolation](#defense-lab-security) · [Design system](#uiux-design-system) · [Checks](#checks) · [Deployment limits](#security-deployment-and-limitations) · [Contributing](#contribution-and-extension-guide) |

## Frontend architecture overview

App Router keeps URL entry points, a shared layout and same-origin HTTP handlers in one application. The layout can keep the navigation and query cache mounted across client transitions. Server page wrappers resolve route parameters, while client components own browser APIs, forms and interactive graphs. The server-side route handler can add the demo credential without sending it to client JavaScript.

```mermaid
flowchart TB
    Browser["Browser · React, query cache and React Flow"]
    Next["Next.js · App Router and local API handlers"]
    API["FastAPI · identity, datasets and tasks"]
    PG[("PostgreSQL · tasks, events and outcomes")]
    Files[("Shared private CSV files")]
    Worker["Python worker · leased steps, tools and evaluation"]
    Sim["Deterministic simulator"]
    Groq["Groq · live mode only"]
    Lab["Operator only · fixed pytest and temporary SQLite"]
    Browser <-->|"Pages and same-origin /api requests"| Next
    Next <-->|"Loopback HTTP with server credentials"| API
    Next -->|"Local lab requests"| Lab
    API <--> PG
    API --> Files
    Worker <-->|"Claim work and commit progress"| PG
    Files --> Worker
    Worker <-->|"SIMULATOR"| Sim
    Worker <-->|"LIVE_GROQ tool decisions"| Groq
```

**Follow a request across four boundaries.**

1. The browser renders the shell and calls [`request<T>`](lib/client.tsx) with a relative route. It receives session metadata and application data.
2. The [Next.js handler](app/api/%5B...path%5D/route.ts) acts as a backend for the frontend (BFF). It checks requests, scopes them to an in-memory session and constructs specific upstream calls. History is local. Lab runs use a separate process.
3. [FastAPI](../agentnetwork/api.py) resolves the demo identity, checks ownership, stores uploads, creates tasks and accepts Stop requests. PostgreSQL holds durable records. Both the API and worker mount the same file volume.
4. The [worker](../agentnetwork/worker.py) claims work from PostgreSQL and checks permissions before applying decisions. The backend owns [selection and reputation](../agentnetwork/trust.py), numerical verification, outcomes and receipts. [Provider calls](../agentnetwork/provider.py) belong to worker steps. Browsing a profile or polling a task does not call Groq.

The UI may display historical evidence or the latest cached response. A green badge, graph edge or client role label cannot grant authority or change an outcome.

## Technology and dependencies

These are the exact direct dependency versions resolved in [package-lock.json](package-lock.json). [package.json](package.json) declares compatible ranges and the scripts. Use `npm ci` for a reproducible installation.

| Package | Locked version | Responsibility |
| --- | --- | --- |
| `next` | 16.5.3 | App Router, server handlers, bundling and local server |
| `react`, `react-dom` | 19.3.1 each | Components, hooks, context and DOM rendering |
| `typescript` | 5.9.3 | Strict type checking, ES2022 target, no compiler output |
| `@types/node`, `@types/react`, `@types/react-dom` | 24.19.5, 19.3.4, 19.3.0 | Runtime and JSX declarations |
| `tailwindcss`, `@tailwindcss/postcss`, `postcss` | 4.3.5, 4.3.5, 8.5.35 | Utility CSS and build-time processing |
| `@fontsource-variable/inter`, `lucide-react` | 6.0.1, 1.96.0 | Bundled typography and interface icons |
| `@xyflow/react` | 13.1.0 | React Flow canvas, handles, controls and directed edges |
| `@tanstack/react-query` | 5.109.0 | Server data cache, polling, mutations and invalidation |
| `zod` | 4.6.7 | BFF input validation. Forms use React state, HTML constraints and `FormData` without a form library. |
| `openapi-typescript` | 7.13.0 | Generates declarations from the pinned FastAPI schema |
| `eslint`, `eslint-config-next`, `prettier` | 9.39.5, 16.5.3, 3.10.3 | Lint rules and formatting tools. There is no npm format script. |
| `@playwright/test`, `@axe-core/playwright` | 1.66.1, 4.14.1 | Chromium journeys and targeted accessibility scans |

Unit tests use Node's built-in `node:test` and `node:assert/strict`. The separate simulator and Defense Lab require Python backend dependencies.

## Prerequisites, installation and development

### Run on Windows

Use **Node.js 24** with npm, **PowerShell 7.4+** and Docker Desktop with Linux containers and Compose. These are the project's workstation targets. The package does not declare a Node `engines` constraint. Use Git to [clone the public repository over HTTPS](../README.md#windows-quick-start) without signing in. Host Python is optional for normal browsing, uploads and tasks. Use Python 3.12 for the lab and browser suite.

**Root terminal.** Start from the repository root. First-time users should follow [the private environment setup](../docs/JUDGE_DEMO_GUIDE.md#32-create-private-local-settings) to generate a root `.env` from [the template](../.env.example). Keep the original file and database password on an existing installation. Avoid printing expanded Compose configuration.

```powershell
$PSVersionTable.PSVersion
node -v
npm -v
docker info --format '{{.OSType}}'
docker compose config --quiet
```

Expect PowerShell 7.4 or newer, Node `v24.x`, a version for npm, `linux` and no Compose validation error. On a new installation start [the backend stack](../compose.yaml) with the following command. Skip it if the stack is already running.

```powershell
docker compose up --build -d
```

Check the services before opening the site.

```powershell
docker compose ps -a
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
docker compose exec -T worker printenv LLM_MODE
```

Look for healthy PostgreSQL 16 and running API and worker containers. Only PostgreSQL has a Compose health check. The API runs migrations and initializes demo data on startup. Health returns `alive` and `llm_mode`. Readiness returns `ready` after a database query. **Confirm both the API and worker say `SIMULATOR` for cost-free tasks.** If either says `LIVE_GROQ`, follow the [provider switch instructions](../README.md#switching-providers) when the installation is idle. The mode label reflects the API at session initialization. After a provider change, check both processes again and reload the page.

**Frontend terminal.** In another PowerShell window at the root, run these commands in order. Keep this window open while using the app.

```powershell
Set-Location .\frontend
npm ci
npm run build
.\Start-Frontend.ps1
```

`npm ci` replaces this directory's dependency installation using the lockfile. The build compiles and type-checks the site in `.next`. The [launcher](Start-Frontend.ps1) runs the built app as Guest by default. Open [127.0.0.1:3000](http://127.0.0.1:3000). Expect the Marketplace, role and provider label. On narrow screens see Settings for the mode. Complete or stop pending work before pressing **Ctrl+C** to end the foreground process. A frontend-only restart needs no migration or database reset.

### Configuration and day-to-day development

| Setting | Source and effect |
| --- | --- |
| `APP_ENV=development`, `ALLOW_DEMO_AUTH=true`, `DEMO_SEED=true` | Backend demo settings in the root file. Keep these out of any production environment. |
| `POSTGRES_PASSWORD`, `GROQ_API_KEY`, `LLM_MODE` | Backend configuration. Leave the Groq key blank in the simulator. The browser cannot switch providers. |
| `DEMO_AUTH_TOKEN` | Shared local API credential. Launcher prefers an existing process value, otherwise requires exactly one unquoted `DEMO_AUTH_TOKEN=` line in `../.env` and at least 24 characters. It restores the previous process value on exit. |
| `AN_ROLE` | Server process role, set and restored by the launcher. See [role rules](#authentication-sessions-and-permissions). |
| `AN_API_PORT` | BFF uses loopback port 8000 by default. The launcher rejects other values. The browser suite sets 8124 on its own processes. |
| `LAB_PYTHON` | Absolute path to the trusted test interpreter, required for Operator and Playwright. |

**Hot reload.** `npm run dev` binds Next.js to `127.0.0.1` and bypasses the PowerShell launcher. It does not load the repository-root token automatically. Stop any frontend using this checkout, use a fresh PowerShell window in `frontend` and run this Guest-only example. Never pass secrets as command-line arguments or `NEXT_PUBLIC_*` variables.

```powershell
$lines = @(Get-Content -LiteralPath ..\.env | Where-Object { $_ -match '^DEMO_AUTH_TOKEN=' })
if ($lines.Count -ne 1) { throw 'Expected one demo token setting.' }
$token = $lines[0].Substring('DEMO_AUTH_TOKEN='.Length)
if ($token.Length -lt 24) { throw 'Demo authentication is not configured.' }
try {
    $env:DEMO_AUTH_TOKEN = $token
    $env:AN_ROLE = 'guest'
    npm run dev
} finally {
    Remove-Item Env:DEMO_AUTH_TOKEN, Env:AN_ROLE -ErrorAction SilentlyContinue
    Remove-Variable token, lines
}
```

Use a fresh shell because the example clears its temporary variables on exit. For a release-like check, stop dev, run `npm run build` and use the launcher. `npm run start` alone runs `next start -H 127.0.0.1` and also needs server credentials. An optimized Next.js build still uses local demo authentication.

## Frontend folder architecture

All paths below are relative to `frontend/`. [TypeScript configuration](tsconfig.json) maps `@/*` to this directory.

| Location | What belongs here |
| --- | --- |
| [app/layout.tsx](app/layout.tsx), [app/](app/) | Shared metadata, Inter, React Flow CSS and global styles, then `Shell` around page children. URL directories supply `page.tsx`. |
| [`app/api/[...path]/route.ts`](app/api/%5B...path%5D/route.ts) | Catch-all GET and POST handler, session map, authorization, input checks and FastAPI adapter |
| [components/shell.tsx](components/shell.tsx), [lib/client.tsx](lib/client.tsx) | Navigation, workspace bootstrap and context, HTTP helper, alerts, headings, status badges and copyable receipt IDs |
| [components/market.tsx](components/market.tsx), [components/marks.tsx](components/marks.tsx) | Cards, score policy, search, comparison, profile tabs and inline SVG artwork |
| [components/network.tsx](components/network.tsx), [lib/recorded-selection.json](lib/recorded-selection.json) | React Flow, equivalent list, selection inspector and historical candidate event |
| [components/tasks.tsx](components/tasks.tsx), [lib/task.ts](lib/task.ts) | Timeline, Stop dialog, result and history views, task and result queries |
| [components/registration.tsx](components/registration.tsx), [lib/lab.ts](lib/lab.ts) | Registration and proof UI, plus a separate server-only test runner. Never import the runner into a client component. |
| [lib/domain.ts](lib/domain.ts), [lib/openapi.d.ts](lib/openapi.d.ts) | Handwritten response types and domain helpers, plus generated OpenAPI declarations |
| [app/globals.css](app/globals.css), [postcss.config.mjs](postcss.config.mjs) | Design tokens, component selectors, responsive rules and Tailwind processing. There is no tracked `public/` directory. Documentation images live in [docs/screenshots](../docs/screenshots/). |
| [tests/](tests/), [playwright.config.ts](playwright.config.ts) | Unit cases, browser journeys, simulator bootstrap and API snapshot |
| [Start-Frontend.ps1](Start-Frontend.ps1), [local-operator.mjs](local-operator.mjs), [next.config.ts](next.config.ts), [eslint.config.mjs](eslint.config.mjs) | Startup, restricted listener, HTTP headers and lint configuration |

## Pages and routing

All pages share the session bootstrap described below. **All** means a valid Guest, Developer or Operator session. **D/O** means Developer or Operator. An ID in a URL is never proof of access. The API column uses FastAPI paths relative to `/api/v1`. **Directory** means the combined directory reads in the [endpoint map](#requests-and-evidence). **Timeline** means task status and events.

| URL and source | Purpose and main components | Role | Backend reads or actions | State and failure behavior |
| --- | --- | --- | --- | --- |
| [`/`](app/page.tsx) | Marketplace · `Home`, `Card`, `Policy` | All | Directory | Fixture cards load separately from recorded preview. Retry on failure, explicit no-featured-agents message. |
| [`/agents`](app/agents/page.tsx) | Search and compare · `Directory` | All | Directory | `?skill=` seeds local search. Skeleton, retry, no matches and clear filters. |
| [`/agents/[id]`](app/agents/%5Bid%5D/page.tsx) | `Profile`, `Metrics`, `Receipts` | All | Directory | Lookup by ID in cached list, local tab state. Missing entry links back to directory. |
| [`/network`](app/network/page.tsx) | `Explorer`, `Network`, `Selection` | All | Directory, local history, optional Timeline | Defaults to recorded data. Selected task can load, fail or await assignment. |
| [`/tasks/new`](app/tasks/new/page.tsx) | `NewTask` input and launch wizard | All, upload D/O | `GET /datasets/demo`, `POST /datasets`, `POST /tasks` | Local step, file and launch key. Invalid file, pending submission, validation and launch errors. |
| [`/tasks/[id]`](app/tasks/%5Bid%5D/page.tsx) | Mission Control · `Mission`, `Activity`, `Stop` | All, own task | Timeline, Directory, Stop, result on completion | Needs session history. Shows loading, unavailable or disconnected state and last data when cached. |
| [`/tasks/[id]/result`](app/tasks/%5Bid%5D/result/page.tsx) | `Mission` with `result`, `Receipts` | All, own task | Timeline, `GET /tasks/{id}/result`, Stop while allowed | Unavailable before completion, preparing or retry on fetch error. Verification label is gated. |
| [`/tasks`](app/tasks/page.tsx) | `History` and `HistoryRow` | All | Local history, Directory, task status and completed results | Temporary entries, ID filter, first-task link, per-row retry. |
| [`/defense`](app/defense/page.tsx) | `Defense` and `Scenario` cards | All read, Operator runs | Local lab only | Recorded outcomes, disabled controls, pending, error or transient pass per card. |
| [`/developer`](app/developer/page.tsx) | `Studio` and owned `Card` entries | All preview, D/O manage | Directory | Guest instructions, loading, retry, no registrations or continue proof. |
| [`/developer/agents/new`](app/developer/agents/new/page.tsx) | `Registration` | D/O | Agent creation, challenges and proofs | `?id=` resumes proof. Guests see a restriction. Form errors allow correction or challenge renewal. |
| [`/about`](app/about/page.tsx) | `About`, `Policy` and historical evidence | Also available on bootstrap error | No additional reads | Static explanations and pinned links. No current-run claims. |
| [`/settings`](app/settings/page.tsx) | `Settings` | All | Session snapshot only | Read-only owner, role, mode, readiness at startup, expiry and limits. |

## API integration architecture

### Requests and evidence

[The browser helper](lib/client.tsx) calls `/api/` plus a relative route. No body means GET. An object, even `{}`, means POST with JSON. A `File` becomes a raw `text/csv` POST. The helper sets `X-Agent-UI: 1` and uses a 40-second timeout, combined with a supplied abort signal where available.

The [catch-all handler](app/api/%5B...path%5D/route.ts) exports GET and POST. It dispatches known route shapes explicitly. It does not accept an upstream URL, arbitrary headers or a browser-selected owner.

- **Request boundary.** Host must be `127.0.0.1:<port>` or `localhost:<port>`. The configured upstream port must be one to five digits. Require the UI header, exact `http://<Host>` Origin for POST and for any request carrying Origin, and `same-origin` if `Sec-Fetch-Site` is present. The Operator listener adds stricter checks.
- **Path and body.** At most three alphanumeric or hyphenated segments follow `/api`. POST requires `Content-Length`. Declared limits are 8,192 bytes normally and 5,242,880 for upload. Zod checks UUIDs, the nonnegative integer event cursor and strict task, registration and proof payloads. The handler constructs fixed bodies for actions such as Stop. It does not parse every POST into a schema.
- **Upstream.** The server sets `X-Demo-User` from the session and `X-Demo-Token` from its process environment. It adds `Idempotency-Key` on creation. Fetch targets `http://127.0.0.1:<port>`, rejects redirects, disables caching and times out after 12 seconds **per upstream request**. JSON responses to the browser use `Cache-Control: no-store`.
- **Errors.** Failed upstream HTTP calls keep their status. The handler returns only `{ status }` for errors. Invalid JSON or Zod input maps to 422, unexpected failures to 503. `ApiError` selects a generic message. A browser timeout or network failure can reject the fetch without an HTTP status. Check the failing request in DevTools before assuming the worker stopped.

### Endpoint map

Each row identifies an actual BFF branch. FastAPI paths below are relative to `/api/v1` except `/health` and `/ready`. `{id}` is the corresponding agent or task UUID. Response codes in the last column are the **browser-facing** successes.

| UI action | Next.js handler | FastAPI requests | Authorization | Response |
| --- | --- | --- | --- | --- |
| Open workspace | `POST /api/session` | `GET /health`, `GET /auth/me`, `GET /ready` in parallel | Create or reuse local session | 200 `Session` plus cookie |
| Browse or inspect agents | `GET /api/agents` | `GET /auth/me`, `GET /agents?limit=100`, then `GET /agents/{id}` and `GET /agents/{id}/trust` | All, filtered by fixture and owner | 200 merged `Agent[]` |
| Select sample | `GET /api/demo` | `GET /datasets/demo` | All | 200 `Dataset` with counts and SHA-256 |
| Validate uploaded CSV | `POST /api/upload` | `POST /datasets` as multipart field `file` | D/O | 201 metadata, `row_counts` mapped to `counts`, size and schema |
| Submit analysis | `POST /api/tasks` | `GET /datasets/demo`, conditional `GET /tasks/{id}` for Guest, `POST /tasks` | All, sample or session upload | 202 task ID, status and polling metadata |
| List references | `GET /api/history` | None | Current session | 200 `Entry[]` newest first |
| Read status | `GET /api/tasks/{id}` | `GET /tasks/{id}` | History membership and backend owner | 200 `Task` with attempt, assignments and `stop_allowed` |
| Read new activity | `GET /api/tasks/{id}/events?after=N` | `GET /tasks/{id}/events?after=N&limit=200` | Same owner checks | 200 `Delta` with unscored candidate identities masked and next cursor |
| Retrieve report | `GET /api/tasks/{id}/result` | `GET /tasks/{id}/result` | Same checks, completed task | 200 report, verification, hash and receipt IDs |
| Human Stop | `POST /api/tasks/{id}/stop` | `POST /tasks/{id}/stop` with reason `Human Stop` | Same owner checks | 200 JSON with status, including possible `ALREADY_TERMINAL` |
| Register | `POST /api/agents` | `POST /agents` | D/O, backend assigns owner | 201 agent ID and `PENDING_PROOF` |
| Obtain challenge | `POST /api/agents/{id}/challenges` | `POST /agents/{id}/challenges` | D/O, owned agent | 201 challenge and signing format |
| Prove possession | `POST /api/agents/{id}/proofs` | `POST /agents/{id}/proofs` | D/O, owned agent and valid proof | 200 verified flag and `PENDING_CERTIFICATION` |
| Execute fixed scenario | `POST /api/lab/{scenario}` | None, local Python process | Operator only | 200 `{ run, test, at }` |

The [OpenAPI snapshot](tests/openapi-v1.json) describes FastAPI, not the BFF. Backend Stop normally returns 202 and returns 200 if already terminal. The BFF serializes either success as 200. Read the body and reconcile task state. The backend also exposes review creation and a certification request route that currently returns 501. Neither is forwarded. There is no FastAPI task-list operation or receipt detail handler.

`Schema` comes from generated `components["schemas"]`. The handler uses `satisfies` on upstream payloads such as `TaskCreate` and `ProofRequest`. Success bodies in this snapshot have empty schemas. [Domain types](lib/domain.ts) describe consumed fields and merged responses. `request<T>` and `api<T>` tell TypeScript what to expect but do not validate returned JSON at runtime.

## Authentication, sessions and permissions

Choose **one** foreground command in `frontend` after building. The [launcher](Start-Frontend.ps1) chooses a role for **all browsers reaching that process**. Switching requires a restart. Finish or stop any tasks first.

| Mode | Launch command | Allowed | Rejected or limited |
| --- | --- | --- | --- |
| Guest | `.\Start-Frontend.ps1` | Seeded agents, sample work, own history/results/Stop, recorded evidence | No uploads, registration, proofs or test execution. Five distinct keys. A new key checks the latest task in history. |
| Developer | `.\Start-Frontend.ps1 -Role developer` | Sample tasks, synthetic uploads and managed registrations for this owner | No lab execution. Twenty launch keys and ten stored uploads. |
| Operator | `.\Start-Frontend.ps1 -Role operator` | Developer features and three fixed lab scenarios | Same data quotas as Developer. No arbitrary command, role override or access to other sessions' tasks. |

For Operator, install the [test environment](#checks) first. In the same frontend shell set the interpreter and start the local listener.

```powershell
$env:LAB_PYTHON = (Resolve-Path ..\.venv\Scripts\python.exe).Path
.\Start-Frontend.ps1 -Role operator
```

**Identity lifecycle.** On a fresh session the handler creates a random session ID and a separate random `web-` user. [Backend authentication](../agentnetwork/auth.py) resolves that user to a developer record, potentially creating one on the first visit. Browser-provided role fields, owner headers and query parameters cannot choose that identity.

- The opaque `an-session-<port>` cookie uses `HttpOnly`, `SameSite=Strict`, path `/` and a Max-Age based on the remaining eight-hour lifetime. The server expiry is fixed. Reloading does not grant another eight hours. HTTP demo cookies lack `Secure`. Port-specific names prevent collisions, but cookies for a host can travel across ports.
- A process-local map holds role, expiry, owner alias, upload metadata, launch keys, submission lock, rate counter and history. Expired entries are pruned on requests. A new session beyond 100 entries receives 429. A session permits 150 handler calls in a 60-second window, including polls. This is a per-process safeguard.
- Tabs in the same profile and origin share the cookie. Use separate browser profiles for independent owners. A reload can reattach while the cookie and map entry remain valid. The shell also schedules expiry from `remainingMs`. A lost cookie, expiry or process restart breaks the association. Reload creates a new session. The new owner cannot retrieve or stop the old tasks. Backend jobs and data can persist.
- A task UUID must occur in this session's history before the BFF calls the backend. FastAPI checks the task owner again. Directory visibility is narrower in the BFF than the backend listing. An authenticated directory read is distinct from authorization to change an agent or sign its challenge.

## State management and data fetching

[Shell](components/shell.tsx) creates a single `QueryClient` per mounted shell. Global query defaults disable automatic retries and focus refetch. `Workspace` bootstraps via `POST /api/session` and supplies `SessionContext`. On initial failure, the shell offers Retry and a recorded preview, or allows the About page. On expiry it shows a reload notice.

| Query key | Data and refresh behavior |
| --- | --- |
| `["session"]` | Infinitely fresh in cache. Expiry is a separate timer. Mode and readiness reflect initialization. |
| `["agents"]` | Shared directory with 30 seconds of freshness. Registration and successful proof invalidate it. Task completion does not explicitly invalidate it. |
| `["demo"]`, `["history"]` | Sample metadata and session references. A successful launch invalidates history before navigation. |
| `["mission", id]` | Task and ordered events fetched together. Disabled for the empty recorded source. Active foreground interval 2 seconds, recoverable error interval 8 seconds. |
| `["status", id]` | History row summary every 15 seconds while active. Stops on any row error or terminal state. |
| `["result", id]` | Enabled on completion and treated as infinitely fresh. Only HTTP 409 is retried, up to three retries 1.2 seconds apart. |

Filters, selected cards, wizard step, file, launch key, graph selection, proof text and lab results are component or mutation state. A reload discards that state. Query freshness is separate from cookie lifetime and from HTTP caching.

### Creation, verification and retrieval

```mermaid
sequenceDiagram
    participant UI as Browser
    participant B as Next.js BFF
    participant A as FastAPI
    participant D as PostgreSQL
    participant W as Worker
    UI->>B: POST /api/tasks
    B->>A: GET datasets/demo
    A-->>B: Sample ID and hash
    B->>A: POST tasks with key
    A->>D: Check owner and key
    D-->>A: New or existing task
    A-->>B: 202 and task_id
    B-->>UI: 202 and task_id
    par Worker steps
        W->>D: Claim task
        W->>W: Analyze and verify
        W->>D: Save verdict and outcomes
    and Foreground Mission Control
        loop Every 2 seconds while active
            UI->>B: GET status and events
            B->>A: Request as owner
            A->>D: Read after cursor
            A-->>B: Task and event data
            B-->>UI: Status and events
        end
    end
    alt Completed
        UI->>B: GET result
        B->>A: GET task result
        A-->>B: Report and receipt IDs
        B-->>UI: Report with verdicts
        UI->>UI: Check both passes
    else Cancelled or failed
        UI->>UI: Skip result fetch
    end
```

**Submission.** [NewTask](app/tasks/new/page.tsx) creates a UUID when the user validates the input. Retrying the launch with the same state keeps that key. Returning to input and validating again creates another. The BFF accepts only `key` and `dataset_id`, sets `placement_analysis` and `placement-csv-v1`, and rejects simultaneous submits in one session with 409. A new Guest key also checks the newest task for a nonterminal state. Keys count toward quota before the upstream POST returns. FastAPI reuses an owner/key request with matching content and rejects a changed body with 409. If FastAPI commits but the response is lost, the task may be missing from history. The Guest check cannot count work it cannot see. Retry the same launch without reloading or revalidating. A new key can create a second task.

**Polling.** [`useTimeline`](lib/task.ts) fetches status, then [`catchUp`](lib/domain.ts) starts at the last cached sequence or zero. Each full page advances via `next_cursor`. A short page or non-advancing cursor ends the loop. A map keyed by sequence collapses overlap, and the result is sorted numerically. A poll can collect final events even when that status read reports completion.

**Stopping refresh.** The timeline uses the query abort signal and rechecks on focus while eligible. Scheduled polling ends on `COMPLETED`, `CANCELLED`, `FAILED_NO_AGENT`, `FAILED_INVALID_INPUT`, `FAILED_VERIFICATION` or HTTP 401/403/404. Other failures back off and cached data can remain visible. `CANCEL_REQUESTED`, `CANCELLING`, `REDISCOVERING` and `WAITING_FOR_HUMAN` are nonterminal. Navigating away can end observation without cancelling backend work.

## Interactive agent graph

[`Explorer`, `Network`, `RoleNode` and `Selection`](components/network.tsx) share one implementation between the explorer and Mission Control. The graph represents observed relationships. It cannot delegate work or edit a team.

### Evidence sources

- **Recorded demo.** An empty source ID disables timeline fetching. The graph uses Orbit, Beacon and Vela, task `eb519ac6-8c64-481c-a00d-87cb1510fed0` and three stored event numbers from the [historical run](../docs/IMPLEMENTATION_STATUS.md). [Event 6](lib/recorded-selection.json) supplies six fictional candidates with shortened identifiers. A recorded node can resolve to a **current** fixture profile. Its current totals can differ from the historical event.
- **Session task.** The dropdown takes IDs from `useHistory`. Selecting one enables `useTimeline(id)` and remounts the keyed graph. These events come from an actual task, which can use the simulator or Groq. The mode label reports the API mode at session initialization. It is not per-action provenance. Inspect `Activity` for recorded model labels.

### From events to nodes and edges

The single custom node type `role` uses the keys of `skills` in insertion order. The Coordinator sits above the Analyst and Verifier. Its identity comes from the first Coordinator event. FastAPI derives **Current role** from the task phase. For example, `VERIFYING` highlights the Verifier even while the Coordinator requests the check. Use Activity for attribution. The other two IDs come from the task's current attempt. Names resolve against the visible directory, falling back to an ID prefix or **Awaiting assignment**. A node can show **Current role**, a tool count, **Assigned** or **Awaiting event**. The selected node gets a separate outline.

The latest `SELECTION` event marks the attempt boundary. Network uses only later events for edges and Analyst/Verifier counts. Coordinator counts span the timeline. For a session task each relationship appears only after its matching tool occurs. The first match supplies the event number.

| Label and trigger | Direction | React Flow rendering | Recorded example |
| --- | --- | --- | --- |
| Delegates · `delegate_task` | Coordinator → Analyst | Default edge to top target | #8 |
| Requests check · `request_verification` | Coordinator → Verifier | Default edge to top target | #15 |
| Verifies · `submit_verdict` | Verifier → Analyst | Straight edge from left to right-side `review` handle | #22 |

Arrows indicate direction. The verdict edge only shows that a verdict was submitted. The results page checks whether it passed. The canvas disables dragging nodes, creating connections and deleting elements. Top-left controls zoom and fit the graph with 0.3 padding and a maximum fit zoom of 1.

**Inspection and accessibility.** Click a node to read status and open its profile when available. Click a connection to see the tool, event number and task ID. The inspector uses a polite live region. **Show list** presents the same nodes and edges as buttons reachable by Tab and Enter. Initial widths under 768 px start in list mode. Resizing does not reset a user's chosen view.

**Selection evidence** retains every selection attempt, including previous ones. Role and eligibility filters operate locally. Selected IDs, eligibility, exclusion reasons such as `OWNER_CONFLICT` and demo scores all come from evidence. The BFF replaces names and identifiers for candidates lacking scores, for every role. Missing selections and relationships have explicit waiting messages. During loading or an error with no session data, the explorer shows `Notice` rather than substituting recorded edges. With cached data it can retain the graph alongside an error.

## Feature-by-feature implementation

| Feature and source | Request, state change and edge cases |
| --- | --- |
| [Marketplace and discovery](components/market.tsx) | `useAgents` loads `GET /api/agents`. The handler requests 100 summaries, filters to fixtures plus owned registrations for non-guests, then expands at most 30 in batches of four. Each expansion fetches profile and trust in parallel. A failed expansion can fail the whole query. There is no directory pagination in the UI. |
| [Directory and comparison](components/market.tsx) | Header search sends `?skill=` to the directory. The component matches name, skill key, label and description locally, filters role/status, sorts by name or evidence count and compares up to three entries. Sorting cannot change backend selection. |
| [Agent profile](components/market.tsx) | Reads the first skill and first claim from the aggregated directory. Overview shows owner and provenance. Outcomes shows current counters, including fictional starting values. Capabilities shows skill, v1, CSV, availability and optional benchmark. Reviews is explanatory only. Missing trust means no scores. |
| [Create task and upload](app/tasks/new/page.tsx) | Input → Validate → Workflow → Launch. Sample validation uses fetched metadata. For uploads the client checks nonempty `.csv` and size, then sends raw bytes. The BFF requires `text/csv` and creates `placement.csv` multipart data. [FastAPI validation](../agentnetwork/placement.py) distinguishes structural errors from excluded records. Changing file resets validation. |
| [Mission Control](components/tasks.tsx) | `Mission` combines current status, session dataset hash, graph, candidates and newest-first `Activity`. The event count includes state changes. Tool rows show the model and expandable agent ID. Separate `PROVIDER_DEFERRED` events show HTTP status, retry number and delay. The completion link is separate from the verified label. |
| [Human Stop](components/tasks.tsx) | `stop_allowed` governs visibility. A native dialog asks for confirmation. The mutation posts to the owned task's Stop route and invalidates its mission query on settlement. The button is disabled while submitting, after a successful request or during cancellation. Check for cancellation requested, already terminal or final cancellation. A successful HTTP response alone does not mean `CANCELLED`. |
| [Results](components/tasks.tsx) | The completed report shows both verdicts, policy version, raw/valid/excluded totals, hash, branch table and expandable exclusions. Missing numeric values render as a dash. [`verified`](lib/domain.ts) requires `COMPLETED` and two `PASS` values. A returned report can display without the verified heading. In the simulator, the Verifier copies the oracle decision. The independent calculation compares two Python implementations. |
| [Trust receipts](lib/client.tsx) | `Receipts` consumes report IDs or up to 20 recent profile IDs from [FastAPI](../agentnetwork/api.py). Clipboard failure leaves selectable text and manual instructions. Empty lists are explicit. There is no receipt lookup, role-by-position guarantee or independent validation UI. |
| [Task history](components/tasks.tsx) | `GET /api/history` returns references with ID, timestamp, sample flag and hash. Filter by ID locally. Each displayed row resolves current status, known names and any completed result. A row failure has its own retry. There is no recovery from PostgreSQL through this screen. |
| [Defense Lab](app/defense/page.tsx) | Each card owns a mutation for one scenario. The recorded paragraph is always visible. A successful run adds a transient timestamp and ID. See [execution boundaries](#defense-lab-security). |
| [Developer Studio](app/developer/page.tsx) | Filters the directory by session owner. `PENDING_PROOF` offers Continue proof. [Registration](components/registration.tsx) posts a declared skill and public key, requests a challenge, then sends only the challenge ID, nonce and signature. Success invalidates the agent cache. |
| [Settings](app/settings/page.tsx) and [About](app/about/page.tsx) | Settings uses session context without a health polling loop or role selector. About displays recorded evidence and limitations. The shared `repo` constant in [client.tsx](lib/client.tsx) pins evidence links to a historical revision. |

### Input and trust boundaries

**CSV.** Use the [synthetic example](../examples/placement-demo.csv). The default backend accepts UTF-8, up to 20,000 data rows and 5 MiB. The BFF independently limits the upload to 5 MiB. The exact column order is `student_id,branch,eligible,placed,ctc_lpa`. Validation uploads and stores the file before task creation. Going back or leaving the wizard does not undo that upload. Even an uploaded task requires the demo metadata lookup in the submission handler.

**Registration.** The server accepts a trimmed 2–150 character name, one of the three skill keys and standard Base64 encoding of a 32-byte Ed25519 public key. It fixes `managed_demo` and `v1`. No score or owner fields are allowed. Sign the exact sorted, compact UTF-8 challenge locally without an added newline. Submit the Base64 signature of 64 bytes. [Backend verification](../agentnetwork/security.py) checks a five-minute, single-use challenge. Renewing clears the pending signature. Valid proof establishes key possession and leaves certification pending. Keep the private key out of the browser. See the [disposable-key demonstration](../docs/JUDGE_DEMO_GUIDE.md#7-developer-studio-demonstration).

**Cancellation.** The [API](../agentnetwork/api.py) invalidates the current worker lease on an accepted Stop. The worker must reject late actions and outcomes after that point. Already committed work stays recorded. An external call may still return and incur cost. Browser fetch cancellation, tab closure and server shutdown are separate operations from Human Stop.

## Defense Lab security

[The local Operator listener](local-operator.mjs) requires `AN_ROLE=operator` and an absolute `LAB_PYTHON` path. The PowerShell launcher checks that the file exists. The listener binds to `127.0.0.1`, checks the actual peer and exact numeric Host with port, and rejects `Forwarded`, `X-Forwarded-*`, `X-Real-IP` and `Via` before Next.js handles the request.

The listener sets a process flag. A normal Next server with only Operator environment settings falls back to Guest. The handler checks both session role and local flag. Hiding or disabling a button is only a usability cue.

| [Scenario key](lib/domain.ts) | Fixed [pytest selector in tests/test_backend.py](../tests/test_backend.py) | Assertion under test |
| --- | --- | --- |
| `identity` | `test_register_agent_ed25519_and_replay` | Wrong account, wrong signature and replay fail. One valid proof leaves no reputation. |
| `reviews` | `test_fake_review_no_score_change` | Five fictional reviews return no reputation effect. Beacon's trust record stays equal. |
| `work` | `test_bad_work_rejected_and_atlas_fallback` | A modified IT mean of 999 causes one Analyst failure. Atlas completes the retry with a matching report. |

[`runScenario`](lib/lab.ts) looks up a fixed entry and allows one run at a time in the process. An unknown key or busy runner returns 409 to an authorized caller. The server calls `execFile` with the configured interpreter, fixed Python snippet and selected test name. It never turns user text into a shell command.

Each run gets a temporary working directory and explicit environment. Python uses `-I -B`, pytest plugin autoload and the cache provider are disabled, and the subprocess receives no inherited demo token, provider key or PostgreSQL test URL. The environment sets a memory SQLite URL, while the [pytest fixture](../tests/conftest.py) creates a temporary file-backed SQLite database and storage under the test path. The runner limits execution to 30 seconds and buffered output to 65,536 bytes, cleans up in `finally` and releases its busy flag.

A successful process must also print `1 passed`. The server returns a UUID, test name and ISO timestamp. The UI shows a predefined summary with the time and run ID. Pytest output and database records stay on the server. Failures surface through the BFF error path. The test runner is trusted local code with workstation privileges. These regression tests provide neither an operating-system sandbox nor a production penetration test.

## UI/UX design system

[The root layout](app/layout.tsx) imports Inter Variable, React Flow styles, then [globals.css](app/globals.css). The stylesheet imports Tailwind CSS 4 and defines CSS custom properties. [PostCSS](postcss.config.mjs) loads the Tailwind plugin. There is no separate Tailwind configuration file.

| Design decision | Implemented values and conventions |
| --- | --- |
| Surfaces and text | Background `#f8fafd`, white panels, ink `#142238`, muted text `#53647b`, borders `#dce4ef` |
| Actions and states | Primary `#275dff`, links `#194fdc`, positive `#117650`, error `#bf2537`, warning text `#925600`. Coordinator blue `#2454d9`, Analyst teal `#037866`, Verifier violet `#6743cb`. |
| Type and focus | Body 14 px with 1.55 line height, tabular numbers and system fallbacks. Headings 28/20/17 px, weight 650. Default visible focus uses a 3 px blue outline. |
| Desktop layout | 240 px sidebar, 76 px header, main width capped at 1510 px. Three-column cards, 20 px grid gaps, 16 px stacks and 22 px panel padding with 12 px corners. Standard buttons and fields have a 44 px minimum height. |
| Responsive layout | At 1199 px and below a dialog drawer replaces the sidebar. At 970 px split layouts stack and cards use two columns. At 767 px cards use one column, header height becomes 66 px, filters collapse, panel padding becomes 18 px and Stop is fixed at the bottom when available. |

Use `Heading`, `Status`, `Notice` and `Receipts` from [lib/client.tsx](lib/client.tsx). `Status` combines icons, words and color. Completed, active, pass and available are positive. Failed states and suspension are red. Other statuses, including cancellation, use the warning treatment. `Notice` renders a loading skeleton with `role="status"` until there is an error, then a `role="alert"` with Retry when provided or Reload for 401. Give empty results their own text.

Preserve the skip link, labeled controls, current-page navigation, Ctrl/Cmd+K search, native dialogs, keyboard-scrollable result tables and reduced-motion rules. Use native constraints for immediate feedback, explicit error text for rejected uploads and server validation for all privileged operations.

**Responsive reference.** Compare the [desktop Marketplace](../docs/screenshots/marketplace.png) with the mobile capture below. The header collapses to a menu and the three agent cards stack in one column. Both captures use the Chromium simulator suite.

<details>
<summary>Mobile Marketplace at 390 px wide</summary>

[![Mobile Guest Marketplace with compact navigation and stacked agent cards](../docs/screenshots/mobile.png)](../docs/screenshots/mobile.png)

</details>

## Testing and quality assurance

### Checks

**One-time Python setup.** In a fresh PowerShell window at the repository root, create a dedicated environment if one does not already exist. Install the backend package and its test extras. Keep live-test and database overrides out of this shell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test]"
.\.venv\Scripts\python.exe -m pytest --version
```

**Run the frontend checks.** Start at the root. Stop any dev or built frontend using this checkout before changing its dependencies or building. Leave unrelated services alone. Reuse the lockfile installation if already current.

```powershell
Set-Location .\frontend
npm ci
$env:LAB_PYTHON = (Resolve-Path ..\.venv\Scripts\python.exe).Path
npx playwright install chromium
npm run lint
npm run typecheck
npm test
npm run build
npm run e2e
```

| Check | What to expect |
| --- | --- |
| `npm run lint` | ESLint with Next Core Web Vitals and TypeScript rules. Fix diagnostics in source. Generated declarations and reports are ignored. |
| `npm run typecheck` | `next typegen` then `tsc --noEmit`. Checks route types, TypeScript and tests. |
| `npm test` | [Five Node tests](tests/domain.test.mts) for the verification gate, terminal states, overlapping event pages, canonical JSON and the pinned schema. |
| `npm run build` | Compiled production routes in `.next`. The browser suite starts built servers. |
| `npm run e2e` | [15 Chromium tests](tests/browser.spec.ts) including discovery, registration, uploads, task completion, Stop, session isolation, error states, lab authorization and accessibility. |

**What the browser suite starts.** [Playwright configuration](playwright.config.ts) runs one test worker and refuses to reuse servers. Keep these five loopback ports free.

| Port | Process |
| --- | --- |
| 8124 | [Python simulator](tests/simulator.py) with FastAPI, seeded temporary SQLite, temporary file storage and a real `TaskWorker` ticking on a background thread every 0.30 seconds |
| 3210 | Guest Next.js server and default test URL |
| 3211 | Special local Operator listener |
| 3212 | Developer Next.js server |
| 3213 | Ordinary Next.js with Operator-like settings, expected to remain Guest |

The harness uses `AN_API_PORT=8124`, local test authentication, `SIMULATOR` and no provider key. It does not submit work to Compose. Passing these tests does not exercise PostgreSQL row locks, multiple production workers or a live model. See [backend test procedures](../docs/TESTING.md) and [historical live evidence](../docs/IMPLEMENTATION_STATUS.md) for those scopes.

**Accessibility.** The full suite includes axe checks using `wcag2a`, `wcag2aa`, `wcag21aa` and `wcag22aa` tags on selected states. It also exercises keyboard controls, the mobile drawer, graph list, Stop and viewport overflow. Run just the graph journey with the following command from `frontend` after setting `LAB_PYTHON`.

```powershell
npm run e2e -- --grep "graph inspection"
```

Automated coverage is partial. Check focus order, meaningful labels, contrast, zoom, long content and screen-reader announcements manually before claiming conformance.

### Inspecting failures and reports

Read the failing test name, expected state and locator in the terminal. Check `test-results/` for automatic failure screenshots. The suite separately saves six named reference captures under `playwright-report/` during successful journeys. Those images alone are not an HTML report.

For an interactive rerun use `npm run e2e -- --grep "mobile Human Stop" --headed`. To generate a report separately from the named captures, use a dedicated output folder. The following example targets the graph test. Remove the grep option to include the full suite.

```powershell
$env:PLAYWRIGHT_HTML_OUTPUT_DIR = 'playwright-report/html'
$env:PLAYWRIGHT_HTML_OPEN = 'never'
npm run e2e -- --grep "graph inspection" --reporter=html
npx playwright show-report playwright-report/html
```

Stop the report viewer with Ctrl+C. Keep generated artifacts private. The report lives under the ignored `playwright-report/` directory. Inspect screenshots for sensitive data before sharing.

## Troubleshooting

Run Docker commands at the repository root and npm commands in `frontend`. For an API error, note the failing path, HTTP status and task state. Keep cookies, credentials, raw headers and unsanitized logs out of issues.

| Symptom | Check | Safe next step |
| --- | --- | --- |
| Build fails or `next start` cannot find a build | Read the first compiler error. Run `npm run typecheck` and verify the working directory. | Stop the server using this checkout, correct the source or configuration issue, then run `npm run build` before launching. |
| Missing packages, inconsistent installs or a lockfile error | Check `node -v`, `npm -v` and `npm ls --depth=0` against the manifest and lockfile. | Use Node 24 and `npm ci`. Reconcile intentional package and lock changes together. Avoid deleting the lockfile. |
| Recorded preview or 503 on session start | Check `docker compose ps -a`, `/health` and `/ready` as in [startup](#run-on-windows). | Wait for migrations. Use `docker compose start` for previously stopped containers. Confirm API port 8000 and retry the page. |
| Wrong role, disabled controls or unexpected provider | Compare Settings with the foreground launcher and the API and worker modes. | Finish active tasks before switching launchers. Refresh after changing servers. Stop before submitting if a cost-free demo shows live mode. |
| History missing, 401 or old task returns 404 | Check session expiry, browser profile, host, port and whether Next.js restarted. | Return to the original valid session if available. Otherwise reload to get a new one. A lost owner cannot be restored through the UI. |
| Browser reports CORS or handler returns 403 | Check the page origin, `/api` path, UI header and use of a proxy. | Open the numeric loopback URL directly. Keep calls same-origin using `request`. Do not loosen origin checks or expose FastAPI credentials. |
| Launcher rejects settings or demo login fails | Check that the root file exists, contains one unquoted token line and matches the backend configuration. An inherited process value takes precedence. | Use a fresh shell and the existing private settings. Apply intentional backend changes only when idle. Never regenerate an existing database password as a login fix. |
| Timeline stalls or shows disconnected | Inspect status and events requests separately. Check tab focus, 429, last sequence, terminal state and worker availability. | Bring the tab forward or use Retry. Run `docker compose start worker` only if it is stopped. Allow lease recovery. A human-review pause needs intervention. Avoid duplicate launches. |
| Graph is blank or an edge is absent | Check the source selector, latest selection event, matching tool, [style imports](app/layout.tsx) and 400 px `.canvas` height. | Use Show list, fit view and inspect Activity. An early task can legitimately have no edges. Correct missing data or CSS instead of drawing guessed relationships. |
| CSV upload disabled, 413 or 422 | Confirm D/O role, size, header order, UTF-8, data rows and `text/csv`. | Reproduce with [placement-demo.csv](../examples/placement-demo.csv). Correct the synthetic file and validate it again. |
| Lab launch fails, 409 or simulation error | Check `Test-Path ..\.venv\Scripts\python.exe`, then `& $env:LAB_PYTHON -m pytest --version`. Confirm Operator and whether a run is in progress. | Revisit [Checks](#checks), resolve the absolute path, restart the Operator listener when idle and run one known card at a time. A timeout or error is never a pass. |
| Playwright reports a port collision | Run `Get-NetTCPConnection -State Listen -LocalPort 3210,3211,3212,3213,8124 -ErrorAction SilentlyContinue` and inspect `OwningProcess`. | Stop only a known previous test server in its own terminal. Leave unrelated processes running. Rerun when the ports are free. |

## Security, deployment and limitations

**Keep this MVP on a trusted local workstation.** Do not host it publicly, expose it through a tunnel or reverse-proxy the Operator listener. Any browser that can reach an instance receives its configured role. A local relay that removes forwarding headers can look like a local client. GitHub visibility has no effect on access to a running process.

- The BFF limits where credentials travel and what the browser can request. Its roles and quotas apply to this web process only. [FastAPI demo auth](../agentnetwork/auth.py) accepts an asserted demo username from direct loopback clients or a caller with the shared bridge token. Anyone holding that token can assert a different demo identity. Origin checks, SameSite and a custom header reduce unwanted cross-site requests. They do not authenticate a person or protect against compromised local software or same-origin script execution.
- [Next configuration](next.config.ts) disables the powered-by header and sets `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and `X-Content-Type-Options: nosniff`. Keep API credentials, provider keys, raw CSVs and private signing keys out of client bundles, recordings and analytics.
- The backend has a [bearer-token validation path](../agentnetwork/auth.py). This web application uses demo headers and has no production OIDC login or per-user operator authorization. Production deployment requires verified identity integration, HTTPS, Secure cookies, durable shared session storage and stronger isolation of privileged operations.
- PostgreSQL persistence does not restore the frontend's reference map. A restart or multiple independent Next.js processes can break access. Persistent owner-scoped history, detailed receipt APIs, certification, remote agents and a full human adjudication workflow remain outstanding.

## Contribution and extension guide

Follow [the repository contribution guide](../CONTRIBUTING.md). Keep an extension small enough to verify from its URL through the BFF to the backend contract.

1. **Add a page.** Follow [the profile wrapper](app/agents/%5Bid%5D/page.tsx) for awaited parameters or [the directory wrapper](app/agents/page.tsx) for search parameters. Add the route under `app/` and use a client component for hooks, browser APIs or interactive controls. Update [navigation](components/shell.tsx) and current-page matching if the page belongs in the sidebar. Cover loading, denied, empty and failure states.
2. **Add a component.** Prefer the existing `Heading`, `Notice`, `Status` and panel styles. Keep display-only props typed, local UI state inside the component and reusable query logic in `lib/`. Test keyboard and narrow-screen behavior. Never infer verification from the presentation.
3. **Integrate a backend operation.** Confirm its owner rules, response and failure cases in [FastAPI](../agentnetwork/api.py). Add a narrow handler branch with explicit method, path, role, allowed inputs and ownership checks. Build the upstream body on the server. Update the response type, query key and invalidation behavior. Test direct denied requests as well as the successful screen.
4. **Display a capability.** Start with `skills`, `Skill`, `Agent` and `Score` in [domain.ts](lib/domain.ts). Check [marks](components/marks.tsx), role styles, descriptions, filters and profile tabs. Current views assume a first skill and claim. For multiple skills, match claims and trust by key **and version** before rendering. Keep missing trust distinct from zero and retain synthetic labels.
5. **Extend the graph.** First establish the backend role, permissions, assignment IDs, tool events and attempt semantics. The current renderer depends on a three-element role order. Update node identity mapping, positions, handles, relation directions, activity labels, role filters, list access and tests together. A new task edge requires backend evidence. Extend historical fixtures only from an actual recorded run.
6. **Test and document.** Add pure cases in [domain.test.mts](tests/domain.test.mts) and journeys in [browser.spec.ts](tests/browser.spec.ts). Cover duplicate events, access loss, cancellation and conflicting verdicts where relevant. Run [Checks](#checks), update both route tables and review the named simulator captures. Copy only reviewed images to [docs/screenshots](../docs/screenshots/), add meaningful alt text and reconcile the [judge walkthrough](../docs/JUDGE_DEMO_GUIDE.md) if behavior changes.

### Refresh the API snapshot and declarations

From `frontend`, with the intended FastAPI revision available locally, compare its schema before replacing the pinned snapshot. These commands **update tracked files** and are intended for a deliberate contract change.

```powershell
Invoke-WebRequest http://127.0.0.1:8000/openapi.json -OutFile .\tests\openapi-v1.json
npx openapi-typescript tests/openapi-v1.json -o lib/openapi.d.ts
git diff -- tests/openapi-v1.json lib/openapi.d.ts
npm run typecheck
npm test
```

Review the semantic API changes as well as any formatting changes. Never hand-edit generated declarations. For success schemas still described as `{}`, inspect actual handler responses, update [domain.ts](lib/domain.ts) and add browser assertions. Run the full browser suite before review.
