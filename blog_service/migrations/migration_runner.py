"""MongoDB migrations for blog_service (Mongo has no Alembic).

    python -m migrations.migration_runner up        # apply pending migrations (default)
    python -m migrations.migration_runner status    # list applied / pending
    python -m migrations.migration_runner down      # revert the last applied migration

A migration is a file `versions/NNNN_name.py` exposing `upgrade(db)` and optionally `downgrade(db)`
where `db` is a pymongo Database. Files run in name order, each exactly once.
"""
import importlib
import os
import pkgutil
import sys
import time

from migrations import versions
from migrations.migration_tracker import MigrationTracker


def discover() -> dict:
    names = sorted(m.name for m in pkgutil.iter_modules(versions.__path__) if m.name[:4].isdigit())
    return {n: importlib.import_module(f"migrations.versions.{n}") for n in names}


def status(db) -> dict:
    applied = MigrationTracker(db).applied()
    return {"applied": applied, "pending": [n for n in discover() if n not in applied]}


def upgrade(db) -> list[str]:
    tracker, ran = MigrationTracker(db), []
    for name, module in discover().items():
        if name in tracker.applied():
            continue
        start = time.perf_counter()
        module.upgrade(db)
        tracker.mark_applied(name, (time.perf_counter() - start) * 1000)
        ran.append(name)
        print(f"applied {name}")
    return ran


def downgrade(db) -> str | None:
    tracker = MigrationTracker(db)
    applied = tracker.applied()
    if not applied:
        return None
    name = applied[-1]
    module = discover()[name]
    if not hasattr(module, "downgrade"):
        raise SystemExit(f"{name} has no downgrade()")
    module.downgrade(db)
    tracker.mark_reverted(name)
    print(f"reverted {name}")
    return name


def get_db():
    from pymongo import MongoClient
    client = MongoClient(os.getenv("MONGO_HOST", "mongo_blog"), int(os.getenv("MONGO_PORT", 27017)), serverSelectionTimeoutMS=15000)
    return client[os.getenv("MONGO_DB_NAME", "blog_db")]


def main(argv: list[str]) -> None:
    cmd = argv[1] if len(argv) > 1 else "up"
    db = get_db()
    if cmd == "up":
        print("nothing to apply" if not upgrade(db) else "done")
    elif cmd == "status":
        s = status(db)
        print("applied:", ", ".join(s["applied"]) or "-")
        print("pending:", ", ".join(s["pending"]) or "-")
    elif cmd == "down":
        downgrade(db)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
