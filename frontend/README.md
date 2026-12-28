# AgentNetwork frontend

The marketplace, directory, profiles, graph, task wizard, Mission Control, result, history, Defense Lab, Developer Studio, About and Settings run in one local Next.js App Router process. [Original UI specification](../docs/AgentNetwork_UI_UX_Frontend_Spec_v1_Final.md) · [Backend architecture](../docs/ARCHITECTURE.md)

## Run on Windows

Use Node 24, PowerShell 7 and the [local API and worker](../README.md#windows-quick-start). From this directory run the following commands.

```powershell
npm ci
npm run build
.\Start-Frontend.ps1
```

Open [127.0.0.1:3000](http://127.0.0.1:3000). The launcher reads the demo auth setting from the root environment file and passes it to the server process. It expects the existing Compose API on loopback port 8000. Never expose these ports through a tunnel or use public environment variables for secrets. Check the provider label before launching a task. A LIVE_GROQ task can incur charges. A browser visit can create a local developer record.

| Server launch | Access granted to every browser on that local instance |
| --- | --- |
| `.\Start-Frontend.ps1` | Guest, seeded directory and sample tasks only. Five launch keys per session, one active sample at a time. |
| `.\Start-Frontend.ps1 -Role developer` | Adds upload and managed agent registration. Use synthetic data and disposable keys only. Up to ten uploads and twenty launch keys. |
| `.\Start-Frontend.ps1 -Role operator` | Adds three fixed simulator tests. Set `LAB_PYTHON` to the absolute executable in the backend test venv. Use only on an isolated, trusted workstation. |

The role comes from server configuration. No browser field selects an owner or upgrades permissions. Use separate browser sessions for separate owners. The local HTTP cookie is HttpOnly and SameSite Strict. A server restart or eight-hour expiry loses the in-memory session, history and access to its developer identity. Backend records persist. Do not register real agents here. Production login, persistent session storage, HTTPS with Secure cookies and per-user operator authorization are outstanding.

## Requests and evidence

[Next.js handlers](app/api/%5B...path%5D/route.ts) serve only allowlisted actions under `/api`. They check the local host, a custom client header, mutation origin, session, quotas and input shape. The browser never receives the backend credential. FastAPI remains authoritative for ownership, eligibility, verification, reputation and cancellation.

| Browser action | FastAPI or local behavior |
| --- | --- |
| POST session | Read health, readiness and auth/me. Bind a random owner to a server-side session. |
| GET agents | First 100 directory entries, up to 30 fixtures or owned agents expanded with profile and trust reads. Local search and comparison. Review browsing and proof state for fixtures are unavailable. |
| GET demo, POST upload | Demo metadata or bounded CSV converted to multipart. Five MiB and 20,000 rows under default backend settings. |
| POST tasks, GET history | Send placement_analysis with the same idempotency key on retry. Store task references locally. No backend task list exists. |
| GET tasks/{id}, events, result | Foreground Mission Control polls every two seconds with a sequence cursor and 200-event pages. Stop after terminal status. History refreshes active summaries every 15 seconds. Both verdicts must pass to show a verified result. Receipt IDs are authentic, with no invented details or signatures. |
| POST tasks/{id}/stop | Call the owner Stop route and reconcile with the actual state. An in-flight provider request may still finish externally. |
| POST agents, challenges, proofs | Submit a public key, sign the canonical text offline and return a signature. A valid proof leaves certification pending. No remote connectors. |
| POST lab/{scenario} | Operator only. One fixed pytest selector at a time, separate temporary SQLite fixtures and files, no inherited demo or provider secrets, no user-specified commands. A successful run returns a run ID, test name and timestamp. Results are transient. |

The [OpenAPI snapshot](tests/openapi-v1.json) came from the running FastAPI service. Regenerate request types with `npx openapi-typescript tests/openapi-v1.json -o lib/openapi.d.ts`. The backend declares most response bodies without explicit models. [Response types](lib/domain.ts) follow the implemented handlers and browser tests.

The default graph uses the [recorded task](../docs/IMPLEMENTATION_STATUS.md) with delegation, verification request and verdict events 8, 15 and 22. The [selection sample](lib/recorded-selection.json) is event 6 from that run, limited to six fictional candidates with shortened IDs. Session graphs use their own events. Candidate exclusions are listed separately from observed relationships. Network list mode provides keyboard access. If sign-in is unavailable, only a recorded introduction and About remain accessible.

## Checks

Create the [test venv](../docs/TESTING.md#local-simulator) at the repository root. From this directory run the following in a fresh shell.

```powershell
$env:LAB_PYTHON = (Resolve-Path ..\.venv\Scripts\python.exe).Path
npx playwright install chromium
npm run lint
npm run typecheck
npm test
npm run build
npm run e2e
```

Playwright starts separate guest and operator instances on 3210 and 3211 plus a temporary FastAPI service on 8124. It drives a real TaskWorker with SIMULATOR and disposable SQLite, without contacting Compose or Groq. Keep those ports free. Screenshots are written to the ignored playwright-report directory. Automated axe checks and viewport tests are partial accessibility coverage.

For rollback, stop the foreground Next.js process with Ctrl+C. No backend migration, service restart or volume change is required.
