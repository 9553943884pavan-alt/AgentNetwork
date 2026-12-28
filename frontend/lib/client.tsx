"use client";
import { useQuery } from "@tanstack/react-query";
import { createContext, useContext } from "react";
import { AlertCircle, CheckCircle2, CircleDot } from "lucide-react";
import { type Agent, type Session, type Entry, title } from "./domain";

const errors: Record<number, string> = {
  401: "Session expired. Reload to start a new session.",
  403: "Access denied. Check your workspace role or proof.",
  404: "This task or agent is unavailable in this session.",
  409: "Action conflicts with the current state. Check active tasks or renew the challenge.",
  413: "CSV exceeds the 5 MiB limit.",
  422: "Invalid input. Check the required format and try again.",
  429: "Rate or session limit reached. Check session limits in Settings.",
  501: "This feature is not available yet.",
  503: "Backend unavailable. Check the local services and retry.",
};
export class ApiError extends Error {
  constructor(readonly status: number) {
    super(errors[status] ?? errors[503]);
  }
}
export async function request<T>(route: string, body?: object): Promise<T> {
  const file = body instanceof File;
  const res = await fetch("/api/" + route, {
    method: body ? "POST" : "GET",
    headers: {
      "X-Agent-UI": "1",
      ...(body && { "Content-Type": file ? "text/csv" : "application/json" }),
    },
    body: file ? body : JSON.stringify(body),
    signal: AbortSignal.timeout(40000),
  });
  if (!res.ok) throw new ApiError(res.status);
  return res.json();
}
export const SessionContext = createContext<Session | null>(null);
export const useSession = () => useContext(SessionContext)!;
export function useAgents() {
  return useQuery({ queryKey: ["agents"], queryFn: () => request<Agent[]>("agents"), staleTime: 30000 });
}
export function useHistory() {
  return useQuery({ queryKey: ["history"], queryFn: () => request<Entry[]>("history") });
}
export function Notice({ error, retry }: { error?: Error | null; retry?: () => void }) {
  return error ? (
    <div className="notice" role="alert">
      <AlertCircle size={18} />
      {error instanceof ApiError ? error.message : errors[503]}
      {retry && <button onClick={retry}>Retry</button>}
    </div>
  ) : (
    <div className="skeleton" role="status">
      Loading…
    </div>
  );
}
export function Status({ value }: { value: string }) {
  const ok = ["COMPLETED", "ACTIVE", "PASS", "AVAILABLE"].includes(value);
  const bad = value.startsWith("FAILED") || value === "SUSPENDED";
  const Icon = ok ? CheckCircle2 : bad ? AlertCircle : CircleDot;
  return (
    <span className={"badge " + (ok ? "good" : bad ? "bad" : "warn")}>
      <Icon size={14} />
      {title(value)}
    </span>
  );
}
export function Heading({
  title,
  sub,
  children,
}: {
  title: string;
  sub?: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="row wrap mb-6">
      <div>
        <h1>{title}</h1>
        {sub && <p>{sub}</p>}
      </div>
      {children}
    </div>
  );
}
export function Receipts({ ids }: { ids: string[] }) {
  return (
    <section className="panel">
      <h2>Trust receipts · {ids.length}</h2>
      {ids.length ? (
        <>
          <p>Evidence IDs issued by the Evaluation Authority. Detailed receipt viewer unavailable.</p>
          {ids.map((id) => (
            <code className="block mt-3" key={id}>
              {id}
            </code>
          ))}
        </>
      ) : (
        <p>No verified task receipts yet.</p>
      )}
    </section>
  );
}
export const repo =
  "https://github.com/9553943884pavan-alt/AgentNetwork/blob/c7a0d39101edcefafbacad323828d02532fd2295/";
