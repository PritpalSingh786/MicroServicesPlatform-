"""Indexes for the `uploads` collection (matches blogs.models.Upload)."""


def upgrade(db):
    db.uploads.create_index("user_id", name="user_id_1")
    db.uploads.create_index([("created_at", -1)], name="created_at_-1")


def downgrade(db):
    db.uploads.drop_index("user_id_1")
    db.uploads.drop_index("created_at_-1")
