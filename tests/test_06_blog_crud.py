"""Blog APIs (through the gateway): create / read / update / delete + ownership + auth."""
import time
import uuid

import jwt
import pytest

from helpers import (ALL_UPLOADS, CREATE_UPLOAD, DELETE_UPLOAD, JWT_ALGORITHM, JWT_AUDIENCE, JWT_ISSUER, JWT_SECRET_KEY,
                     LOGOUT, MY_UPLOADS, ONE_UPLOAD, UPDATE_UPLOAD, Client)

BAD_ID = "000000000000000000000000"  # valid ObjectId format, does not exist


def create(client, token, title="My post", description="About things", **kw):
    r = client.gql(CREATE_UPLOAD, {"title": title, "description": description, **kw}, token=token)
    assert r.ok, r
    assert r["createUpload"]["success"] is True
    return r["createUpload"]["upload"]


# ---------------------------------------------------------------- create
def test_create_upload_without_images(session):
    up = create(session.client, session.access, title="Hello", description="World")
    assert up["title"] == "Hello" and up["description"] == "World"
    assert up["userId"] == session.user["id"]
    assert up["images"] == [] and up["imageUrls"] == []
    assert up["id"] and up["createdAt"]


def test_create_upload_without_description_defaults_to_empty(session):
    r = session.client.gql(CREATE_UPLOAD, {"title": "No desc"}, token=session.access)
    assert r.ok and r["createUpload"]["upload"]["description"] == ""


def test_create_upload_requires_login(client):
    r = client.gql(CREATE_UPLOAD, {"title": "anon"})
    assert r.errors and "authentication required" in r.message.lower()


def test_create_upload_requires_title(session):
    r = session.client.gql("mutation { createUpload { success } }", token=session.access)
    assert r.errors and not r.data.get("createUpload")


def test_create_upload_title_longer_than_255_is_rejected(session):
    r = session.client.gql(CREATE_UPLOAD, {"title": "t" * 256}, token=session.access)
    assert r.errors


@pytest.mark.known_gap
@pytest.mark.xfail(reason="blog_service accepts an empty title (\"\") - should be a validation error", strict=False)
def test_create_upload_empty_title_is_rejected(session):
    r = session.client.gql(CREATE_UPLOAD, {"title": ""}, token=session.access)
    assert r.errors


def test_unicode_and_special_characters_are_stored_verbatim(session):
    title = "नमस्ते 😀 <script>alert(1)</script> ' OR 1=1 --"
    up = create(session.client, session.access, title=title)
    assert up["title"] == title


# ---------------------------------------------------------------- read
def test_all_uploads_is_public_and_contains_new_upload(session, client):
    up = create(session.client, session.access)
    r = client.gql(ALL_UPLOADS)
    assert r.ok and up["id"] in [u["id"] for u in r["allUploads"]]


def test_all_uploads_newest_first(session):
    a = create(session.client, session.access, title="first")
    time.sleep(0.05)
    b = create(session.client, session.access, title="second")
    ids = [u["id"] for u in session.client.gql(ALL_UPLOADS)["allUploads"]]
    assert ids.index(b["id"]) < ids.index(a["id"])


def test_my_uploads_only_returns_own_items(make_user):
    a, b = make_user().login(), make_user().login()
    mine = create(a.client, a.access, title="A's post")
    theirs = create(b.client, b.access, title="B's post")
    ids = [u["id"] for u in a.client.gql(MY_UPLOADS, token=a.access)["myUploads"]]
    assert mine["id"] in ids and theirs["id"] not in ids


def test_my_uploads_without_login_is_empty(client):
    r = client.gql(MY_UPLOADS)
    assert r.ok and r["myUploads"] == []


def test_get_single_upload_is_public(session, client):
    up = create(session.client, session.access, title="single")
    r = client.gql(ONE_UPLOAD, {"id": up["id"]})
    assert r.ok and r["upload"]["title"] == "single"


def test_get_unknown_upload_returns_null(client):
    r = client.gql(ONE_UPLOAD, {"id": BAD_ID})
    assert r.ok and r["upload"] is None


def test_get_upload_with_malformed_id_does_not_crash(client):
    r = client.gql(ONE_UPLOAD, {"id": "not-an-object-id"})
    assert r.status == 200 and (r.errors or r["upload"] is None)


# ---------------------------------------------------------------- update
def test_update_title_and_description(session):
    up = create(session.client, session.access)
    r = session.client.gql(UPDATE_UPLOAD, {"id": up["id"], "title": "New title", "description": "New desc"},
                           token=session.access)
    assert r.ok
    new = r["updateUpload"]["upload"]
    assert new["title"] == "New title" and new["description"] == "New desc"
    assert session.client.gql(ONE_UPLOAD, {"id": up["id"]})["upload"]["title"] == "New title"


def test_partial_update_keeps_other_fields(session):
    up = create(session.client, session.access, title="keep", description="old")
    r = session.client.gql(UPDATE_UPLOAD, {"id": up["id"], "description": "changed"}, token=session.access)
    new = r["updateUpload"]["upload"]
    assert new["title"] == "keep" and new["description"] == "changed"


def test_update_by_other_user_is_forbidden(make_user):
    owner, other = make_user().login(), make_user().login()
    up = create(owner.client, owner.access, title="mine")
    r = other.client.gql(UPDATE_UPLOAD, {"id": up["id"], "title": "hacked"}, token=other.access)
    assert r.errors and "permission" in r.message.lower()
    assert owner.client.gql(ONE_UPLOAD, {"id": up["id"]})["upload"]["title"] == "mine"


def test_update_without_login(session, client):
    up = create(session.client, session.access)
    r = client.gql(UPDATE_UPLOAD, {"id": up["id"], "title": "anon"})
    assert r.errors and "authentication" in r.message.lower()


def test_update_unknown_upload(session):
    r = session.client.gql(UPDATE_UPLOAD, {"id": BAD_ID, "title": "x"}, token=session.access)
    assert r.errors and "not found" in r.message.lower()


# ---------------------------------------------------------------- delete
def test_delete_own_upload(session):
    up = create(session.client, session.access)
    r = session.client.gql(DELETE_UPLOAD, {"id": up["id"]}, token=session.access)
    assert r.ok and r["deleteUpload"]["success"] is True
    assert session.client.gql(ONE_UPLOAD, {"id": up["id"]})["upload"] is None
    assert up["id"] not in [u["id"] for u in session.client.gql(ALL_UPLOADS)["allUploads"]]


def test_delete_by_other_user_is_forbidden(make_user):
    owner, other = make_user().login(), make_user().login()
    up = create(owner.client, owner.access)
    r = other.client.gql(DELETE_UPLOAD, {"id": up["id"]}, token=other.access)
    assert r.errors and "permission" in r.message.lower()
    assert owner.client.gql(ONE_UPLOAD, {"id": up["id"]})["upload"] is not None


def test_delete_without_login(session, client):
    up = create(session.client, session.access)
    assert client.gql(DELETE_UPLOAD, {"id": up["id"]}).errors


def test_delete_unknown_upload(session):
    r = session.client.gql(DELETE_UPLOAD, {"id": BAD_ID}, token=session.access)
    assert r.errors and "not found" in r.message.lower()


def test_delete_twice_second_time_fails(session):
    up = create(session.client, session.access)
    assert session.client.gql(DELETE_UPLOAD, {"id": up["id"]}, token=session.access).ok
    assert session.client.gql(DELETE_UPLOAD, {"id": up["id"]}, token=session.access).errors


# ---------------------------------------------------------------- token handling at the gateway
def test_logged_out_token_is_rejected_by_blog_operations(session):
    from helpers import LOGOUT
    session.client.gql(LOGOUT, {"input": {"refresh": session.refresh, "platform": "mobile"}}, token=session.access)
    r = session.client.gql(CREATE_UPLOAD, {"title": "after logout"}, token=session.access)
    assert r.status == 401 and r.code == "UNAUTHENTICATED"


@pytest.mark.skipif(not JWT_SECRET_KEY, reason="JWT_SECRET_KEY env var not set")
def test_expired_token_is_rejected_by_blog_operations(client):
    now = int(time.time())
    token = jwt.encode({"user_id": str(uuid.uuid4()), "type": "access", "ver": 0, "iat": now - 100, "exp": now - 10,
                        "jti": "e", "iss": JWT_ISSUER, "aud": JWT_AUDIENCE}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    r = client.gql(CREATE_UPLOAD, {"title": "expired"}, token=token)
    assert r.status == 401


def test_password_change_invalidates_token_for_blog_operations(user, session):
    from test_04_auth_password import _reset_link, _reset_input
    from helpers import PASSWORD_CHANGE
    uid, tok = _reset_link(user)
    assert Client().gql(PASSWORD_CHANGE, _reset_input(uid, tok)).ok
    r = session.client.gql(CREATE_UPLOAD, {"title": "stale token"}, token=session.access)
    assert r.status == 401
