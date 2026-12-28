import base64
import binascii
import hashlib
import json
import secrets
from datetime import timedelta, timezone
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Agent, AgentKey, IdentityChallenge, SecurityIncident, now


def canonical(data) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest(data) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else canonical(data)).hexdigest()


def b64decode(data: str) -> bytes:
    return base64.b64decode(data.encode("ascii"), validate=True)


def validate_public_key(key_b64: str):
    raw = b64decode(key_b64)
    Ed25519PublicKey.from_public_bytes(raw)
    if len(raw) != 32:
        raise ValueError("INVALID_PUBLIC_KEY")


def new_challenge(db: Session, agent: Agent):
    key = db.scalar(select(AgentKey).where(AgentKey.agent_id == agent.id, AgentKey.is_current.is_(True)))
    if key is None or key.revoked_at is not None:
        raise ValueError("NO_ACTIVE_KEY")
    nonce = secrets.token_urlsafe(32)
    challenge = IdentityChallenge(agent_id=agent.id, key_id=key.id, nonce_hash=digest(nonce.encode()),
                                  action="AGENT_REGISTER_PROOF", audience="dumroo-agent-network-api",
                                  expires_at=now() + timedelta(minutes=5))
    db.add(challenge)
    db.flush()
    payload = {"action": challenge.action, "agent_id": agent.id, "audience": challenge.audience,
               "challenge_id": challenge.id, "expires_at": challenge.expires_at.isoformat(),
               "key_id": key.id, "nonce": nonce}
    return payload


def verify_challenge(db: Session, agent: Agent, challenge_id: str, nonce: str, signature_b64: str) -> bool:
    challenge = db.scalar(select(IdentityChallenge).where(IdentityChallenge.id == challenge_id,
                            IdentityChallenge.agent_id == agent.id).with_for_update())
    if not challenge or challenge.used_at or digest(nonce.encode()) != challenge.nonce_hash:
        reason = "INVALID_OR_REPLAYED_CHALLENGE"
    elif agent.status != "PENDING_PROOF":
        reason = "AGENT_NOT_PENDING_PROOF"
    else:
        expiry = challenge.expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        reason = "EXPIRED_CHALLENGE" if expiry < now() else ""
    if reason:
        db.add(SecurityIncident(kind="IMPERSONATION_OR_REPLAY", target_agent_id=agent.id,
                                decision="DENIED", reason_code=reason))
        return False
    key = db.scalar(select(AgentKey).where(AgentKey.id == challenge.key_id,
                                         AgentKey.agent_id == agent.id).with_for_update())
    if not key or not key.is_current or key.revoked_at is not None:
        reason = "REVOKED_KEY"
    else:
        payload = {"action": challenge.action, "agent_id": agent.id, "audience": challenge.audience,
                   "challenge_id": challenge.id, "expires_at": expiry.isoformat(),
                   "key_id": challenge.key_id, "nonce": nonce}
        try:
            Ed25519PublicKey.from_public_bytes(b64decode(key.public_key_b64)).verify(
                b64decode(signature_b64), canonical(payload))
            challenge.used_at = now()
            agent.status = "PENDING_CERTIFICATION"
            return True
        except (InvalidSignature, ValueError, TypeError, binascii.Error, UnicodeError):
            reason = "INVALID_SIGNATURE"
    db.add(SecurityIncident(kind="IMPERSONATION_OR_REPLAY", target_agent_id=agent.id,
                            decision="DENIED", reason_code=reason))
    return False
