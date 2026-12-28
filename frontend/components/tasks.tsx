"use client";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { OctagonX, ArrowRight, CheckCircle2 } from "lucide-react";
import { useTimeline, useResult } from "@/lib/task";
import {
  type Entry,
  type Task,
  type Trace,
  verified,
  skills,
  display,
  terminal,
  title,
} from "@/lib/domain";
import {
  useHistory,
  useSession,
  useAgents,
  Status,
  request,
  Notice,
  Heading,
  Receipts,
} from "@/lib/client";
import { Network, Selection } from "./network";

function eventTime(at: string) {
  return new Date(/[Zz]|[+-]\d\d:\d\d$/.test(at) ? at : at + "Z").toLocaleTimeString();
}
function Stop({ task }: { task: Task }) {
  const dialog = useRef<HTMLDialogElement>(null),
    cache = useQueryClient();
  const stop = useMutation({
    mutationFn: () => request<{ status: string }>("tasks/" + task.task_id + "/stop", {}),
    onSettled: () => cache.invalidateQueries({ queryKey: ["mission", task.task_id] }),
  });
  const stopping = ["CANCEL_REQUESTED", "CANCELLING"].includes(task.status);
  return (
    <>
      <div className={task.stop_allowed ? "stop" : ""}>
        {task.stop_allowed && (
          <button
            className="danger"
            disabled={stop.isPending || stopping || stop.isSuccess}
            onClick={() => dialog.current?.showModal()}
          >
            <OctagonX size={18} />
            {stop.isPending ? "Requesting stop…" : stopping ? "Cancellation requested" : "Stop task"}
          </button>
        )}
        {stop.error && <Notice error={stop.error} />}
        {stop.data && (
          <span role="alert">
            {stop.data.status === "ALREADY_TERMINAL"
              ? "Task already ended before Stop was received."
              : task.status === "CANCELLED"
                ? "Cancelled"
                : "Cancellation requested"}
          </span>
        )}
      </div>
      <dialog aria-labelledby="stop-title" ref={dialog}>
        <div className="stack">
          <h2 id="stop-title">Stop this task?</h2>
          <p>
            The network will prevent future tool actions and ignore late results. A request already sent
            to an AI provider may still finish processing.
          </p>
          <p>This cannot be undone.</p>
          <div className="row wrap">
            <button onClick={() => dialog.current?.close()}>
              {task.stop_allowed && !stopping ? "Keep running" : "Close"}
            </button>
            <button
              className="danger"
              disabled={stop.isPending || !task.stop_allowed || stopping}
              onClick={() => {
                dialog.current?.close();
                stop.mutate();
              }}
            >
              Confirm stop
            </button>
          </div>
          {!task.stop_allowed && <p role="status">Task already ended.</p>}
        </div>
      </dialog>
    </>
  );
}
function Activity({ rows }: { rows: Trace[] }) {
  return (
    <section className="panel">
      <h2>Activity · {rows.length}</h2>
      <ol className="timeline">
        {rows.toReversed().map(({ at, details: d, type, sequence }) => (
          <li className="line" key={sequence}>
            <small>
              #{sequence} · {eventTime(at)} {d.role && " · " + skills[d.role]}
            </small>
            <strong>{d.tool ?? title(d.to ?? type)}</strong>
            {d.model && <p>{d.model}</p>}
            {d.agent_id && (
              <details>
                <summary>Agent ID</summary>
                <code>{d.agent_id}</code>
              </details>
            )}
            {d.reason && <p>{d.reason}</p>}
            {type === "PROVIDER_DEFERRED" && (
              <p>
                HTTP {d.status} · Retry {d.retry_attempt} · {d.delay_seconds}s delay
              </p>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}
export function Mission({ id, result = false }: { id: string; result?: boolean }) {
  const session = useSession(),
    history = useHistory();
  const query = useTimeline(id);
  const report = useResult(id, query.data?.task.status === "COMPLETED");
  if (!query.data) return <Notice error={query.error} retry={query.refetch} />;
  const { task, events } = query.data;
  const done = task.status === "COMPLETED";
  const data = report.data;
  const entry = history.data?.find((e) => e.id === id);
  return (
    <>
      <Link href="/tasks" className="mb-4">
        ← Task history
      </Link>
      <Heading title={result ? "Placement results" : "Mission Control"} sub={id}>
        <Stop task={task} />
      </Heading>
      {query.error && (
        <>
          <p>Disconnected. Showing the last known state.</p>
          <Notice error={query.error} retry={query.refetch} />
        </>
      )}
      <div className="panel row wrap mb-5">
        <div role="status">
          <Status value={task.status} /> {task.error_code}
        </div>
        <span>
          API mode at session start · {session.mode} · Attempt {task.attempt}
        </span>
        <span>Updated {eventTime(task.updated_at)}</span>
        {result ? (
          <Link href={"/tasks/" + id}>Mission Control</Link>
        ) : (
          done && (
            <Link className="btn primary" href={"/tasks/" + id + "/result"}>
              View result <ArrowRight size={16} />
            </Link>
          )
        )}
      </div>
      {result ? (
        !done ? (
          <p>Report unavailable until verified completion.</p>
        ) : !data ? (
          <>
            <p>Preparing report</p>
            <Notice error={report.error} retry={report.refetch} />
          </>
        ) : (
          <div className="stack">
            <section className="panel stack">
              {verified(data) && (
                <h2 className="positive">
                  <CheckCircle2 size={20} />
                  Verified result
                </h2>
              )}
              <div className="row wrap">
                <span>
                  Independent oracle <Status value={data.verification.oracle_status} />
                </span>
                <span>
                  Agent Verifier <Status value={data.verification.verifier_status} />
                </span>
                <code>{data.verification.policy_version}</code>
              </div>
              <div className="totals">
                {[data.report.raw_count, data.report.valid_count, data.report.invalid_count].map(
                  (n, i) => (
                    <div key={i}>
                      <small>{["Raw", "Valid", "Excluded"][i]}</small>
                      <strong>{n}</strong>
                    </div>
                  ),
                )}
              </div>
              <p>
                {entry?.demo ? "Synthetic demo · " : ""}
                {data.report.schema_version}
              </p>
              <code>SHA-256 · {data.dataset_sha256}</code>
            </section>
            <section className="panel stack">
              <h2>Placement by branch</h2>
              <div className="scroll" tabIndex={0}>
                <table>
                  <thead>
                    <tr>
                      {[
                        "Branch",
                        "Eligible",
                        "Placed",
                        "Rate",
                        "Mean CTC (LPA)",
                        "Median CTC (LPA)",
                      ].map((t) => (
                        <th key={t}>{t}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(data.report.branches).map(([key, b]) => (
                      <tr key={key}>
                        <th scope="row">{key}</th>
                        <td>{b.eligible_count}</td>
                        <td>{b.placed_count}</td>
                        <td>
                          {b.placement_rate_pct === null ? "—" : b.placement_rate_pct.toFixed(2) + "%"}
                        </td>
                        <td>{b.mean_ctc_lpa?.toFixed(2) ?? "—"}</td>
                        <td>{b.median_ctc_lpa?.toFixed(2) ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <details>
                <summary>Excluded rows ({data.report.invalid_count})</summary>
                <div className="scroll" tabIndex={0}>
                  <table>
                    <thead>
                      <tr>
                        <th>Row</th>
                        <th>Student ID</th>
                        <th>Reasons</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.report.invalid_records.map((r) => (
                        <tr key={r.row}>
                          <td>{r.row}</td>
                          <td>{r.student_id}</td>
                          <td>{r.reasons.join(", ")}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </section>
            <Receipts ids={data.trust_receipt_ids} />
          </div>
        )
      ) : (
        <div className="split mission">
          <div className="stack">
            <Network task={task} events={events} />
            {entry && <code>Dataset SHA-256 · {entry.sha}</code>}
            <Selection events={events} />
          </div>
          <Activity rows={events} />
        </div>
      )}
    </>
  );
}
function HistoryRow({ entry: e }: { entry: Entry }) {
  const { data, error, refetch } = useQuery({
    queryKey: ["status", e.id],
    queryFn: () => request<Task>("tasks/" + e.id),
    refetchInterval: (q) => (q.state.error || terminal(q.state.data?.status ?? "") ? false : 15000),
  });
  const agents = useAgents();
  const result = useResult(e.id, data?.status === "COMPLETED");
  const names = [data?.analyst_agent_id, data?.verifier_agent_id]
    .map((id) => agents.data?.find((a) => a.agent_id === id))
    .flatMap((a) => (a ? [display(a)] : []));
  return (
    <article className="panel row wrap">
      <div>
        <Link href={"/tasks/" + e.id}>{e.id}</Link>
        <p>
          {new Date(e.time).toLocaleString()} · {e.demo ? "Synthetic demo" : "CSV upload"}
        </p>
        {names.join(" → ")}
      </div>
      {error || !data ? <Notice error={error} retry={refetch} /> : <Status value={data.status} />}
      {!error && data?.status === "COMPLETED" && (
        <Link href={"/tasks/" + e.id + "/result"}>
          {result.data && verified(result.data) ? "Verified result" : "View result"}
        </Link>
      )}
    </article>
  );
}
export function History() {
  const { data, error, refetch } = useHistory();
  const { expiresAt } = useSession();
  const [filter, set] = useState("");
  if (error || !data) return <Notice error={error} retry={refetch} />;
  return (
    <>
      <Heading
        title="Task history"
        sub={"Temporary session · Expires " + new Date(expiresAt).toLocaleString() + " local time"}
      >
        <Link href="/tasks/new">
          Create a task <ArrowRight size={16} />
        </Link>
      </Heading>
      <div className="stack">
        <p>
          Reloading keeps this history until expiry. Restarting the frontend or clearing cookies ends
          access early. A new session cannot recover your tasks. Backend records persist and active tasks
          may keep running.
        </p>
        {!data.length ? (
          <Link className="panel" href="/tasks/new">
            Create your first task
          </Link>
        ) : (
          <>
            <input
              aria-label="Find a task"
              placeholder="Filter by task ID"
              value={filter}
              onChange={(e) => set(e.target.value)}
            />
            {data
              .filter((e) => e.id.includes(filter))
              .map((e) => (
                <HistoryRow key={e.id} entry={e} />
              ))}
          </>
        )}
      </div>
    </>
  );
}
