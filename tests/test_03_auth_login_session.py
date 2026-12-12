"""Auth APIs: login, me (JWT), refresh rotation, logout, CSRF, web vs mobile platform."""
import time

import jwt
import pytest

from helpers import (CSRF, JWT_ALGORITHM, JWT_AUDIENCE, JWT_ISSUER, JWT_SECRET_KEY, LOGIN, LOGOUT, ME, REFRESH,
                     Client, clear_mail, wait_for_mail)

needs_secret = pytest.mark.skipif(not JWT_SECRET_KEY, reason="JWT_SECRET_KEY env var not set")


def _login(client, user_id, password, platform="mobile"):
    return client.gql(LOGIN, {"input": {"userId": user_id, "password": password, "platform": platform}})


def _forge(uid, kind="access", **over):
    now = int(time.time())
    p = {"user_id": uid, "type": kind, "ver": 0, "iat": now, "exp": now + 600, "jti": f"forged-{now}",
         "iss": JWT_ISSUER, "aud": JWT_AUDIENCE, "device_id": None, "platform": "mobile"}
    p.update(over)
    return jwt.encode(p, over.pop("_secret", JWT_SECRET_KEY), algorithm=JWT_ALGORITHM)


# ---------------------------------------------------------------- login
def test_mobile_login_returns_access_and_refresh(user):
    s = user.login("mobile")
    assert s.access and s.refresh
    assert s.user["userId"] == user.user_id and s.user["email"] == user.email


def test_web_login_hides_refresh_token_and_sets_cookie(user):
    c = Client()
    s = user.login("web", client=c)
    assert s.access and s.refresh is None
    assert c.session.cookies.get("refresh_token")


def test_login_wrong_password(client, user):
    r = _login(client, user.user_id, "totally-wrong")
    assert r.code == "BAD_REQUEST" and "invalid credentials" in r.message.lower()


def test_login_unknown_user_gives_same_error_as_wrong_password(client, user):
    a = _login(client, "no_such_user_1", "whatever1")
    b = _login(client, user.user_id, "whatever1")
    assert a.code == b.code and a.message == b.message


def test_login_sends_new_login_alert_mail(user):
    clear_mail(user.email)
    user.login("mobile")
    body = wait_for_mail(user.email, "New Login Detected")
    assert "secure-password-change" in body


def test_login_is_rate_limited_per_ip(client):
    for _ in range(5):
        assert _login(client, "ghost_user_1", "x" * 8).code == "BAD_REQUEST"
    assert _login(client, "ghost_user_1", "x" * 8).code == "RATE_LIMITED"


@pytest.mark.parametrize("pwd", ["", " ", "' OR '1'='1", "a" * 5000])
def test_login_odd_passwords_never_crash(client, user, pwd):
    r = _login(client, user.user_id, pwd)
    assert r.code == "BAD_REQUEST" and r.status == 200


# ---------------------------------------------------------------- me / JWT
def test_me_with_valid_token(session, user):
    r = session.client.gql(ME, token=session.access)
    assert r.ok
    me = r["me"]
    assert me["user"]["userId"] == user.user_id and me["platform"] == "mobile" and me["deviceId"]


def test_me_without_token(client):
    assert client.gql(ME).code == "UNAUTHENTICATED"


@pytest.mark.parametrize("header", ["Bearer", "Bearer ", "Basic abc", "Token abc", "abc"])
def test_me_with_malformed_authorization_header(client, header):
    r = client.gql(ME, headers={"Authorization": header})
    assert r.code == "UNAUTHENTICATED"


def test_me_with_garbage_token(client):
    assert client.gql(ME, token="not.a.jwt").code == "UNAUTHENTICATED"


@needs_secret
def test_me_rejects_expired_token(client, session):
    token = _forge(session.user["id"], exp=int(time.time()) - 10)
    assert client.gql(ME, token=token).code == "UNAUTHENTICATED"


@needs_secret
def test_me_rejects_token_signed_with_other_secret(client, session):
    bad = jwt.encode({"user_id": session.user["id"], "type": "access", "ver": 0, "iat": int(time.time()),
                      "exp": int(time.time()) + 600, "jti": "x", "iss": JWT_ISSUER, "aud": JWT_AUDIENCE},
                     "some-other-secret-key-0123456789abcdef", algorithm="HS256")
    assert client.gql(ME, token=bad).code == "UNAUTHENTICATED"


@needs_secret
def test_me_rejects_wrong_audience_and_issuer(client, session):
    assert client.gql(ME, token=_forge(session.user["id"], aud="other")).code == "UNAUTHENTICATED"
    assert client.gql(ME, token=_forge(session.user["id"], iss="other")).code == "UNAUTHENTICATED"


@needs_secret
def test_me_rejects_unsigned_alg_none_token(client, session):
    payload = {"user_id": session.user["id"], "type": "access", "ver": 0, "jti": "n", "iat": int(time.time()),
               "exp": int(time.time()) + 600, "iss": JWT_ISSUER, "aud": JWT_AUDIENCE}
    token = jwt.encode(payload, None, algorithm="none")
    assert client.gql(ME, token=token).code == "UNAUTHENTICATED"


def test_refresh_token_cannot_be_used_as_access_token(session):
    assert session.client.gql(ME, token=session.refresh).code == "UNAUTHENTICATED"


# ---------------------------------------------------------------- refresh (mobile)
def test_refresh_returns_new_pair_and_rotates(session):
    r = session.client.gql(REFRESH, {"input": {"refresh": session.refresh, "platform": "mobile"}})
    assert r.ok
    new = r["refreshToken"]
    assert new["access"] != session.access and new["refresh"] != session.refresh
    assert session.client.gql(ME, token=new["access"]).ok


def test_refresh_token_is_single_use(session):
    inp = {"input": {"refresh": session.refresh, "platform": "mobile"}}
    assert session.client.gql(REFRESH, inp).ok
    again = session.client.gql(REFRESH, inp)
    assert again.code == "UNAUTHENTICATED"


def test_refresh_without_token(client):
    r = client.gql(REFRESH, {"input": {"platform": "mobile"}})
    assert r.code == "UNAUTHENTICATED"


def test_refresh_with_garbage_token(client):
    r = client.gql(REFRESH, {"input": {"refresh": "garbage", "platform": "mobile"}})
    assert r.code == "UNAUTHENTICATED"


def test_refresh_with_access_token_is_rejected(session):
    r = session.client.gql(REFRESH, {"input": {"refresh": session.access, "platform": "mobile"}})
    assert r.code == "UNAUTHENTICATED"


# ---------------------------------------------------------------- logout (mobile)
def test_logout_revokes_access_and_refresh_tokens(session):
    r = session.client.gql(LOGOUT, {"input": {"refresh": session.refresh, "platform": "mobile"}}, token=session.access)
    assert r.ok and r["logout"]["success"] is True
    assert session.client.gql(ME, token=session.access).code == "UNAUTHENTICATED"
    again = session.client.gql(REFRESH, {"input": {"refresh": session.refresh, "platform": "mobile"}})
    assert again.code == "UNAUTHENTICATED"


def test_logout_twice_is_harmless(session):
    inp = {"input": {"refresh": session.refresh, "platform": "mobile"}}
    assert session.client.gql(LOGOUT, inp, token=session.access).ok
    assert session.client.gql(LOGOUT, inp, token=session.access).ok


def test_each_login_creates_independent_session(user):
    a, b = user.login("mobile"), user.login("mobile")
    assert a.access != b.access
    a.client.gql(LOGOUT, {"input": {"refresh": a.refresh, "platform": "mobile"}}, token=a.access)
    assert b.client.gql(ME, token=b.access).ok


# ---------------------------------------------------------------- web platform: CSRF + cookie
def test_csrf_token_query_sets_cookie(client):
    r = client.gql(CSRF)
    token = r["csrfToken"]["csrfToken"]
    assert token and client.session.cookies.get("csrf_token") == token


def test_web_refresh_requires_csrf_header(user):
    c = Client()
    c.gql(CSRF)
    user.login("web", client=c)
    r = c.gql(REFRESH, {"input": {"platform": "web"}})
    assert r.code == "FORBIDDEN"


def test_web_refresh_rejects_wrong_csrf_header(user):
    c = Client()
    c.gql(CSRF)
    user.login("web", client=c)
    r = c.gql(REFRESH, {"input": {"platform": "web"}}, headers={"X-CSRF-Token": "forged.value.here"})
    assert r.code == "FORBIDDEN"


def test_web_refresh_with_cookie_and_csrf_works(user):
    c = Client()
    token = c.gql(CSRF)["csrfToken"]["csrfToken"]
    s = user.login("web", client=c)
    r = c.gql(REFRESH, {"input": {"platform": "web"}}, headers={"X-CSRF-Token": token})
    assert r.ok and r["refreshToken"]["access"] != s.access and r["refreshToken"]["refresh"] is None


def test_web_refresh_without_cookie_is_unauthenticated(client):
    token = client.gql(CSRF)["csrfToken"]["csrfToken"]
    r = client.gql(REFRESH, {"input": {"platform": "web"}}, headers={"X-CSRF-Token": token})
    assert r.code == "UNAUTHENTICATED"


def test_mobile_refresh_token_is_rejected_on_web_platform(user):
    c = Client()
    token = c.gql(CSRF)["csrfToken"]["csrfToken"]
    s = user.login("mobile", client=c)
    r = c.gql(REFRESH, {"input": {"refresh": s.refresh, "platform": "web"}}, headers={"X-CSRF-Token": token})
    assert r.code == "UNAUTHENTICATED"  # web reads the cookie, which does not exist


def test_web_logout_requires_csrf_and_revokes_session(user):
    c = Client()
    token = c.gql(CSRF)["csrfToken"]["csrfToken"]
    s = user.login("web", client=c)
    assert c.gql(LOGOUT, {"input": {"platform": "web"}}, token=s.access).code == "FORBIDDEN"
    ok = c.gql(LOGOUT, {"input": {"platform": "web"}}, token=s.access, headers={"X-CSRF-Token": token})
    assert ok.ok
    assert c.gql(ME, token=s.access).code == "UNAUTHENTICATED"
