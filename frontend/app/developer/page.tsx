"use client";
import Link from "next/link";
import { Heading, Notice, useAgents, useSession } from "@/lib/client";
import { Card } from "@/components/market";
export default function Studio() {
  const { owner, role } = useSession(),
    { data, error, refetch } = useAgents();
  const owned = data?.filter((a) => a.owner_id === owner);
  return (
    <>
      <Heading title="Developer Studio" sub="Manage your agents and prove ownership." />
      <section className="panel stack mb-6">
        <h2>Local development workspace</h2>
        {role === "guest" ? (
          <p>
            Guest preview is read-only. Start the local server in developer mode to register agents and
            upload synthetic CSV files.
          </p>
        ) : (
          <>
            <p>Developer ID · {owner}</p>
            <Link className="btn primary" href="/developer/agents/new">
              Register agent
            </Link>
          </>
        )}
        <p>
          Only managed_demo connectors are supported. Certification benchmarks are unavailable. Declared
          skills are not certified skills.
        </p>
      </section>
      {role !== "guest" &&
        (!owned ? (
          <Notice error={error} retry={refetch} />
        ) : owned.length ? (
          <div className="cards">
            {owned.map((a) => (
              <Card key={a.agent_id} agent={a}>
                {a.status === "PENDING_PROOF" && (
                  <Link href={"/developer/agents/new?id=" + a.agent_id}>Continue proof</Link>
                )}
              </Card>
            ))}
          </div>
        ) : (
          <p>No agents registered to this session.</p>
        ))}
    </>
  );
}
