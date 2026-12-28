import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { canonical, catchUp, terminal, verified, type Result, type Trace } from "../lib/domain.ts";
test("only matching PASS verdicts on a completed task render verified", () => {
  for (const status of ["CREATED", "COMPLETED", "CANCELLED"])
    for (const oracle_status of ["PASS", "FAIL"])
      for (const verifier_status of ["PASS", "FAIL"]) {
        assert.equal(
          verified({ status, verification: { oracle_status, verifier_status } } as Result),
          status === "COMPLETED" && oracle_status === verifier_status && oracle_status === "PASS",
        );
      }
});
test("stop requests and human review are not a completed cancellation", () => {
  for (const s of ["CANCELLING", "CANCEL_REQUESTED", "WAITING_FOR_HUMAN", "REDISCOVERING"])
    assert.equal(terminal(s), false);
  for (const s of [
    "COMPLETED",
    "CANCELLED",
    "FAILED_INVALID_INPUT",
    "FAILED_NO_AGENT",
    "FAILED_VERIFICATION",
  ])
    assert.equal(terminal(s), true);
});
test("cursor drains pages, orders numerically and collapses overlap", async () => {
  const events = Array.from({ length: 201 }, (_, i) => ({ sequence: i + 1 }) as Trace);
  const calls: number[] = [];
  const all = await catchUp([events[0]], async (after) => {
    calls.push(after);
    return after === 1
      ? { events: events.slice(0, 200).reverse(), next_cursor: 200 }
      : { events: events.slice(199), next_cursor: 201 };
  });
  assert.deepEqual(all, events);
  assert.deepEqual(calls, [1, 200]);
});
test("flat ASCII challenges use sorted compact JSON", () => {
  assert.equal(canonical({ nonce: "x", action: "test" }), '{"action":"test","nonce":"x"}');
});
test("pinned OpenAPI requires idempotency and has no owner list", () => {
  const api = JSON.parse(readFileSync("tests/openapi-v1.json", "utf8"));
  const tasks = api.paths["/api/v1/tasks"];
  assert.equal(tasks.get, undefined);
  assert.ok(
    tasks.post.parameters.some(
      (p: { name: string; required: boolean }) => p.name === "Idempotency-Key" && p.required,
    ),
  );
  assert.equal(api.components.schemas.RegisterAgent.additionalProperties, false);
});
