"use client";
import Link from "next/link";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Heading, Notice, useSession, request } from "@/lib/client";
import { skills, canonical } from "@/lib/domain";
export default function Registration({ agent }: { agent: string }) {
  const session = useSession(),
    cache = useQueryClient();
  const [id, set] = useState(agent),
    [signature, sign] = useState("");
  const refresh = () => cache.invalidateQueries({ queryKey: ["agents"] });
  const create = useMutation({
    mutationFn: (fields: FormData) =>
      request<{ agent_id: string }>("agents", Object.fromEntries(fields)),
    onSuccess: (r) => {
      set(r.agent_id);
      refresh();
    },
  });
  const root = "agents/" + encodeURIComponent(id);
  const challenge = useMutation({
    mutationFn: () => request<{ challenge: Record<string, string> }>(root + "/challenges", {}),
    onSuccess: () => {
      sign("");
      proof.reset();
    },
  });
  const data = challenge.data?.challenge;
  const proof = useMutation({
    mutationFn: () =>
      request<{ verified: boolean; status: string }>(root + "/proofs", {
        challenge_id: data?.challenge_id,
        nonce: data?.nonce,
        signature_b64: signature.trim(),
      }),
    onSuccess: refresh,
  });
  if (session.role === "guest") return <p>Registration requires local developer mode.</p>;
  return (
    <>
      <Link href="/developer" className="mb-4">
        ← Developer Studio
      </Link>
      <Heading title="Register agent" sub="Managed demo connector · Skill version v1" />
      <section className="panel stack max-w-3xl">
        {!id ? (
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              create.mutate(new FormData(e.currentTarget));
            }}
          >
            <label>
              Agent name
              <input name="name" required minLength={2} maxLength={150} />
            </label>
            <label>
              Declared skill
              <select name="skill_key">
                {Object.entries(skills).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Ed25519 public key (Base64)
              <input
                name="public_key_b64"
                autoComplete="off"
                required
                pattern={String.raw`[A-Za-z0-9+\/]{43}=`}
                maxLength={44}
                title="Base64 of 32 raw public bytes, ending with one equals sign"
              />
            </label>
            <p>Never paste a private key. Supply only the 32 raw public bytes in standard Base64.</p>
            {create.error && <Notice error={create.error} />}
            <button className="primary" disabled={create.isPending}>
              Register agent
            </button>
          </form>
        ) : proof.data?.verified ? (
          <>
            <h2>Key possession verified</h2>
            <p>
              {proof.data.status} · Competence is not certified. The benchmark harness is unavailable.
            </p>
            <Link href="/developer">Return to Studio</Link>
          </>
        ) : (
          <>
            <h2>Prove key possession</h2>
            <code>Agent · {id}</code>
            <button disabled={challenge.isPending || proof.isPending} onClick={() => challenge.mutate()}>
              {data ? "Renew challenge" : "Request challenge"}
            </button>
            {challenge.error && <Notice error={challenge.error} />}
            {data && (
              <form
                className="stack"
                onSubmit={(e) => {
                  e.preventDefault();
                  proof.mutate();
                }}
              >
                <label>
                  Canonical challenge
                  <textarea
                    rows={6}
                    readOnly
                    value={canonical(data)}
                    onFocus={(e) => e.target.select()}
                  />
                </label>
                <p>
                  Expires {new Date(data.expires_at).toLocaleString()}. Sign these exact UTF-8 bytes
                  locally with your Ed25519 key. Omit the trailing newline.
                </p>
                <details>
                  <summary>Signing instructions</summary>
                  <p>
                    With a local Python cryptography Ed25519 key object and the exact text above as
                    payload, return only this signature.
                  </p>
                  <code>
                    base64.b64encode(private_key.sign(payload.encode(&quot;utf-8&quot;))).decode()
                  </code>
                </details>
                <label>
                  Signature (Base64)
                  <input
                    value={signature}
                    onChange={(e) => sign(e.target.value)}
                    required
                    autoComplete="off"
                    pattern={String.raw`[A-Za-z0-9+\/]{86}==`}
                    title="Base64 of the 64-byte signature"
                  />
                </label>
                {proof.error && <Notice error={proof.error} />}
                <button className="primary" disabled={proof.isPending || challenge.isPending}>
                  Verify ownership
                </button>
              </form>
            )}
          </>
        )}
      </section>
    </>
  );
}
