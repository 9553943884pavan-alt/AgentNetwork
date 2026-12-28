"use client";
import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, FileSpreadsheet, Upload } from "lucide-react";
import { Heading, Notice, request, useSession } from "@/lib/client";
import { type Dataset } from "@/lib/domain";

export default function NewTask() {
  const session = useSession(),
    router = useRouter(),
    cache = useQueryClient();
  const [step, setStep] = useState(0),
    [file, setFile] = useState<File>(),
    [upload, select] = useState(false);
  const [key, setKey] = useState("");
  const demo = useQuery({
    queryKey: ["demo"],
    queryFn: () => request<Dataset>("demo"),
  });
  const validate = useMutation({
    mutationFn: (csv: File) => request<Dataset>("upload", csv),
    onSuccess: () => setStep(1),
  });
  const dataset = upload ? validate.data : demo.data;
  const launch = useMutation({
    mutationFn: () =>
      request<{ task_id: string }>("tasks", {
        key,
        dataset_id: dataset?.dataset_id,
      }),
    onSuccess: async (r) => {
      await cache.invalidateQueries({ queryKey: ["history"] });
      router.push("/tasks/" + r.task_id);
    },
  });
  const invalid =
    file && (!file.size || file.size > 5242880 || !file.name.toLowerCase().endsWith(".csv"));
  const busy = validate.isPending || launch.isPending || launch.isSuccess;
  return (
    <>
      <Heading title="Create task" sub="Placement analysis · Guided setup" />
      <div className="split">
        <section className="panel stack">
          <ol className="steps">
            {["Input", "Validate", "Workflow", "Launch"].map((t, i) => (
              <li key={t} aria-current={i === step ? "step" : undefined}>
                {i + 1}. {t}
              </li>
            ))}
          </ol>
          {step === 0 ? (
            <>
              <h2>Choose a dataset</h2>
              <button
                className="option"
                aria-pressed={!upload}
                disabled={busy}
                onClick={() => {
                  select(false);
                  validate.reset();
                }}
              >
                <FileSpreadsheet />
                Synthetic placement CSV
              </button>
              <button
                className="option"
                disabled={session.role === "guest" || busy}
                aria-pressed={upload}
                onClick={() => select(true)}
              >
                <Upload />
                Upload CSV {session.role === "guest" && "· Developer only"}
              </button>
              {upload ? (
                <>
                  <label>
                    CSV file · Synthetic data only
                    <input
                      type="file"
                      disabled={busy}
                      accept=".csv"
                      onChange={(e) => {
                        setFile(e.target.files?.[0]);
                        validate.reset();
                      }}
                    />
                  </label>
                  <p>UTF-8 · 5 MiB · 20,000 rows max. Use the exact header below.</p>
                  <code>student_id,branch,eligible,placed,ctc_lpa</code>
                  {invalid && <p role="alert">Choose a nonempty .csv file no larger than 5 MiB.</p>}
                  {validate.error && <Notice error={validate.error} />}
                </>
              ) : demo.data ? (
                <p>Use the provided {demo.data.counts.raw}-row synthetic dataset. No upload needed.</p>
              ) : (
                <Notice error={demo.error} retry={demo.refetch} />
              )}
            </>
          ) : (
            dataset && (
              <>
                <h2>{["", "Validation summary", "Review workflow", "Ready to launch"][step]}</h2>
                <p>
                  {upload ? file?.name : "Synthetic demo"} · {dataset.schema_version}
                  {dataset.bytes ? " · " + dataset.bytes + " bytes" : ""}
                </p>
                <div className="totals">
                  {Object.entries(dataset.counts).map(([k, v]) => (
                    <div key={k}>
                      <small>{k}</small>
                      <strong>{v}</strong>
                    </div>
                  ))}
                </div>
                <code>SHA-256 · {dataset.sha256}</code>
                {step === 2 && (
                  <p>
                    Workflow · placement_analysis. The backend selects agents based on skill, demo scores
                    and owner independence. You can inspect the selection in Mission Control.
                  </p>
                )}
                {step === 3 && (
                  <p>
                    {session.mode === "LIVE_GROQ"
                      ? "Live Groq requests may incur charges."
                      : "Simulator uses deterministic tools."}{" "}
                    Human Stop is available during execution.
                  </p>
                )}
                {launch.error && <Notice error={launch.error} />}
              </>
            )
          )}
          <div className="row wrap">
            {step ? (
              <button
                disabled={busy}
                onClick={() => {
                  launch.reset();
                  setStep(step - 1);
                }}
              >
                Back
              </button>
            ) : (
              <Link href="/tasks">Task history</Link>
            )}
            <button
              className="primary"
              disabled={busy || (!step && (upload ? !file || !!invalid : !dataset))}
              onClick={() => {
                if (!step) {
                  setKey(crypto.randomUUID());
                  if (upload && file) {
                    validate.mutate(file);
                    return;
                  }
                }
                if (step === 3) launch.mutate();
                else setStep(step + 1);
              }}
            >
              {busy
                ? "Please wait…"
                : ["Validate dataset", "Choose workflow", "Review launch", "Start verified analysis"][
                    step
                  ]}
              <ArrowRight size={16} />
            </button>
          </div>
        </section>
        <section className="panel stack">
          <h2>How it runs</h2>
          <p>1. The Coordinator discovers eligible agents.</p>
          <p>2. The Analyst computes placement statistics.</p>
          <p>
            3. A Verifier with a different owner checks the result. An independent oracle must agree.
          </p>
          <strong>{session.mode} · Local demo</strong>
          <p>
            Session access ends {new Date(session.expiresAt).toLocaleString()} or on frontend restart.
            Tasks may keep running after you lose access to results and Human Stop.
          </p>
        </section>
      </div>
    </>
  );
}
