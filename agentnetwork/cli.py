"""Run one worker tick or a bounded local simulator demo."""
import json
import argparse
from .worker import TaskWorker
from .db import new_session_factory
from .models import Task
from sqlalchemy import select


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("tick", "run"))
    parser.add_argument("--max-ticks", type=int, default=100)
    args = parser.parse_args()
    worker = TaskWorker()
    if args.command == "tick":
        print({"processed": worker.tick()})
        return
    for i in range(args.max_ticks):
        if not worker.tick():
            break
    with new_session_factory()() as db:
        for t in db.scalars(select(Task)).all():
            print(json.dumps({"task_id": t.id, "status": t.status}))


if __name__ == "__main__":
    main()
