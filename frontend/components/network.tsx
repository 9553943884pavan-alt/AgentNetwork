"use client";
import {
  Background,
  Controls,
  Handle,
  type NodeProps,
  MarkerType,
  ReactFlow,
  Position,
  type Node,
  type Edge,
} from "@xyflow/react";
import Link from "next/link";
import { useState } from "react";
import { List, Workflow } from "lucide-react";
import { display, skills, type Trace, type Skill, type Task } from "@/lib/domain";
import { Heading, useAgents, useHistory, useSession, Notice, repo } from "@/lib/client";
import { useTimeline } from "@/lib/task";
import { Mark } from "./marks";
import recordedSelection from "@/lib/recorded-selection.json";

const roles = Object.keys(skills) as Skill[];
const sample = "eb519ac6-8c64-481c-a00d-87cb1510fed0";
const relations = [
  { label: "Delegates", tool: "delegate_task", from: 0, to: 1, sequence: 8 },
  {
    label: "Requests check",
    tool: "request_verification",
    from: 0,
    to: 2,
    sequence: 15,
  },
  { label: "Verifies", tool: "submit_verdict", from: 2, to: 1, sequence: 22 },
];
function RoleNode({ data, id }: NodeProps) {
  return (
    <>
      {id !== roles[0] && <Handle type="target" position={Position.Top} />}
      {id === roles[1] ? (
        <Handle id="review" type="target" position={Position.Right} />
      ) : (
        <Handle type="source" position={id === roles[2] ? Position.Left : Position.Bottom} />
      )}
      {data.label as React.ReactNode}
    </>
  );
}
const nodeTypes = { role: RoleNode };
const fit = { padding: 0.3, maxZoom: 1 };
export function Network({ task, events = [] }: { task?: Task; events?: Trace[] }) {
  const [selected, pick] = useState(""),
    [list, toggle] = useState(() => typeof window !== "undefined" && window.innerWidth < 768);
  const { data: agents } = useAgents();
  const selection = events.findLast((e) => e.type === "SELECTION");
  const current = events.filter((e) => e.sequence > (selection?.sequence ?? 0));
  const nodes: Node[] = roles.map((skill, i) => {
    const id = [
      events.find((e) => e.details.role === roles[0])?.details.agent_id,
      task?.analyst_agent_id,
      task?.verifier_agent_id,
    ][i];
    const historic = ["Orbit", "Beacon", "Vela"][i];
    const agent = agents?.find((a) =>
      task ? a.agent_id === id : a.fixture_seed && display(a) === historic,
    );
    const name = task ? (agent ? display(agent) : (id?.slice(0, 8) ?? "Awaiting assignment")) : historic;
    const actions = (i === 0 ? events : current).filter((e) => e.details.role === skill);
    const status = task
      ? task.current_role === skill
        ? "Current role"
        : actions.length
          ? actions.length + " tools recorded"
          : id
            ? "Assigned"
            : "Awaiting event"
      : "Recorded demo";
    return {
      type: "role",
      id: skill,
      position: [
        { x: 185, y: 0 },
        { x: 0, y: 222 },
        { x: 370, y: 222 },
      ][i],

      className: selected === skill ? "picked" : task?.current_role === skill ? "activeRole" : "",
      ariaLabel: name + " " + skills[skill],
      data: {
        agent,
        name,
        status,
        label: (
          <div className="node">
            <Mark skill={skill} size={40} />
            <div>
              <strong>{name}</strong>
              <p>{skills[skill]}</p>
              <small>{status}</small>
            </div>
          </div>
        ),
      },
    };
  });
  const edges: Edge[] = relations.flatMap((r) => {
    const action = current.find((e) => e.details.tool === r.tool);
    if (task && !action) return [];
    const seq = action?.sequence ?? r.sequence;
    return [
      {
        id: r.tool,
        source: roles[r.from],
        target: roles[r.to],
        label: r.label,
        ariaLabel: r.label + " event " + seq,
        targetHandle: r.from === 2 ? "review" : undefined,
        type: r.from === 2 ? "straight" : "default",
        style: {
          stroke: selected === r.tool ? "#275dff" : "#087f95",
          strokeWidth: 2,
        },
        markerEnd: { type: MarkerType.ArrowClosed, color: "#087f95" },
        data: { seq },
      },
    ];
  });
  const node = nodes.find((n) => n.id === selected);
  const edge = edges.find((e) => e.id === selected);
  return (
    <section className="panel network">
      <div className="row wrap mb-3">
        <h2>{task ? "Task network" : "Recorded network"}</h2>
        <button onClick={() => toggle(!list)}>
          {list ? <Workflow size={17} /> : <List size={17} />}
          {list ? "Show graph" : "Show list"}
        </button>
      </div>
      {list ? (
        <div className="stack">
          {nodes.map((n) => (
            <button key={n.id} onClick={() => pick(n.id)}>
              {n.data.label as React.ReactNode}
            </button>
          ))}
          {edges.map((e) => (
            <button key={e.id} onClick={() => pick(e.id)}>
              {skills[e.source as Skill]} · {e.label} → {skills[e.target as Skill]} · #
              {String(e.data?.seq)}
            </button>
          ))}
        </div>
      ) : (
        <div className="canvas">
          <ReactFlow
            nodeTypes={nodeTypes}
            nodes={nodes}
            edges={edges}
            nodesDraggable={false}
            nodesConnectable={false}
            deleteKeyCode={null}
            fitView
            fitViewOptions={fit}
            onNodeClick={(_, n) => pick(n.id)}
            onEdgeClick={(_, e) => pick(e.id)}
          >
            <Background gap={18} color="#a7bbdc" />
            <Controls position="top-left" fitViewOptions={fit} showInteractive={false} />
          </ReactFlow>
        </div>
      )}
      <div className="inspector" aria-live="polite">
        {node ? (
          <>
            <strong>
              {String(node.data.name)} · {skills[node.id as Skill]}
            </strong>
            <p>{String(node.data.status)}</p>
            {node.data.agent ? (
              <Link href={"/agents/" + (node.data.agent as { agent_id: string }).agent_id}>
                {task ? "View profile" : "View profile · current data"}
              </Link>
            ) : null}
          </>
        ) : edge ? (
          <>
            <strong>
              Event #{String(edge.data?.seq)} · {edge.id}
            </strong>
            <p>{task?.task_id ?? sample}</p>
          </>
        ) : (
          <p>
            {edges.length
              ? "Select an agent or connection to inspect its evidence."
              : "No observed relationships yet."}
          </p>
        )}
      </div>
    </section>
  );
}
export function Selection({ events }: { events: Trace[] }) {
  const [eligible, set] = useState(false);
  const [role, filter] = useState("all");
  const rows = events.filter((e) => e.type === "SELECTION");
  return (
    <div className="panel stack">
      <h2>Selection evidence</h2>
      <p>
        Synthetic demo scores · Competence and initial outcomes are fictional. Scores do not certify
        skills.
      </p>
      {!rows.length ? (
        <p>Awaiting a selection event.</p>
      ) : (
        <>
          <div className="row wrap">
            <select
              className="max-w-40"
              aria-label="Candidate role"
              value={role}
              onChange={(e) => filter(e.target.value)}
            >
              <option value="all">All candidates</option>
              <option value="analyst">Analysts</option>
              <option value="verifier">Verifiers</option>
            </select>
            <label className="check">
              <input type="checkbox" checked={eligible} onChange={(e) => set(e.target.checked)} />
              Eligible only
            </label>
          </div>
          {rows.map(({ sequence, details: d }) => (
            <section key={sequence}>
              <h3>
                Attempt {d.attempt} · Event #{sequence}
              </h3>
              {[
                ...(role === "verifier" ? [] : (d.analyst_candidates ?? [])),
                ...(role === "analyst" ? [] : (d.verifier_candidates ?? [])),
              ]
                .filter((c) => !eligible || c.eligible)
                .map((c) => (
                  <div className={"candidate " + (c.eligible ? "" : "excluded")} key={c.agent_id}>
                    <div className="row wrap">
                      <strong>{c.name}</strong>
                      <span className={c.eligible ? "positive" : "caution"}>
                        {[d.analyst, d.verifier].includes(c.agent_id)
                          ? "Selected"
                          : c.eligible
                            ? "Eligible"
                            : c.reasons.join(", ")}
                      </span>
                    </div>
                    <p>
                      Owner {c.owner_id.slice(0, 8)} ·{" "}
                      {c.score
                        ? "Demo · C " +
                          c.score.C +
                          " / R " +
                          c.score.R.toFixed(1) +
                          " / N " +
                          c.score.N +
                          " / S " +
                          c.score.S.toFixed(1)
                        : "Uncertified"}
                    </p>
                  </div>
                ))}
            </section>
          ))}
        </>
      )}
    </div>
  );
}
export default function Explorer() {
  const [id, set] = useState("");
  const { mode } = useSession();
  const history = useHistory();
  const { data, error, refetch } = useTimeline(id);
  return (
    <>
      <Heading
        title="Network explorer"
        sub={
          id
            ? "Session task · " + (data?.task.status ?? "Loading") + " · API mode at start · " + mode
            : "Example network from a verified demo task. This is a recording."
        }
      >
        <label>
          Evidence source
          <select value={id} onChange={(e) => set(e.target.value)}>
            <option value="">Recorded demo · 28 Dec 2026</option>
            {history.data?.map((t) => (
              <option key={t.id} value={t.id}>
                {t.id.slice(0, 8)} · {t.demo ? "Demo" : "Upload"}
              </option>
            ))}
          </select>
        </label>
      </Heading>
      {history.error && <Notice error={history.error} retry={history.refetch} />}
      {id && !data ? (
        <Notice error={error} retry={refetch} />
      ) : (
        <div className="split">
          <div className="stack">
            <Network key={id} {...data} />
            {!id && (
              <section className="panel stack">
                <h2>Recorded placement analysis</h2>
                <p>Task {sample}</p>
                <p>
                  Orbit delegated to Beacon. Vela checked the report against an independent computation.
                  Both checks passed.
                </p>
                {relations.map((r) => (
                  <code key={r.tool}>
                    #{r.sequence} · {r.tool}
                  </code>
                ))}
                <p>12 tools · 3 receipts · Synthetic demo</p>
                <a href={repo + "docs/IMPLEMENTATION_STATUS.md"}>Read the validation report ↗</a>
              </section>
            )}
          </div>
          {data ? (
            <div className="stack">
              {error && <Notice error={error} retry={refetch} />}
              <Link href={"/tasks/" + id}>Open Mission Control</Link>
              <Selection events={data.events} />
            </div>
          ) : (
            <Selection events={[recordedSelection]} />
          )}
        </div>
      )}
    </>
  );
}
