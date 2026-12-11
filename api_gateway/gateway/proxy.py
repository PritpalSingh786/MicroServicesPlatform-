"""Thin HTTP GraphQL router. The gateway owns no GraphQL schema or resolvers."""
import json
import re
from http.cookies import SimpleCookie

import httpx
from django.conf import settings
from django.http import HttpResponse, JsonResponse

from gateway.utils.logger import get_logger
from gateway.utils.request_id import current_request_id

log = get_logger("proxy")
_client: httpx.AsyncClient | None = None

AUTH_FIELDS = {
    "csrfToken", "register", "verifyEmail", "login", "refreshToken", "logout",
    "forgotPassword", "passwordChange", "securePasswordChange", "me",
}
BLOG_FIELDS = {"allUploads", "myUploads", "upload", "createUpload", "updateUpload", "deleteUpload"}


def _target(body: dict) -> str | None:
    query = body.get("query", "")
    if not isinstance(query, str):
        return None
    found_auth = any(re.search(rf"\b{re.escape(field)}\s*(?:\(|\{{)", query) for field in AUTH_FIELDS)
    found_blog = any(re.search(rf"\b{re.escape(field)}\s*(?:\(|\{{)", query) for field in BLOG_FIELDS)
    if found_auth and found_blog:
        return "mixed"
    if found_auth:
        return "auth"
    if found_blog:
        return "blog"
    if re.search(r"\bhealth\b", query):
        return "health"
    return None


def _forward_headers(request) -> dict:
    headers = {"X-Request-ID": current_request_id()}
    for name in ("authorization", "cookie", "x-csrf-token", "user-agent", "content-type"):
        value = request.headers.get(name)
        if value:
            headers[name] = value
    forwarded_for = request.headers.get("x-forwarded-for") or request.META.get("REMOTE_ADDR", "")
    if forwarded_for:
        headers["X-Forwarded-For"] = forwarded_for
    return headers


def _copy_cookies(response: HttpResponse, headers) -> None:
    for header in headers:
        cookie = SimpleCookie()
        cookie.load(header)
        for name, morsel in cookie.items():
            response.cookies[name] = morsel.value
            for attr, value in morsel.items():
                if value:
                    response.cookies[name][attr] = value


async def proxy_view(request):
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)
    content_type = request.headers.get("content-type", "")
    try:
        if "application/json" in content_type:
            raw = request.body
            body = json.loads(raw)
            if not isinstance(body, dict):
                body = {}
        elif "multipart/form-data" in content_type:
            # Cache the raw multipart payload before Django parses its operations field.
            raw = request.body
            body = json.loads(request.POST.get("operations", "{}"))
            if not isinstance(body, dict):
                body = {}
        else:
            raw, body = request.body, {}
    except (json.JSONDecodeError, UnicodeDecodeError):
        raw, body = request.body, {}

    target = _target(body)
    if target == "health":
        return JsonResponse({"data": {"health": "ok"}})
    if target == "mixed":
        return JsonResponse({"errors": [{"message": "One request cannot combine Auth and Blog operations"}]}, status=400)
    if target not in {"auth", "blog"}:
        return JsonResponse({"errors": [{"message": "Unsupported or missing GraphQL operation"}]}, status=400)

    # blog_service only checks the JWT signature: reject expired / logged-out / pre-password-change tokens here
    if target == "blog" and request.headers.get("authorization") and not request.auth:
        return JsonResponse({"errors": [{"message": "Invalid or expired token",
                                         "extensions": {"code": "UNAUTHENTICATED"}}]}, status=401)

    base = settings.AUTH_SERVICE_URL if target == "auth" else settings.BLOG_SERVICE_URL
    url = f"{base}/graphql" if target == "auth" else f"{base}/graphql/"
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=settings.UPSTREAM_TIMEOUT)
    try:
        upstream = await _client.post(url, content=raw, headers=_forward_headers(request))
    except httpx.HTTPError as exc:
        log.error("upstream %s unavailable: %s", target, exc)
        return JsonResponse({"errors": [{"message": "Service temporarily unavailable"}]}, status=503)

    response = HttpResponse(upstream.content, status=upstream.status_code,
                            content_type=upstream.headers.get("content-type", "application/json"))
    _copy_cookies(response, upstream.headers.get_list("set-cookie"))
    return response
