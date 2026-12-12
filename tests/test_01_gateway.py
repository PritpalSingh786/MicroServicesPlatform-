"""API gateway: routing, error handling, request-id, CORS, rate limiting."""
import pytest

from helpers import (ALL_UPLOADS, GATEWAY_RATE_LIMIT, GATEWAY_URL, HEALTH, ME, Client)


def test_gateway_health_endpoint():
    r = Client().session.get(GATEWAY_URL + "/health", timeout=10)
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_graphql_health_query_answered_by_gateway(client):
    r = client.gql(HEALTH)
    assert r.ok and r["health"] == "ok"


def test_get_on_graphql_is_not_allowed(client):
    r = client.session.get(GATEWAY_URL + "/graphql", timeout=10)
    assert r.status_code == 405


@pytest.mark.parametrize("body", [b"", b"not json", b"[]", b'{"query": 123}', b'{"query": "query { unknownField }"}'])
def test_unsupported_or_malformed_body_returns_400_not_500(client, body):
    r = client.raw_post(data=body, headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    assert r.json()["errors"][0]["message"]


def test_request_mixing_auth_and_blog_fields_is_rejected(client):
    r = client.gql("query { me { msg } allUploads { id } }")
    assert r.status == 400 and "cannot combine" in r.message.lower()


def test_auth_operation_is_routed_to_auth_service(client):
    r = client.gql(ME)
    assert r.status == 200 and r.code == "UNAUTHENTICATED"


def test_blog_operation_is_routed_to_blog_service(client):
    r = client.gql(ALL_UPLOADS)
    assert r.ok and isinstance(r["allUploads"], list)


def test_response_has_generated_request_id(client):
    r = client.raw_post(json={"query": HEALTH})
    assert r.headers.get("X-Request-ID")


def test_incoming_request_id_is_echoed(client):
    r = client.raw_post(json={"query": HEALTH}, headers={"X-Request-ID": "my-trace-123"})
    assert r.headers["X-Request-ID"] == "my-trace-123"


def test_cors_preflight_allows_frontend_origin(client):
    r = client.session.options(GATEWAY_URL + "/graphql", timeout=10, headers={
        "Origin": "http://localhost:9000", "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type"})
    assert r.status_code == 200
    assert r.headers.get("Access-Control-Allow-Origin") == "http://localhost:9000"
    assert r.headers.get("Access-Control-Allow-Credentials") == "true"


def test_cors_preflight_rejects_unknown_origin(client):
    r = client.session.options(GATEWAY_URL + "/graphql", timeout=10, headers={
        "Origin": "http://evil.example.com", "Access-Control-Request-Method": "POST"})
    assert "Access-Control-Allow-Origin" not in r.headers


def test_invalid_bearer_on_blog_operation_gets_401(client):
    r = client.gql(ALL_UPLOADS, token="garbage.token.value")
    assert r.status == 401 and r.code == "UNAUTHENTICATED"


def test_gateway_rate_limit_returns_429_with_retry_after():
    c = Client()  # dedicated IP, so only this test is throttled
    for i in range(GATEWAY_RATE_LIMIT):
        assert c.gql(HEALTH).status == 200, f"request {i + 1} should pass"
    r = c.gql(HEALTH)
    assert r.status == 429 and r.code == "RATE_LIMITED"
    assert int(r.headers["Retry-After"]) >= 1


def test_rate_limit_is_per_ip():
    a, b = Client(), Client()
    for _ in range(GATEWAY_RATE_LIMIT + 1):
        a.gql(HEALTH)
    assert b.gql(HEALTH).status == 200
