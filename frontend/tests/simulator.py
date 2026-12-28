"""Playwright-only FastAPI plus worker. Never connect to the Compose database."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread

import uvicorn


def main(root: Path):
    os.chdir(root)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    os.environ.update(APP_ENV="test", ALLOW_DEMO_AUTH="true", DEMO_SEED="true",
                      LLM_MODE="SIMULATOR", GROQ_API_KEY="", DEMO_AUTH_TOKEN="",
                      STORAGE_ROOT=str(root / "files"), DATABASE_URL="sqlite:///browser.db")
    from agentnetwork.db import Base, get_engine, new_session_factory
    from agentnetwork.main import app
    from agentnetwork.seed import seed_demo
    from agentnetwork.config import get_settings
    from agentnetwork.worker import TaskWorker

    assert get_engine().dialect.name == "sqlite"
    assert get_settings().llm_mode == "SIMULATOR"
    Base.metadata.create_all(get_engine())
    with new_session_factory()() as db:
        seed_demo(db, get_settings())

    done = Event()

    def process():
        worker = TaskWorker()
        while not done.wait(0.30):
            worker.tick()

    thread = Thread(target=process, daemon=True)
    thread.start()
    try:
        uvicorn.run(app, host="127.0.0.1", port=8124, log_level="warning")
    finally:
        done.set()
        thread.join()
        get_engine().dispose()


if __name__ == "__main__":
    with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        main(Path(temp))
