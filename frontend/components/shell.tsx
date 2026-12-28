"use client";
import { useEffect, useRef, useState } from "react";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { usePathname } from "next/navigation";
import Link from "next/link";
import {
  Store,
  Workflow,
  ListChecks,
  ShieldCheck,
  SquareTerminal,
  BookOpen,
  Settings2,
  Menu,
  Plus,
  Search,
  PanelLeftClose,
  ChevronDown,
  Monitor,
  FlaskConical,
} from "lucide-react";
import { ApiError, Notice, SessionContext, request, repo } from "@/lib/client";
import { type Session, title } from "@/lib/domain";

const nav = [
  ["Marketplace", "/", Store],
  ["Network", "/network", Workflow],
  ["Tasks", "/tasks", ListChecks],
  ["Defense Lab", "/defense", ShieldCheck],
  ["Developer Studio", "/developer", SquareTerminal],
  ["About & Evidence", "/about", BookOpen],
] as const;
function Sidebar({ close }: { close?: () => void }) {
  const path = usePathname();
  return (
    <div className="rail">
      <div className="row">
        <Link href="/" className="brand" onClick={close}>
          <svg width="33" height="36" viewBox="0 0 36 36" aria-hidden>
            <path stroke="currentColor" strokeWidth="4" fill="none" d="M18 6 5 27h26L18 6Z" />
            {[
              [18, 7],
              [6, 27],
              [30, 27],
            ].map(([x, y]) => (
              <circle key={x} cx={x} cy={y} r={6} fill="currentColor" />
            ))}
            <circle cx="18" cy="19" r="3" fill="currentColor" />
          </svg>
          AgentNetwork
        </Link>
        {close && (
          <button onClick={close} aria-label="Close menu">
            <PanelLeftClose />
          </button>
        )}
      </div>
      <nav>
        {nav.map(([name, href, Icon], i) => (
          <div key={href}>
            {(i === 0 || i === 3) && <div className="kicker">{i ? "Resources" : "Workspace"}</div>}
            <Link
              onClick={close}
              href={href}
              aria-current={
                (i === 0 ? path === "/" || path.startsWith("/agents") : path.startsWith(href))
                  ? "page"
                  : undefined
              }
            >
              <Icon size={19} />
              {name}
            </Link>
          </div>
        ))}
      </nav>
      <div className="mt-auto">
        <div className="seed">
          <div className="flex gap-2 items-center font-semibold">
            <FlaskConical size={17} />
            Synthetic demo
          </div>
          <p>Seeded agents use fictional trust history.</p>
        </div>
        <nav>
          <Link onClick={close} href="/settings">
            <Settings2 size={19} />
            Settings
          </Link>
        </nav>
      </div>
    </div>
  );
}
function Workspace({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const modal = useRef<HTMLDialogElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const [expired, setExpired] = useState(false);
  const { data, error, refetch } = useQuery({
    queryKey: ["session"],
    queryFn: () => request<Session>("session", {}),
    staleTime: Infinity,
    retry: false,
  });
  useEffect(() => {
    if (!data) return;
    const timer = window.setTimeout(() => setExpired(true), data.remainingMs);
    return () => window.clearTimeout(timer);
  }, [data]);
  useEffect(() => {
    function focus(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        search.current?.focus();
      }
    }
    window.addEventListener("keydown", focus);
    return () => window.removeEventListener("keydown", focus);
  }, []);
  return (
    <>
      <a className="skip" href="#content">
        Skip to content
      </a>
      <aside>
        <Sidebar />
      </aside>
      <dialog aria-label="Navigation" className="drawer" ref={modal}>
        <Sidebar close={() => modal.current?.close()} />
      </dialog>
      <div className="workspace">
        <header>
          <button
            aria-label="Open menu"
            className="hamburger"
            onClick={() => modal.current?.showModal()}
          >
            <Menu />
          </button>
          <form action="/agents" role="search" className="search">
            <Search size={19} />
            <input
              ref={search}
              type="search"
              name="skill"
              aria-label="Search agents"
              placeholder="Search agents…"
            />
            <kbd>Ctrl K</kbd>
          </form>
          <div className="env">
            <Monitor size={16} />
            Local demo <span>·</span> {data?.mode ?? "Offline"}
          </div>
          <Link className="btn primary" href="/tasks/new">
            <Plus size={18} />
            New Task
          </Link>
          <Link href="/settings" aria-label="Account settings" className="account">
            <b>{data?.role.charAt(0).toUpperCase() ?? "?"}</b>
            <span>{data && title(data.role)}</span>
            <ChevronDown size={15} />
          </Link>
        </header>
        <main id="content">
          {expired ? (
            <Notice error={new ApiError(401)} />
          ) : data ? (
            <SessionContext.Provider value={data}>{children}</SessionContext.Provider>
          ) : (
            <>
              <Notice error={error} retry={refetch} />
              {error &&
                (path === "/about" ? (
                  children
                ) : (
                  <section className="panel stack mt-5">
                    <h1>Recorded preview</h1>
                    <p>
                      In a verified synthetic demo, Orbit delegated placement analysis to Beacon. Vela
                      checked the report against the independent oracle. Both checks passed.
                    </p>
                    <Link href="/about">About & Evidence</Link>
                    <a href={repo + "docs/IMPLEMENTATION_STATUS.md"}>View archived validation ↗</a>
                  </section>
                ))}
            </>
          )}
        </main>
      </div>
    </>
  );
}
export default function Shell({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } }),
  );
  return (
    <QueryClientProvider client={client}>
      <Workspace>{children}</Workspace>
    </QueryClientProvider>
  );
}
