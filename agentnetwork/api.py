"""Public owner-scoped FastAPI routes. No public endpoint can issue official trust outcomes."""
import base64
import binascii
import logging
from datetime import timedelta
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from .auth import current_owner
from .config import get_settings
from .db import session_dependency
from .models import (Agent, AgentKey, AgentSkill, Certification, Dataset, Developer,
                     IdempotencyRequest, Reputation, Task, TaskAttempt, TaskEvent,
                     TrustReceipt, EvaluationOutcome, UntrustedReview, now)
from .placement import read_csv, oracle_report, sha
from .security import validate_public_key, new_challenge, verify_challenge, digest
from .storage import store_dataset
from .trust import ROLE_TOOLS, agent_trust, discover
from .worker import event

api = APIRouter(prefix="/api/v1")


class RegisterAgent(BaseModel, extra="forbid"):
    name: str = Field(min_length=2, max_length=150)
    skill_key: str
    skill_version: str = "v1"
    public_key_b64: str
    connector_kind: str = "managed_demo"


class ProofRequest(BaseModel):
    challenge_id: str
    nonce: str
    signature_b64: str


class TaskCreate(BaseModel):
    dataset_id: str
    task_kind: str = "placement_analysis"
    schema_version: str = "placement-csv-v1"


class StopRequest(BaseModel):
    reason: str = Field(default="User requested Stop", max_length=200)


class ReviewCreate(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


def owned_agent(db: Session, owner: Developer, agent_id: str):
    agent = db.scalar(select(Agent).where(Agent.id == agent_id, Agent.owner_id == owner.id).with_for_update())
    if agent is None:
        raise HTTPException(404, "Agent not found")
    return agent


def owned_task(db: Session, owner: Developer, task_id: str):
    task = db.get(Task, task_id)
    if task is None or task.owner_id != owner.id:
        raise HTTPException(404, "Task not found")
    return task


@api.get("/auth/me")
def me(owner: Developer = Depends(current_owner)):
    return {"developer_id": owner.id, "display_name": owner.display_name,
            "account_status": owner.account_status}


@api.post("/agents", status_code=201)
def register_agent(data: RegisterAgent, owner: Developer = Depends(current_owner),
                   db: Session = Depends(session_dependency)):
    if data.skill_key not in ROLE_TOOLS or data.skill_version != "v1":
        raise HTTPException(422, "Unsupported skill/version")
    if data.connector_kind != "managed_demo":
        raise HTTPException(422, "Remote connectors are disabled until HTTPS/SSRF attestation is implemented")
    try:
        validate_public_key(data.public_key_b64)
    except (ValueError, TypeError, binascii.Error) as exc:
        raise HTTPException(422, "Invalid Ed25519 public key") from exc
    agent = Agent(owner_id=owner.id, name=data.name, connector_kind="managed_demo",
                  declared_input_types=["text/csv"], status="PENDING_PROOF")
    db.add(agent)
    db.flush()
    db.add(AgentKey(agent_id=agent.id, public_key_b64=data.public_key_b64))
    db.add(AgentSkill(agent_id=agent.id, skill_key=data.skill_key, skill_version="v1",
                      claimed_tools=list(ROLE_TOOLS[data.skill_key]), input_types=["text/csv"]))
    db.commit()
    return {"agent_id": agent.id, "status": agent.status, "skill_key": data.skill_key,
            "certification": "NOT_CERTIFIED"}


@api.post("/agents/{agent_id}/challenges", status_code=201)
def challenge(agent_id: str, owner: Developer = Depends(current_owner),
              db: Session = Depends(session_dependency)):
    agent = owned_agent(db, owner, agent_id)
    if agent.status != "PENDING_PROOF":
        raise HTTPException(409, "Agent does not need initial proof")
    try:
        payload = new_challenge(db, agent)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return {"challenge": payload, "signing_format": "canonical JSON UTF-8 with sorted keys"}


@api.post("/agents/{agent_id}/proofs")
def proof(agent_id: str, data: ProofRequest, owner: Developer = Depends(current_owner),
          db: Session = Depends(session_dependency)):
    agent = owned_agent(db, owner, agent_id)
    ok = verify_challenge(db, agent, data.challenge_id, data.nonce, data.signature_b64)
    db.commit()
    if not ok:
        raise HTTPException(403, "Agent identity proof failed")
    return {"agent_id": agent.id, "status": agent.status, "verified": True,
            "certification": "PENDING"}


@api.post("/agents/{agent_id}/certification-runs")
def request_certification(agent_id: str, owner: Developer = Depends(current_owner),
                          db: Session = Depends(session_dependency)):
    owned_agent(db, owner, agent_id)
    # Do not falsely certify a developer's LLM using the built-in deterministic oracle.
    raise HTTPException(501, "Developer agent benchmark harness is not implemented; agent remains uncertified")


@api.get("/agents")
def list_agents(skill: str | None = None, limit: int = Query(30, ge=1, le=100),
                owner: Developer = Depends(current_owner), db: Session = Depends(session_dependency)):
    stmt = select(Agent).order_by(Agent.created_at, Agent.id).limit(limit)
    if skill:
        if skill not in ROLE_TOOLS:
            raise HTTPException(422, "Unknown skill")
        stmt = select(Agent).join(AgentSkill).where(AgentSkill.skill_key == skill).limit(limit)
    agents = db.scalars(stmt).all()
    return {"agents": [{"agent_id": a.id, "name": a.name, "owner_id": a.owner_id,
                        "status": a.status, "fixture_seed": a.fixture_seed} for a in agents]}


@api.get("/agents/{agent_id}")
def agent_profile(agent_id: str, owner: Developer = Depends(current_owner),
                  db: Session = Depends(session_dependency)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    skills = db.scalars(select(AgentSkill).where(AgentSkill.agent_id == agent.id)).all()
    return {"agent_id": agent.id, "name": agent.name, "owner_id": agent.owner_id,
            "status": agent.status, "connector_kind": agent.connector_kind,
            "fixture_seed": agent.fixture_seed,
            "claimed_skills": [{"skill": s.skill_key, "version": s.skill_version,
                                "availability": s.availability_status} for s in skills]}


@api.get("/agents/{agent_id}/trust")
def trust(agent_id: str, owner: Developer = Depends(current_owner),
          db: Session = Depends(session_dependency)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    skills = db.scalars(select(AgentSkill).where(AgentSkill.agent_id == agent_id)).all()
    receipts = db.scalars(select(TrustReceipt).where(TrustReceipt.agent_id == agent_id)
                          .order_by(TrustReceipt.created_at.desc()).limit(20)).all()
    return {"agent_id": agent_id, "fixture_seed": agent.fixture_seed,
            "skills": [{"skill": s.skill_key, "version": s.skill_version,
                        "trust": agent_trust(db, agent_id, s.skill_key, s.skill_version)} for s in skills],
            "recent_receipt_ids": [r.id for r in receipts]}


@api.post("/agents/{agent_id}/reviews", status_code=201)
def untrusted_review(agent_id: str, data: ReviewCreate, owner: Developer = Depends(current_owner),
                     db: Session = Depends(session_dependency)):
    if db.get(Agent, agent_id) is None:
        raise HTTPException(404, "Agent not found")
    review = UntrustedReview(author_owner_id=owner.id, target_agent_id=agent_id, text=data.text)
    db.add(review)
    db.commit()
    return {"review_id": review.id, "status": "UNVERIFIED",
            "reputation_effect": "NONE"}


@api.get("/datasets/demo")
def demo_dataset(owner: Developer = Depends(current_owner),
                 db: Session = Depends(session_dependency)):
    data = db.scalar(select(Dataset).where(Dataset.kind == "DEMO"))
    if not data:
        raise HTTPException(404, "Demo dataset not initialized")
    return {"dataset_id": data.id, "sha256": data.sha256,
            "schema_version": data.schema_version, "counts": data.row_counts}


@api.post("/datasets", status_code=201)
async def upload_dataset(file: UploadFile = File(...), owner: Developer = Depends(current_owner),
                         db: Session = Depends(session_dependency)):
    settings = get_settings()
    if file.content_type not in ("text/csv", "application/csv", "application/vnd.ms-excel", "application/octet-stream"):
        raise HTTPException(422, "Upload a CSV file")
    blob = await file.read(settings.max_upload_bytes + 1)
    if len(blob) > settings.max_upload_bytes:
        raise HTTPException(413, "CSV exceeds 5MB limit")
    try:
        rows = read_csv(blob, settings.max_csv_rows)
        report = oracle_report(blob, settings.max_csv_rows)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    ref = store_dataset(settings.storage_root, blob)
    dataset = Dataset(owner_id=owner.id, kind="UPLOAD", object_ref=ref,
                      sha256=sha(blob), byte_size=len(blob),
                      row_counts={"raw": report["raw_count"], "valid": report["valid_count"],
                                  "excluded": report["invalid_count"]})
    db.add(dataset)
    db.commit()
    return {"dataset_id": dataset.id, "sha256": dataset.sha256,
            "validation_status": "VALID", "row_counts": dataset.row_counts}


@api.post("/tasks", status_code=202)
def submit_task(data: TaskCreate, idempotency_key: str = Header(..., alias="Idempotency-Key"),
                owner: Developer = Depends(current_owner), db: Session = Depends(session_dependency)):
    if len(idempotency_key) > 128 or not idempotency_key.strip():
        raise HTTPException(422, "Invalid Idempotency-Key")
    if data.task_kind != "placement_analysis" or data.schema_version != "placement-csv-v1":
        raise HTTPException(422, "Unsupported task/schema version")
    dataset = db.get(Dataset, data.dataset_id)
    if not dataset or (dataset.kind != "DEMO" and dataset.owner_id != owner.id):
        raise HTTPException(404, "Dataset not found")
    spec = data.model_dump()
    hash_ = digest(spec)
    existing = db.get(IdempotencyRequest, (owner.id, "create_task", idempotency_key))
    if existing:
        if existing.request_sha256 != hash_:
            raise HTTPException(409, "Idempotency-Key reused for different task")
        task = db.get(Task, existing.response_ref)
        if not task:
            raise HTTPException(409, "Previous task is no longer available")
        return {"task_id": task.id, "status": task.status,
                "poll_url": f"/api/v1/tasks/{task.id}", "poll_interval_seconds": 2}
    task = Task(owner_id=owner.id, dataset_id=dataset.id, task_spec_json=spec,
                task_spec_sha256=hash_, status="CREATED", checkpoint_json={})
    db.add(task)
    db.flush()
    db.add(IdempotencyRequest(owner_id=owner.id, route_key="create_task",
                              idempotency_key=idempotency_key, request_sha256=hash_,
                              response_ref=task.id, expires_at=now() + timedelta(days=1)))
    try:
        event(db, task, "TASK_CREATED", {"dataset_id": dataset.id}, actor_type="OWNER", actor_id=owner.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.get(IdempotencyRequest, (owner.id, "create_task", idempotency_key))
        if not existing:
            raise
        if existing.request_sha256 != hash_:
            raise HTTPException(409, "Idempotency key collision")
        task = db.get(Task, existing.response_ref)
        if not task:
            raise HTTPException(409, "Previous task is no longer available")
    return {"task_id": task.id, "status": task.status,
            "poll_url": f"/api/v1/tasks/{task.id}", "poll_interval_seconds": 2}


@api.get("/tasks/{task_id}")
def get_task(task_id: str, owner: Developer = Depends(current_owner),
             db: Session = Depends(session_dependency)):
    task = owned_task(db, owner, task_id)
    attempt = db.scalar(select(TaskAttempt).where(TaskAttempt.task_id == task.id)
                        .order_by(TaskAttempt.attempt_no.desc()))
    return {"task_id": task.id, "status": task.status,
            "attempt": attempt.attempt_no if attempt else 0,
            "current_role": ("output_verification" if task.status == "VERIFYING" else
                             "statistics_analysis" if task.status == "RUNNING" else
                             "task_coordination" if task.status in ("DISCOVERING", "SELECTING", "ASSIGNED") else None),
            "analyst_agent_id": attempt.worker_agent_id if attempt else None,
            "verifier_agent_id": attempt.verifier_agent_id if attempt else None,
            "error_code": task.error_code,
            "stop_allowed": task.status not in ("COMPLETED", "CANCELLED", "FAILED_INVALID_INPUT", "FAILED_NO_AGENT", "FAILED_VERIFICATION"),
            "updated_at": task.updated_at}


@api.get("/tasks/{task_id}/events")
def task_events(task_id: str, after: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200),
                owner: Developer = Depends(current_owner), db: Session = Depends(session_dependency)):
    task = owned_task(db, owner, task_id)
    rows = db.scalars(select(TaskEvent).where(TaskEvent.task_id == task.id,
                      TaskEvent.sequence_no > after).order_by(TaskEvent.sequence_no).limit(limit)).all()
    return {"events": [{"sequence": e.sequence_no, "type": e.event_type, "details": e.details_json,
                        "at": e.created_at} for e in rows],
            "next_cursor": rows[-1].sequence_no if rows else after}


@api.get("/tasks/{task_id}/result")
def task_result(task_id: str, owner: Developer = Depends(current_owner),
                db: Session = Depends(session_dependency)):
    task = owned_task(db, owner, task_id)
    if task.status != "COMPLETED":
        raise HTTPException(409, "Result not available until verified completion")
    dataset = db.get(Dataset, task.dataset_id)
    attempts = db.scalars(select(TaskAttempt).where(TaskAttempt.task_id == task.id)).all()
    attempt_ids = [a.id for a in attempts]
    outcomes = db.scalars(select(EvaluationOutcome).where(EvaluationOutcome.task_id == task.id)).all()
    receipts = []
    for outcome in outcomes:
        receipt = db.scalar(select(TrustReceipt).where(TrustReceipt.outcome_id == outcome.id))
        if receipt:
            receipts.append(receipt.id)
    return {"task_id": task.id, "status": task.status,
            "dataset_sha256": dataset.sha256, "report": task.report_json,
            "verification": task.verification_json, "trust_receipt_ids": receipts}


@api.post("/tasks/{task_id}/stop", status_code=202)
def stop_task(task_id: str, reason: StopRequest = StopRequest(),
              owner: Developer = Depends(current_owner), db: Session = Depends(session_dependency)):
    task = db.scalar(select(Task).where(Task.id == task_id, Task.owner_id == owner.id).with_for_update())
    if not task:
        raise HTTPException(404, "Task not found")
    if task.status in ("COMPLETED", "CANCELLED", "FAILED_INVALID_INPUT", "FAILED_NO_AGENT", "FAILED_VERIFICATION"):
        return Response(status_code=200, content='{"status":"ALREADY_TERMINAL"}', media_type="application/json")
    if not task.stop_requested_at:
        task.stop_requested_at = now()
        task.cancel_version += 1
        task.lease_version += 1  # fences a currently running network/model call
        task.lease_owner = None
        task.lease_expires_at = None
        task.next_run_at = now()
        event(db, task, "STOP_REQUESTED", {"reason": reason.reason[:200]},
              actor_type="OWNER", actor_id=owner.id)
        task.status = "CANCEL_REQUESTED"
        task.updated_at = now()
    db.commit()
    return {"task_id": task.id, "status": task.status, "cancel_version": task.cancel_version}
