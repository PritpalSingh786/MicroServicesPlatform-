"""Older uploads may have no description / images field -> give them safe defaults."""


def upgrade(db):
    db.uploads.update_many({"description": {"$exists": False}}, {"$set": {"description": ""}})
    db.uploads.update_many({"images": {"$exists": False}}, {"$set": {"images": []}})


def downgrade(db):
    pass  # data backfill only; nothing to undo
