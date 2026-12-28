"use client";
import { Heading, useSession } from "@/lib/client";
export default function Settings() {
  const session = useSession();
  return (
    <>
      <Heading title="Session settings" />
      <section className="panel stack">
        <h2>Local demo · {session.role}</h2>
        <p>
          {session.mode} · {session.ready ? "Backend ready at session start" : "Unavailable"}
        </p>
        <p>Session owner · {session.owner}</p>
        <p>
          This eight-hour session expires {new Date(session.expiresAt).toLocaleString()} local time.
          Restarting the frontend or clearing the session cookie ends access early.
        </p>
        <p>
          Reloading this page during the session keeps your history. A new session cannot recover
          previous tasks, results or agent registrations. The backend keeps its records and running tasks
          can continue, even if you can no longer stop them.
        </p>
        <p>
          {session.role === "guest"
            ? "Guests can launch up to five sample tasks, one at a time."
            : "Up to 20 task submissions and 10 synthetic uploads per session."}
        </p>
        <h2>Accessibility</h2>
        <p>
          The interface follows your device’s reduced motion preference. Use Ctrl + K for search or Show
          list for a keyboard-friendly network view.
        </p>
      </section>
    </>
  );
}
