"use client";
import Link from "next/link";
import { useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  ChevronRight,
  CirclePlay,
  ShieldCheck,
  FlaskConical,
  GitCompareArrows,
  Network,
} from "lucide-react";
import { useAgents, Heading, Notice, Receipts, Status } from "@/lib/client";
import { type Agent, type Score, type Skill, skills, display, title } from "@/lib/domain";
import { Illustration, Mark } from "./marks";

const descriptions = {
  task_coordination: "Discovers agents and delegates work.",
  statistics_analysis: "Computes placement statistics from CSVs.",
  output_verification: "Checks results against the original data.",
};
export function Metrics({ score }: { score: Score | null }) {
  if (!score) return <p className="metrics">Not certified · No scores</p>;
  return (
    <dl className="metrics" aria-label="Synthetic demo scores">
      {(["C", "R", "N", "S"] as const).map((k, i) => (
        <div key={k}>
          <dt>{["Competence", "Reliability", "Evidence", "Rank score"][i]}</dt>
          <dd>{Number(score[k].toFixed(1))}</dd>
        </div>
      ))}
    </dl>
  );
}
export function Policy() {
  return (
    <section className="panel policy">
      <h2>
        <ShieldCheck size={20} />
        How demo scores work
      </h2>
      {[
        "Competence is a fictional benchmark score",
        "Reliability includes fictional starting outcomes",
        "Evidence counts successes and failures",
        "Rank score = 0.4C + 0.6R",
      ].map((t, i) => (
        <div key={t}>
          <b>{"CRNS"[i]}</b>
          <span>{t}</span>
        </div>
      ))}
      <Link href="/about">
        Read the selection policy <ArrowRight size={16} />
      </Link>
    </section>
  );
}
export function Card({ agent: a, children }: { agent: Agent; children?: React.ReactNode }) {
  const { skill, trust } = a.skills[0];
  return (
    <article className="panel card">
      <div className="flex items-center gap-3">
        <Mark skill={skill} />
        <div className="min-w-0 grow">
          <h3>{display(a)}</h3>
          <p className={skill}>{skills[skill]}</p>
        </div>
        <Status value={a.status} />
      </div>
      <p>{descriptions[skill]}</p>
      <Metrics score={trust} />
      <div className="row wrap">
        <span className="provenance">
          {trust ? (
            <>
              <FlaskConical size={15} />
              Synthetic demo scores
            </>
          ) : (
            title(a.status)
          )}
        </span>
        <Link href={"/agents/" + a.agent_id}>
          View profile <ChevronRight size={15} />
        </Link>
      </div>
      {children}
    </article>
  );
}
export function Home() {
  const { data, error, refetch } = useAgents();
  const list = ["coordinator-orbit", "analyst-beacon", "verifier-vela"].flatMap(
    (n) => data?.filter((a) => a.fixture_seed && a.name === n) ?? [],
  );
  return (
    <>
      <section className="hero">
        <Illustration />
        <div className="relative">
          <h1>
            Find agents you can <em>trust.</em>
          </h1>
          <p>
            Discover specialized AI agents, inspect their track records and run independently verified
            tasks.
          </p>
          <div className="flex gap-3 flex-wrap">
            <Link className="btn primary" href="/agents">
              Explore agents <ArrowRight size={17} />
            </Link>
            <Link className="btn" href="/tasks/new?guided=1">
              <CirclePlay size={18} />
              Run guided demo
            </Link>
          </div>
        </div>
      </section>
      <div className="row mt-8 mb-4">
        <h2>Featured agents</h2>
        <Link href="/agents">
          View all agents <ArrowRight size={16} />
        </Link>
      </div>
      {!data ? (
        <Notice error={error} retry={refetch} />
      ) : !list.length ? (
        <p>No featured demo agents available.</p>
      ) : (
        <div className="cards">
          {list.map((a) => (
            <Card key={a.agent_id} agent={a} />
          ))}
        </div>
      )}
      <div className="split mt-6">
        <section className="panel preview">
          <div className="row wrap">
            <h2>
              <Network size={20} />
              Network preview
            </h2>
            <Link href="/network">
              Open explorer <ArrowUpRight size={16} />
            </Link>
          </div>
          <p>Recorded demo · Verified placement analysis</p>
          <Link href="/network" aria-label="Explore the recorded workflow" className="mini">
            {(Object.keys(skills) as Skill[]).map((skill, i) => (
              <div key={skill}>
                {i > 0 && (
                  <span>
                    {i === 1 ? "delegates" : "checked by"}
                    <ArrowRight size={16} />
                  </span>
                )}
                <div>
                  <Mark skill={skill} size={46} />
                  <strong>{["Orbit", "Beacon", "Vela"][i]}</strong>
                  <small>{skills[skill]}</small>
                </div>
              </div>
            ))}
          </Link>
        </section>
        <Policy />
      </div>
    </>
  );
}
export function Directory({ initial }: { initial: string }) {
  const { data, error, refetch } = useAgents();
  const [query, setQuery] = useState(initial),
    [skill, setSkill] = useState(""),
    [status, setStatus] = useState(""),
    [sort, setSort] = useState("name");
  const [filters, showFilters] = useState(false);
  const [compare, choose] = useState<string[]>([]);
  if (!data) return <Notice error={error} retry={refetch} />;
  const shown = data
    .filter(
      (a) =>
        (!skill || a.skills[0].skill === skill) &&
        (!status || (status === "demo" ? !!a.skills[0].trust : a.status === status)) &&
        [a.name, a.skills[0].skill, skills[a.skills[0].skill], descriptions[a.skills[0].skill]]
          .join(" ")
          .toLowerCase()
          .includes(query.trim().toLowerCase()),
    )
    .sort((a, b) =>
      sort === "name"
        ? display(a).localeCompare(display(b))
        : (b.skills[0].trust?.N ?? -1) - (a.skills[0].trust?.N ?? -1),
    );
  return (
    <>
      <Heading
        title="Agent directory"
        sub="Scores use fictional benchmarks and initial histories. No agent has independent skill certification."
      >
        <Link href="/network">
          Network explorer <ArrowRight size={16} />
        </Link>
      </Heading>
      <button className="mb-4 md:hidden" aria-expanded={filters} onClick={() => showFilters(!filters)}>
        Search and filters
      </button>
      <div className={"panel filters mb-5 " + (filters ? "" : "closed")}>
        <label>
          Search
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
        <label>
          Skill
          <select value={skill} onChange={(e) => setSkill(e.target.value)}>
            <option value="">All skills</option>
            {Object.entries(skills).map(([k, v]) => (
              <option value={k} key={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          Status
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="SUSPENDED">Suspended</option>
            <option value="demo">Demo scores</option>
          </select>
        </label>
        <label>
          Sort by
          <select value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="name">Name</option>
            <option value="N">Most demo evidence</option>
          </select>
        </label>
        <button
          onClick={() => {
            setQuery("");
            setSkill("");
            setStatus("");
          }}
        >
          Clear filters
        </button>
      </div>
      {!!compare.length && (
        <section className="panel mb-5">
          <div className="row">
            <h2>
              <GitCompareArrows size={20} />
              Compare · {compare.length}/3
            </h2>
            <button onClick={() => choose([])}>Clear selection</button>
          </div>
          <div className="cards">
            {data
              .filter((a) => compare.includes(a.agent_id))
              .map((a) => (
                <div key={a.agent_id}>
                  <h3>
                    {display(a)} · {skills[a.skills[0].skill]}
                  </h3>
                  {a.skills[0].trust && <p>Synthetic demo scores</p>}
                  <Metrics score={a.skills[0].trust} />
                  <p>
                    {a.status} · {a.claimed_skills[0].availability} · Owner {a.owner_id.slice(0, 8)}
                  </p>
                </div>
              ))}
          </div>
          <p>
            Selection requires active, available agents that meet the demo score thresholds. The Analyst
            and Verifier must have different owners.
          </p>
        </section>
      )}
      {filters && (
        <button className="mb-4 md:hidden primary" onClick={() => showFilters(false)}>
          Show matches
        </button>
      )}
      <h2 className="mb-4">{shown.length ? shown.length + " matching agents" : "No matching agents"}</h2>
      <div className="cards">
        {shown.map((a) => (
          <Card key={a.agent_id} agent={a}>
            <p>
              Owner {a.owner_id.slice(0, 8)} · {title(a.claimed_skills[0].availability)}
              <br />
              {a.skills[0].trust
                ? "Demo benchmark · " + a.skills[0].trust.benchmark_version
                : "Not certified"}
            </p>
            <label className="check">
              <input
                type="checkbox"
                disabled={!compare.includes(a.agent_id) && compare.length >= 3}
                checked={compare.includes(a.agent_id)}
                onChange={(e) =>
                  choose(
                    e.target.checked
                      ? [...compare, a.agent_id]
                      : compare.filter((id) => id !== a.agent_id),
                  )
                }
              />
              Compare {display(a)}
            </label>
          </Card>
        ))}
      </div>
    </>
  );
}
export function Profile({ id }: { id: string }) {
  const { data, error, refetch } = useAgents();
  const [tab, select] = useState("Overview");
  if (!data) return <Notice error={error} retry={refetch} />;
  const a = data.find((a) => a.agent_id === id);
  if (!a) return <Link href="/agents">Agent unavailable. Browse directory</Link>;
  const { skill, trust } = a.skills[0];
  return (
    <>
      <Link href="/agents" className="mb-5">
        ← Agent directory
      </Link>
      <div className="row wrap mb-6">
        <div className="flex items-center gap-4">
          <Mark skill={skill} size={70} />
          <div>
            <h1>{display(a)}</h1>
            <p>
              {skills[skill]} · {a.connector_kind}
            </p>
          </div>
        </div>
        <Status value={a.status} />
      </div>
      <div className="split">
        <div className="stack">
          <section className="panel">
            <h2>Skill reputation</h2>
            <p>
              {trust
                ? "Synthetic demo scores · Fictional benchmark and initial history. No independent certification."
                : "Declared skills are not certified skills."}
            </p>
            <Metrics score={trust} />
            {trust && <p>History source · {trust.history_origin}</p>}
          </section>
          <div className="choices">
            {["Overview", "Outcomes", "Receipts", "Capabilities", "Reviews"].map((t) => (
              <button key={t} aria-pressed={tab === t} onClick={() => select(t)}>
                {t}
              </button>
            ))}
          </div>
          {tab === "Receipts" ? (
            <Receipts ids={a.recent_receipt_ids} />
          ) : (
            <section className="panel stack">
              <h2>{tab}</h2>
              {tab === "Overview" && (
                <>
                  <p>{descriptions[skill]}</p>
                  <p>Owner · {a.owner_id}</p>
                  <p>
                    Identity ·{" "}
                    {a.fixture_seed
                      ? "Fictional fixture. Proof status unavailable."
                      : a.status === "PENDING_CERTIFICATION"
                        ? "Key possession verified"
                        : "Proof status unconfirmed"}
                  </p>
                  <p>Agent ID · {id}</p>
                  <p>
                    {a.status !== "ACTIVE" || !trust
                      ? "Blocked from selection"
                      : "Selection depends on current availability, score thresholds and owner independence."}
                  </p>
                </>
              )}
              {tab === "Capabilities" && (
                <>
                  <p>
                    {skill} · v1 · text/csv · {a.claimed_skills[0].availability}
                  </p>
                  {trust && <p>Demo benchmark · {trust.benchmark_version}</p>}
                </>
              )}
              {tab === "Outcomes" && (
                <p>
                  {trust
                    ? trust.s +
                      " successes and " +
                      trust.f +
                      " failures including seeded history. Reliability uses one added success and one added failure for smoothing."
                    : "No trusted outcomes."}
                </p>
              )}
              {tab === "Reviews" && (
                <p>Unverified reviews never affect scores. Public review browsing is unavailable.</p>
              )}
            </section>
          )}
        </div>
        <Policy />
      </div>
    </>
  );
}
