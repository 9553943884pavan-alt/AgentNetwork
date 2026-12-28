"""PostgreSQL row locks, simultaneous HTTP requests and real worker processes."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import multiprocessing
import os
from threading import Barrier, Event
import time

import httpx
import pytest
from sqlalchemy import create_engine, event, select

from agentnetwork.config import Settings
from agentnetwork.db import new_session_factory
from agentnetwork.provider import ToolChooser
from agentnetwork.models import (AgentAction, Developer, EvaluationOutcome, Reputation,
                                 Task, TaskAttempt, TaskEvent, TrustReceipt, WorkResult,
                                 VerificationVerdict, now)
from agentnetwork.worker import TaskWorker
from test_backend import new_task, get_status, register, signed_challenge

pytestmark = pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"), reason="requires TEST_POSTGRES_URL")


def test_concurrent_registration_proofs(harness):
    h = harness
    agent_id, private = register(h)
    proofs = [signed_challenge(h, agent_id, private)[1] for _ in range(2)]
    start = Barrier(3, timeout=10)

    def prove(proof):
        start.wait()
        return h.client.post(f"/api/v1/agents/{agent_id}/proofs", json=proof,
                             headers=h.headers()).status_code

    with ThreadPoolExecutor(3) as pool:
        assert sorted(pool.map(prove, [*proofs, proofs[0]])) == [200, 403, 403]


@pytest.mark.parametrize("table", ["developer_accounts", "idempotency_requests"])
def test_simultaneous_first_login_and_task_retry(harness, test_engine, table):
    h = harness
    path = "/api/v1/auth/me"
    if table == "idempotency_requests":
        dataset = h.client.get("/api/v1/datasets/demo", headers=h.headers()).json()["dataset_id"]
        path = "/api/v1/tasks"
    synced = Event()
    both_read = Barrier(2, action=synced.set, timeout=10)

    @event.listens_for(test_engine, "after_cursor_execute")
    def synchronize_reads(conn, cursor, statement, params, context, many):
        if statement.startswith("SELECT") and f"FROM {table} " in statement and not synced.is_set():
            both_read.wait()

    def request(_):
        if table == "developer_accounts":
            response = h.client.get(path, headers=h.headers())
            assert response.status_code == 200
            return response.json()["developer_id"]
        response = h.client.post(path, headers={**h.headers(), "Idempotency-Key": "shared"},
                                 json={"dataset_id": dataset})
        assert response.status_code == 202
        return response.json()["task_id"]

    with ThreadPoolExecutor(2) as pool:
        ids = list(pool.map(request, range(2)))
    assert synced.is_set() and ids[0] == ids[1]
    with h.sessions() as db:
        assert len(db.scalars(select(Developer).where(Developer.oidc_subject == "demo:judge")).all()) == 1
        if table == "idempotency_requests":
            assert db.scalars(select(Task.id)).all() == [ids[0]]
            assert db.scalars(select(TaskEvent.event_type)).all() == ["TASK_CREATED"]


def test_claim_only_locks_one_row(harness):
    h = harness
    first, second = [new_task(h, key=str(i)) for i in range(2)]
    other = h.worker(worker_id="other")

    @event.listens_for(h.sessions, "before_flush")
    def claim_before_commit(session, context, instances):
        if any(isinstance(t, Task) and t.lease_owner == "first" for t in session.dirty):
            assert other.claim() == (second, 1)

    assert h.worker(worker_id="first").claim() == (first, 1)
    assert other.claim() is None


def run_worker(url, settings, name, start=None, in_flight=None):
    engine = create_engine(url)
    worker = TaskWorker(new_session_factory(engine), settings, worker_id=name)
    if in_flight is not None:
        def pause(*args):
            in_flight.set()
            time.sleep(30)
            raise AssertionError("Expected process termination")
        worker.chooser.choose = pause
    if start:
        start.wait(timeout=20)
        claim = worker.claim()
        assert claim is not None
        start.wait(timeout=20)
        worker.run_claim(*claim)
    for _ in range(150):
        if not worker.tick():
            break
    engine.dispose()


def assert_completions(h, task_ids, before):
    with h.sessions() as db:
        assert set(db.scalars(select(Task.id))) == set(task_ids)
        for tid in task_ids:
            task = db.get(Task, tid)
            assert task.status == "COMPLETED" and task.lease_owner is None
            assert task.report_json["valid_count"] == 480
            attempt = db.scalars(select(TaskAttempt).where(TaskAttempt.task_id == tid)).one()
            assert db.scalars(select(WorkResult).where(WorkResult.attempt_id == attempt.id)).one()
            assert db.scalars(select(VerificationVerdict.verdict).where(
                VerificationVerdict.attempt_id == attempt.id)).one() == "PASS"
            actions = db.scalars(select(AgentAction).where(AgentAction.task_id == tid)).all()
            assert len(actions) == len({a.selected_tool for a in actions}) == 12
            assert len({a.authorized_scope["lease_version"] for a in actions}) == 12
            seq = db.scalars(select(TaskEvent.sequence_no).where(
                TaskEvent.task_id == tid).order_by(TaskEvent.sequence_no)).all()
            assert seq == list(range(1, len(seq) + 1))
            outcomes = db.scalars(select(EvaluationOutcome).where(EvaluationOutcome.task_id == tid)).all()
            assert len(outcomes) == 3
            assert {o.evaluated_role for o in outcomes} == {
                "statistics_analysis", "output_verification", "task_coordination"}
            assert all(o.outcome == "SUCCESS" and o.attempt_id == attempt.id for o in outcomes)
        counts = Counter(db.scalars(select(EvaluationOutcome.evaluated_agent_id)))
        receipts = db.scalars(select(TrustReceipt)).all()
        assert len(receipts) == 3 * len(task_ids)
        for r in receipts:
            assert r.after_json["s"] == r.before_json["s"] + 1
        for rep in db.scalars(select(Reputation)):
            s, f = before[rep.agent_id]
            assert (rep.success_count, rep.failure_count) == (s + counts[rep.agent_id], f)


def counters(h):
    with h.sessions() as db:
        return {r.agent_id: (r.success_count, r.failure_count) for r in db.scalars(select(Reputation))}


@pytest.mark.skipif(os.getenv("RUN_LIVE_STOP") != "1", reason="opt-in Groq request")
def test_stop_during_live_groq_verdict(harness, monkeypatch):
    h = harness
    before = counters(h)
    tid = new_task(h)
    h.process(14)  # Only the last decision needs a live provider.
    path = f"/api/v1/tasks/{tid}"
    with h.sessions() as db:
        assert db.get(Task, tid).checkpoint_json["verifier_done"][-1] == "compare_claims"
        actions = set(db.scalars(select(AgentAction.id)))
        assert len(actions) == 11
    stopped = []
    replies = []
    send = httpx.Client.send

    def trace(name, info):
        if name.endswith("send_request_body.complete"):
            response = h.client.post(path + "/stop", headers=h.headers())
            assert response.status_code == 202
            stopped.append(response.json()["cancel_version"])

    def traced_send(client, request, **kwargs):
        if request.url.host == "api.groq.com":
            request.extensions["trace"] = trace
        return send(client, request, **kwargs)

    monkeypatch.setattr(httpx.Client, "send", traced_send)

    class LiveVerifier(ToolChooser):
        def choose(self, *args):
            decision = super().choose(*args)
            assert stopped == [1]
            replies.append((decision["tool"], decision["verdict"], decision["completion_tokens"]))
            return decision

    live = Settings(app_env="test", llm_mode="LIVE_GROQ")
    live.validate_deployment()
    worker = h.worker(LiveVerifier(live))
    assert worker.tick()
    assert len(replies) == 1 and replies[0][:2] == ("submit_verdict", "PASS") and replies[0][2] > 0
    assert worker.tick() and not worker.tick()
    assert get_status(h, tid).json()["status"] == "CANCELLED"
    assert h.client.get(path + "/result", headers=h.headers()).status_code == 409
    assert counters(h) == before
    with h.sessions() as db:
        task = db.get(Task, tid)
        assert task.report_json is None and task.verification_json is None
        assert set(db.scalars(select(AgentAction.id))) == actions
        assert not db.scalar(select(VerificationVerdict))
        assert not db.scalar(select(EvaluationOutcome))
        assert not db.scalar(select(TrustReceipt))
        events = db.scalars(select(TaskEvent.event_type).order_by(TaskEvent.sequence_no)).all()
        assert events[-2:] == ["STOP_REQUESTED", "TASK_STATE"]


def test_concurrent_workers_and_task_owners(harness, test_engine):
    h = harness
    before = counters(h)
    users = [f"owner{i}" for i in range(6)]
    with ThreadPoolExecutor(6) as pool:
        tasks = list(pool.map(lambda user: new_task(h, user), users))
    assert len(set(tasks)) == len(users)
    ctx = multiprocessing.get_context("spawn")
    start = ctx.Barrier(3)
    children = [ctx.Process(target=run_worker, args=(test_engine.url, h.settings, f"worker{i}", start))
                for i in range(3)]
    for child in children:
        child.start()
    try:
        for child in children:
            child.join(60)
            assert child.exitcode == 0
    finally:
        for child in children:
            if child.is_alive():
                child.kill()
                child.join()
    for user, tid in zip(users, tasks):
        assert get_status(h, tid, user).json()["status"] == "COMPLETED"
        assert get_status(h, tid, "outsider").status_code == 404
    assert_completions(h, tasks, before)


def test_killed_worker_recovers_after_expiry(harness, test_engine):
    h = harness
    before = counters(h)
    tid = new_task(h)
    h.process(8)
    with h.sessions() as db:
        checkpoint = db.get(Task, tid).checkpoint_json
        assert checkpoint["analyst_done"][-1] == "compute_statistics"
        actions = set(db.scalars(select(AgentAction.id)))
    ctx = multiprocessing.get_context("spawn")
    in_flight = ctx.Event()
    h.settings.worker_lease_seconds = 2
    old = ctx.Process(target=run_worker, args=(test_engine.url, h.settings, "old", None, in_flight))
    old.start()
    try:
        assert in_flight.wait(20)
    finally:
        old.kill()
        old.join()
    assert old.exitcode != 0
    with h.sessions() as db:
        task = db.get(Task, tid)
        assert task.lease_owner == "old" and task.checkpoint_json == checkpoint
        assert h.worker().claim() is None
        time.sleep(max(0, (task.lease_expires_at - now()).total_seconds()) + 0.05)
    new = ctx.Process(target=run_worker, args=(test_engine.url, h.settings, "new"))
    new.start()
    new.join(30)
    if new.is_alive():
        new.kill()
        new.join()
    assert new.exitcode == 0
    with h.sessions() as db:
        assert actions < set(db.scalars(select(AgentAction.id)))
        assert db.get(Task, tid).report_json == checkpoint["analyst_report"]
    assert_completions(h, [tid], before)
