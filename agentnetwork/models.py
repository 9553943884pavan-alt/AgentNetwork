"""Database model: UUIDs use string IDs for PostgreSQL/SQLite test portability.

PostgreSQL is the supported deployment database. SQLite is used only in isolated unit tests.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Integer, DateTime, ForeignKey, Boolean, Text, LargeBinary, UniqueConstraint, Index, JSON as SQLJSON
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB

JSON = SQLJSON().with_variant(JSONB(), "postgresql")
from .db import Base


def uid() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(timezone.utc)


class Developer(Base):
    __tablename__ = "developer_accounts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    oidc_subject: Mapped[str] = mapped_column(String(256), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    account_status: Mapped[str] = mapped_column(String(24), default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Agent(Base):
    __tablename__ = "agents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("developer_accounts.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    connector_kind: Mapped[str] = mapped_column(String(40), default="managed_demo")
    endpoint_ref: Mapped[str | None] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(32), default="PENDING_PROOF")
    declared_input_types: Mapped[list] = mapped_column(JSON, default=list)
    max_concurrency: Mapped[int] = mapped_column(Integer, default=1)
    fixture_seed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AgentKey(Base):
    __tablename__ = "agent_keys"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), index=True)
    public_key_b64: Mapped[str] = mapped_column(String(64), nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class IdentityChallenge(Base):
    __tablename__ = "identity_challenges"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    key_id: Mapped[str] = mapped_column(ForeignKey("agent_keys.id"))
    nonce_hash: Mapped[str] = mapped_column(String(64), unique=True)
    action: Mapped[str] = mapped_column(String(64))
    audience: Mapped[str] = mapped_column(String(128))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AgentSkill(Base):
    __tablename__ = "agent_skills"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), index=True)
    skill_key: Mapped[str] = mapped_column(String(64))
    skill_version: Mapped[str] = mapped_column(String(32), default="v1")
    claimed_tools: Mapped[list] = mapped_column(JSON, default=list)
    input_types: Mapped[list] = mapped_column(JSON, default=list)
    availability_status: Mapped[str] = mapped_column(String(24), default="AVAILABLE")
    __table_args__ = (UniqueConstraint("agent_id", "skill_key", "skill_version"),)


class Certification(Base):
    __tablename__ = "certifications"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), index=True)
    skill_key: Mapped[str] = mapped_column(String(64))
    skill_version: Mapped[str] = mapped_column(String(32))
    benchmark_version: Mapped[str] = mapped_column(String(64))
    passed_cases: Mapped[int] = mapped_column(Integer)
    total_cases: Mapped[int] = mapped_column(Integer)
    competence_c: Mapped[float] = mapped_column()
    evaluator_ref: Mapped[str] = mapped_column(String(128))
    case_report_ref: Mapped[str | None] = mapped_column(String(512))
    case_report_sha256: Mapped[str | None] = mapped_column(String(64))
    certification_status: Mapped[str] = mapped_column(String(24), default="ACTIVE")
    history_origin: Mapped[str] = mapped_column(String(32), default="OBSERVED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("agent_id", "skill_key", "skill_version", "benchmark_version"),)


class Reputation(Base):
    __tablename__ = "reputation_counters"
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"), primary_key=True)
    skill_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    skill_version: Mapped[str] = mapped_column(String(32), primary_key=True)
    success_count: Mapped[int] = mapped_column(Integer, default=0)
    failure_count: Mapped[int] = mapped_column(Integer, default=0)
    history_origin: Mapped[str] = mapped_column(String(32), default="OBSERVED")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Dataset(Base):
    __tablename__ = "datasets"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    owner_id: Mapped[str | None] = mapped_column(ForeignKey("developer_accounts.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="UPLOAD")
    schema_version: Mapped[str] = mapped_column(String(40), default="placement-csv-v1")
    object_ref: Mapped[str] = mapped_column(String(512))
    sha256: Mapped[str] = mapped_column(String(64))
    byte_size: Mapped[int] = mapped_column(Integer)
    validation_status: Mapped[str] = mapped_column(String(32), default="VALID")
    row_counts: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("developer_accounts.id"), index=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"))
    task_spec_json: Mapped[dict] = mapped_column(JSON)
    task_spec_sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(36), default="CREATED")
    policy_version: Mapped[str] = mapped_column(String(40), default="selection-v1")
    stop_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_version: Mapped[int] = mapped_column(Integer, default=0)
    next_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    lease_owner: Mapped[str | None] = mapped_column(String(128))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_version: Mapped[int] = mapped_column(Integer, default=0)
    checkpoint_json: Mapped[dict] = mapped_column(JSON, default=dict)
    report_json: Mapped[dict | None] = mapped_column(JSON)
    verification_json: Mapped[dict | None] = mapped_column(JSON)
    error_code: Mapped[str | None] = mapped_column(String(96))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)
    __table_args__ = (Index("ix_tasks_queue", "status", "next_run_at", "lease_expires_at"),)


class TaskAttempt(Base):
    __tablename__ = "task_attempts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), index=True)
    attempt_no: Mapped[int] = mapped_column(Integer)
    worker_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    verifier_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    phase: Mapped[str] = mapped_column(String(40), default="ASSIGNED")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("task_id", "attempt_no"),)


class AgentAction(Base):
    __tablename__ = "agent_actions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), index=True)
    attempt_id: Mapped[str | None] = mapped_column(ForeignKey("task_attempts.id"))
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    role: Mapped[str] = mapped_column(String(64))
    step_index: Mapped[int] = mapped_column(Integer)
    selected_tool: Mapped[str] = mapped_column(String(64))
    authorized_scope: Mapped[dict] = mapped_column(JSON, default=dict)
    input_sha256: Mapped[str] = mapped_column(String(64))
    output_ref: Mapped[str | None] = mapped_column(String(512))
    output_sha256: Mapped[str | None] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(24), default="COMPLETED")
    model_id: Mapped[str] = mapped_column(String(128))
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    checkpoint_ref: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("task_id", "attempt_id", "role", "step_index"),)


class TaskEvent(Base):
    __tablename__ = "task_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), index=True)
    sequence_no: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(64))
    actor_type: Mapped[str] = mapped_column(String(32), default="SYSTEM")
    actor_id: Mapped[str | None] = mapped_column(String(36))
    details_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("task_id", "sequence_no"),)


class WorkResult(Base):
    __tablename__ = "work_results"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("task_attempts.id"), unique=True)
    analyst_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    input_sha256: Mapped[str] = mapped_column(String(64))
    result_json: Mapped[dict] = mapped_column(JSON)
    result_sha256: Mapped[str] = mapped_column(String(64))
    result_schema_version: Mapped[str] = mapped_column(String(40), default="placement-report-v1")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class VerificationVerdict(Base):
    __tablename__ = "verification_verdicts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("task_attempts.id"), unique=True)
    verifier_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    verdict: Mapped[str] = mapped_column(String(24))
    oracle_sha256: Mapped[str] = mapped_column(String(64))
    discrepancies_json: Mapped[list] = mapped_column(JSON, default=list)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class EvaluationOutcome(Base):
    __tablename__ = "evaluation_outcomes"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    task_id: Mapped[str] = mapped_column(ForeignKey("tasks.id"), index=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey("task_attempts.id"))
    evaluated_role: Mapped[str] = mapped_column(String(64))
    evaluated_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    outcome: Mapped[str] = mapped_column(String(24))
    oracle_ref: Mapped[str] = mapped_column(String(128))
    input_sha256: Mapped[str] = mapped_column(String(64))
    result_sha256: Mapped[str] = mapped_column(String(64))
    authority_id: Mapped[str] = mapped_column(String(64), default="EVALUATION_AUTHORITY_V1")
    policy_version: Mapped[str] = mapped_column(String(64), default="reputation-v1")
    counted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (UniqueConstraint("attempt_id", "evaluated_role"),)


class TrustReceipt(Base):
    __tablename__ = "trust_receipts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    outcome_id: Mapped[str] = mapped_column(ForeignKey("evaluation_outcomes.id"), unique=True)
    agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    skill_key: Mapped[str] = mapped_column(String(64))
    skill_version: Mapped[str] = mapped_column(String(32))
    before_json: Mapped[dict] = mapped_column(JSON)
    after_json: Mapped[dict] = mapped_column(JSON)
    proof_refs: Mapped[dict] = mapped_column(JSON)
    evaluator_ref: Mapped[str] = mapped_column(String(64), default="EVALUATION_AUTHORITY_V1")
    policy_version: Mapped[str] = mapped_column(String(64), default="reputation-v1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class UntrustedReview(Base):
    __tablename__ = "reviews_untrusted"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    author_owner_id: Mapped[str] = mapped_column(ForeignKey("developer_accounts.id"))
    target_agent_id: Mapped[str] = mapped_column(ForeignKey("agents.id"))
    text: Mapped[str] = mapped_column(Text)
    moderation_status: Mapped[str] = mapped_column(String(32), default="UNVERIFIED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class SecurityIncident(Base):
    __tablename__ = "security_incidents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    kind: Mapped[str] = mapped_column(String(64))
    subject_agent_id: Mapped[str | None] = mapped_column(ForeignKey("agents.id"))
    target_agent_id: Mapped[str | None] = mapped_column(ForeignKey("agents.id"))
    task_id: Mapped[str | None] = mapped_column(ForeignKey("tasks.id"))
    decision: Mapped[str] = mapped_column(String(32))
    reason_code: Mapped[str] = mapped_column(String(64))
    evidence_ref: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AttackRun(Base):
    __tablename__ = "attack_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    scenario: Mapped[str] = mapped_column(String(64))
    sandbox_run_id: Mapped[str] = mapped_column(String(64))
    expected_json: Mapped[dict] = mapped_column(JSON)
    observed_json: Mapped[dict] = mapped_column(JSON)
    before_after_refs: Mapped[dict] = mapped_column(JSON, default=dict)
    passed: Mapped[bool] = mapped_column(Boolean)
    attack_succeeded: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class IdempotencyRequest(Base):
    __tablename__ = "idempotency_requests"
    owner_id: Mapped[str] = mapped_column(ForeignKey("developer_accounts.id"), primary_key=True)
    route_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    request_sha256: Mapped[str] = mapped_column(String(64))
    response_ref: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
