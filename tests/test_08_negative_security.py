"""Negative / security tests across the whole API surface (nothing here may produce a 500 or leak data)."""
import pytest

from helpers import (ALL_UPLOADS, CREATE_UPLOAD, FORGOT, LOGIN, ME, ONE_UPLOAD, PASSWORD, REGISTER, Client)

INJECTIONS = ["' OR '1'='1' --", "\" OR \"\"=\"", "'; DROP TABLE users; --", "{\"$ne\": null}", "${7*7}", "<script>alert(1)</script>",
              "../../etc/passwd", "a" * 3000]


@pytest.mark.parametrize("payload", INJECTIONS)
def test_login_injection_payloads_are_just_invalid_credentials(client, payload):
    r = client.gql(LOGIN, {"input": {"userId": payload, "password": payload, "platform": "mobile"}})
    assert r.status == 200 and r.code == "BAD_REQUEST" and not r.data.get("login")


@pytest.mark.parametrize("payload", INJECTIONS)
def test_register_injection_payloads_are_validation_errors(client, payload):
    r = client.gql(REGISTER, {"input": {"userId": payload, "email": "a@example.com", "password": PASSWORD}})
    assert r.code == "VALIDATION_ERROR"


@pytest.mark.parametrize("payload", INJECTIONS[:6])
def test_forgot_password_injection_payloads_do_not_fail(client, payload):
    assert client.gql(FORGOT, {"input": {"userId": payload}}).ok


@pytest.mark.parametrize("payload", ["{\"$ne\": null}", "' || '1'=='1", "*", "0" * 24 + "' }"])
def test_nosql_injection_in_upload_id_does_not_leak_data(client, payload):
    r = client.gql(ONE_UPLOAD, {"id": payload})
    assert r.status == 200 and not (r.data.get("upload"))


def test_bcrypt_72_byte_limit_does_not_cause_server_error(client):
    """bcrypt rejects >72 byte passwords; the API must answer with a clean error, not an unexpected failure."""
    from helpers import Client
    import uuid
    uid = f"u_{uuid.uuid4().hex[:10]}"
    r = Client().gql(REGISTER, {"input": {"userId": uid, "email": f"{uid}@example.com", "password": "p" * 200}})
    assert r.status == 200
    assert r.code in (None, "VALIDATION_ERROR", "BAD_REQUEST"), f"unexpected error: {r}"


def test_unexpected_server_errors_are_masked(client):
    """No stack traces / internals in error bodies."""
    r = client.gql(LOGIN, {"input": {"userId": "x" * 10, "password": "p", "platform": "mobile"}})
    text = str(r.body)
    assert "Traceback" not in text and "sqlalchemy" not in text.lower() and "File \"/" not in text


def test_graphql_syntax_error_is_clean(client):
    r = client.raw_post(json={"query": "query { me { "})
    assert r.status_code in (200, 400) and "Traceback" not in r.text


def test_unknown_field_on_known_operation_is_clean_error(client):
    r = client.gql("query { me { doesNotExist } }")
    assert r.errors and "Traceback" not in str(r.body)


def test_introspection_does_not_crash_gateway(client):
    r = client.gql("query { __schema { types { name } } }")
    assert r.status in (200, 400)


def test_oversized_json_body_is_rejected_or_handled(client):
    r = client.raw_post(json={"query": ME, "pad": "a" * (25 * 1024 * 1024)})
    assert r.status_code < 500 or r.status_code == 503


@pytest.mark.parametrize("ctype", ["text/plain", "application/x-www-form-urlencoded", "application/xml"])
def test_wrong_content_type_is_400(client, ctype):
    r = client.raw_post(data='{"query":"query { me { msg } }"}', headers={"Content-Type": ctype})
    assert r.status_code == 400


def test_user_cannot_read_other_users_session_via_me(make_user):
    a, b = make_user().login(), make_user().login()
    assert a.client.gql(ME, token=a.access)["me"]["user"]["id"] != b.client.gql(ME, token=b.access)["me"]["user"]["id"]


def test_blog_header_x_user_id_cannot_be_spoofed(session, client):
    """Identity must come from the signed JWT only; a forged X-User-Id header must not authenticate."""
    r = client.gql(CREATE_UPLOAD, {"title": "spoof"}, headers={"X-User-Id": session.user["id"]})
    assert r.errors and "authentication" in r.message.lower()


@pytest.mark.known_gap
@pytest.mark.xfail(reason="NUL byte in userId reaches PostgreSQL and comes back as 'Unexpected error' instead of BAD_REQUEST", strict=False)
def test_login_with_nul_byte_is_clean_bad_request(client):
    r = client.gql(LOGIN, {"input": {"userId": "ab\x00cd", "password": "x" * 8, "platform": "mobile"}})
    assert r.code == "BAD_REQUEST"
