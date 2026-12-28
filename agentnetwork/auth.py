"""OIDC JWT validation in production; token-protected demo login via Docker."""
from fastapi import Depends, Header, HTTPException, Request
import hmac
import jwt
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .db import session_dependency
from .models import Developer
from .config import get_settings

_jwks_clients = {}


def current_owner(request: Request, db: Session = Depends(session_dependency), authorization: str | None = Header(None), x_demo_user: str | None = Header(None), x_demo_token: str | None = Header(None)) -> Developer:
    config = get_settings()
    if config.app_env in {"development", "test"} and config.allow_demo_auth and x_demo_user:
        # Windows localhost reaches Docker through its bridge gateway (typically 172.x),
        # so the remote address is *not* a loopback address. Require a secret instead
        # of trusting the bridge subnet or a client-controlled Host/X-Forwarded-For.
        caller_ip = request.client.host if request.client else None
        if caller_ip not in {"127.0.0.1", "::1", "testclient"}:
            authorized = (
                len(config.demo_auth_token) >= 24
                and x_demo_token is not None
                and hmac.compare_digest(x_demo_token, config.demo_auth_token)
            )
            if not authorized:
                raise HTTPException(403, "Docker-host demo login requires valid X-Demo-Token")
        if not 1 <= len(x_demo_user) <= 100:
            raise HTTPException(400, "Invalid demo user")
        subject = "demo:" + x_demo_user
        name = x_demo_user
    else:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(401, "Valid developer session required")
        if not (config.oidc_issuer and config.oidc_audience and config.oidc_jwks_url):
            raise HTTPException(503, "OIDC provider is not configured")
        token = authorization[7:].strip()
        try:
            client = _jwks_clients.setdefault(config.oidc_jwks_url, PyJWKClient(config.oidc_jwks_url))
            public = client.get_signing_key_from_jwt(token)
            claims = jwt.decode(token, key=public.key, algorithms=["RS256", "ES256"],
                                audience=config.oidc_audience, issuer=config.oidc_issuer)
        except (jwt.PyJWTError, ValueError) as exc:
            raise HTTPException(401, "Invalid login token") from exc
        subject = str(claims["sub"])
        name = str(claims.get("name") or subject)[:160]
    lookup = select(Developer).where(Developer.oidc_subject == subject)
    owner = db.scalar(lookup)
    if not owner:
        owner = Developer(oidc_subject=subject, display_name=name)
        db.add(owner)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            # A concurrent first login may have created this account.
            owner = db.scalar(lookup)
            if owner is None:
                raise
    if owner.account_status != "ACTIVE":
        raise HTTPException(403, "Account not active")
    return owner
