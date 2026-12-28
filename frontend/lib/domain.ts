export const skills = {
  task_coordination: "Coordinator",
  statistics_analysis: "Analyst",
  output_verification: "Verifier",
} as const;
export type Skill = keyof typeof skills;
export type Score = {
  C: number;
  R: number;
  N: number;
  S: number;
  s: number;
  f: number;
  history_origin: string;
  benchmark_version: string;
};
export type Summary = {
  agent_id: string;
  owner_id: string;
  name: string;
  status: string;
  fixture_seed: boolean;
};
export type Agent = Summary & {
  connector_kind: string;
  claimed_skills: { skill: Skill; version: string; availability: string }[];
  skills: { skill: Skill; version: string; trust: Score | null }[];
  recent_receipt_ids: string[];
};
export type Session = {
  expiresAt: number;
  remainingMs: number;
  role: "guest" | "developer" | "operator";
  mode: string;
  owner: string;
  ready: boolean;
};
export type Dataset = {
  dataset_id: string;
  sha256: string;
  schema_version: string;
  counts: { raw: number; valid: number; excluded: number };
  bytes?: number;
};
export type Task = {
  task_id: string;
  status: string;
  attempt: number;
  stop_allowed: boolean;
  updated_at: string;
  current_role: Skill | null;
  analyst_agent_id: string | null;
  verifier_agent_id: string | null;
  error_code: string | null;
};
export type Entry = { id: string; time: string; demo: boolean; sha: string };
export type Candidate = {
  agent_id: string;
  owner_id: string;
  name: string;
  score: Score | null;
  eligible: boolean;
  reasons: string[];
};
export type Trace = {
  sequence: number;
  at: string;
  type: string;
  details: {
    agent_id?: string;
    role?: Skill;
    tool?: string;
    model?: string;
    to?: string;
    reason?: string;
    status?: number;
    delay_seconds?: number;
    retry_attempt?: number;
    analyst_candidates?: Candidate[];
    verifier_candidates?: Candidate[];
    analyst?: string;
    verifier?: string;
    attempt?: number;
  };
};
export type Delta = { events: Trace[]; next_cursor: number };
export type Result = {
  status: string;
  dataset_sha256: string;
  verification: { oracle_status: string; verifier_status: string; policy_version: string };
  trust_receipt_ids: string[];
  report: {
    raw_count: number;
    valid_count: number;
    invalid_count: number;
    schema_version: string;
    branches: Record<
      string,
      {
        eligible_count: number;
        placed_count: number;
        placement_rate_pct: number | null;
        mean_ctc_lpa: number | null;
        median_ctc_lpa: number | null;
      }
    >;
    invalid_records: { row: number; student_id: string; reasons: string[] }[];
  };
};
export const verified = (r: Result) =>
  r.status === "COMPLETED" &&
  r.verification.oracle_status === "PASS" &&
  r.verification.verifier_status === "PASS";
export const terminal = (s: string) =>
  ["COMPLETED", "CANCELLED", "FAILED_NO_AGENT", "FAILED_INVALID_INPUT", "FAILED_VERIFICATION"].includes(
    s,
  );
export const title = (s: string) =>
  s.charAt(0).toUpperCase() + s.slice(1).toLowerCase().replaceAll("_", " ");
export const display = (a: Pick<Summary, "fixture_seed" | "name">) =>
  a.fixture_seed ? title(a.name.split("-").at(-1)!) : a.name;
export const canonical = (data: Record<string, string>) =>
  JSON.stringify(data, Object.keys(data).sort());
export const scenarios = [
  {
    key: "identity",
    name: "Impersonation & replay",
    test: "test_register_agent_ed25519_and_replay",
    attempt: "Submit a wrong signature and replay a used proof.",
    outcome: "Invalid and repeated proofs denied. No trust granted.",
  },
  {
    key: "reviews",
    name: "Fake reviews",
    test: "test_fake_review_no_score_change",
    attempt: "Submit five reviews from distinct fictional accounts.",
    outcome: "Reviews remained unverified. Demo scores stayed unchanged.",
  },
  {
    key: "work",
    name: "Incorrect work",
    test: "test_bad_work_rejected_and_atlas_fallback",
    attempt: "Change the IT mean salary to 999 before submission.",
    outcome:
      "First attempt rejected. One failure recorded before a different Analyst completed the task.",
  },
];
export async function catchUp(previous: Trace[], fetchPage: (after: number) => Promise<Delta>) {
  let cursor = previous.at(-1)?.sequence ?? 0;
  const rows = new Map(previous.map((e) => [e.sequence, e]));
  for (;;) {
    const page = await fetchPage(cursor);
    for (const event of page.events) rows.set(event.sequence, event);
    if (page.events.length < 200 || page.next_cursor <= cursor) break;
    cursor = page.next_cursor;
  }
  return [...rows.values()].sort((a, b) => a.sequence - b.sequence);
}
