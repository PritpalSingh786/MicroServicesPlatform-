"""Remembers which migrations ran, in the `_migrations` collection of the blog database."""
from datetime import datetime, timezone

COLLECTION = "_migrations"


class MigrationTracker:
    def __init__(self, db):
        self.col = db[COLLECTION]
        self.col.create_index("name", unique=True)

    def applied(self) -> list[str]:
        return [d["name"] for d in self.col.find({}, {"name": 1}).sort("name", 1)]

    def mark_applied(self, name: str, duration_ms: float) -> None:
        self.col.insert_one({"name": name, "applied_at": datetime.now(timezone.utc), "duration_ms": round(duration_ms, 1)})

    def mark_reverted(self, name: str) -> None:
        self.col.delete_one({"name": name})
