# Notes

## Request flow
The browser only talks to **api_gateway** (GraphQL over HTTP + WebSocket). The gateway:
1. assigns/keeps `X-Request-ID` (logged everywhere, forwarded downstream),
2. rate-limits per IP (Redis, `RATE_LIMIT_PER_MINUTE`, default 120),
3. verifies the access JWT itself (signature, expiry, **plus** the same Redis blacklist / token-version checks auth_service uses),
   so a logged-out token or a token from before a password change is rejected at the edge (HTTP 401 `UNAUTHENTICATED`) for blog operations too
   (blog_service alone would only check the signature),
4. forwards to auth_service / blog_service (Authorization, Cookie, X-CSRF-Token, User-Agent, X-Forwarded-For) and copies `Set-Cookie` back,
5. owns no GraphQL schema: it routes each request by its root field (auth fields -> auth_service, `allUploads / myUploads / upload / createUpload / updateUpload / deleteUpload` -> blog_service;
   one request cannot mix both) and passes the WebSocket `/ws/graphql` (`subscription logoutNotification`) through to auth_service.
Public: register, login, refresh, forgot/reset password, `allUploads`, `upload`. Protected (`UNAUTHENTICATED` without token): `me`, `myUploads`, create/update/delete upload.

Image upload: browser -> gateway as a GraphQL multipart request -> re-sent to blog_service the same way.

## auth_service (REST -> GraphQL, Strawberry)
| Old REST | GraphQL |
|---|---|
| GET /csrf/ | `query csrfToken` (also sets cookie) |
| POST /register/ | `mutation register` |
| GET /verify-email/ | HTML page `/pages/verify-email` + `mutation verifyEmail` |
| POST /login/ | `mutation login` (`platform: web` -> refresh token only in HttpOnly cookie; `mobile` -> in the response) |
| POST /token/refresh/ | `mutation refreshToken` (web needs CSRF header) |
| POST /logout/ | `mutation logout` |
| GET /authenticated/ | `query me` |
| POST /forgot-password/ | `mutation forgotPassword` |
| POST /password-change/ | `mutation passwordChange` (page `/pages/password-change/{id}/{token}`) |
| POST /secure-password-change/ | `mutation securePasswordChange` |
| Socket.IO `logout_notification` | `subscription logoutNotification(token)` (graphql-transport-ws + Redis pub/sub, no socket.io) |

Kept: bcrypt, access/refresh JWT with `jti`, token-version revocation, single-use refresh rotation, blacklist, per-device sessions,
CSRF for web refresh/logout, e-mail verification, new-login alert, secure password change, logout of all devices after a password change.

Changed on purpose: e-mails go through Celery (`auth_worker` container, Redis db 1 as broker, 3 retries with backoff), no slowapi (small Redis limiter: register 3/min, login 5/min, forgot 3/min per IP),
async SQLAlchemy + asyncpg (Alembic uses psycopg2 automatically), one active one-time token per user per kind, unexpected errors masked in GraphQL
responses (expected ones carry `extensions.code`: `VALIDATION_ERROR`, `UNAUTHENTICATED`, `RATE_LIMITED`, `FORBIDDEN`, ...).
Fixed while porting: `Device.last_login` had no column; SMTP used SSL on the STARTTLS port.

## blog_service
Your code is untouched (folder names `blog_service/` + `blogs/` + `gql_schema/` kept, they differ from the tree in the brief).
Added only: `migrations/` (Mongo migration runner + tracker, 2 sample migrations), `.dockerignore`, compose glue.
It verifies JWTs with `JWT_SECRET_KEY`, issuer `my-app`, audience `my-users` -> auth_service defaults match; change both sides together.
MongoDB has **no auth** (your code connects without credentials); it is published on 127.0.0.1 only.

## Frontend
React 18 + Vite, plain JavaScript. Access token lives in memory only; on page load the session is restored from the HttpOnly refresh cookie
(CSRF token fetched first). A 401-style `UNAUTHENTICATED` triggers one silent refresh + retry. The logout subscription signs the user out
when the password was changed elsewhere.

## Security notes
- Your uploaded `blog_service/.env` was not copied; its keys were inside the zip, so treat them as leaked and rotate.
- `.env` contains freshly generated secrets; it is in `.gitignore`.
- `X-Forwarded-For` is trusted for rate limiting: expose the gateway through nginx (or another proxy that sets it), not directly, in production.
- Set `DEBUG=False` in `.env` for production (secure cookies, no GraphiQL). blog_service serves `/media/` through Django only in DEBUG; use nginx/object storage in production.
- Gmail needs an App Password in `EMAIL_HOST_PASSWORD`. Without SMTP, signup works but the e-mail fails (logged, not fatal).

## What was verified here (and what was not)
- All 3 Postman collections replayed request by request against real processes (auth_service, api_gateway, blog_service) with real PostgreSQL 16 + Redis: 13 + 19 + 6 requests OK
  (MongoDB was replaced by mongomock for blog_service).
- `alembic upgrade head` on real PostgreSQL; `alembic check` shows the models match the migration.
- Revoked / expired token sent through the gateway to a blog operation -> 401; WebSocket through the gateway -> `LOGOUT` event pushed after a password change.
- `blog_service` own tests (`blogs/tests.py`): 9/9 pass; frontend `vite build` succeeds.
- **Not run here:** Docker builds / `docker compose up`, real MongoDB, SMTP. If compose fails on first start, send me `docker compose logs <service>`.
