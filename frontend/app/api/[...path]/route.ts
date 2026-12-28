import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { runScenario } from "@/lib/lab";
import {
  terminal,
  type Agent,
  type Dataset,
  type Entry,
  type Session,
  type Summary,
  type Task,
  type Delta,
} from "@/lib/domain";
import type { components } from "@/lib/openapi";

type Schema = components["schemas"];
type Local = {
  user: string;
  expires: number;
  history: Entry[];
  role: Session["role"];
  limit: number;
  window: number;
  submitting: boolean;
  keys: Set<string>;
  uploads: Map<string, Dataset>;
};
const globalStore = globalThis as typeof globalThis & {
  anSessions?: Map<string, Local>;
  anLocalOperator?: boolean;
};
const sessions = (globalStore.anSessions ??= new Map<string, Local>());
const role =
  globalStore.anLocalOperator === true && process.env.AN_ROLE === "operator" && process.env.LAB_PYTHON
    ? "operator"
    : process.env.AN_ROLE === "developer"
      ? "developer"
      : "guest";
const uuid = z.uuid();
const skill = z.enum(["statistics_analysis", "output_verification", "task_coordination"]);
const register = z.strictObject({
  name: z.string().trim().min(2).max(150),
  skill_key: skill,
  public_key_b64: z
    .base64()
    .length(44)
    .regex(/^[A-Za-z0-9+/]{43}=$/),
});
const proof = z.strictObject({
  challenge_id: uuid,
  nonce: z.string().min(1).max(100),
  signature_b64: z.base64().length(88),
});
const port = process.env.AN_API_PORT || "8000";
const local = /^(localhost|127\.0\.0\.1):\d+$/;
class Failure extends Error {
  constructor(readonly status: number) {
    super();
  }
}
function deny(status: number): never {
  throw new Failure(status);
}
const json = (data: unknown, status = 200) =>
  NextResponse.json(data, { status, headers: { "Cache-Control": "no-store" } });
async function handle(req: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  try {
    const host = req.headers.get("host") || "";
    const post = req.method === "POST";
    if (
      !local.test(host) ||
      !/^\d{1,5}$/.test(port) ||
      req.headers.get("x-agent-ui") !== "1" ||
      ((post || req.headers.has("origin")) && req.headers.get("origin") !== "http://" + host) ||
      (req.headers.has("sec-fetch-site") && req.headers.get("sec-fetch-site") !== "same-origin")
    )
      deny(403);
    const parts = (await params).path;
    const [route, id, action] = parts;
    if (parts.some((p) => !/^[a-zA-Z0-9-]+$/.test(p)) || parts.length > 3) deny(404);
    const size = Number(req.headers.get("content-length"));
    if (post && (!req.headers.has("content-length") || size > (route === "upload" ? 5242880 : 8192)))
      deny(413);
    const now = Date.now();
    for (const [key, value] of sessions) if (value.expires <= now) sessions.delete(key);
    // Cookies are shared across ports. Keep simultaneous local workspaces distinct.
    const cookie = "an-session-" + host.split(":")[1];
    let sid = req.cookies.get(cookie)?.value || "";
    const init = post && route === "session" && !id;
    const fresh = init && !sessions.has(sid);
    if (fresh) {
      if (sessions.size >= 100) deny(429);
      sid = crypto.randomUUID();
      sessions.set(sid, {
        user: "web-" + crypto.randomUUID(),
        role,
        expires: now + 28800000,
        history: [],
        window: now,
        limit: 0,
        keys: new Set(),
        uploads: new Map(),
        submitting: false,
      });
    }
    const s = sessions.get(sid);
    if (!s || s.role !== role) deny(401);
    if (now - s.window > 60000) {
      s.limit = 0;
      s.window = now;
    }
    if (++s.limit > 150) deny(429);
    const guest = s.role === "guest";
    async function api<T>(path: string, body?: object, key?: string): Promise<T> {
      const headers = new Headers({
        "X-Demo-User": s!.user,
        "X-Demo-Token": process.env.DEMO_AUTH_TOKEN || "",
      });
      if (key) headers.set("Idempotency-Key", key);
      if (body && !(body instanceof FormData)) headers.set("Content-Type", "application/json");
      const response = await fetch(
        "http://127.0.0.1:" + port + (path.startsWith("/") ? path : "/api/v1/" + path),
        {
          cache: "no-store",
          redirect: "error",
          headers,
          method: body ? "POST" : "GET",
          body: body instanceof FormData ? body : JSON.stringify(body),
          signal: AbortSignal.timeout(12000),
        },
      );
      if (!response.ok) deny(response.status);
      return response.json();
    }
    if (init) {
      const [health, me, ready] = await Promise.all([
        api<{ llm_mode: string }>("/health"),
        api<{ developer_id: string }>("auth/me"),
        api<{ status: string }>("/ready"),
      ]).catch((error) => {
        if (fresh) sessions.delete(sid);
        throw error;
      });
      const remainingMs = s.expires - Date.now();
      if (remainingMs <= 0) deny(401);
      const res = json({
        role,
        expiresAt: s.expires,
        remainingMs,
        mode: health.llm_mode,
        owner: me.developer_id,
        ready: ready.status === "ready",
      } satisfies Session);
      res.cookies.set(cookie, sid, {
        httpOnly: true,
        sameSite: "strict",
        path: "/",
        maxAge: Math.ceil(remainingMs / 1000),
      });
      return res;
    }
    if (!post && route === "agents" && !id) {
      const me = await api<{ developer_id: string }>("auth/me");
      const { agents } = await api<{ agents: Summary[] }>("agents?limit=100");
      const visible = agents
        .filter((a) => a.fixture_seed || (!guest && a.owner_id === me.developer_id))
        .slice(0, 30);
      const results: Agent[] = [];
      for (let i = 0; i < visible.length; i += 4)
        results.push(
          ...(await Promise.all(
            visible.slice(i, i + 4).map(async (a) => {
              const root = "agents/" + uuid.parse(a.agent_id);
              const [profile, trust] = await Promise.all([
                api<Agent>(root),
                api<Pick<Agent, "skills" | "recent_receipt_ids">>(root + "/trust"),
              ]);
              return { ...profile, ...trust };
            }),
          )),
        );
      return json(results);
    }
    const demo = () => api<Dataset>("datasets/demo");
    if (!post && route === "demo" && !id) return json(await demo());
    if (!post && route === "history" && !id) return json(s.history);
    if (route === "tasks") {
      if (post && !id) {
        const { key, dataset_id } = z
          .strictObject({ key: uuid, dataset_id: uuid })
          .parse(await req.json());
        if (s.submitting) deny(409);
        s.submitting = true;
        try {
          const sample = await demo();
          const data = dataset_id === sample.dataset_id ? sample : s.uploads.get(dataset_id);
          if (!data) deny(403);
          if (!s.keys.has(key)) {
            if (s.keys.size >= (guest ? 5 : 20)) deny(429);
            if (
              guest &&
              s.history.length &&
              !terminal((await api<Task>("tasks/" + s.history[0].id)).status)
            )
              deny(409);
            s.keys.add(key);
          }
          const body = {
            dataset_id,
            task_kind: "placement_analysis",
            schema_version: "placement-csv-v1",
          } satisfies Schema["TaskCreate"];
          const result = await api<{ task_id: string }>("tasks", body, key);
          if (!s.history.some((e) => e.id === result.task_id))
            s.history.unshift({
              id: result.task_id,
              demo: data === sample,
              time: new Date().toISOString(),
              sha: data.sha256,
            });
          return json(result, 202);
        } finally {
          s.submitting = false;
        }
      }
      if (!uuid.safeParse(id).success || !s.history.some((e) => e.id === id)) deny(404);
      const task = "tasks/" + id;
      if (post && action === "stop")
        return json(await api(task + "/stop", { reason: "Human Stop" } satisfies Schema["StopRequest"]));
      if (!post && !action) return json(await api(task));
      if (!post && action === "result") return json(await api(task + "/result"));
      if (!post && action === "events") {
        const after = z.coerce
          .number()
          .int()
          .nonnegative()
          .parse(req.nextUrl.searchParams.get("after") || 0);
        const page = await api<Delta>(task + "/events?after=" + after + "&limit=200");
        // Selection can include other developers' pending registrations.
        for (const { details: d } of page.events) {
          const candidates = [...(d.analyst_candidates ?? []), ...(d.verifier_candidates ?? [])];
          candidates.forEach((c, i) => {
            if (!c.score) {
              c.name = "Uncertified candidate";
              c.owner_id = "Private";
              c.agent_id = "private-" + i;
            }
          });
        }
        return json(page);
      }
    }
    if (!post) deny(404);
    if (guest) deny(403);
    if (route === "upload" && !id) {
      if (s.uploads.size >= 10) deny(429);
      if (req.headers.get("content-type") !== "text/csv" || !size) deny(422);
      const form = new FormData();
      form.set("file", await req.blob(), "placement.csv");
      const data = await api<Dataset & { row_counts: Dataset["counts"] }>("datasets", form);
      const dataset = {
        ...data,
        counts: data.row_counts,
        bytes: size,
        schema_version: "placement-csv-v1",
      };
      s.uploads.set(data.dataset_id, dataset);
      return json(dataset, 201);
    }
    if (route === "agents") {
      if (!id)
        return json(
          await api("agents", {
            ...register.parse(await req.json()),
            skill_version: "v1",
            connector_kind: "managed_demo",
          } satisfies Schema["RegisterAgent"]),
          201,
        );
      if (uuid.safeParse(id).success && action === "challenges")
        return json(await api("agents/" + id + "/challenges", {}), 201);
      if (uuid.safeParse(id).success && action === "proofs")
        return json(
          await api(
            "agents/" + id + "/proofs",
            proof.parse(await req.json()) satisfies Schema["ProofRequest"],
          ),
        );
    }
    if (route === "lab" && id && !action && s.role === "operator" && globalStore.anLocalOperator) {
      const run = await runScenario(id);
      if (!run) deny(409);
      return json(run);
    }
    deny(403);
  } catch (e) {
    const status =
      e instanceof Failure ? e.status : e instanceof z.ZodError || e instanceof SyntaxError ? 422 : 503;
    return json({ status }, status);
  }
}
export { handle as GET, handle as POST };
