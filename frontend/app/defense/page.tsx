"use client";
import { useMutation } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { useSession, request, repo, Notice, Heading } from "@/lib/client";
import { scenarios } from "@/lib/domain";
function Scenario({ scenario: s }: { scenario: (typeof scenarios)[number] }) {
  const { role } = useSession();
  const run = useMutation({
    mutationFn: () => request<{ run: string; test: string; at: string }>("lab/" + s.key, {}),
  });
  return (
    <section className="panel stack">
      <h2>
        <ShieldCheck size={20} />
        {s.name}
      </h2>
      <p>{s.attempt}</p>
      <h3>Recorded evidence</h3>
      <p>{s.outcome}</p>
      <a href={repo + "tests/test_backend.py"}>{s.test} ↗</a>
      <button disabled={role !== "operator" || run.isPending} onClick={() => run.mutate()}>
        {run.isPending ? "Running…" : "Run isolated simulation"}
      </button>
      {run.error && <Notice error={run.error} />}
      {run.data && (
        <div role="status">
          <strong className="positive">Simulation passed</strong>
          <p>{s.outcome}</p>
          <p>
            {run.data.at} · Run {run.data.run}
          </p>
        </div>
      )}
    </section>
  );
}
export default function Defense() {
  const { role } = useSession();
  return (
    <>
      <Heading title="Defense Lab" sub="Controlled scenarios using fictional accounts and data." />
      <section className="panel mb-6">
        <h2>
          {role === "operator" ? "Local test operator · SIMULATOR" : "Recorded evidence · 28 Dec 2026"}
        </h2>
        <p>
          {role === "operator"
            ? "Each run executes one fixed regression in a fresh temporary SQLite database."
            : "Runs require an isolated local test operator and configured Python test environment."}{" "}
          These checks cover specific scenarios. They do not establish immunity to collusion.
        </p>
        <a href={repo + "docs/IMPLEMENTATION_STATUS.md"}>Backend test report ↗</a>
      </section>
      <div className="cards">
        {scenarios.map((s) => (
          <Scenario key={s.key} scenario={s} />
        ))}
      </div>
    </>
  );
}
