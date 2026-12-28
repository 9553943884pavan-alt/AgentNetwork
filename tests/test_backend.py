import base64
import json
import secrets
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from sqlalchemy import select, func
from agentnetwork.db import Base
from agentnetwork.models import (Agent, AgentKey, Task, TaskAttempt, TaskEvent, AgentAction,
                                  SecurityIncident, EvaluationOutcome, TrustReceipt,
                                  WorkResult, Reputation, VerificationVerdict, now)
from agentnetwork.placement import oracle_report, analyst_report, report_differences, demo_csv, read_csv
from agentnetwork.security import canonical, digest
from agentnetwork.trust import discover, record_outcome
from agentnetwork.worker import TaskWorker
from agentnetwork.provider import ProviderDeferred, ToolChooser, retry_delay


def new_task(h, user="judge", key="run-1"):
    demo = h.client.get("/api/v1/datasets/demo", headers=h.headers(user)).json()
    response = h.client.post("/api/v1/tasks", json={"dataset_id": demo["dataset_id"]},
                             headers={**h.headers(user), "Idempotency-Key": key})
    assert response.status_code == 202, response.text
    return response.json()["task_id"]


def get_status(h, task_id, user="judge"):
    return h.client.get(f"/api/v1/tasks/{task_id}", headers=h.headers(user))


def test_schema_has_all_twenty_tables():
    assert len(Base.metadata.tables) == 20
    assert "trust_receipts" in Base.metadata.tables
    assert "identity_challenges" in Base.metadata.tables


def test_oracle_and_independent_worker_agree():
    blob = demo_csv()
    assert (Path(__file__).parents[1] / "examples" / "placement-demo.csv").read_bytes() == blob
    a = analyst_report(blob)
    b = oracle_report(blob)
    assert (b["raw_count"], b["valid_count"], b["invalid_count"]) == (500, 480, 20)
    assert report_differences(a, b) == []


def test_public_endpoints_require_login(harness):
    h = harness
    assert h.client.get("/api/v1/datasets/demo").status_code == 401
    assert h.client.get("/health").status_code == 200
    assert h.client.get("/ready").status_code == 200
    assert h.client.get("/api/v1/datasets/demo", headers=h.headers()).status_code == 200


def test_registration_rejects_owner_and_score_fields(harness):
    h = harness
    pub = Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    body = {"name": "Claimant", "skill_key": "statistics_analysis",
            "public_key_b64": base64.b64encode(pub).decode()}
    for forged in ({"owner_id": "another-owner"}, {"competence_c": 100}, {"C": 99, "R": 99, "N": 500}):
        assert h.client.post("/api/v1/agents", json={**body, **forged}, headers=h.headers()).status_code == 422


def register(h):
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    body = {"name": "Research Analyst", "skill_key": "statistics_analysis",
            "public_key_b64": base64.b64encode(pub).decode()}
    response = h.client.post("/api/v1/agents", json=body, headers=h.headers())
    assert response.status_code == 201, response.text
    agent_id = response.json()["agent_id"]
    assert response.json()["status"] == "PENDING_PROOF"
    me = h.client.get("/api/v1/auth/me", headers=h.headers()).json()
    profile = h.client.get(f"/api/v1/agents/{agent_id}", headers=h.headers()).json()
    assert profile["owner_id"] == me["developer_id"]
    return agent_id, priv


def signed_challenge(h, agent_id, priv):
    c = h.client.post(f"/api/v1/agents/{agent_id}/challenges", headers=h.headers())
    assert c.status_code == 201, c.text
    payload = c.json()["challenge"]
    return payload, {"challenge_id": payload["challenge_id"], "nonce": payload["nonce"],
                     "signature_b64": base64.b64encode(priv.sign(canonical(payload))).decode()}


def test_register_agent_ed25519_and_replay(harness):
    h = harness
    agent_id, priv = register(h)
    payload, valid = signed_challenge(h, agent_id, priv)
    _, outstanding = signed_challenge(h, agent_id, priv)
    path = f"/api/v1/agents/{agent_id}"
    assert h.client.post(path + "/challenges", headers=h.headers("other")).status_code == 404
    assert h.client.post(path + "/proofs", json=valid, headers=h.headers("other")).status_code == 404
    wrong = dict(valid, signature_b64=base64.b64encode(Ed25519PrivateKey.generate().sign(canonical(payload))).decode())
    assert h.client.post(f"/api/v1/agents/{agent_id}/proofs", json=wrong,
                         headers=h.headers()).status_code == 403
    correct = h.client.post(f"/api/v1/agents/{agent_id}/proofs", json=valid, headers=h.headers())
    assert correct.status_code == 200, correct.text
    assert correct.json()["status"] == "PENDING_CERTIFICATION"
    assert h.client.post(f"/api/v1/agents/{agent_id}/proofs", json=valid,
                         headers=h.headers()).status_code == 403
    assert h.client.post(path + "/proofs", json=outstanding, headers=h.headers()).status_code == 403
    response = h.client.get(f"/api/v1/agents/{agent_id}/trust", headers=h.headers())
    assert response.json()["skills"][0]["trust"] is None
    assert h.client.post(f"/api/v1/agents/{agent_id}/certification-runs",
                         headers=h.headers()).status_code == 501
    with h.sessions() as db:
        assert db.scalar(select(func.count()).select_from(SecurityIncident)) >= 2
        assert db.get(Reputation, (agent_id, "statistics_analysis", "v1")) is None
        assert not next(row["eligible"] for row in discover(db, "statistics_analysis")["candidates"]
                        if row["agent_id"] == agent_id)


@pytest.mark.parametrize("change", ["revoke", "suspend"])
def test_pending_proof_cannot_override_revocation_or_suspension(harness, change):
    h = harness
    agent_id, priv = register(h)
    payload, valid = signed_challenge(h, agent_id, priv)
    with h.sessions() as db:
        if change == "revoke":
            db.get(AgentKey, payload["key_id"]).revoked_at = now()
        else:
            db.get(Agent, agent_id).status = "SUSPENDED"
        db.commit()
    response = h.client.post(f"/api/v1/agents/{agent_id}/proofs", json=valid, headers=h.headers())
    assert response.status_code == 403
    with h.sessions() as db:
        assert db.get(Agent, agent_id).status == ("SUSPENDED" if change == "suspend" else "PENDING_PROOF")
        assert db.scalar(select(SecurityIncident).where(SecurityIncident.target_agent_id == agent_id))


def test_selection_gates_owner_independence_and_suspended(harness):
    h = harness
    with h.sessions() as db:
        choice = discover(db, "statistics_analysis")
        chosen = db.get(Agent, choice["selected"])
        assert chosen.name == "analyst-beacon"
        assert next(x for x in choice["candidates"] if x["name"] == "analyst-cygnus")["eligible"] is False
        verif = discover(db, "output_verification", forbidden_owners={chosen.owner_id})
        assert db.get(Agent, verif["selected"]).name == "verifier-vela"
        quartz = next(x for x in verif["candidates"] if x["name"] == "verifier-quartz")
        assert "OWNER_CONFLICT" in quartz["reasons"]


def test_fake_review_no_score_change(harness):
    h = harness
    with h.sessions() as db:
        beacon = db.scalar(select(Agent).where(Agent.name == "analyst-beacon"))
        beacon_id = beacon.id
    first = h.client.get(f"/api/v1/agents/{beacon_id}/trust", headers=h.headers()).json()["skills"][0]["trust"]
    for i in range(5):
        response = h.client.post(f"/api/v1/agents/{beacon_id}/reviews", json={"text": "Fake review"},
                                 headers=h.headers(f"sybil{i}"))
        assert response.status_code == 201
        assert response.json()["reputation_effect"] == "NONE"
    second = h.client.get(f"/api/v1/agents/{beacon_id}/trust", headers=h.headers()).json()["skills"][0]["trust"]
    assert first == second


def test_idempotent_creation_and_ownership(harness):
    h = harness
    tid = new_task(h)
    demo = h.client.get("/api/v1/datasets/demo", headers=h.headers()).json()
    body = {"dataset_id": demo["dataset_id"]}
    again = h.client.post("/api/v1/tasks", json=body,
                          headers={**h.headers(), "Idempotency-Key": "run-1"})
    assert again.status_code == 202 and again.json()["task_id"] == tid
    conflict = h.client.post("/api/v1/tasks", json={**body, "task_kind": "different"},
                             headers={**h.headers(), "Idempotency-Key": "run-1"})
    assert conflict.status_code == 422  # unsupported task is independently rejected
    upload = h.client.post("/api/v1/datasets", files={"file": ("other.csv", demo_csv(), "text/csv")},
                           headers=h.headers())
    conflict = h.client.post("/api/v1/tasks", json={"dataset_id": upload.json()["dataset_id"]},
                             headers={**h.headers(), "Idempotency-Key": "run-1"})
    assert conflict.status_code == 409
    assert get_status(h, tid, "intruder").status_code == 404
    assert h.client.get(f"/api/v1/tasks/{tid}/events", headers=h.headers("intruder")).status_code == 404
    assert h.client.post(f"/api/v1/tasks/{tid}/stop", headers=h.headers("intruder")).status_code == 404


def test_simulator_three_roles_real_db_lifecycle(harness):
    h = harness
    tid = new_task(h)
    h.process(60)
    status = get_status(h, tid).json()
    assert status["status"] == "COMPLETED", status
    response = h.client.get(f"/api/v1/tasks/{tid}/result", headers=h.headers())
    assert response.status_code == 200
    report = response.json()["report"]
    assert (report["raw_count"], report["valid_count"], report["invalid_count"]) == (500, 480, 20)
    assert response.json()["verification"]["oracle_status"] == "PASS"
    assert len(response.json()["trust_receipt_ids"]) == 3
    with h.sessions() as db:
        actions = db.scalars(select(AgentAction).where(AgentAction.task_id == tid)).all()
        assert len(actions) == 12
        assert {a.role for a in actions} == {"task_coordination", "statistics_analysis", "output_verification"}
        assert {a.model_id for a in actions} == {"SIMULATOR"}
        events = db.scalars(select(TaskEvent).where(TaskEvent.task_id == tid)
                            .order_by(TaskEvent.sequence_no)).all()
        assert [e.sequence_no for e in events] == list(range(1, len(events) + 1))
    assert len(h.client.get(f"/api/v1/tasks/{tid}/events?after=0&limit=200", headers=h.headers()).json()["events"]) >= 10


def test_stop_blocks_new_actions_and_outcomes(harness):
    h = harness
    tid = new_task(h)
    for _ in range(5): h.worker().tick()
    with h.sessions() as db:
        actions_before = db.scalar(select(func.count()).select_from(AgentAction).where(AgentAction.task_id == tid))
    response = h.client.post(f"/api/v1/tasks/{tid}/stop", json={"reason":"Judge pressed stop"}, headers=h.headers())
    assert response.status_code == 202
    h.process(40)
    assert get_status(h, tid).json()["status"] == "CANCELLED"
    with h.sessions() as db:
        actions_after = db.scalar(select(func.count()).select_from(AgentAction).where(AgentAction.task_id == tid))
        outcomes = db.scalar(select(func.count()).select_from(EvaluationOutcome).where(EvaluationOutcome.task_id == tid))
    assert actions_before == actions_after
    assert outcomes == 0


def test_restart_resumes_without_duplicate_actions(harness):
    h = harness
    tid = new_task(h)
    w1 = h.worker(worker_id="first-process")
    for _ in range(7): w1.tick()
    with h.sessions() as db:
        original = db.scalar(select(func.count()).select_from(AgentAction).where(AgentAction.task_id == tid))
    w2 = h.worker(worker_id="second-process")
    for _ in range(50):
        if not w2.tick(): break
    assert get_status(h, tid).json()["status"] == "COMPLETED"
    with h.sessions() as db:
        actions = db.scalars(select(AgentAction).where(AgentAction.task_id == tid)).all()
        keys = {(x.attempt_id, x.role, x.step_index) for x in actions}
        assert len(keys) == len(actions) == 12
        assert original < len(actions)
        assert db.scalar(select(func.count()).select_from(EvaluationOutcome).where(EvaluationOutcome.task_id == tid)) == 3


def test_bad_work_rejected_and_atlas_fallback(harness):
    h = harness
    tid = new_task(h)
    for _ in range(30):
        with h.sessions() as db:
            t = db.get(Task, tid)
            cp = t.checkpoint_json or {}
            if t.status == "RUNNING" and cp.get("analyst_done") == ["read_synthetic_dataset", "inspect_schema", "compute_statistics"]:
                cp = dict(cp)
                cp["analyst_report"] = dict(cp["analyst_report"])
                cp["analyst_report"]["branches"] = dict(cp["analyst_report"]["branches"])
                cp["analyst_report"]["branches"]["IT"] = dict(cp["analyst_report"]["branches"]["IT"])
                cp["analyst_report"]["branches"]["IT"]["mean_ctc_lpa"] = 999.0
                t.checkpoint_json = cp
                db.commit()
                break
        assert h.worker().tick()
    else:
        assert False, "Analyst compute phase not reached"
    h.process(70)
    assert get_status(h, tid).json()["status"] == "COMPLETED"
    with h.sessions() as db:
        attempts = db.scalars(select(TaskAttempt).where(TaskAttempt.task_id == tid)
                              .order_by(TaskAttempt.attempt_no)).all()
        assert len(attempts) == 2
        assert attempts[0].worker_agent_id != attempts[1].worker_agent_id
        assert db.get(Agent, attempts[1].worker_agent_id).name == "analyst-atlas"
        failures = db.scalars(select(EvaluationOutcome).where(EvaluationOutcome.task_id == tid,
                              EvaluationOutcome.outcome == "FAILURE")).all()
        assert len(failures) == 1 and failures[0].evaluated_agent_id == attempts[0].worker_agent_id
        rep = db.get(Reputation, (attempts[0].worker_agent_id, "statistics_analysis", "v1"))
        assert (rep.success_count, rep.failure_count) == (8, 3)
        assert report_differences(db.get(Task, tid).report_json, oracle_report(demo_csv())) == []
        assert db.scalar(select(func.count()).select_from(TrustReceipt).join(EvaluationOutcome,
            TrustReceipt.outcome_id == EvaluationOutcome.id).where(EvaluationOutcome.task_id == tid)) == 4


def test_rate_limit_defers_without_penalty(harness):
    h = harness
    tid = new_task(h)
    for _ in range(2): h.worker().tick()  # CREATED, VALIDATING
    class RateLimiter:
        def choose(self,*args,**kwargs):
            raise ProviderDeferred(5, 429, "GROQ_RATE_LIMIT")
    assert h.worker(chooser=RateLimiter()).tick()
    with h.sessions() as db:
        task = db.get(Task, tid)
        assert task.status == "DISCOVERING"
        assert task.checkpoint_json["provider_retry_count"] == 1
        assert task.next_run_at > task.created_at
        assert db.scalar(select(func.count()).select_from(EvaluationOutcome).where(EvaluationOutcome.task_id == tid)) == 0
    assert retry_delay({"retry-after":"8"}) == 8


@pytest.mark.parametrize("steps", [2, 8, 14])
def test_stop_fences_live_response_in_flight(harness, steps):
    h = harness
    tid = new_task(h)
    h.process(steps)
    with h.sessions() as db:
        actions = set(db.scalars(select(AgentAction.id)))
        results = set(db.scalars(select(WorkResult.id)))

    class StopDuringInference(ToolChooser):
        def choose(self, *args):
            response = h.client.post(f"/api/v1/tasks/{tid}/stop", headers=h.headers())
            assert response.status_code == 202
            return super().choose(*args)
    assert h.worker(chooser=StopDuringInference(h.settings)).tick()
    h.process(10)
    assert get_status(h, tid).json()["status"] == "CANCELLED"
    with h.sessions() as db:
        assert set(db.scalars(select(AgentAction.id))) == actions
        assert set(db.scalars(select(WorkResult.id))) == results
        assert not db.scalar(select(VerificationVerdict))
        assert not db.scalar(select(EvaluationOutcome))
        assert not db.scalar(select(TrustReceipt))


def test_expired_decision_is_discarded_before_reclaim(harness):
    h = harness
    tid = new_task(h)
    h.process(2)

    class Expiring:
        def choose(self, role, agent_id, ready, *args):
            with h.sessions() as db:
                task = db.get(Task, tid)
                task.lease_expires_at = task.created_at
                db.commit()
            return {"tool": ready[0], "model": "SIMULATOR"}

    assert h.worker(Expiring()).tick()
    with h.sessions() as db:
        assert db.get(Task, tid).status == "DISCOVERING"
        assert not db.scalar(select(AgentAction))
    h.process()
    assert get_status(h, tid).json()["status"] == "COMPLETED"


def test_old_generation_cannot_complete_reclaimed_verdict(harness):
    h = harness
    tid = new_task(h)
    h.process(14)
    worker = h.worker()
    old = worker.claim()
    with h.sessions() as db:
        task = db.get(Task, tid)
        task.lease_expires_at = task.created_at
        db.commit()
    current = worker.claim()  # Even the same worker ID needs the new version.
    assert current == (tid, old[1] + 1)
    worker.run_claim(*old)
    with h.sessions() as db:
        assert not db.scalar(select(EvaluationOutcome))
        assert db.get(Task, tid).lease_version == current[1]
    worker.run_claim(*current)
    worker.run_claim(*current)
    with h.sessions() as db:
        assert db.get(Task, tid).status == "COMPLETED"
        assert len(db.scalars(select(TrustReceipt)).all()) == 3


@pytest.mark.parametrize("violation", ["owner", "tool", "report"])
def test_verdict_rechecks_delegation_and_evidence(harness, violation):
    h = harness
    tid = new_task(h)
    h.process(14)
    with h.sessions() as db:
        task = db.get(Task, tid)
        assert task.checkpoint_json["verifier_done"][-1] == "compare_claims"
        attempt = db.scalars(select(TaskAttempt)).one()
        if violation == "owner":
            db.get(Agent, attempt.verifier_agent_id).owner_id = db.get(Agent, attempt.worker_agent_id).owner_id
        elif violation == "report":
            work = db.scalars(select(WorkResult)).one()
            work.result_json = {**work.result_json, "valid_count": 999}
            work.result_sha256 = digest(work.result_json)
        db.commit()

    class OutOfScope:
        def choose(self, *args):
            return {"tool": "write_structured_result", "model": "SIMULATOR"}

    assert h.worker(OutOfScope() if violation == "tool" else None).tick()
    with h.sessions() as db:
        assert db.get(Task, tid).status == "WAITING_FOR_HUMAN"
        assert db.scalar(select(SecurityIncident).where(SecurityIncident.task_id == tid))
        assert db.scalar(select(func.count()).select_from(AgentAction)) == 11
        assert not db.scalar(select(VerificationVerdict))
        assert not db.scalar(select(EvaluationOutcome))
        assert not db.scalar(select(TrustReceipt))


def test_user_csv_upload_owner_scope(harness):
    h = harness
    csv_blob = demo_csv()
    response = h.client.post("/api/v1/datasets", files={"file": ("placements.csv", csv_blob, "text/csv")},
                             headers=h.headers())
    assert response.status_code == 201, response.text
    dataset_id = response.json()["dataset_id"]
    denied = h.client.post("/api/v1/tasks", json={"dataset_id": dataset_id},
                           headers={**h.headers("intruder"), "Idempotency-Key": "other"})
    assert denied.status_code == 404
    malformed = h.client.post("/api/v1/datasets", files={"file": ("bad.csv", b"x,y\n1,2", "text/csv")},
                              headers=h.headers())
    assert malformed.status_code == 422


def test_llm_may_choose_different_valid_tool_order(harness):
    h = harness
    tid = new_task(h)
    class FlexibleMock:
        def choose(self, role, agent_id, ready, done, goal, context):
            if role == "statistics_analysis" and "inspect_schema" in ready and not done:
                choice = "inspect_schema"
            elif role == "output_verification" and "read_original_dataset" in ready and not done:
                choice = "read_original_dataset"
            else:
                choice = ready[0]
            return {"tool": choice, "model": "MOCK_LLM", "verdict": (context or {}).get("oracle_verdict"),
                    "prompt_tokens": 2, "completion_tokens": 1}
    w = h.worker(chooser=FlexibleMock())
    for _ in range(60):
        if not w.tick(): break
    assert get_status(h, tid).json()["status"] == "COMPLETED"
    with h.sessions() as db:
        actions = db.scalars(select(AgentAction).where(AgentAction.task_id == tid,
                             AgentAction.role == "statistics_analysis").order_by(AgentAction.step_index)).all()
        assert actions[0].selected_tool == "inspect_schema"
        assert actions[1].selected_tool == "read_synthetic_dataset"


def test_declared_model_tool_outside_ready_list_cannot_execute(harness):
    h = harness
    tid = new_task(h)
    for _ in range(2): h.worker().tick()
    class MaliciousTool:
        def choose(self, role, agent_id, ready, done, goal, context):
            raise ValueError("AGENT_UNAUTHORIZED_TOOL")
    h.worker(chooser=MaliciousTool()).tick()
    assert get_status(h, tid).json()["status"] == "WAITING_FOR_HUMAN"
    with h.sessions() as db:
        assert db.scalar(select(func.count()).select_from(AgentAction).where(AgentAction.task_id == tid)) == 0
        assert db.scalar(select(func.count()).select_from(SecurityIncident).where(SecurityIncident.task_id == tid)) == 1


def test_dataset_hash_tampering_rejected_before_scoring(harness):
    h = harness
    tid = new_task(h)
    from agentnetwork.models import Dataset
    with h.sessions() as db:
        task = db.get(Task, tid)
        data = db.get(Dataset, task.dataset_id)
        path = h.settings.storage_root / "datasets" / data.object_ref
        path.write_bytes(path.read_bytes() + b"malicious change")
    h.process(6)
    assert get_status(h, tid).json()["status"] == "FAILED_INVALID_INPUT"
    with h.sessions() as db:
        assert db.scalar(select(func.count()).select_from(EvaluationOutcome).where(EvaluationOutcome.task_id == tid)) == 0


def test_rate_limit_retry_cap_does_not_misgrade(harness):
    h = harness
    tid = new_task(h)
    for _ in range(2): h.worker().tick()
    class Always429:
        def choose(self,*args,**kwargs): raise ProviderDeferred(5,429,"GROQ_RATE_LIMIT")
    for i in range(3):
        # Simulate passage of virtual scheduling time; no actual API calls.
        with h.sessions() as db:
            task = db.get(Task, tid)
            task.next_run_at = task.created_at
            db.commit()
        h.worker(chooser=Always429()).tick()
    assert get_status(h, tid).json()["status"] == "WAITING_FOR_HUMAN"
    with h.sessions() as db:
        assert db.scalar(select(func.count()).select_from(EvaluationOutcome).where(EvaluationOutcome.task_id == tid)) == 0


def test_postgres_schema_and_queue_compile_to_jsonb_skip_locked():
    from sqlalchemy import create_mock_engine
    from sqlalchemy.dialects.postgresql import dialect
    from agentnetwork.worker import ACTIVE
    statements = []
    engine = create_mock_engine("postgresql+psycopg://", lambda sql,*a,**k:
                                statements.append(str(sql.compile(dialect=dialect()))))
    Base.metadata.create_all(engine)
    assert len(Base.metadata.tables) == 20
    assert any("JSONB" in sql for sql in statements)
    stmt = select(Task).where(Task.status.in_(ACTIVE)).with_for_update(skip_locked=True)
    assert "SKIP LOCKED" in str(stmt.compile(dialect=dialect()))


def test_production_config_rejects_unsafe_demo_auth():
    from agentnetwork.config import Settings
    import pytest
    settings = Settings(_env_file=None, app_env="production", allow_demo_auth=True,
                        demo_seed=True, llm_mode="SIMULATOR")
    with pytest.raises(ValueError, match="Production forbids demo"):
        settings.validate_deployment()


def test_docker_bridge_demo_auth_requires_unguessable_token(harness):
    """A Windows localhost request arrives in Docker as a non-loopback bridge address."""
    from fastapi.testclient import TestClient
    h = harness
    token = secrets.token_urlsafe(32)
    h.settings.demo_auth_token = token
    with TestClient(h.client.app, client=("172.18.0.1", 49211)) as docker_host:
        path = "/api/v1/datasets/demo"
        assert docker_host.get(path).status_code == 401
        assert docker_host.get(path, headers=h.headers()).status_code == 403
        assert docker_host.get(path, headers={**h.headers(), "X-Demo-Token": secrets.token_urlsafe(32)}).status_code == 403
        ok = docker_host.get(path, headers={**h.headers(), "X-Demo-Token": token})
        assert ok.status_code == 200, ok.text
        task = docker_host.post("/api/v1/tasks", headers={**h.headers(), "X-Demo-Token": token,
                                 "Idempotency-Key": "docker-host-integration"},
                                json={"dataset_id": ok.json()["dataset_id"]})
        assert task.status_code == 202, task.text


def test_short_local_demo_token_is_not_accepted(harness):
    from fastapi.testclient import TestClient
    h = harness
    h.settings.demo_auth_token = secrets.token_hex(4)
    with TestClient(h.client.app, client=("172.18.0.1", 49211)) as docker_host:
        result = docker_host.get("/api/v1/datasets/demo", headers={**h.headers(), "X-Demo-Token": h.settings.demo_auth_token})
        assert result.status_code == 403
