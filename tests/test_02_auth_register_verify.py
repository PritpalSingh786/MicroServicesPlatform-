"""Auth APIs: register + e-mail verification."""
import uuid

import pytest

from helpers import (LOGIN, REGISTER, VERIFY_EMAIL, PASSWORD, Client, clear_mail, verify_link_parts, wait_for_mail)


def _input(**over):
    uid = f"u_{uuid.uuid4().hex[:10]}"
    base = {"userId": uid, "email": f"{uid}@example.com", "password": PASSWORD}
    base.update(over)
    return {"input": base}


def test_register_success(client):
    v = _input()
    r = client.gql(REGISTER, v)
    assert r.ok
    d = r["register"]
    assert d["success"] is True and d["userId"] == v["input"]["userId"] and d["email"] == v["input"]["email"]
    assert "verification" in d["message"].lower()


def test_register_sends_verification_mail(client):
    v = _input()
    assert client.gql(REGISTER, v).ok
    body = wait_for_mail(v["input"]["email"], "Verify Your Email")
    uid, token = verify_link_parts(body)
    assert uid == v["input"]["userId"] and len(token) > 20


def test_email_is_stored_lowercase(client):
    v = _input()
    v["input"]["email"] = v["input"]["email"].upper()
    r = client.gql(REGISTER, v)
    assert r.ok and r["register"]["email"] == v["input"]["email"].lower()


def test_register_duplicate_user_id(client, user):
    r = client.gql(REGISTER, _input(userId=user.user_id))
    assert r.code == "BAD_REQUEST" and "userId" in r.fields


def test_register_duplicate_user_id_is_case_insensitive(client, user):
    r = client.gql(REGISTER, _input(userId=user.user_id.upper()))
    assert r.code == "BAD_REQUEST"


def test_register_duplicate_email(client, user):
    r = client.gql(REGISTER, _input(email=user.email))
    assert r.code == "BAD_REQUEST" and "email" in r.fields


@pytest.mark.parametrize("override,field", [
    ({"userId": "abc"}, "userId"),                 # shorter than 4
    ({"userId": "bad user!"}, "userId"),           # illegal characters
    ({"userId": "अनुज_user"}, "userId"),            # non ascii
    ({"userId": "a" * 151}, "userId"),             # longer than 150
    ({"email": "not-an-email"}, "email"),
    ({"email": "missing@tld"}, "email"),
    ({"password": "12345"}, "password"),           # shorter than 6
])
def test_register_validation_errors(client, override, field):
    r = client.gql(REGISTER, _input(**override))
    assert r.code == "VALIDATION_ERROR" and field in r.fields


def test_register_missing_required_field_is_graphql_error(client):
    r = client.gql(REGISTER, {"input": {"userId": "someone_1", "email": "x@example.com"}})
    assert r.errors and not r.data.get("register")


def test_register_is_rate_limited_per_ip():
    c = Client()
    for _ in range(3):
        assert c.gql(REGISTER, _input()).ok
    r = c.gql(REGISTER, _input())
    assert r.code == "RATE_LIMITED"


# ---------------------------------------------------------------- verify e-mail
def test_verify_email_success_then_login_works(make_user):
    u = make_user(verify=False)
    u.verify()
    assert u.login("mobile").access


def test_unverified_user_cannot_login(make_user):
    u = make_user(verify=False)
    r = Client().gql(LOGIN, {"input": {"userId": u.user_id, "password": u.password, "platform": "mobile"}})
    assert r.code == "EMAIL_NOT_VERIFIED"


def test_login_attempt_of_unverified_user_resends_verification_mail(make_user):
    u = make_user(verify=False)
    wait_for_mail(u.email, "Verify Your Email")
    clear_mail(u.email)
    Client().gql(LOGIN, {"input": {"userId": u.user_id, "password": u.password, "platform": "mobile"}})
    wait_for_mail(u.email, "Verify Your Email")


def test_verify_with_wrong_token_fails(client, make_user):
    u = make_user(verify=False)
    r = client.gql(VERIFY_EMAIL, {"u": u.user_id, "t": "wrong-token"})
    assert r.code == "BAD_REQUEST"


def test_verify_unknown_user_fails(client):
    r = client.gql(VERIFY_EMAIL, {"u": "nobody_here_1", "t": "whatever"})
    assert r.code == "BAD_REQUEST"


def test_verification_link_is_single_use(client, make_user):
    u = make_user(verify=False)
    uid, token = verify_link_parts(wait_for_mail(u.email, "Verify Your Email"))
    assert client.gql(VERIFY_EMAIL, {"u": uid, "t": token}).ok
    assert client.gql(VERIFY_EMAIL, {"u": uid, "t": token}).code == "BAD_REQUEST"


def test_verification_page_renders_for_valid_link(make_user):
    import requests
    from helpers import AUTH_URL
    u = make_user(verify=False)
    uid, token = verify_link_parts(wait_for_mail(u.email, "Verify Your Email"))
    r = requests.get(f"{AUTH_URL}/pages/verify-email", params={"user_id": uid, "token": token}, timeout=15)
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]


def test_verification_page_with_incomplete_link_is_400():
    import requests
    from helpers import AUTH_URL
    assert requests.get(f"{AUTH_URL}/pages/verify-email", timeout=15).status_code == 400
