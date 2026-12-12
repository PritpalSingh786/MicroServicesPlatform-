"""GraphQL subscription logoutNotification through the gateway (graphql-transport-ws)."""
import json

import pytest
from websockets.sync.client import connect

from helpers import NEW_PASSWORD, PASSWORD_CHANGE, WS_URL, Client, FORGOT, clear_mail, reset_link_parts, wait_for_mail

SUB = "subscription($t: String!){ logoutNotification(token:$t){ type message action } }"


def _open(token):
    ws = connect(WS_URL, subprotocols=["graphql-transport-ws"], open_timeout=15, additional_headers={"X-Forwarded-For": "10.9.9.9"})
    ws.send(json.dumps({"type": "connection_init"}))
    assert json.loads(ws.recv(timeout=10))["type"] == "connection_ack"
    ws.send(json.dumps({"id": "1", "type": "subscribe", "payload": {"query": SUB, "variables": {"t": token}}}))
    return ws


def test_subscription_connects_with_valid_token(session):
    ws = _open(session.access)
    try:
        msg = json.loads(ws.recv(timeout=10))
        assert msg["type"] == "next"
        ev = msg["payload"]["data"]["logoutNotification"]
        assert ev["type"] == "CONNECTED"
    finally:
        ws.close()


def test_subscription_with_invalid_token_returns_error():
    ws = _open("garbage")
    try:
        msg = json.loads(ws.recv(timeout=10))
        errors = msg.get("payload") if msg["type"] == "error" else msg["payload"].get("errors")
        assert errors
    finally:
        ws.close()


def test_logout_event_is_pushed_after_password_change(user):
    sess = user.login("mobile")
    ws = _open(sess.access)
    try:
        assert json.loads(ws.recv(timeout=10))["payload"]["data"]["logoutNotification"]["type"] == "CONNECTED"
        clear_mail(user.email)
        c = Client()
        assert c.gql(FORGOT, {"input": {"userId": user.user_id}}).ok
        uid, token = reset_link_parts(wait_for_mail(user.email, "Reset Your Password"), "password-change")
        r = c.gql(PASSWORD_CHANGE, {"input": {"userId": uid, "token": token, "newPassword": NEW_PASSWORD,
                                                "confirmPassword": NEW_PASSWORD}})
        assert r.ok
        ev = json.loads(ws.recv(timeout=15))["payload"]["data"]["logoutNotification"]
        assert ev["type"] == "LOGOUT" and ev["action"] == "redirect_login"
    finally:
        ws.close()


def test_unknown_websocket_path_is_closed():
    url = WS_URL.replace("/ws/graphql", "/ws/other")
    with pytest.raises(Exception):
        ws = connect(url, subprotocols=["graphql-transport-ws"], open_timeout=10)
        ws.recv(timeout=5)
