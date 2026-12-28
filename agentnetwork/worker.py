"""Durable, one-step-per-tick PostgreSQL worker. Never holds a SQL lock during LLM I/O."""
import json
import logging
import os
import socket
import time
from datetime import timedelta, timezone
from sqlalchemy import and_, or_, select, func
from sqlalchemy.orm import Session
from .config import get_settings, Settings
from .db import new_session_factory
from .models import (Task, TaskEvent, TaskAttempt, Agent, AgentAction, Dataset, WorkResult,
                     VerificationVerdict, SecurityIncident, now)
from .placement import sha, read_csv, analyst_report, oracle_report, report_differences
from .provider import ToolChooser, ProviderDeferred
from .storage import read_dataset
from .security import digest
from .trust import ROLE_TOOLS, discover, record_outcome

LOG = logging.getLogger("agentnetwork.worker")
ACTIVE = ("CREATED", "VALIDATING", "DISCOVERING", "SELECTING", "ASSIGNED",
          "RUNNING", "VERIFYING", "REDISCOVERING", "CANCEL_REQUESTED", "CANCELLING")
ANALYST_DEPS = {
    "read_synthetic_dataset": (), "inspect_schema": (),
    "compute_statistics": ("read_synthetic_dataset", "inspect_schema"),
    "write_structured_result": ("compute_statistics",),
}
VERIFIER_DEPS = {
    "read_original_task": (), "read_original_dataset": (),
    "run_independent_checks": ("read_original_task", "read_original_dataset"),
    "compare_claims": ("run_independent_checks",),
    "submit_verdict": ("compare_claims",),
}


def available_tools(allowed: tuple[str, ...], done: list[str], deps: dict) -> list[str]:
    completed = set(done)
    return [tool for tool in allowed if tool not in completed and set(deps[tool]).issubset(completed)]


def event(db: Session, task: Task, kind: str, details: dict | None = None,
          actor_type: str = "SYSTEM", actor_id: str | None = None):
    # Caller has already locked Task row. Sequence is stable across worker/API requests.
    next_seq = db.scalar(select(func.coalesce(func.max(TaskEvent.sequence_no), 0) + 1)
                         .where(TaskEvent.task_id == task.id))
    db.add(TaskEvent(task_id=task.id, sequence_no=int(next_seq), event_type=kind,
                     actor_type=actor_type, actor_id=actor_id, details_json=details or {}))
    db.flush()


def change(db: Session, task: Task, status: str, details: dict | None = None):
    old = task.status
    task.status = status
    task.updated_at = now()
    event(db, task, "TASK_STATE", {"from": old, "to": status, **(details or {})})


def latest_attempt(db: Session, task_id: str) -> TaskAttempt | None:
    return db.scalar(select(TaskAttempt).where(TaskAttempt.task_id == task_id)
                     .order_by(TaskAttempt.attempt_no.desc()))


def coordinator_for(db: Session, task: Task) -> str | None:
    cp = task.checkpoint_json or {}
    if cp.get("coordinator_id"):
        return cp["coordinator_id"]
    return discover(db, "task_coordination")["selected"]


class TaskWorker:
    def __init__(self, session_factory=None, settings: Settings | None = None,
                 chooser: ToolChooser | None = None, worker_id: str | None = None):
        self.settings = settings or get_settings()
        self.sessions = session_factory or new_session_factory()
        self.chooser = chooser or ToolChooser(self.settings)
        self.worker_id = worker_id or f"{socket.gethostname()}-{os.getpid()}"

    def claim(self) -> tuple[str, int] | None:
        with self.sessions() as db:
            t = now()
            statement = (select(Task).where(Task.status.in_(ACTIVE), Task.next_run_at <= t)
                         .where(or_(Task.lease_expires_at.is_(None), Task.lease_expires_at < t))
                         .order_by(Task.next_run_at, Task.created_at).limit(1).with_for_update(skip_locked=True))
            task = db.scalar(statement)
            if not task:
                return None
            task.lease_owner = self.worker_id
            task.lease_expires_at = now() + timedelta(seconds=self.settings.worker_lease_seconds)
            task.lease_version += 1
            version = task.lease_version
            db.commit()
            return task.id, version

    @staticmethod
    def _lease_ok(task: Task, worker_id: str, version: int) -> bool:
        expiry = task.lease_expires_at
        if expiry is None or task.lease_owner != worker_id or task.lease_version != version:
            return False
        if expiry.tzinfo is None:  # SQLite stores UTC timestamps without the timezone.
            expiry = expiry.replace(tzinfo=timezone.utc)
        return expiry > now()

    def _release(self, task: Task):
        task.lease_owner = None
        task.lease_expires_at = None
        task.updated_at = now()

    def _claim_db(self, db: Session, task_id: str, version: int) -> Task | None:
        task = db.scalar(select(Task).where(Task.id == task_id).with_for_update())
        if not task or not self._lease_ok(task, self.worker_id, version):
            return None
        return task

    def tick(self) -> bool:
        claim = self.claim()
        if not claim:
            return False
        task_id, version = claim
        self.run_claim(task_id, version)
        return True

    def run_claim(self, task_id: str, version: int):
        # Phase 1: inspect/advance deterministic state in a short DB transaction.
        with self.sessions() as db:
            task = self._claim_db(db, task_id, version)
            if not task:
                return
            if task.status in ("CANCEL_REQUESTED", "CANCELLING") or task.stop_requested_at:
                change(db, task, "CANCELLED")
                self._release(task)
                db.commit()
                return
            if task.status in ("CREATED", "VALIDATING", "SELECTING", "REDISCOVERING"):
                self._advance_without_model(db, task)
                self._release(task)
                db.commit()
                return
            plan = self._plan(db, task)
            if plan is None:
                self._release(task)
                db.commit()
                return
            role, agent_id, ready, done, goal, context = plan
            lease_cancel_generation = task.cancel_version
            db.commit()  # Do not lock DB row during API call.

        # Phase 2: a possibly slow model request, outside any SQL transaction.
        try:
            decision = self.chooser.choose(role, agent_id, ready, done, goal, context)
        except ProviderDeferred as exc:
            self._defer(task_id, version, exc)
            return
        except ValueError as exc:
            self._reject_bad_choice(task_id, version, agent_id, str(exc))
            return

        # Phase 3: revalidate lease, Stop generation, agent identity & scope before executing.
        with self.sessions() as db:
            task = self._claim_db(db, task_id, version)
            if not task:
                return  # Another worker generation owns this job; ignore late LLM response.
            if task.stop_requested_at or task.cancel_version != lease_cancel_generation:
                self._release(task)
                db.commit()
                return
            current = self._plan(db, task)
            if current is None or current[:4] != (role, agent_id, ready, done):
                self._release(task)
                db.commit()
                return  # Checkpoints/permissions changed while the model was running.
            if decision["tool"] not in ready or decision["tool"] not in ROLE_TOOLS[role]:
                db.add(SecurityIncident(kind="UNAUTHORIZED_TOOL", subject_agent_id=agent_id,
                                        task_id=task.id, decision="DENIED", reason_code="TOOL_NOT_READY"))
                change(db, task, "WAITING_FOR_HUMAN", {"reason": "INVALID_TOOL_CHOICE"})
            else:
                agent = db.get(Agent, agent_id)
                if not agent or agent.status != "ACTIVE":
                    db.add(SecurityIncident(kind="UNAUTHORIZED_TOOL", subject_agent_id=agent_id,
                                            task_id=task.id, decision="DENIED", reason_code="AGENT_NOT_ACTIVE"))
                    change(db, task, "WAITING_FOR_HUMAN", {"reason": "AGENT_NOT_ACTIVE"})
                else:
                    try:
                        self._apply_tool(db, task, role, agent_id, decision)
                    except (PermissionError, ValueError, OSError) as exc:
                        # Roll back any partially inserted actions/events and quarantine the step.
                        db.rollback()
                        with self.sessions() as quarantine_db:
                            quarantined = self._claim_db(quarantine_db, task_id, version)
                            if quarantined and not quarantined.stop_requested_at:
                                quarantine_db.add(SecurityIncident(kind="TOOL_EXECUTION_DENIED",
                                    subject_agent_id=agent_id, task_id=task_id,
                                    decision="DENIED", reason_code=str(exc)[:64]))
                                change(quarantine_db, quarantined, "WAITING_FOR_HUMAN",
                                       {"reason": "TOOL_PRECONDITION_OR_INPUT_FAILED"})
                                self._release(quarantined)
                                quarantine_db.commit()
                        return
            self._release(task)
            db.commit()

    def _advance_without_model(self, db: Session, task: Task):
        if task.status == "CREATED":
            change(db, task, "VALIDATING")
            return
        if task.status == "VALIDATING":
            dataset = db.get(Dataset, task.dataset_id)
            try:
                blob = read_dataset(self.settings.storage_root, dataset.object_ref, dataset.sha256)
                read_csv(blob, self.settings.max_csv_rows)
            except (ValueError, OSError):
                change(db, task, "FAILED_INVALID_INPUT")
                task.error_code = "DATASET_INVALID_OR_MODIFIED"
                return
            change(db, task, "DISCOVERING")
            return
        if task.status == "REDISCOVERING":
            change(db, task, "SELECTING", {"retry": True})
            return
        if task.status == "SELECTING":
            cp = dict(task.checkpoint_json or {})
            history = db.scalars(select(TaskAttempt).where(TaskAttempt.task_id == task.id)).all()
            excluded = {a.worker_agent_id for a in history}
            selection = discover(db, "statistics_analysis", excluded=excluded)
            if selection["selected"] is None:
                change(db, task, "FAILED_NO_AGENT")
                task.error_code = "NO_ELIGIBLE_ANALYST"
                return
            analyst = db.get(Agent, selection["selected"])
            verifier_selection = discover(db, "output_verification", forbidden_owners={analyst.owner_id})
            if verifier_selection["selected"] is None:
                change(db, task, "FAILED_NO_AGENT")
                task.error_code = "NO_INDEPENDENT_VERIFIER"
                return
            attempt_no = len(history) + 1
            if attempt_no > 2 or selection["selected"] in excluded:
                change(db, task, "FAILED_NO_AGENT")
                task.error_code = "RETRY_LIMIT"
                return
            db.add(TaskAttempt(task_id=task.id, attempt_no=attempt_no,
                               worker_agent_id=analyst.id, verifier_agent_id=verifier_selection["selected"]))
            cp["attempt_no"] = attempt_no
            cp["analyst_done"] = []
            cp["verifier_done"] = []
            cp["verification_requested"] = False
            cp["delegated"] = False
            cp["analyst_report"] = None
            cp["oracle_differences"] = None
            task.checkpoint_json = cp
            event(db, task, "SELECTION", {"analyst": analyst.id,
                                           "verifier": verifier_selection["selected"],
                                           "attempt": attempt_no,
                                           "analyst_candidates": selection["candidates"],
                                           "verifier_candidates": verifier_selection["candidates"]})
            change(db, task, "ASSIGNED")

    def _plan(self, db: Session, task: Task):
        cp = task.checkpoint_json or {}
        if task.status == "DISCOVERING":
            agent_id = coordinator_for(db, task)
            if not agent_id:
                change(db, task, "FAILED_NO_AGENT")
                task.error_code = "NO_COORDINATOR"
                return None
            return ("task_coordination", agent_id, ["search_agents"], [],
                    "Discover eligible agents for a synthetic placement-analysis task", {})
        attempt = latest_attempt(db, task.id)
        if not attempt:
            change(db, task, "WAITING_FOR_HUMAN", {"reason": "ATTEMPT_MISSING"})
            return None
        if task.status == "ASSIGNED":
            return ("task_coordination", coordinator_for(db, task), ["delegate_task"], [],
                    "Delegate to selected independent Analyst and Verifier", {"attempt": attempt.attempt_no})
        if task.status == "RUNNING":
            done = list(cp.get("analyst_done", []))
            tools = ROLE_TOOLS["statistics_analysis"]
            ready = available_tools(tools, done, ANALYST_DEPS)
            if not ready:
                change(db, task, "WAITING_FOR_HUMAN", {"reason": "ANALYST_TOOL_SEQUENCE"})
                return None
            return ("statistics_analysis", attempt.worker_agent_id, ready, done,
                    "Read placement CSV, inspect schema, compute correct statistics and submit result",
                    {"dataset_sha256": db.get(Dataset, task.dataset_id).sha256})
        if task.status == "VERIFYING":
            if not cp.get("verification_requested"):
                return ("task_coordination", coordinator_for(db, task), ["request_verification"], [],
                        "Ask independent Verifier to examine Analyst work", {})
            done = list(cp.get("verifier_done", []))
            tools = ROLE_TOOLS["output_verification"]
            ready = available_tools(tools, done, VERIFIER_DEPS)
            if not ready:
                change(db, task, "WAITING_FOR_HUMAN", {"reason": "VERIFIER_TOOL_SEQUENCE"})
                return None
            return ("output_verification", attempt.verifier_agent_id, ready, done,
                    "Independently verify the original CSV and Analyst's report",
                    {"oracle_verdict": "FAIL" if cp.get("oracle_differences") else "PASS",
                     "differences_count": len(cp.get("oracle_differences") or [])})
        return None

    def _apply_tool(self, db: Session, task: Task, role: str, agent_id: str, decision: dict):
        dataset = db.get(Dataset, task.dataset_id)
        blob = read_dataset(self.settings.storage_root, dataset.object_ref, dataset.sha256)
        attempt = latest_attempt(db, task.id)
        cp = dict(task.checkpoint_json or {})
        cp["provider_retry_count"] = 0
        tool = decision["tool"]
        if role == "task_coordination":
            steps = cp.get("coordinator_steps", 0)
            cp["coordinator_steps"] = steps + 1
        elif role == "statistics_analysis":
            steps = len(cp.get("analyst_done", []))
        else:
            steps = len(cp.get("verifier_done", []))
        db.add(AgentAction(task_id=task.id, attempt_id=attempt.id if attempt else None,
                           agent_id=agent_id, role=role, step_index=steps + 1,
                           selected_tool=tool, authorized_scope={"task_id": task.id,
                           "dataset_id": dataset.id, "lease_version": task.lease_version,
                           "cancel_version": task.cancel_version}, input_sha256=dataset.sha256,
                           output_sha256=digest({"tool": tool, "task_id": task.id}),
                           model_id=decision.get("model", "UNKNOWN"),
                           prompt_tokens=decision.get("prompt_tokens", 0),
                           completion_tokens=decision.get("completion_tokens", 0)))
        event(db, task, "AGENT_TOOL", {"role": role, "agent_id": agent_id,
                                      "tool": tool, "model": decision.get("model", "UNKNOWN")},
              actor_type="AGENT", actor_id=agent_id)
        if tool == "search_agents":
            selection = discover(db, "statistics_analysis")
            cp["coordinator_id"] = agent_id
            cp["first_discovery"] = {"selected": selection["selected"],
                                     "candidates": selection["candidates"]}
            task.checkpoint_json = cp
            change(db, task, "SELECTING")
            return
        if tool == "delegate_task":
            cp["delegated"] = True
            task.checkpoint_json = cp
            change(db, task, "RUNNING")
            return
        if tool == "request_verification":
            cp["verification_requested"] = True
            task.checkpoint_json = cp
            return
        if role == "statistics_analysis":
            if agent_id != attempt.worker_agent_id:
                raise PermissionError("ANALYST_NOT_DELEGATED")
            done = list(cp.get("analyst_done", []))
            if tool == "read_synthetic_dataset":
                read_csv(blob, self.settings.max_csv_rows)
            elif tool == "inspect_schema":
                # Reading the header is independent of reading all rows.
                read_csv(blob, self.settings.max_csv_rows)
            elif tool == "compute_statistics":
                cp["analyst_report"] = analyst_report(blob, self.settings.max_csv_rows)
            elif tool == "write_structured_result":
                result = cp.get("analyst_report")
                if not result or result["dataset_sha256"] != dataset.sha256:
                    raise PermissionError("INVALID_ANALYST_REPORT")
                if db.scalar(select(WorkResult).where(WorkResult.attempt_id == attempt.id)) is None:
                    db.add(WorkResult(attempt_id=attempt.id, analyst_agent_id=agent_id,
                                      input_sha256=dataset.sha256, result_json=result,
                                      result_sha256=digest(result)))
                attempt.phase = "VERIFYING"
            done.append(tool)
            cp["analyst_done"] = done
            task.checkpoint_json = cp
            if tool == "write_structured_result":
                change(db, task, "VERIFYING")
            return
        if role == "output_verification":
            if agent_id != attempt.verifier_agent_id:
                raise PermissionError("VERIFIER_NOT_DELEGATED")
            worker = db.get(Agent, attempt.worker_agent_id)
            verifier = db.get(Agent, attempt.verifier_agent_id)
            if worker.owner_id == verifier.owner_id:
                raise PermissionError("SAME_OWNER_VERIFIER")
            done = list(cp.get("verifier_done", []))
            if tool in ("compare_claims", "submit_verdict"):
                work = db.scalar(select(WorkResult).where(WorkResult.attempt_id == attempt.id).with_for_update())
                if (work is None or work.input_sha256 != dataset.sha256
                        or work.analyst_agent_id != attempt.worker_agent_id
                        or digest(work.result_json) != work.result_sha256):
                    raise PermissionError("NO_VERIFIED_WORK_RESULT")
                diffs = report_differences(work.result_json, cp["oracle_report"])
            if tool == "read_original_task":
                if task.task_spec_sha256 != digest(task.task_spec_json):
                    raise PermissionError("TASK_SPEC_TAMPERED")
            elif tool == "read_original_dataset":
                read_csv(blob, self.settings.max_csv_rows)
            elif tool == "run_independent_checks":
                cp["oracle_report"] = oracle_report(blob, self.settings.max_csv_rows)
            elif tool == "compare_claims":
                cp["oracle_differences"] = diffs
                cp["compared_result_sha256"] = work.result_sha256
            elif tool == "submit_verdict":
                if (cp.get("compared_result_sha256", work.result_sha256) != work.result_sha256
                        or diffs != cp.get("oracle_differences")):
                    raise PermissionError("VERIFICATION_EVIDENCE_CHANGED")
                verdict = decision.get("verdict") or "INCONCLUSIVE"
                # Model cannot overrule numeric ground truth or self-award reputation.
                db.add(VerificationVerdict(attempt_id=attempt.id, verifier_agent_id=agent_id,
                                            verdict=verdict, oracle_sha256=digest(cp["oracle_report"]),
                                            discrepancies_json=diffs))
                db.flush()
                if not diffs and verdict == "PASS":
                    for evaluated_agent, evaluated_role in (
                        (attempt.worker_agent_id, "statistics_analysis"),
                        (attempt.verifier_agent_id, "output_verification"),
                        (coordinator_for(db, task), "task_coordination"),
                    ):
                        record_outcome(db, task, attempt, evaluated_agent, evaluated_role, True,
                                       dataset.sha256, work.result_sha256)
                    task.report_json = work.result_json
                    task.verification_json = {"oracle_status": "PASS", "verifier_status": "PASS",
                                              "policy_version": "verification-v1"}
                    attempt.finished_at = now()
                    change(db, task, "COMPLETED")
                elif diffs and verdict == "FAIL":
                    record_outcome(db, task, attempt, attempt.worker_agent_id, "statistics_analysis",
                                   False, dataset.sha256, work.result_sha256)
                    attempt.finished_at = now()
                    if attempt.attempt_no < 2:
                        change(db, task, "REDISCOVERING", {"reason": "BAD_WORK", "retry": True})
                    else:
                        change(db, task, "FAILED_VERIFICATION")
                else:
                    change(db, task, "WAITING_FOR_HUMAN", {"reason": "VERIFIER_ORACLE_DISAGREE"})
            done.append(tool)
            cp["verifier_done"] = done
            task.checkpoint_json = cp

    def _defer(self, task_id: str, version: int, reason: ProviderDeferred):
        with self.sessions() as db:
            task = self._claim_db(db, task_id, version)
            if not task:
                return
            cp = dict(task.checkpoint_json or {})
            attempts = cp.get("provider_retry_count", 0) + 1
            cp["provider_retry_count"] = attempts
            task.checkpoint_json = cp
            event(db, task, "PROVIDER_DEFERRED", {"status": reason.status,
                                                   "reason_code": reason.code,
                                                   "retry_attempt": attempts,
                                                   "delay_seconds": reason.delay_seconds})
            if attempts >= self.settings.max_model_attempts:
                change(db, task, "WAITING_FOR_HUMAN", {"reason": "PROVIDER_RETRY_LIMIT"})
                task.error_code = reason.code
            else:
                task.next_run_at = now() + timedelta(seconds=reason.delay_seconds)
            self._release(task)
            db.commit()

    def _reject_bad_choice(self, task_id: str, version: int, agent_id: str, code: str):
        with self.sessions() as db:
            task = self._claim_db(db, task_id, version)
            if not task:
                return
            db.add(SecurityIncident(kind="INVALID_AGENT_CHOICE", subject_agent_id=agent_id,
                                    task_id=task.id, decision="DENIED", reason_code=code[:64]))
            change(db, task, "WAITING_FOR_HUMAN", {"reason": "INVALID_AGENT_CHOICE"})
            self._release(task)
            db.commit()


def run_forever():
    settings = get_settings()
    settings.validate_deployment()
    worker = TaskWorker(settings=settings)
    LOG.warning("Worker started; mode=%s (SIMULATOR is NOT live LLM validation)", settings.llm_mode)
    while True:
        try:
            if not worker.tick():
                time.sleep(settings.worker_poll_seconds)
        except Exception:
            LOG.exception("Worker tick failed; lease will expire; task will be retried")
            time.sleep(settings.worker_poll_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_forever()
