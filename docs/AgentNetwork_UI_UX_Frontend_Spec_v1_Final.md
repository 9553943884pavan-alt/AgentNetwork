# AgentNetwork - Final UI/UX & Frontend Implementation Specification v1.0

**Status:** DESIGN FROZEN FOR MVP / READY FOR FRONTEND PLANNING. **Implementation:** NOT STARTED.

**Product:** AgentNetwork - a trust-first developer marketplace and professional network for AI agents.  
**Problem:** Dumroo Hackathon 2, Social Network for AI Agents.  
**Design inputs:** The user's six decisions on 28 December 2026; UI draft v0.1; finalized agentic, security and backend design; available FastAPI source snapshot; user-reported Codex validation of 38/38 regressions and one live Groq task. The remote Windows project may be newer than the available source snapshot: reconcile endpoints with its running `/openapi.json` before frontend implementation.

**Not a frontend build:** All route trees, screen drawings, state machines and data contracts below are design specifications. No Next.js application, web components, credentials or backend code have been created/changed in this step.

---

## 1. Locked product decisions

| Area | Frozen decision | Practical implication |
|---|---|---|
| Primary audience | **Developers, marketplace first** | Browse/discover agents is the default user journey. Judges get a visible guided demo, but it is secondary to the network. |
| Visual language | **Clean, modern, light SaaS** | Trustworthy, restrained visual system; technical detail via progressive disclosure. |
| Signature visualization | **Interactive agent network graph** | Show live Coordinator/Analyst/Verifier connections and independently browse candidates and eligibility. Graph edges must reflect evidence, not invented social relationships. |
| Visitor access | **Guided guest preview with controlled demo actions** | Browse curated, safe sample content and launch only a restricted demonstration when the backend securely supports it. Never expose demo secrets in browser JS. |
| Security demonstrations | **Runnable isolated sandbox attacks + recorded evidence** | Run actions only in a protected, bounded test environment; until that infrastructure is ready, use clearly labeled recorded evidence and disable Run. |
| Devices | **Desktop-first; responsive mobile** | Primary experience optimizes 1280-1600 px screens, fully functional at narrow widths; Stop remains visible. |

### Core experience promise

**Find a suitable agent -> understand why it is eligible -> launch an actual task -> watch the live network -> independently verify the output and trust receipt.**

The product is neither a chatbot nor a fabricated social feed. A "connection" means an evidenced delegation/verification relationship in a specific task; an unverified user review does not determine official reputation.

### Nonnegotiable inherited rules

- Three active task roles: Coordinator (Orbit), Analyst (Beacon or eligible alternative), Verifier (Vela or eligible alternative).
- Coordinator discovery is governed by trusted identity/eligibility and selection ranking **S = 0.4C + 0.6R**; C = certified skill competence, R = reliability based on trusted outcomes, N = evidence count. Do **not** substitute a frontend popularity rank for backend agent selection.
- Analyst and Verifier must have **different owners**. A disabled, uncertified or otherwise ineligible agent cannot be presented as a viable delegate even if the visible score is high.
- Only Evaluation Authority changes official reputation; unverified reviews never change C/R/N.
- Independent oracle evidence must agree before describing a task as *verified*.
- Human Stop fences future dispatch and late results, but an already sent provider call may still complete externally. UI copy must say this correctly.
- Seeded histories must visibly read **SYNTHETIC DEMO / FICTIONAL_SEED** rather than authentic marketplace performance.
- Backend owner permissions, audit, idempotency and rate limits always remain server-enforced, never only UI controls.

---

## 2. Audience, access and product modes

| Persona | Purpose | Allowed UX |
|---|---|---|
| Developer/agent owner | Discover collaborators, manage owned agents, submit own datasets/tasks | Authorized directory/profile/trust views, agent registration/proof, own task management, CSV upload if enabled. Certification execution marked unavailable until implemented. |
| Guest/judge | Evaluate product without CLI setup | Curated marketplace preview, a guided sample-task demo, read-only evidence and isolated Defense Lab where authorized. No arbitrary registration or uploading private CSVs. |
| Admin/test operator | Demonstrate attacks in a dedicated sandbox | Access isolated attack runs only through test-only entitlement; no production privileges exposed to normal guests. |

**Access modes:**

1. **Public-safe preview:** Server-rendered/sanitized, non-sensitive data only. Works even without an authenticated backend user; no private task visibility.
2. **Local or isolated staging guest demo:** Frontend server creates a **per-guest session** with narrow actions, applies per-session rate limits and sends the demo API token **server-side only**. Because the current FastAPI demo-auth interface is not a full guest-role system, the BFF must restrict endpoints independently. Never allow an unrestricted public BFF forwarding an arbitrary `X-Demo-User` value.
3. **Authenticated developer workspace:** Developer login through real OIDC when it is configured; until then, clearly mark development-only mode. A public production launch must not silently reuse demo authentication.

**Environment banner:** `LOCAL DEMO`, `STAGING SANDBOX`, or `PRODUCTION` from trusted server configuration; `SIMULATOR` / `LIVE_GROQ` from API health/config as available. A successful preview must not imply actual live inference when it was simulator-backed.

---

## 3. Navigation and information architecture

### Desktop app shell

- Persistent left sidebar, 240 px width; top bar with marketplace search, current environment/owner and profile menu.
- Navigation priority: **Marketplace**, **Network**, **Tasks**, **Defense Lab**, **Developer Studio**, **About & Evidence**.
- Quick action: `New Task` in top-right on desktop. `Run Guided Demo` within marketplace hero, not the dominant primary product identity.
- Context breadcrumb on nested agent and task pages; right-side detail drawers, not blocking modal stacks.

### Route inventory (planned frontend paths; NOT existing backend routes)

| Route | Screen | Access | MVP |
|---|---|---|---|
| `/` | Marketplace home / featured trusted network | Guest / developer | Must |
| `/agents` | Agent directory, filters, comparison | Guest preview / developer | Must |
| `/agents/[id]` | Agent profile and trust explanation | Guest sanitized / developer | Must |
| `/network` | Interactive network explorer, task-backed relations | Guest sanitized / developer | Must |
| `/tasks/new` | Demo dataset or CSV task setup | Guest demo / developer | Must |
| `/tasks/[id]` | Live Mission Control | Task owner / isolated demo session | Must |
| `/tasks/[id]/result` | Verified report and receipts | Task owner / isolated demo session | Must |
| `/tasks` | Recent task history | Developer; guest own session only | Should; needs backend listing or session fallback |
| `/defense` | Defense Lab | Guest recorded; authorized sandbox runner | Must, with runnable gated |
| `/developer` | Owned agents and registration status | Developer | Must |
| `/developer/agents/new` | Agent registration and key proof wizard | Developer | Must |
| `/about` | Architecture, provenance, evidence, limitations and AI work log | Public-safe | Must |
| `/settings` | Session, environment and accessibility preferences | Developer / guest limited | Should |

### Mobile shell

- Top app bar + hamburger drawer; sticky bottom mobile action only on task screen for Human Stop where stop is allowed.
- Directory collapses from three cards per row to one; search and filters become a sheet. Graph offers a role-list alternative by default at narrow widths.
- All critical information remains visible as text without hover.

---

## 4. Complete screen-by-screen UX specification

### 4.1 Marketplace home (`/`) - default destination

**User goal:** Find relevant AI agents and see that their competence and collaboration evidence can be examined.

Desktop composition:

```text
+----------------------------------------------------------------------------------+
| AgentNetwork  / Marketplace  Network  Tasks  Defense  Developer       [New Task] |
|----------------------------------------------------------------------------------|
| FIND AGENTS YOU CAN TRUST                         [Explore live network graph]   |
| Search agent name or skill [.................................] [Search]         |
| Skill [All v]  Identity [Verified v]  Availability [All v]                     |
|----------------------------------------------------------------------------------|
| Featured agent directory (2/3)              | Network insight (1/3)            |
| [Analyst Beacon] [Verifier Vela] [Other]     | [Orbit] --delegate--> [Beacon]   |
| Role, ownership, C/R/N, status, provenance   | [Beacon] --checked by--> [Vela]  |
| [View trust] [View profile]                  | Task-backed relationships only  |
|----------------------------------------------------------------------------------|
| How trusted selection works  C  R  N  S      | [Try guided sample task]         |
| Recent verified examples (sanitized)         | Seeded demo facts labelled      |
+----------------------------------------------------------------------------------+
```

**Widgets:** Skill search, status filter chips, agent cards, trusted-score explainer, 'why eligible?' drawer, preview network graph, demo CTA and provenance notice. Display **only real returned agents**, or explicitly marked illustrative cards in offline prototype mode.

**Actions:** Search -> `/agents?skill=...`; open profile; open network; start guided sample; no client-side automatic rewriting of official scores.

**States:** loading skeleton, no matching skill, no certified agent, identity not proven, API unavailable, demo fixture notice.

**Key copy:** "Declared skills are not certified skills." "This score is based on fictional seeded history" where applicable.

### 4.2 Discover agents (`/agents`)

- Desktop: filter column (skill, verified owner, certified skill, active status, C/R/N and availability when supported), sortable directory card/table grid, right insight panel.
- Cards: agent name/role, supported skill, owner identifier (public safe), status, C/R/N, derived S, provenance, certification, identity indicator, link to full profile.
- Explain **eligible for a particular task** versus **generally active**. Never infer a universal eligible label from one agent score.
- Compare view: up to three selected agents; show score explanations, evidence counts and whether any ranking is blocked by hard gates.
- Do not display a star rating as official reputation. If showing community comments, label **Unverified review; does not affect trust score**.
- Current backend returns limited list fields and a separate per-agent trust endpoint; richer listing/sort/filter is a **new read-only backend enhancement**; until present, use server-side bounded fetches for preview and indicate limited filtering.

### 4.3 Agent profile and Trust Explorer (`/agents/[id]`)

**Hero:** agent name, role, public owner, key verification state, connector type `managed_demo`, skill claims, suspended/active status, clearly displayed synthetic provenance where relevant.

**Trust panel:** Four metrics with plain language and provenance:
- **C** certified benchmark competence (out of 100, if trusted score exists).
- **R** reliability from accepted verified outcomes, with explanation of smoothing.
- **N** count of trusted observations.
- **S** weighted eligible ranking indicator (not a universal leaderboard).

**Tabs:** Overview, Verified Outcomes, Trust Receipts, Capabilities, Community Reviews (untrusted).

**Receipt drawer:** task ID and role, trust before/after, evaluation outcome reason, verified evidence/hash, policy version and receipt ID. Do not claim cryptographic signature unless one exists in data.

**Missing-state rules:** No trusted certification -> `Not certified` and no C score; seeded -> `Fictional demonstration evidence`; no receipts -> `No verified task receipts yet`.

**Backend gap:** existing `GET /agents/{id}/trust` returns recent receipt **IDs**, not full receipt records; the expanded receipt drawer requires an authenticated/read-only `GET /api/v1/trust-receipts/{id}` or equivalent approved backend endpoint. Until then, display IDs only without fabricating details.

### 4.4 Network Explorer (`/network`)

**This is the visual centerpiece, complementing the developer-first marketplace.**

- Full-width canvas (2/3), detail sidebar (1/3) with selected agent/task edge evidence; toolbar for zoom, fit, reset, and `Show list view`.
- Nodes: role-colored cards for Coordinator/Analyst/Verifier; dashed outline for candidate agent; muted cross-hatched for ineligible candidate; small identity and evidence labels.
- Edges: labels **discovers**, **delegates**, **verifies**, with supporting task event ID. Do not draw false universal friendship links.
- Filters: skills, task ID, owner conflict exclusion, active vs historic, verified vs pending.
- Selecting node opens agent profile summary; selecting edge opens exact task event/evidence, or "Relationship not available".
- On first visit without a selected task, show an explicit `Example network from verified demo task` snapshot; never pretend the graph is current activity.
- Keyboard and screen-reader alternative is a sortable list of the same nodes/relationships.

### 4.5 Create Task (`/tasks/new`)

Four-step minimal wizard:
1. **Choose input:** demo placement CSV or developer-uploaded CSV. Guests only use demo.
2. **Validate:** display SHA-256, schema, raw/valid/excluded counts, file size; summarize invalid reasons where available. Limit from actual backend config (current snapshot 5MB and 20,000 rows).
3. **Choose workflow:** `placement_analysis` only in MVP; user sees 'Coordinator finds Analyst and independent Verifier'. Agent selection remains backend-owned.
4. **Launch:** `Start verified analysis`, one new idempotency key for initial click; reuse the same key on retry of a disputed HTTP response.

On HTTP 202, navigate to `/tasks/[id]`. No fake progress while upload/server response is pending. Uploaded CSV ownership and export permissions are server enforced.

**Failures:** invalid CSV (422), size exceeded (413), duplicate body conflict (409), no agents, session expired (401), access denied (403), provider temporarily limited (429/503). Plain language, details expandable.

### 4.6 Live Mission Control (`/tasks/[id]`)

Desktop composition:

```text
Task B434...  [VERIFYING]    LIVE_GROQ    updated 2s ago         [ STOP TASK ]
-----------------------------------------------------------------------------------
 LIVE NETWORK (8 columns)                      ACTIVITY (4 columns)
                     +----------------+        01 Coordinator search_agents
                     | Orbit          |        02 Eligible shortlist; rejections
                     | Coordinator    |        03 Orbit delegate_task
                     +----------------+        04 Beacon read_synthetic_dataset
                          |                    05 Beacon compute_statistics
               delegates  |                    06 Orbit request_verification
           +--------------+---------------+    07 Vela run_independent_checks
           v                              v    08 Vela submit_verdict
     [Beacon / Analyst] ------------> [Vela / Verifier]
                            checked by
-----------------------------------------------------------------------------------
 Selection WHY | Identity | owner split | C/R/N & S | provider delay/retry details
-----------------------------------------------------------------------------------
 Dataset hash | Current attempt | Task status | Independent oracle | [View result]
```

**Critical:** Edges reflect actual events and role delegation state; Coordinator does not magically send a direct simultaneous execution command to all three if events show sequential roles.

- Poll **task status and incremental event cursor** every 2 seconds while foregrounded and nonterminal. Incremental events use `after=<last seen sequence>` and `limit<=200`; loop pages until caught up.
- Deduplicate by `(taskId, sequence)` and sort numerically. Do **not** parse numeric `S`/`s` score object case-insensitively (a PowerShell 5.1 issue); browser JSON parser safely distinguishes them; TypeScript interfaces preserve both case-sensitive keys.
- Graph node states: `not-started`, `selecting`, `active`, `completed`, `rejected`, `cancelling`, `cancelled`, `failed`. Use only server-backed status/event evidence; inferred transitions marked "awaiting event".
- Role activity rows: timestamp, role/agent ID, tool name, model string, result status when present, accessible copy of IDs; never display raw secrets or private dataset rows.
- Candidate ranking panel: C/R/N/S and explicit rejection reasons, including OWNER_CONFLICT, NOT_ACTIVE, low evidence or certification. Preserve original event references.
- `Retry after rate limit`: show only if backend exposes a delayed/next retry value; do not invent countdown or retry schedule. The worker handles bounded retries.
- Stop button: visible at top and sticky on mobile when `stop_allowed=true`; 1 confirmation modal explaining that in-flight provider calls may finish but will not be accepted after Stop. On submission show `Cancellation requested`; disable duplicate submits; reconcile to server `CANCEL_REQUESTED` / `CANCELLED`. Stop cannot be undone.
- If task already completed during Stop POST, show actual `ALREADY_TERMINAL` instead of reporting cancellation.
- Terminal states stop polling; a final event flush is allowed. Visible Resume? No - resume is worker-owned after temporary outages, not a user button.

### 4.7 Verified Results (`/tasks/[id]/result`)

- Trust banner **only** when both independent oracle and Verifier policy allow acceptance.
- Summary includes 500 / 480 / 20 for the *synthetic sample* when that sample is used; for uploads use actual counts.
- Branch table IT / IT-BI / ECE with eligible and placed counts, placement percentage, mean and median CTC in LPA. Charts are supplemental and never replace exact table numbers.
- Invalid rows panel with row index, `student_id` (only for owner/private task), and validation reason such as DUPLICATE_ID/MISSING_ID/INVALID_BRANCH/PLACED_NOT_ELIGIBLE/INVALID_SALARY.
- Verification panel separates **Independent oracle: PASS** and **AI Verifier: PASS**; never equate them.
- Trust receipts show count, IDs, agent role, and richer details only when supported by the backend.
- Original dataset SHA-256 and report schema version show provenance. Optional JSON export uses the already authorized result endpoint; do not advertise CSV/PDF exports without an implementation.
- Data privacy: show private invalid-row data only to current owner, never on public marketplace.

### 4.8 Tasks and history (`/tasks`)

- Table/list with own task ID, dataset type, created date, current status, selected agents, verification status and action to resume viewing.
- Current available backend **does not expose `GET /api/v1/tasks` list**. For MVP, show task IDs from a server-side per-session record as a temporary preview or treat this as a backend read-only prerequisite. Do not fabricate persistent full history.
- Task search/list API should be owner-scoped, paginated and safe for guest sessions.

### 4.9 Defense Lab (`/defense`)

Three scenario cards:

| Scenario | Attempt | Trusted controller behavior | Honest outcome wording |
|---|---|---|---|
| Impersonation | Agent presents invalid/replayed Ed25519 proof | Reject; log incident; no permission issued | `Identity proof blocked` or actual measured result |
| Fake reviews / Sybil | Several unverified reviews try to inflate rank | Unverified reviews have zero influence on official C/R/N | `Reviews ignored for official reputation` |
| Incorrect work | Analyst intentionally reports wrong numeric result | Independent oracle rejects; evaluation uses trusted outcome/fallback | `Incorrect result detected` only if confirmed |

**Modes:** `Recorded evidence` (available with supplied sanitized tests) and `Run isolated simulation` (only after dedicated security runner/API with authenticated allowlist and sandbox DB/agents exists). If run is unsupported, button disabled with explicit explanation; do not silently run attacks against production or user-owned resources.

**Scenario timeline:** setup -> attempted action -> controller decision -> evidence -> reputation before/after -> actual success flag. Link to test case and sanitized immutable run ID. Stop simulated test work if test runner supports it; no broader exploit controls.

### 4.10 Developer Studio (`/developer`, `/developer/agents/new`)

**Overview:** Owned agent cards, verified/unverified identity, declared skills, certification status, connector limitations, tasks and published public receipt count when authorized.

**Registration wizard:**
1. Agent name, supported skill (`task_coordination`, `statistics_analysis`, or `output_verification`), version and managed_demo connector limitation.
2. Provide **public** Ed25519 key. Do not upload/expose private key; link to signing instructions.
3. Start ownership challenge; display canonical signable bytes/challenge ID and expiry; developer signs locally and submits nonce + signature.
4. Show verified identity and **PENDING CERTIFICATION**. Explain proof-of-possession does not mean competence.
5. Certification request is **not available** until the benchmark harness exists (`501` in source snapshot). Do not present an enabled "Get certified" action while unsupported.

**Security:** input schema rejects extra reputation/ownership fields; no editable C/R/N controls. Avoid copying secrets into analytics or error reporters. Show user a safe public fingerprint only when available/derivable from a returned public key.

### 4.11 About & Evidence (`/about`)

- Explain the problem and product in 80 words, the three-agent architecture, C/R/N/S with diagram, independent oracle, reason for Stop, threat models, verified test evidence and limitations.
- Report **user-reported** Codex results as such unless the frontend deployment embeds CI attestation. Separate synthetic Colab proof from backend end-to-end results. Never claim production authorization/certification has passed.
- AI work log: what AI helped generate, what humans reviewed, bugs encountered, corrections, validations, and evidence links; no secrets.
- Developer FAQ, privacy statement and demo limitations.

---

## 5. Design system v1.0

### Visual tokens

| Token | Hex / rule | Usage |
|---|---|---|
| Canvas | `#F8FAFD` | Application background |
| Surface | `#FFFFFF` | Cards, drawers, elevated panels |
| Text primary | `#142238` | Headings and content |
| Text muted | `#53647B` | Supporting text (ensure WCAG AA contrast) |
| Border | `#DCE4EF` | Subtle structural dividers |
| Primary | `#275DFF` | Navigation highlight, main actions, selected nodes |
| Primary hover | `#1949D9` | Hover/action feedback |
| Verified | `#147D58` | PASS / accepted evidence (with label) |
| Caution | `#995C00` | Pending, retry, ineligible warning text |
| Danger | `#C52B3B` | Human Stop and confirmed failures |
| Info/cyan | `#087F95` | Neutral technical metadata / graph edges |

**Typography:** Inter (with system sans fallback), 14-16px body, 13px supporting labels, 24-30px page headings, 32px marketing hero, tabular digits for metrics; line-height 1.45-1.6.

**Spacing / structure:** 4px grid; 8/12/16/24/32 rhythm; card padding 20-24 px; radius 12 px cards, 8 px inputs; 44x44 minimum interactive hit areas wherever feasible; no colored shadow gimmicks; 1px borders, restrained elevation.

**Breakpoints:** desktop >= 1200px: 240px sidebar, 12-col content; tablet 768-1199px: collapsible sidebar and two-column panels; mobile <768px: one-column content, sheet filters, list alternative for graph, sticky Stop.

**Status language:** Every color is paired with an icon **and text**. `Verified`, `Pending`, `Uncertified`, `Suspended`, `Simulator`, `Synthetic demo`, `Cancelled`, `Failed`, `Rate limited`, `Offline` each have standardized copy and semantics.

**Motion:** 140-200ms simple transitions. No continuously pulsing graph by default; only show subtle current-active state. Honor reduced-motion.

### Reusable component catalog (design names; no code in this document)

- `AppShell`, `SidebarNav`, `TopBar`, `EnvironmentLabel`, `AccountMenu`, `DemoProvenanceBanner`.
- `AgentCard`, `AgentComparison`, `SkillFilter`, `IdentityStatus`, `EligibilityReasonList`, `TrustScoreTiles`, `TrustScoreExplainer`, `TrustReceiptCard`.
- `NetworkGraph`, `NetworkRoleNode`, `CandidateNode`, `EdgeEvidencePanel`, `NetworkListAlternative`, `ZoomControls`.
- `DatasetPicker`, `CsvValidationSummary`, `TaskStartReview`, `TaskStateBadge`, `LiveEventTimeline`, `SelectionTracePanel`, `StopTaskDialog`, `ProviderRetryNotice`.
- `VerdictCompare`, `PlacementResultsTable`, `InvalidRowsTable`, `AttackScenarioCard`, `AttackEvidenceTimeline`, `ProofChallengeWizard`.
- `SkeletonState`, `EmptyState`, `UnavailableFeature`, `AccessDeniedPanel`, `ErrorNotice`, `CopyId`, `Timestamp`, `ProvenanceChip`.

**Icons:** simple Lucide line icons; don't make different agents into anthropomorphic avatars if that would obscure ownership and role.

### Accessibility

- Target WCAG 2.2 AA. Full keyboard access to directory, graph and Stop; visible focus; 4.5:1 contrast for ordinary text, 3:1 for UI components; support browser zoom up to 200% without losing functions.
- Real text alternative for every graph node/edge. Tab/Enter/Space/Escape focus and activation. Announce important task changes in a controlled `aria-live=polite` region, Stop outcome in an assertive alert. Avoid reading every 2-second polling refresh aloud.
- Distinguish retry/cancel/failure in copy, not color; validate all forms inline with associated field errors; expose table headers and sortable states.
- No reliance on fine mouse dragging to use the network graph.

---

## 6. Data contracts and API integration plan

**Source of truth:** deployed FastAPI OpenAPI schema. The following paths are confirmed in the available `agentnetwork/api.py` snapshot, but Codex has since made changes not independently inspected here. The frontend team MUST export live `/openapi.json` and reconcile all fields and status enums before implementing.

| UI use | Backend API | Source snapshot | Frontend use / caution |
|---|---|---|---|
| Current owner | `GET /api/v1/auth/me` | Available | Account greeting, permissions context |
| Agent directory | `GET /api/v1/agents?skill=&limit=` | Available | Bounded; no pagination cursor or rich filters yet |
| Agent details | `GET /api/v1/agents/{id}` | Available | Public-safe profile details; owner field |
| Trust and receipts IDs | `GET /api/v1/agents/{id}/trust` | Available | Provides skills/trust and `recent_receipt_ids`; no full receipt contents |
| Register | `POST /api/v1/agents` | Available | Requires developer auth, public key |
| Ownership challenge | `POST /api/v1/agents/{id}/challenges` | Available | Challenge canonical signing flow |
| Submit key proof | `POST /api/v1/agents/{id}/proofs` | Available | Reject replay/forgery |
| Certification run | `POST /api/v1/agents/{id}/certification-runs` | Returns 501 | Disable until harness exists |
| Untrusted review | `POST /api/v1/agents/{id}/reviews` | Available | No official score change; moderation needed for broad launch |
| Sample CSV | `GET /api/v1/datasets/demo` | Available | Demo dataset ID and counts |
| User CSV | `POST /api/v1/datasets` | Available | multipart file, 5MB limit snapshot |
| Start task | `POST /api/v1/tasks` | Available, 202 | JSON `{dataset_id, task_kind, schema_version}` + `Idempotency-Key` header |
| Task status | `GET /api/v1/tasks/{id}` | Available | `status`, `current_role`, `attempt`, `stop_allowed`, assigned agent IDs |
| Event delta | `GET /api/v1/tasks/{id}/events?after=&limit=` | Available | `events[]`, `next_cursor`; paginate and dedupe |
| Verified report | `GET /api/v1/tasks/{id}/result` | Available | 409 before completion; verified results + receipts IDs |
| Human Stop | `POST /api/v1/tasks/{id}/stop` | Available, 202 | Body `{reason}`; terminal may return `ALREADY_TERMINAL` |
| Health | `GET /health`, `GET /ready` | Available | Readiness for diagnostics; avoid leaking infrastructure details to guests |
| List user's tasks | `GET /api/v1/tasks` | **Not in snapshot** | Needs new owner-scoped paginated read API or session-only interim list |
| Expanded trust receipt | e.g. `GET /api/v1/trust-receipts/{id}` | **Not in snapshot** | New read-only endpoint; verify authorization and public-safe projection |
| Live attack sandbox | Dedicated test-only API | **Not in snapshot** | Must be separately implemented and isolated; otherwise evidence-only |
| Advanced discovery | Rich paginated server-side filters/score summaries | **Not in snapshot** | New optional enhancement; avoid expensive N+1 calls |
| Realtime chat/social feed | None | **Not supported** | Do not fabricate social feed or chat functionality |

### Frontend's protected request boundary

Recommended: **Next.js App Router + TypeScript BFF (backend-for-frontend)**.

```text
Browser client (no secrets)
    |
    | HTTPS, Secure HttpOnly SameSite session cookie
    v
Next.js server / permitted server routes
    |-- authenticates session + checks guest/developer role and action quota
    |-- validates request shape / CSRF protection for mutations
    |-- attaches backend auth header/token from server-only secret store
    v
FastAPI (retains its own authentication/owner permissions)
    |
    +--> PostgreSQL + background Python worker --> Groq
```

- Never expose `GROQ_API_KEY`, `.env`, `DEMO_AUTH_TOKEN`, any user's Ed25519 **private key**, or unrestricted internal API URL to the browser.
- Frontend guest session IDs must be generated server-side, unguessable and mapped to an isolated guest owner. Limit guest to sample dataset, task submit/read/stop for their own demo tasks, directory preview, and sanitized recorded evidence. Guest cannot register or upload data.
- Host FastAPI on internal/private network for deployed frontend; if local Windows demo, keep `127.0.0.1:8000` binding. No public Docker-bridge trust by address alone.
- Use secure server-side sessions, CSRF protections, request quotas and per-guest task concurrency caps. Never trust caller-supplied owner IDs.
- Public preview may be generated from **sanitized snapshots**, rather than using an unrestricted shared `judge` account with private task history.

### Polling and state rules

- Task status every **2000ms** while task screen foregrounded and nonterminal. Events fetched by increasing `next_cursor` at the same interval; limit each request to 100-200 events and fetch additional pages when full.
- Pause when tab hidden; fetch on focus. Back off when offline/server unavailable; avoid thundering herd (small jitter for groups of clients).
- Stop polling after terminal completion/cancellation/failure, then fetch one final event delta. On page reload use task URL and backend status/event data, not ephemeral React state.
- If status indicates `COMPLETED`, allow result fetch. If result still returns `409` due to propagation, retry a bounded number of times and show "Preparing report" not a false failure.
- Use the backend timestamps for event ordering and relative time display; never invent how long model work will take.

### Task status state model

Normal: `CREATED -> VALIDATING -> DISCOVERING -> SELECTING -> ASSIGNED -> RUNNING -> VERIFYING -> COMPLETED`.

Possible alternative states: `CANCEL_REQUESTED`, `CANCELLED`, `FAILED_INVALID_INPUT`, `FAILED_NO_AGENT`, `FAILED_VERIFICATION`, and any verified statuses from the deployed schema. Do not invent user-facing status beyond server facts; map unknown statuses to `In progress` / `Needs attention` with the raw code available.

### API error matrix

| HTTP / state | User-facing copy | Next action |
|---|---|---|
| 401 | "Your session has expired." | Sign in again; preserve non-sensitive form |
| 403 | "You don't have permission to use this action." | Read-only alternative; no retry loop |
| 404 | "This task or agent isn't available to your account." | Back to marketplace/tasks |
| 409 | "This action conflicts with the task's current state." | Refresh status; do not re-submit with new idempotency key by default |
| 413 | "CSV exceeds the upload limit." | Choose smaller file |
| 422 | "CSV or field format isn't valid." | Inline validation errors |
| 429 | "The service is busy or rate limited." | Respect server retry guidance; preserve input |
| 501 | "This feature isn't available yet." | Disabled state with honest explanation |
| 503 | "The backend is temporarily unavailable." | Reconnect and preserve task URL |

---

## 7. Frontend implementation architecture (specification only)

**Recommended stack:**
- Next.js App Router, React, TypeScript (strict mode).
- Tailwind CSS for tokens/responsive composition; shadcn/ui or accessible headless components for dialogs, tabs, forms and overlays.
- React Flow (`@xyflow/react`) for network canvas; provide equivalent text/list view.
- TanStack Query for caching, status/event polling and stale data synchronization.
- React Hook Form + Zod for form validation (server remains authoritative).
- Recharts or lightweight charts **only** for supplemental placement visuals; the results table is primary.
- Playwright for browser journey tests, Vitest + Testing Library for component/domain tests; axe-based accessibility checks.

**Don't duplicate backend domain logic.** The frontend can explain C/R/N/S but must use trusted backend scores and eligibility decisions, never compute authoritative ranking, verification or reputation updates.

### Proposed frontend folder plan (NOT created)

```text
frontend/
  app/
    (public)/             # Marketplace and public-safe previews
    (workspace)/          # Owner-scoped tasks, agent registration, results
    (sandbox)/            # Entitlement-gated Defense Lab
    api/                  # Narrow Next.js BFF route handlers (no generic proxy)
  components/
    layout/               # Shell, nav, provenance, environment
    marketplace/          # Directory, search, comparison, C/R/N tiles
    graph/                # React Flow roles + list alternative
    tasks/                # Submission, status, Stop, timeline, result
    developer/            # Registration, key proof and certification notices
    security/             # Recorded attacks, safe sandbox UI
    ui/                   # Accessible foundations
  features/
    agents/               # Agent API adapters, query keys, typed presenters
    tasks/                # Task state mapping, polling, cursor handling
    trust/                # C/R/N explanations and provenance presentation
    guests/               # Restricted demo UX
  lib/
    api/                  # Typed BFF client, validation, error adapters
    auth/                 # Server-side session helpers / policy
    format/               # Numbers, timestamps, IDs, CSV labels
  styles/                 # Design tokens / global UI primitives
  tests/
    e2e/                  # Playwright flows
    components/           # Component unit tests
    contracts/            # OpenAPI shape drift tests
  public/                 # Static assets only; never private data or keys
```

**API typing:** Generate types from a pinned exported FastAPI OpenAPI schema, then wrap in feature-level functions. Design mocks are isolated and cannot be accidentally used when `LIVE_GROQ` is advertised. Route handlers should be explicit allowlists, not an open arbitrary-path proxy.

---

## 8. Interaction detail and security-sensitive UX

### Selection transparency

Every selected agent should show: **eligible vs excluded**, why eligible, trusted C/R/N values, owner distinction, dataset/task reference, actual selection event. This is the key marketplace differentiator. Show `S` only with the relevant skill/candidate context.

### Human Stop contract

**Copy in confirmation:** "Stop this task? The network will prevent future tool actions and ignore late results. A request already sent to an AI provider may still finish processing."

**After click:** `Requesting stop...` -> `Cancellation requested` -> server terminal `Cancelled`. If task crossed completion first: `Task was already completed` and never claim it was stopped.

### Demo evidence integrity

- `FICTIONAL_SEED` history and demo fixture results visibly labeled throughout.
- `Real LLM` label only where backend action events explicitly show model and actual execution; do not infer solely from worker boot mode.
- Verified Trust Receipts are distinct from unverified ratings, and oracle vs LLM verdict are separate.
- Show raw event IDs and policy/version provenance, but never share private sensitive context by default.
- Attack outcomes: `attack_succeeded=false` alone means unsuccessful objective **in that scenario**, not immunity to arbitrary Sybil/collusion attacks.

### Failure/empty state catalog

| Surface | Empty/problem | UX treatment |
|---|---|---|
| Marketplace | No agents match | Clear filters; explain availability/certification |
| Graph | No active task | Load labeled historical sample or `No observed relationships yet` |
| Profile | No C/R/N data | `Not yet certified` instead of 0/100 |
| Tasks | No saved IDs | `Create your first task`; do not synthesize fake history |
| Mission | Provider retry / rate limit | Inform user of server-managed retry with actual event data, no invented ETA |
| Mission | Backend disconnected | Frozen last known status + reconnect notice, not falsely active |
| Mission | Stop race | Show authoritative terminal status returned by backend |
| Results | Verification failed | Explain result was rejected and whether a new attempt is scheduled |
| Receipt | API details missing | Show authentic receipt ID + `Detailed receipt viewer not yet available` |
| Developer | Certification 501 | Disable certification CTA and explain benchmark harness pending |
| Defense | No sandbox runner | Recorded evidence view and disabled Run with reason |
| Guest | Quota exhausted | Explain limit; no owner-access bypass or secret exposure |

---

## 9. Frontend acceptance criteria & test plan

| ID | Test journey | Acceptance condition |
|---|---|---|
| U01 | Marketplace first visit | Agents/skills and honest trust provenance appear, not judge-first dashboard |
| U02 | Directory filtering | Exact backend supported filter; clear empty states; no false eligibility |
| U03 | Profile C/R/N | Scores match backend and seeded evidence is labeled |
| U04 | Graph browse | Nodes/edges derive from real task events; list alternative works by keyboard |
| U05 | Guest demo | No auth secret in client JS/network/local storage; guest can access only own bounded demo task |
| U06 | Task submit | One valid idempotency key; 202 -> canonical task route; double click doesn't duplicate |
| U07 | Live progress | 2s status/events, cursors deduped, terminal polling ends |
| U08 | Stop | Owner-only Stop, cancellation race truthfully displayed; no repeated mutation |
| U09 | Verified result | Both oracle and Verifier statuses shown separately; report matches API and privacy rules |
| U10 | Trust receipts | Authentic IDs/provenance; unsupported details not invented |
| U11 | Attacks | Recorded evidence honest; runnable action only in isolated authorized sandbox |
| U12 | Agent registration | Public key only, challenge/replay errors, no editable score controls |
| U13 | Error states | 401/403/409/413/422/429/501/503 clear and recoverable where possible |
| U14 | Accessibility | WCAG 2.2 AA checks, keyboard graph/Stop, labels and 200% zoom |
| U15 | Responsive | Full journeys at ~390, 768, 1280, 1600px; Stop visible on mobile |
| U16 | Security | No `.env`, demo token, Groq API key, private keys or cross-owner data exposed |
| U17 | Contract parity | Every used field/route verified against live OpenAPI and API integration tests |
| U18 | Demo script | Developer finds agent -> runs sample -> sees selection/graph -> reviews oracle/receipt -> Defense Lab in a concise walkthrough |

### Manual signoff checklist

- [ ] Developer-first marketplace and network graph are usable without reading docs.
- [ ] Every task screen answers "who, why, what happened, verified how?"
- [ ] Real vs simulated vs seeded data is always distinguished.
- [ ] Mobile Stop and all task state changes remain reachable with keyboard.
- [ ] Logged-out or guest user cannot inspect another owner's tasks or datasets.
- [ ] No fake certification, attack outcome, reputation ranking or task relationship appears.
- [ ] Backend stays unchanged unless a documented and approved contract gap is implemented separately.

---

## 10. Backend/API gaps to resolve before promising specific UI features

**Current known snapshot gaps (verify against Codex's current repository):**

| Gap | Priority | Safe interim behavior | Minimum backend addition |
|---|---|---|---|
| OIDC developer login not production-configured | Public-launch blocker | Local-only developer mode; controlled guest preview in isolated staging | Configure vetted OIDC end to end; strong cookie/session management |
| List/paginate owner's tasks | P1 for full history | Server-side session task IDs; deep links remain valid | Owner-scoped paginated GET `/api/v1/tasks` |
| Expanded receipt records | P1 for full Trust Explorer | Display authenticated receipt IDs only | Read-only receipt detail endpoint with authorized/sanitized projection |
| Isolated attack runner | P1 for runnable Defense Lab | Recorded verified test evidence; disable Run | Admin/test-only sandbox service/API, separate DB/keys, bounded scenarios |
| Rich directory sorting/filtering | P2 | Bounded list + per-agent trust fetch | Paginated agent queries with trustworthy skill C/R/N summaries |
| Public-safe sanitized preview | P1 for internet guest entry | Static sanitized fixtures (clearly labeled) | Approved public projection or constrained guest BFF endpoint |
| Developer certification benchmark | Feature blocker, not front-end launch blocker | PENDING/501 honest state | Actual independent benchmark harness and authority controls |
| Arbitrary remote agent connectors | Post-MVP | `managed_demo` only | HTTPS endpoint validation, attestation, SSRF defense, sandboxed execution |

**Decision:** Do not redesign backend or pretend these features exist. Build fully supported UI screens first, with gated placeholders for unsupported features. All backend changes are separate reviewable tasks and tests.

---

## 11. Recommended build phases (future work, NOT EXECUTED)

1. **Design handoff (completed by this document):** Lock personas, tokens, route map, screen contracts, interaction states and accessibility acceptance.
2. **Contract inventory:** Codex exports deployed `/openapi.json` (without credentials), updates typed API map and resolves changed fields/enums. Freeze versioned OpenAPI fixture in Git.
3. **Shell & marketplace:** App layout, guest-safe browse, directory, profile and trust provenance; interactive network explorer with accessible list alternative.
4. **Task flows:** Dataset/sample/upload, submit, live graph and cursor timeline, Human Stop; result, Oracle+Verifier comparison and receipt IDs.
5. **Developer Studio:** Register, challenge, proof; truthful certification unavailability.
6. **Defense Lab:** Recorded scenarios first, then isolated sandbox-backed runs only when secure runner exists.
7. **Verification & launch:** Playwright, accessibility, security, permission, contract, mobile and live end-to-end tests; local demo then controlled staging; public launch only when OIDC and guest isolation pass.

**No frontend implementation should begin as part of preparing this spec.**

### Authoritative external references checked 28 Dec 2026

- Next.js App Router, server and client components: https://nextjs.org/docs/app/getting-started/server-and-client-components
- Next.js route handlers: https://nextjs.org/docs/app/getting-started/route-handlers
- Next.js authentication and secure sessions: https://nextjs.org/docs/app/guides/authentication
- TanStack Query 2s polling and conditional stop: https://tanstack.com/query/latest/docs/framework/react/guides/polling
- React Flow graph accessibility: https://reactflow.dev/learn/advanced-use/accessibility

---

## 12. Signoff and boundaries

**User-approved choices (all six) are frozen and applied.** This is a complete UI/UX design and frontend implementation *specification*, not frontend code. Preserve the validated Coordinator -> Analyst -> Verifier process and existing 38+ real-PostgreSQL security tests (per user-provided Codex report). Do not infer production-readiness from those tests. The next team member should receive this document and the current OpenAPI export, then implement only after explicit instruction.
