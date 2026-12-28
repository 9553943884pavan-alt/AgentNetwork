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
          {session.mode} · {session.ready ? "Backend ready at sign-in" : "Unavailable"}
        </p>
        <p>Session owner · {session.owner}</p>
        <p>
          Access expires after eight hours or a server restart. Task history and local developer access
          are session-only. This demo has no production login.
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
