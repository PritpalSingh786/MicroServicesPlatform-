"""Shared helpers for the API tests: GraphQL client, GraphQL documents, Mailpit access, PNG maker."""
import json
import os
import random
import re
import struct
import time
import zlib
from dataclasses import dataclass, field

import requests

GATEWAY_URL = os.getenv("GATEWAY_URL", "http://localhost:9001").rstrip("/")
AUTH_URL = os.getenv("AUTH_URL", "http://localhost:9002").rstrip("/")
BLOG_URL = os.getenv("BLOG_URL", "http://localhost:9003").rstrip("/")
MAILPIT_URL = os.getenv("MAILPIT_URL", "http://localhost:8025").rstrip("/")
WS_URL = os.getenv("WS_URL", GATEWAY_URL.replace("http", "ws", 1) + "/ws/graphql")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ISSUER = os.getenv("JWT_ISSUER", "my-app")
JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "my-users")
GATEWAY_RATE_LIMIT = int(os.getenv("RATE_LIMIT_PER_MINUTE", "120"))

PASSWORD = "Passw0rd!123"
NEW_PASSWORD = "N3wPassw0rd!456"
TIMEOUT = 30


def rand_ip() -> str:
    """Every test gets its own X-Forwarded-For so the per-IP rate limits never leak between tests."""
    return "10.{}.{}.{}".format(random.randint(1, 254), random.randint(1, 254), random.randint(1, 254))


# --------------------------------------------------------------------------- GraphQL documents
REGISTER = "mutation($input: RegisterInput!){ register(input:$input){ success message userId email } }"
VERIFY_EMAIL = "mutation($u: String!, $t: String!){ verifyEmail(userId:$u, token:$t){ success message } }"
LOGIN = "mutation($input: LoginInput!){ login(input:$input){ access refresh user{ id userId email } } }"
REFRESH = "mutation($input: TokenInput!){ refreshToken(input:$input){ access refresh } }"
LOGOUT = "mutation($input: TokenInput!){ logout(input:$input){ success message } }"
ME = "query { me { msg deviceId platform user { id userId email } } }"
CSRF = "query { csrfToken { csrfToken } }"
HEALTH = "query { health }"
FORGOT = "mutation($input: ForgotPasswordInput!){ forgotPassword(input:$input){ success message } }"
PASSWORD_CHANGE = "mutation($input: PasswordChangeInput!){ passwordChange(input:$input){ success message } }"
SECURE_CHANGE = ("mutation($input: SecurePasswordChangeInput!){ securePasswordChange(input:$input)"
                 "{ success message redirect } }")

UPLOAD_FIELDS = "id userId title description images imageUrls createdAt"
ALL_UPLOADS = "query { allUploads { %s } }" % UPLOAD_FIELDS
MY_UPLOADS = "query { myUploads { %s } }" % UPLOAD_FIELDS
ONE_UPLOAD = "query($id: String!){ upload(id:$id){ %s } }" % UPLOAD_FIELDS
CREATE_UPLOAD = ("mutation($title: String!, $description: String, $uploadedImages: [Upload]){ "
                 "createUpload(title:$title, description:$description, uploadedImages:$uploadedImages)"
                 "{ success message upload{ %s } } }" % UPLOAD_FIELDS)
UPDATE_UPLOAD = ("mutation($id: ID!, $title: String, $description: String, $uploadedImages: [Upload]){ "
                 "updateUpload(id:$id, title:$title, description:$description, uploadedImages:$uploadedImages)"
                 "{ success message upload{ %s } } }" % UPLOAD_FIELDS)
DELETE_UPLOAD = "mutation($id: ID!){ deleteUpload(id:$id){ success message } }"


# --------------------------------------------------------------------------- response wrapper
class Gql:
    """Small wrapper around a GraphQL HTTP response."""

    def __init__(self, resp: requests.Response):
        self.resp = resp
        self.status = resp.status_code
        self.headers = resp.headers
        try:
            self.body = resp.json()
        except ValueError:
            self.body = {}
        if not isinstance(self.body, dict):
            self.body = {}

    @property
    def data(self):
        return self.body.get("data") or {}

    @property
    def errors(self) -> list:
        return self.body.get("errors") or []

    @property
    def ok(self) -> bool:
        return self.status == 200 and not self.errors

    @property
    def code(self):
        return (self.errors[0].get("extensions") or {}).get("code") if self.errors else None

    @property
    def message(self) -> str:
        return self.errors[0].get("message", "") if self.errors else ""

    @property
    def fields(self) -> dict:
        return ((self.errors[0].get("extensions") or {}).get("fields") or {}) if self.errors else {}

    def __getitem__(self, name):
        return self.data[name]

    def __repr__(self):
        return f"<Gql status={self.status} body={json.dumps(self.body)[:300]}>"


class Client:
    """HTTP client with its own cookie jar and its own fake client IP."""

    def __init__(self, base: str = GATEWAY_URL, ip: str | None = None):
        self.base = base
        self.ip = ip or rand_ip()
        self.session = requests.Session()

    def _headers(self, token=None, extra=None) -> dict:
        h = {"X-Forwarded-For": self.ip}
        if token:
            h["Authorization"] = f"Bearer {token}"
        h.update(extra or {})
        return h

    def gql(self, query, variables=None, token=None, headers=None, path="/graphql") -> Gql:
        payload = {"query": query, "variables": variables or {}}
        resp = self.session.post(self.base + path, json=payload, headers=self._headers(token, headers), timeout=TIMEOUT)
        return Gql(resp)

    def raw_post(self, path="/graphql", token=None, headers=None, **kwargs) -> requests.Response:
        return self.session.post(self.base + path, headers=self._headers(token, headers), timeout=TIMEOUT, **kwargs)

    def multipart(self, query, variables, files, token=None, path="/graphql") -> Gql:
        """GraphQL multipart request spec: files go into variables.uploadedImages[i]."""
        variables = {**variables, "uploadedImages": [None] * len(files)}
        data = {"operations": json.dumps({"query": query, "variables": variables}),
                "map": json.dumps({str(i): [f"variables.uploadedImages.{i}"] for i in range(len(files))})}
        parts = [(str(i), (name, content, mime)) for i, (name, content, mime) in enumerate(files)]
        resp = self.session.post(self.base + path, data=data, files=parts or None,
                                 headers=self._headers(token), timeout=TIMEOUT)
        return Gql(resp)


# --------------------------------------------------------------------------- Mailpit (fake SMTP inbox)
def clear_mail(address: str) -> None:
    requests.delete(f"{MAILPIT_URL}/api/v1/search", params={"query": f'to:"{address}"'}, timeout=TIMEOUT)


def wait_for_mail(address: str, subject_part: str, timeout: float = 40) -> str:
    """Block until a mail to `address` whose subject contains `subject_part` arrives; return its text body."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = requests.get(f"{MAILPIT_URL}/api/v1/search", params={"query": f'to:"{address}"'}, timeout=TIMEOUT)
        for m in (r.json().get("messages") or []):
            if subject_part.lower() in m["Subject"].lower():
                return requests.get(f"{MAILPIT_URL}/api/v1/message/{m['ID']}", timeout=TIMEOUT).json()["Text"]
        time.sleep(0.5)
    raise AssertionError(f"mail '{subject_part}' to {address} did not arrive within {timeout}s")


def mail_count(address: str) -> int:
    r = requests.get(f"{MAILPIT_URL}/api/v1/search", params={"query": f'to:"{address}"'}, timeout=TIMEOUT)
    return len(r.json().get("messages") or [])


def verify_link_parts(text: str) -> tuple[str, str]:
    m = re.search(r"verify-email\?user_id=([^&\s]+)&token=([^\s]+)", text)
    assert m, f"no verify link in mail: {text}"
    return m.group(1), m.group(2)


def reset_link_parts(text: str, page: str) -> tuple[str, str]:
    m = re.search(rf"/pages/{page}/([0-9a-f-]{{36}})/([^\s]+)", text)
    assert m, f"no {page} link in mail: {text}"
    return m.group(1), m.group(2)


# --------------------------------------------------------------------------- account helper
@dataclass
class Session:
    access: str
    refresh: str | None
    client: Client
    user: dict = field(default_factory=dict)


@dataclass
class Account:
    user_id: str
    email: str
    password: str = PASSWORD
    id: str | None = None  # UUID, known after the first login

    def verify(self):
        user_id, token = verify_link_parts(wait_for_mail(self.email, "Verify Your Email"))
        r = Client().gql(VERIFY_EMAIL, {"u": user_id, "t": token})
        assert r.ok, r
        return r

    def login(self, platform="mobile", password=None, client=None, user_agent=None) -> Session:
        client = client or Client()
        headers = {"User-Agent": user_agent} if user_agent else None
        r = client.gql(LOGIN, {"input": {"userId": self.user_id, "password": password or self.password,
                                         "platform": platform}}, headers=headers)
        assert r.ok, r
        d = r["login"]
        self.id = d["user"]["id"]
        return Session(d["access"], d["refresh"], client, d["user"])


def make_png(r=255, g=0, b=0, size=1) -> bytes:
    """Tiny valid PNG without Pillow."""
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + bytes([r, g, b]) * size for _ in range(size))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
