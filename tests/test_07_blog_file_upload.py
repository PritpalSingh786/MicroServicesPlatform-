"""File upload APIs: single, multiple, replace on update, cleanup on delete, invalid files."""
import pytest
import requests

from helpers import (BLOG_URL, CREATE_UPLOAD, DELETE_UPLOAD, ONE_UPLOAD, UPDATE_UPLOAD, make_png)


def _fetch(url: str) -> requests.Response:
    """imageUrls point at PUBLIC_MEDIA_BASE_URL; re-base on BLOG_URL so the test also works in CI."""
    path = "/" + url.split("/", 3)[3]
    return requests.get(BLOG_URL + path, timeout=15)


def _create(session, files, title="with images"):
    r = session.client.multipart(CREATE_UPLOAD, {"title": title, "description": "d"}, files, token=session.access)
    assert r.ok, r
    return r["createUpload"]["upload"]


def test_single_image_upload(session, png_file):
    up = _create(session, [png_file()])
    assert len(up["images"]) == 1 and len(up["imageUrls"]) == 1
    assert up["images"][0].startswith(f"blog_uploads/{session.user['id']}/")
    assert up["images"][0].endswith(".png")


def test_uploaded_image_is_downloadable_and_identical(session):
    data = make_png(10, 200, 30, size=4)
    up = _create(session, [("a.png", data, "image/png")])
    r = _fetch(up["imageUrls"][0])
    assert r.status_code == 200 and r.content == data


def test_multiple_image_upload(session, png_file):
    up = _create(session, [png_file("1.png", (255, 0, 0)), png_file("2.png", (0, 255, 0)), png_file("3.png", (0, 0, 255))])
    assert len(up["images"]) == 3 and len(set(up["images"])) == 3
    assert all(_fetch(u).status_code == 200 for u in up["imageUrls"])


def test_two_uploads_with_same_file_name_do_not_overwrite(session, png_file):
    a = _create(session, [png_file("same.png", (1, 2, 3))])
    b = _create(session, [png_file("same.png", (9, 9, 9))])
    assert a["images"][0] != b["images"][0]
    assert _fetch(a["imageUrls"][0]).content != _fetch(b["imageUrls"][0]).content


def test_upload_requires_login(client, png_file):
    r = client.multipart(CREATE_UPLOAD, {"title": "anon"}, [png_file()])
    assert r.errors and "authentication" in r.message.lower()


def test_upload_with_expired_or_garbage_token_is_401(client, png_file):
    r = client.multipart(CREATE_UPLOAD, {"title": "x"}, [png_file()], token="garbage")
    assert r.status == 401


def test_multipart_without_operations_is_rejected_cleanly(client):
    r = client.raw_post(data={"map": "{}"}, files={"0": ("a.png", make_png(), "image/png")})
    assert r.status_code in (400, 422)


def test_update_with_new_image_replaces_old_files(session, png_file):
    up = _create(session, [png_file("old.png", (5, 5, 5))])
    old_url = up["imageUrls"][0]
    r = session.client.multipart(UPDATE_UPLOAD, {"id": up["id"]}, [png_file("new.png", (200, 100, 50))],
                                 token=session.access)
    assert r.ok
    new = r["updateUpload"]["upload"]
    assert new["images"] != up["images"] and len(new["images"]) == 1
    assert _fetch(new["imageUrls"][0]).status_code == 200
    assert _fetch(old_url).status_code == 404


def test_update_without_image_keeps_existing_images(session, png_file):
    up = _create(session, [png_file()])
    r = session.client.gql(UPDATE_UPLOAD, {"id": up["id"], "title": "retitled"}, token=session.access)
    assert r.ok and r["updateUpload"]["upload"]["images"] == up["images"]


def test_update_images_by_other_user_is_forbidden(make_user, png_file):
    owner, other = make_user().login(), make_user().login()
    up = owner.client.multipart(CREATE_UPLOAD, {"title": "t"}, [png_file()], token=owner.access)["createUpload"]["upload"]
    r = other.client.multipart(UPDATE_UPLOAD, {"id": up["id"]}, [png_file("x.png", (1, 1, 1))], token=other.access)
    assert r.errors and "permission" in r.message.lower()
    assert _fetch(up["imageUrls"][0]).status_code == 200


def test_delete_upload_removes_image_files(session, png_file):
    up = _create(session, [png_file()])
    url = up["imageUrls"][0]
    assert _fetch(url).status_code == 200
    assert session.client.gql(DELETE_UPLOAD, {"id": up["id"]}, token=session.access).ok
    assert _fetch(url).status_code == 404


def test_image_urls_are_listed_in_public_query(session, client, png_file):
    up = _create(session, [png_file()])
    got = client.gql(ONE_UPLOAD, {"id": up["id"]})["upload"]
    assert got["imageUrls"] == up["imageUrls"]


# ---- invalid files: what a strict API *should* do. Marked known_gap when the service does not enforce it yet.
@pytest.mark.known_gap
@pytest.mark.xfail(reason="blog_service saves any file type; no image validation yet", strict=False)
def test_non_image_file_is_rejected(session):
    r = session.client.multipart(CREATE_UPLOAD, {"title": "exe"}, [("evil.exe", b"MZ\x90\x00not an image", "application/octet-stream")],
                                 token=session.access)
    assert r.errors


@pytest.mark.known_gap
@pytest.mark.xfail(reason="blog_service does not check that the file content is really an image", strict=False)
def test_fake_png_with_text_content_is_rejected(session):
    r = session.client.multipart(CREATE_UPLOAD, {"title": "fake"}, [("fake.png", b"this is plain text", "image/png")],
                                 token=session.access)
    assert r.errors


@pytest.mark.known_gap
@pytest.mark.xfail(reason="blog_service keeps the client's file extension (e.g. .html) as-is", strict=False)
def test_html_or_script_extension_is_not_kept(session):
    up = session.client.multipart(CREATE_UPLOAD, {"title": "x"}, [("page.html", b"<script>alert(1)</script>", "text/html")],
                                  token=session.access)
    imgs = up.data.get("createUpload", {}) and up["createUpload"]["upload"]["images"] or []
    assert not any(i.endswith((".html", ".js", ".svg", ".php")) for i in imgs)


def test_path_traversal_in_file_name_stays_inside_user_folder(session):
    up = _create(session, [("../../../evil.png", make_png(), "image/png")])
    assert up["images"][0].startswith(f"blog_uploads/{session.user['id']}/")
    assert ".." not in up["images"][0]
