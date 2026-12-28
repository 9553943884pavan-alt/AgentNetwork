"""The only trusted scoring interface. Never call it from a public route."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Agent, AgentSkill, Certification, Reputation, EvaluationOutcome, TrustReceipt, Task, TaskAttempt, now

ROLE_TOOLS = {
    "task_coordination": ("search_agents", "delegate_task", "request_verification", "get_task_state"),
    "statistics_analysis": ("read_synthetic_dataset", "inspect_schema", "compute_statistics", "write_structured_result"),
    "output_verification": ("read_original_task", "read_original_dataset", "run_independent_checks", "compare_claims", "submit_verdict"),
}


def scores(c: float, s: int, f: int) -> dict:
    r = 100 * (s + 1) / (s + f + 2)
    return {"C": float(c), "s": s, "f": f, "R": r, "N": s + f, "S": 0.40 * c + 0.60 * r}


def agent_trust(db: Session, agent_id: str, skill: str, version: str = "v1") -> dict | None:
    cert = db.scalar(select(Certification).where(Certification.agent_id == agent_id,
                     Certification.skill_key == skill, Certification.skill_version == version,
                     Certification.certification_status == "ACTIVE"))
    rep = db.get(Reputation, (agent_id, skill, version))
    if not cert or not rep:
        return None
    return {**scores(cert.competence_c, rep.success_count, rep.failure_count),
            "history_origin": rep.history_origin, "benchmark_version": cert.benchmark_version,
            "certification_origin": cert.history_origin}


def discover(db: Session, skill: str, excluded: set[str] | None = None,
             forbidden_owners: set[str] | None = None, input_type: str = "text/csv") -> dict:
    excluded = excluded or set()
    forbidden_owners = forbidden_owners or set()
    rows = []
    for agent, claim in db.execute(select(Agent, AgentSkill).join(AgentSkill, AgentSkill.agent_id == Agent.id)
                                     .where(AgentSkill.skill_key == skill, AgentSkill.skill_version == "v1")).all():
        score = agent_trust(db, agent.id, skill)
        reasons = []
        if agent.id in excluded: reasons.append("EXCLUDED_FOR_TASK")
        if agent.owner_id in forbidden_owners: reasons.append("OWNER_CONFLICT")
        if agent.status != "ACTIVE": reasons.append("NOT_ACTIVE")
        if claim.availability_status != "AVAILABLE": reasons.append("UNAVAILABLE")
        if input_type not in claim.input_types: reasons.append("INPUT_INCOMPATIBLE")
        if not score: reasons.append("NOT_CERTIFIED")
        else:
            if score["C"] < 70: reasons.append("LOW_COMPETENCE")
            if score["R"] < 60: reasons.append("LOW_RELIABILITY")
            if score["N"] < 3: reasons.append("COLD_START")
        if agent.connector_kind != "managed_demo": reasons.append("CONNECTOR_UNSUPPORTED")
        rows.append({"agent_id": agent.id, "owner_id": agent.owner_id, "name": agent.name,
                     "score": score, "eligible": not reasons, "reasons": reasons})
    eligible = sorted((x for x in rows if x["eligible"]),
                      key=lambda x: (-x["score"]["S"], -x["score"]["C"], x["agent_id"]))
    return {"role": skill, "selected": eligible[0]["agent_id"] if eligible else None,
            "candidates": rows, "policy_version": "selection-v1"}


def record_outcome(db: Session, task: Task, attempt: TaskAttempt, agent_id: str,
                   role: str, success: bool, source_hash: str, report_hash: str) -> TrustReceipt | None:
    """Must be called inside worker-owned DB transaction with Task row FOR UPDATE."""
    if task.stop_requested_at is not None or task.status in ("CANCEL_REQUESTED", "CANCELLING", "CANCELLED"):
        raise PermissionError("STOP_BLOCKS_REPUTATION")
    old = db.scalar(select(EvaluationOutcome).where(EvaluationOutcome.attempt_id == attempt.id,
                    EvaluationOutcome.evaluated_role == role))
    if old:
        return None
    rep = db.scalar(select(Reputation).where(Reputation.agent_id == agent_id,
                    Reputation.skill_key == role, Reputation.skill_version == "v1").with_for_update())
    if rep is None:
        raise ValueError("MISSING_REPUTATION_RECORD")
    before = agent_trust(db, agent_id, role)
    if success:
        rep.success_count += 1
    else:
        rep.failure_count += 1
    rep.updated_at = now()
    cert = db.scalar(select(Certification).where(Certification.agent_id == agent_id,
                     Certification.skill_key == role, Certification.skill_version == "v1",
                     Certification.certification_status == "ACTIVE"))
    after = scores(cert.competence_c, rep.success_count, rep.failure_count)
    outcome = EvaluationOutcome(task_id=task.id, attempt_id=attempt.id, evaluated_role=role,
                                evaluated_agent_id=agent_id, outcome="SUCCESS" if success else "FAILURE",
                                oracle_ref="PLACEMENT_ORACLE_V1", input_sha256=source_hash,
                                result_sha256=report_hash)
    db.add(outcome)
    db.flush()
    receipt = TrustReceipt(outcome_id=outcome.id, agent_id=agent_id, skill_key=role,
                           skill_version="v1", before_json=before, after_json=after,
                           proof_refs={"task_id": task.id, "attempt_id": attempt.id,
                                       "dataset_sha256": source_hash, "result_sha256": report_hash})
    db.add(receipt)
    return receipt
