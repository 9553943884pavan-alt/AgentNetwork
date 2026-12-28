from dataclasses import dataclass, field
import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateSchema, DropSchema
from agentnetwork.db import Base, session_dependency
from agentnetwork.config import Settings, get_settings
from agentnetwork.main import create_app
from agentnetwork.seed import seed_demo
from agentnetwork.worker import TaskWorker


@dataclass
class Harness:
    client: TestClient
    sessions: object
    settings: Settings = field(repr=False)

    def headers(self, name="judge"):
        return {"X-Demo-User": name}

    def worker(self, chooser=None, worker_id="test-worker"):
        return TaskWorker(self.sessions, self.settings, chooser, worker_id=worker_id)

    def process(self, maximum=100):
        w = self.worker()
        for _ in range(maximum):
            if not w.tick():
                break
        return w


@pytest.fixture
def test_engine(tmp_path):
    url = os.getenv("TEST_POSTGRES_URL")
    if not url:
        engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'test.db'}",
                               connect_args={"check_same_thread": False})
        try:
            yield engine
        finally:
            engine.dispose()
        return

    schema = "test_" + uuid4().hex
    target = make_url(url)
    assert target.get_backend_name() == "postgresql"
    engine = create_engine(target.update_query_dict({"options": f"-csearch_path={schema}"}))
    with engine.begin() as conn:
        conn.execute(CreateSchema(schema))
    try:
        yield engine
    finally:
        with engine.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        engine.dispose()


@pytest.fixture
def harness(tmp_path, monkeypatch, test_engine):
    settings = Settings(_env_file=None, app_env="test", allow_demo_auth=True,
                        demo_seed=True, storage_root=tmp_path / "data",
                        llm_mode="SIMULATOR", groq_api_key="", demo_auth_token="",
                        database_url="sqlite+pysqlite:///:memory:")
    monkeypatch.setattr("agentnetwork.main.get_settings", lambda: settings)
    monkeypatch.setattr("agentnetwork.api.get_settings", lambda: settings)
    monkeypatch.setattr("agentnetwork.auth.get_settings", lambda: settings)
    Base.metadata.create_all(test_engine)
    sessions = sessionmaker(test_engine, expire_on_commit=False)
    with sessions() as db:
        seed_demo(db, settings)
    app = create_app()
    def local_db():
        with sessions() as db:
            yield db
    app.dependency_overrides[session_dependency] = local_db
    with TestClient(app) as client:
        yield Harness(client, sessions, settings)
