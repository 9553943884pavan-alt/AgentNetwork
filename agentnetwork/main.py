from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from .config import get_settings
from .db import session_dependency
from .api import api


def create_app() -> FastAPI:
    settings = get_settings()
    settings.validate_deployment()
    app = FastAPI(title="Dumroo Agent Network", version="0.1.0",
                  description="Owner-scoped three-agent network, with separately operated worker")
    app.include_router(api)

    @app.get("/health")
    def health():
        return {"status": "alive", "llm_mode": settings.llm_mode}

    @app.get("/ready")
    def ready(db: Session = Depends(session_dependency)):
        try:
            db.execute(text("SELECT 1"))
            return {"status": "ready"}
        except Exception as exc:
            raise HTTPException(503, "Database unavailable") from exc
    return app


app = create_app()
