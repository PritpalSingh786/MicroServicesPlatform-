"""Auth APIs: forgot password, reset via e-mail link, secure password change from login alert."""
import time

import pytest

from helpers import (FORGOT, LOGIN, ME, NEW_PASSWORD, PASSWORD_CHANGE, SECURE_CHANGE, Client, clear_mail,
                     mail_count, reset_link_parts, wait_for_mail)


def _forgot(client, user_id):
    return client.gql(FORGOT, {"input": {"userId": user_id}})


def _reset_input(uid, token, new=NEW_PASSWORD, confirm=None):
    return {"input": {"userId": uid, "token": token, "newPassword": new, "confirmPassword": confirm or new}}


def _reset_link(user):
    clear_mail(user.email)
    assert _forgot(Client(), user.user_id).ok
    return reset_link_parts(wait_for_mail(user.email, "Reset Your Password"), "password-change")


def _login_status(user, password):
    return Client().gql(LOGIN, {"input": {"userId": user.user_id, "password": password, "platform": "mobile"}})


# ---------------------------------------------------------------- forgot password
def test_forgot_password_sends_reset_mail(user):
    clear_mail(user.email)
    r = _forgot(Client(), user.user_id)
    assert r.ok and r["forgotPassword"]["success"] is True
    body = wait_for_mail(user.email, "Reset Your Password")
    assert "/pages/password-change/" in body


def test_forgot_password_does_not_reveal_if_user_exists(user):
    known = _forgot(Client(), user.user_id)
    unknown = _forgot(Client(), "nobody_at_all_1")
    assert known.ok and unknown.ok and known["forgotPassword"] == unknown["forgotPassword"]


def test_forgot_password_for_unknown_user_sends_no_mail():
    c = Client()
    assert _forgot(c, "ghost_account_1").ok
    time.sleep(2)
    assert mail_count("ghost_account_1@example.com") == 0


def test_forgot_password_is_rate_limited():
    c = Client()
    for _ in range(3):
        assert _forgot(c, "ghost_account_2").ok
    assert _forgot(c, "ghost_account_2").code == "RATE_LIMITED"


# ---------------------------------------------------------------- password change via reset link
def test_password_change_success_replaces_password(client, user):
    uid, token = _reset_link(user)
    r = client.gql(PASSWORD_CHANGE, _reset_input(uid, token))
    assert r.ok and "changed" in r["passwordChange"]["message"].lower()
    assert _login_status(user, user.password).code == "BAD_REQUEST"
    assert _login_status(user, NEW_PASSWORD).ok


def test_password_change_revokes_existing_sessions(client, user):
    old = user.login("mobile")
    uid, token = _reset_link(user)
    assert client.gql(PASSWORD_CHANGE, _reset_input(uid, token)).ok
    assert old.client.gql(ME, token=old.access).code == "UNAUTHENTICATED"


def test_reset_link_is_single_use(client, user):
    uid, token = _reset_link(user)
    assert client.gql(PASSWORD_CHANGE, _reset_input(uid, token)).ok
    assert client.gql(PASSWORD_CHANGE, _reset_input(uid, token, new="An0therPass!789")).code == "BAD_REQUEST"


def test_password_change_with_wrong_token(client, user):
    uid, _ = _reset_link(user)
    assert client.gql(PASSWORD_CHANGE, _reset_input(uid, "wrong")).code == "BAD_REQUEST"
    assert _login_status(user, user.password).ok  # untouched


def test_password_change_with_invalid_user_id_format(client):
    r = client.gql(PASSWORD_CHANGE, _reset_input("not-a-uuid", "x"))
    assert r.code == "BAD_REQUEST"


def test_password_change_with_unknown_uuid(client):
    r = client.gql(PASSWORD_CHANGE, _reset_input("00000000-0000-0000-0000-000000000000", "x"))
    assert r.code == "BAD_REQUEST"


def test_password_change_confirm_mismatch(client, user):
    uid, token = _reset_link(user)
    r = client.gql(PASSWORD_CHANGE, _reset_input(uid, token, confirm="Different123"))
    assert r.code == "VALIDATION_ERROR" and "confirmPassword" in r.fields


def test_password_change_too_short(client, user):
    uid, token = _reset_link(user)
    r = client.gql(PASSWORD_CHANGE, _reset_input(uid, token, new="12345"))
    assert r.code == "VALIDATION_ERROR" and "newPassword" in r.fields


# ---------------------------------------------------------------- secure password change (login alert link)
def _secure_link(user):
    clear_mail(user.email)
    sess = user.login("mobile")
    uid, token = reset_link_parts(wait_for_mail(user.email, "New Login Detected"), "secure-password-change")
    return sess, uid, token


def _secure_input(uid, token, current, new=NEW_PASSWORD):
    return {"input": {"userId": uid, "token": token, "currentPassword": current,
                      "newPassword": new, "confirmPassword": new}}


def test_secure_password_change_success_logs_out_all_devices(client, user):
    other = user.login("mobile")  # a login issues a new alert token, so take the link after it
    sess, uid, token = _secure_link(user)
    r = client.gql(SECURE_CHANGE, _secure_input(uid, token, user.password))
    assert r.ok and r["securePasswordChange"]["redirect"] == "/login"
    for s in (sess, other):
        assert s.client.gql(ME, token=s.access).code == "UNAUTHENTICATED"
    assert _login_status(user, NEW_PASSWORD).ok
    wait_for_mail(user.email, "Password Changed Successfully")


def test_secure_password_change_wrong_current_password(client, user):
    _, uid, token = _secure_link(user)
    r = client.gql(SECURE_CHANGE, _secure_input(uid, token, "wrong-current-1"))
    assert r.code == "BAD_REQUEST" and "current password" in r.message.lower()


def test_secure_password_change_requires_8_chars(client, user):
    _, uid, token = _secure_link(user)
    r = client.gql(SECURE_CHANGE, _secure_input(uid, token, user.password, new="Short1!"))
    assert r.code == "VALIDATION_ERROR" and "newPassword" in r.fields


def test_secure_password_change_invalid_token(client, user):
    _, uid, _ = _secure_link(user)
    r = client.gql(SECURE_CHANGE, _secure_input(uid, "bad", user.password))
    assert r.code == "BAD_REQUEST"


def test_reset_token_cannot_be_used_for_secure_change(client, user):
    uid, token = _reset_link(user)
    r = client.gql(SECURE_CHANGE, _secure_input(uid, token, user.password))
    assert r.code == "BAD_REQUEST"
