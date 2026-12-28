"""Sandbox-only fictional fixtures. Never run on production accounts."""
import base64
from sqlalchemy import select
from sqlalchemy.orm import Session
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from .config import Settings
from .models import Developer, Agent, AgentKey, AgentSkill, Certification, Reputation, Dataset
from .placement import demo_csv, sha, oracle_report
from .storage import store_dataset
from .trust import ROLE_TOOLS

SEED = [
    ("coordinator-orbit", "owner-orbit", "task_coordination", 90, 5, 0, "ACTIVE"),
    ("analyst-beacon", "owner-b", "statistics_analysis", 85, 8, 2, "ACTIVE"),
    ("analyst-atlas", "owner-a", "statistics_analysis", 90, 4, 1, "ACTIVE"),
    ("analyst-cygnus", "owner-c", "statistics_analysis", 100, 18, 0, "SUSPENDED"),
    ("verifier-vela", "owner-v", "output_verification", 95, 9, 1, "ACTIVE"),
    ("verifier-quartz", "owner-b", "output_verification", 95, 9, 1, "ACTIVE"),
    ("verifier-nova", "owner-v2", "output_verification", 90, 4, 1, "ACTIVE"),
]


def seed_demo(db: Session, settings: Settings):
    if settings.app_env not in ("development", "test") or not settings.demo_seed:
        raise RuntimeError("Demo seeding disabled: enable DEMO_SEED in a non-production environment")
    for name, owner_name, skill, c, successes, failures, status in SEED:
        owner = db.scalar(select(Developer).where(Developer.oidc_subject == "fixture:" + owner_name))
        if not owner:
            owner = Developer(oidc_subject="fixture:" + owner_name, display_name="FICTIONAL " + owner_name)
            db.add(owner)
            db.flush()
        agent = db.scalar(select(Agent).where(Agent.name == name, Agent.fixture_seed.is_(True)))
        if agent:
            continue
        agent = Agent(owner_id=owner.id, name=name, status=status, fixture_seed=True,
                      connector_kind="managed_demo", declared_input_types=["text/csv"])
        db.add(agent)
        db.flush()
        key = Ed25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        db.add(AgentKey(agent_id=agent.id, public_key_b64=base64.b64encode(key).decode()))
        db.add(AgentSkill(agent_id=agent.id, skill_key=skill, skill_version="v1",
                          claimed_tools=list(ROLE_TOOLS[skill]), input_types=["text/csv"]))
        db.add(Certification(agent_id=agent.id, skill_key=skill, skill_version="v1",
                             benchmark_version="FICTIONAL_SEED_v1", passed_cases=c,
                             total_cases=100, competence_c=float(c), evaluator_ref="FICTIONAL_SEED_ONLY",
                             certification_status="ACTIVE", history_origin="FICTIONAL_SEED"))
        db.add(Reputation(agent_id=agent.id, skill_key=skill, skill_version="v1",
                          success_count=successes, failure_count=failures,
                          history_origin="FICTIONAL_SEED"))
    if not db.scalar(select(Dataset).where(Dataset.kind == "DEMO")):
        blob = demo_csv()
        report = oracle_report(blob)
        assert (report["raw_count"], report["valid_count"], report["invalid_count"]) == (500, 480, 20)
        ref = store_dataset(settings.storage_root, blob)
        db.add(Dataset(owner_id=None, kind="DEMO", object_ref=ref,
                       sha256=sha(blob), byte_size=len(blob),
                       row_counts={"raw": 500, "valid": 480, "excluded": 20}))
    db.commit()
