"use client";
import { useQuery } from "@tanstack/react-query";
import { createContext, useContext, useState } from "react";
import { AlertCircle, CheckCircle2, CircleDot } from "lucide-react";
import { type Agent, type Session, type Entry, title } from "./domain";

const errors: Record<number, string> = {
  401: "Session expired or unavailable. Reload for a new session. Previous task history cannot be restored, and active tasks may continue running.",
  403: "Access denied. Check your workspace role or proof.",
  404: "This task or agent is unavailable in this session. A new session cannot recover previous tasks or registrations.",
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
export async function request<T>(route: string, body?: object, signal?: AbortSignal): Promise<T> {
  const file = body instanceof File;
  const timeout = AbortSignal.timeout(40000);
  const res = await fetch("/api/" + route, {
    method: body ? "POST" : "GET",
    headers: {
      "X-Agent-UI": "1",
      ...(body && { "Content-Type": file ? "text/csv" : "application/json" }),
    },
    body: file ? body : JSON.stringify(body),
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
  });
  if (!res.ok) throw new ApiError(res.status);
  return res.json();
}
export const SessionContext = createContext<Session | null>(null);
export const useSession = () => useContext(SessionContext)!;
export function useAgents() {
  return useQuery({
    queryKey: ["agents"],
    queryFn: () => request<Agent[]>("agents"),
    staleTime: 30000,
  });
}
export function useHistory() {
  return useQuery({
    queryKey: ["history"],
    queryFn: () => request<Entry[]>("history"),
  });
}
export function Notice({ error, retry }: { error?: Error | null; retry?: () => void }) {
  return error ? (
    <div className="notice" role="alert">
      <AlertCircle size={18} />
      {error instanceof ApiError ? error.message : errors[503]}
      {error instanceof ApiError && error.status === 401 ? (
        <button onClick={() => window.location.reload()}>Reload</button>
      ) : (
        retry && <button onClick={retry}>Retry</button>
      )}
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
  const [message, setMessage] = useState("");
  async function copy(id: string) {
    try {
      await navigator.clipboard.writeText(id);
      setMessage("Receipt ID copied · " + id);
    } catch {
      setMessage("Clipboard unavailable. Select the receipt ID and copy it manually.");
    }
  }
  return (
    <section className="panel">
      <h2>Trust receipts · {ids.length}</h2>
      <p>Only receipt IDs are available. Detailed receipt verification is not yet implemented.</p>
      {ids.length ? (
        ids.map((id) => (
          <div className="row wrap mt-3" key={id}>
            <code className="select-all">{id}</code>
            <button aria-label={"Copy receipt ID " + id} onClick={() => copy(id)}>
              Copy receipt ID
            </button>
          </div>
        ))
      ) : (
        <p>No receipt IDs available.</p>
      )}
      <p role="status">{message}</p>
    </section>
  );
}
export const repo =
  "https://github.com/9553943884pavan-alt/AgentNetwork/blob/c7a0d39101edcefafbacad323828d02532fd2295/";
