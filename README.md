# Microservices Platform (GraphQL)

[![CI](https://github.com/PritpalSingh786/MicroServicesPlatform-/actions/workflows/ci.yml/badge.svg)](https://github.com/PritpalSingh786/MicroServicesPlatform-/actions/workflows/ci.yml)

A small but complete full-stack platform built to **learn and demonstrate microservices and GraphQL**.
Users register, verify their e-mail, log in and publish blog posts with images. Behind one GraphQL endpoint there are
three independent services, each with its own language framework and database.

## Table of Contents
1. [Project Overview & Purpose](#1-project-overview--purpose)
2. [Technology Stack](#2-technology-stack)
3. [Project Structure](#3-project-structure)
4. [Project Architecture & Workflow](#4-project-architecture--workflow)
5. [System Design](#5-system-design)
6. [Packages Used](#6-packages-used)
7. [CI Workflows](#7-ci-workflows)
8. [API Documentation](#8-api-documentation)
9. [Frontend–Backend Workflow & Functional Testing](#9-frontendbackend-workflow--step-by-step-functional-testing)
10. [Demo Video](#10-demo-video)
11. [Future Scope](#11-future-scope)
12. [Installation & Setup](#12-installation--setup)
13. [How to Run the Project](#13-how-to-run-the-project)
14. [Author / Contact](#14-author--contact)

---

## 1. Project Overview & Purpose

**Why this project exists:** I built it to understand **microservices** (independent services, own databases,
one gateway in front) and **GraphQL** (queries, mutations, subscriptions, file upload) in a realistic setting
rather than with toy examples.

**What it does**
- **Authentication service:** register, e-mail verification, login (web and mobile style), JWT access/refresh tokens with rotation,
  logout, forgot/reset password, new-login alert mail, logout of all devices after a password change.
- **Blog service:** create, read, update and delete posts with one or many images (GraphQL multipart upload).
- **API gateway:** the only API the browser talks to. It routes, rate-limits and verifies tokens.
- **React frontend:** register/login pages and a dashboard (All posts / My posts).
- **Real-time logout:** a GraphQL **subscription** signs you out in every open tab when your password is changed elsewhere.
- **API test suite + CI:** 181 API tests run on every pull request in GitHub Actions.

**What I learned:** splitting responsibilities across services, GraphQL over HTTP and WebSocket, JWT + refresh-token rotation + CSRF,
Redis for rate limits, blacklists and pub/sub, background jobs with Celery, Docker Compose orchestration, and automated API testing in CI.

---

## 2. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, Redux Toolkit, React Router, `graphql-ws` (plain JavaScript) |
| API Gateway | Django 6, Uvicorn (ASGI), httpx, Redis |
| Auth service | FastAPI, Strawberry GraphQL, SQLAlchemy (async) + Alembic, Celery |
| Blog service | Django 5, Graphene-Django, MongoEngine, Gunicorn |
| Databases / cache | PostgreSQL 16 (auth), MongoDB 7 (blog), Redis 7 (limits, blacklist, pub/sub, Celery broker) |
| Infra | Docker, Docker Compose v2, nginx (optional single entry point), pgAdmin |
| Testing / CI | pytest, GitHub Actions, Mailpit (fake SMTP), Postman collections |

---

## 3. Project Structure

```
MicroServicesPlatform/
├── frontend/                 React + Vite app (pages, components, Redux store, GraphQL operations)
│   └── src/ {pages, components, store, services, hooks, routes, graphql}
├── api_gateway/              Django: thin GraphQL proxy (routing, rate limit, JWT check, request-id)
├── auth_service/             FastAPI + Strawberry: users, sessions, e-mails
│   ├── app/                  graphql/, services/, models/, schemas/, core/, tasks.py (Celery)
│   ├── migrations/           Alembic (PostgreSQL)
│   └── templates/            HTML pages and e-mail templates
├── blog_service/             Django + Graphene: posts and images (MongoDB)
│   ├── blogs/ gql_schema/ middleware/ migrations/ media/
├── collections/              Postman collections (gateway, auth, blog)
├── infrastructure/           nginx.conf, redis.conf
├── tests/                    API test suite (pytest) + tests/README.md
├── .github/workflows/ci.yml  GitHub Actions pipeline
├── docker-compose.yml        Full stack
├── docker-compose.ci.yml     CI override (temporary databases + Mailpit)
├── .env.example              Template for secrets and ports
├── .env.ci                   Throw-away values used only by CI
├── NOTES.md                  Design notes
└── COMMANDS.md               Handy Docker/migration commands
```

---

## 4. Project Architecture & Workflow

The browser talks **only** to the API gateway. The gateway looks at the root field of every GraphQL request and forwards it to the right service.

```mermaid
flowchart TB
  B["🌐 <b>Browser</b><br/>React + Vite · :9000"]
  G["🚪 <b>API Gateway</b><br/>Django · :9001<br/>rate limit · JWT check · routing"]

  subgraph SV["Services"]
    A["🔐 <b>auth_service</b><br/>FastAPI + Strawberry · :9002"]
    L["📝 <b>blog_service</b><br/>Django + Graphene · :9003"]
    W["📧 <b>auth_worker</b><br/>Celery"]
  end

  subgraph ST["Data stores"]
    P[("PostgreSQL<br/>:9004")]
    R[("Redis<br/>:9006")]
    D[("MongoDB<br/>:9005")]
  end

  S["✉️ SMTP server"]

  B -->|"GraphQL over HTTP / WebSocket"| G
  G -->|"auth operations"| A
  G -->|"blog operations"| L
  G -.->|"limits, blacklist"| R
  A --> P
  A --> R
  A -.->|"queue e-mail"| W
  W --> R
  W --> S
  L --> D

  classDef client fill:#dbeafe,stroke:#2563eb,color:#0f172a
  classDef gate fill:#fef3c7,stroke:#d97706,color:#0f172a
  classDef svc fill:#dcfce7,stroke:#16a34a,color:#0f172a
  classDef work fill:#f3e8ff,stroke:#9333ea,color:#0f172a
  classDef db fill:#e0f2fe,stroke:#0284c7,color:#0f172a
  classDef cache fill:#fee2e2,stroke:#dc2626,color:#0f172a
  classDef ext fill:#f1f5f9,stroke:#64748b,color:#0f172a
  class B client
  class G gate
  class A,L svc
  class W work
  class P,D db
  class R cache
  class S ext
```

**Gateway responsibilities (it owns no database and no schema):**
1. Assigns or keeps an `X-Request-ID` and logs it everywhere.
2. Rate-limits per IP using Redis (default 120 requests/minute).
3. Verifies the access JWT, including the Redis blacklist and token-version checks, so a logged-out token or a token from before a password change is rejected at the edge (HTTP 401).
4. Routes by root field: auth fields go to `auth_service`; `allUploads`, `myUploads`, `upload`, `createUpload`, `updateUpload`, `deleteUpload` go to `blog_service`. One request cannot mix both.
5. Passes the WebSocket `/ws/graphql` (subscription `logoutNotification`) through to `auth_service`.

| Service | Port | | Service | Port |
|---|---|---|---|---|
| frontend | 9000 | | PostgreSQL | 9004 |
| api_gateway | 9001 | | MongoDB | 9005 |
| auth_service | 9002 | | Redis | 9006 |
| blog_service | 9003 | | pgAdmin / nginx (optional) | 9007 / 9008 |

---

## 5. System Design

**Design decisions**

| Decision | Reason |
|---|---|
| One gateway, three services | One public entry point; services stay independent and can be changed or scaled separately |
| Database per service (PostgreSQL for users, MongoDB for posts) | No shared tables; each service owns its data. Right tool per job: relational for accounts, documents for posts |
| Access token in memory, refresh token in an HttpOnly cookie | JavaScript cannot read the refresh token (protects against XSS theft); CSRF token protects the cookie flow |
| Single-use refresh tokens with rotation + `jti` blacklist | A stolen refresh token stops working after one use |
| Token version per user (kept in Redis) | A password change instantly invalidates every old token on all devices |
| Celery for e-mails | The request returns immediately; sending mail (with retries) happens in the background |
| Redis | Rate limits, token blacklist, one-time tokens, pub/sub for the logout subscription, Celery broker |
| GraphQL subscription over `graphql-transport-ws` | Real-time logout without Socket.IO |

**Data stores**

```mermaid
flowchart TB
  subgraph PG["🐘 PostgreSQL · auth_service"]
    direction TB
    U["<b>users</b><br/>id · user_id · email<br/>hashed_password<br/>email_verified · last_login"]
    DV["<b>devices</b><br/>device_name · ip_address<br/>user_agent · last_login"]
    U -->|"1 to many"| DV
  end

  subgraph MG["🍃 MongoDB · blog_service"]
    UP["<b>uploads</b><br/>user_id · title · description<br/>images · created_at"]
  end

  subgraph RD["⚡ Redis"]
    direction TB
    K1["rate-limit counters"]
    K2["blacklisted token ids<br/>+ user token version"]
    K3["one-time tokens<br/>verify · reset · secure change"]
    K4["pub/sub: logout events"]
    K5["Celery queue (db 1)"]
  end

  U -.->|"user id inside JWT"| UP

  classDef pg fill:#e0f2fe,stroke:#0284c7,color:#0f172a
  classDef mg fill:#dcfce7,stroke:#16a34a,color:#0f172a
  classDef rd fill:#fee2e2,stroke:#dc2626,color:#0f172a
  class U,DV pg
  class UP mg
  class K1,K2,K3,K4,K5 rd
```

> The services share no tables: `uploads.user_id` simply stores the user id taken from the JWT.

**Authentication flow**

```mermaid
sequenceDiagram
  autonumber
  actor U as Browser
  participant G as API Gateway
  participant A as auth_service
  participant R as Redis
  participant W as Celery worker

  rect rgb(239, 246, 255)
    Note over U,W: Register and verify e-mail
    U->>G: register
    G->>A: register
    A->>A: validate, hash password, save user
    A->>R: store verify token
    A-->>W: queue verification e-mail
    W-->>U: e-mail with verify link
    U->>A: open verify link
    A->>R: check token, mark verified
  end

  rect rgb(240, 253, 244)
    Note over U,W: Login (platform web)
    U->>G: login
    G->>A: login
    A-->>G: access token + Set-Cookie refresh_token
    G-->>U: access token in body, refresh in HttpOnly cookie
  end

  rect rgb(254, 252, 232)
    Note over U,W: Any later request
    U->>G: request with Bearer access token
    G->>R: blacklist + token-version check
    G->>A: forward
  end
```

---

## 6. Packages Used

**Frontend** (`frontend/package.json`)

| Package | Use |
|---|---|
| react, react-dom 18 | UI |
| vite, @vitejs/plugin-react | Build and dev server |
| @reduxjs/toolkit, react-redux | State (auth, uploads) |
| react-router-dom 6 | Routing and protected routes |
| graphql-ws | GraphQL subscription client |

**auth_service**: `fastapi`, `uvicorn`, `strawberry-graphql[fastapi]`, `SQLAlchemy[asyncio]`, `asyncpg`, `psycopg2-binary`, `alembic`, `pydantic`, `pydantic-settings`, `email-validator`, `PyJWT`, `bcrypt`, `redis`, `Jinja2`, `celery[redis]`

**api_gateway**: `Django`, `django-cors-headers`, `uvicorn`, `httpx`, `redis`, `PyJWT`

**blog_service**: `Django`, `graphene-django`, `graphene`, `graphene-file-upload`, `pymongo`, `mongoengine`, `PyJWT`, `django-cors-headers`, `Pillow`, `gunicorn`, `python-dotenv`

**Test suite** (`tests/requirements.txt`): `pytest`, `requests`, `PyJWT`, `websockets`

**Docker images**: `postgres:16-alpine`, `mongo:7`, `redis:7-alpine`, `dpage/pgadmin4:8`, `nginx:1.27-alpine`, `axllent/mailpit` (CI only)

Exact versions are pinned in each `requirements.txt` and `package.json`.

---

## 7. CI Workflows

File: `.github/workflows/ci.yml`, job name **API Tests**.

```mermaid
flowchart TB
  PR["🔀 Pull request to main<br/>or push to main"]
  UP["🐳 docker compose up<br/>docker-compose.ci.yml<br/>RAM databases + Mailpit"]
  WT["⏳ Wait for health endpoints"]
  T["🧪 pytest · 181 API tests"]
  OK["✅ All pass<br/>Merge allowed"]
  NO["❌ Any fail<br/>Merge blocked"]
  DN["🧹 docker compose down -v<br/>all temporary data deleted"]

  PR --> UP --> WT --> T
  T -->|"all pass"| OK
  T -->|"any fail"| NO
  OK -.-> DN
  NO -.-> DN

  classDef start fill:#dbeafe,stroke:#2563eb,color:#0f172a
  classDef step fill:#fef3c7,stroke:#d97706,color:#0f172a
  classDef good fill:#dcfce7,stroke:#16a34a,color:#0f172a
  classDef bad fill:#fee2e2,stroke:#dc2626,color:#0f172a
  classDef clean fill:#f3e8ff,stroke:#9333ea,color:#0f172a
  class PR start
  class UP,WT,T step
  class OK good
  class NO bad
  class DN clean
```

- **Triggers:** pull request to `main`, push to `main`, manual run.
- **Temporary data:** in CI, PostgreSQL, MongoDB, Redis and uploaded images live in RAM (`tmpfs`) and are deleted when the job ends. Nothing touches a real database.
- **E-mail in CI:** messages go to **Mailpit** (fake SMTP inbox); tests read verification and reset links from its API. No real credentials are needed.
- **Secrets:** `.env.ci` holds only throw-away values. The real `.env` is git-ignored and never used in CI.
- **Branch protection:** a ruleset on `main` blocks direct pushes and force pushes and requires the **API Tests** check to pass before a pull request can be merged.
- **Report:** `junit.xml` is uploaded as the `api-test-report` artifact on every run.
- **Last verified result:** 181 tests, 0 failures, 5 known-gap tests marked `xfail`.

**What the 181 tests cover** (details in [`tests/README.md`](tests/README.md))

| Area | Examples |
|---|---|
| Gateway | routing, 400/405 handling, request-id, CORS, rate limit (429) |
| Auth | register validation, e-mail verify, login, JWT checks (expired, forged, `alg=none`), refresh rotation, logout, CSRF, password reset, secure change |
| Subscription | real-time logout event over WebSocket |
| Blog | CRUD, ownership rules, single and multiple image upload, replace and delete cleanup |
| Negative / security | injection payloads, wrong content types, spoofed headers, masked errors |

**Known gaps** (kept visible as `xfail`; they turn into XPASS when fixed): non-image files are accepted, an empty title is accepted, a NUL byte in `userId` gives "Unexpected error".

---

## 8. API Documentation

The API is **GraphQL**. The browser and Postman use the gateway.

**Endpoints**

| What | URL |
|---|---|
| Gateway GraphQL / GraphiQL | `http://localhost:9001/graphql` |
| Gateway WebSocket (subscriptions) | `ws://localhost:9001/ws/graphql` |
| Gateway health | `http://localhost:9001/health` |
| auth_service GraphiQL (direct) | `http://localhost:9002/graphql` |
| blog_service GraphiQL (direct) | `http://localhost:9003/graphql/` |

**Postman collections** (folder `collections/`)

| File | Requests |
|---|---|
| `api_gateway.postman_collection.json` | All 19 requests through the gateway (use this one) |
| `auth_service.postman_collection.json` | 13 requests, direct to auth_service |
| `blog_service.postman_collection.json` | 6 requests, direct to blog_service |

**Operations**

| Operation | Type | Access | Purpose |
|---|---|---|---|
| `health` | query | public | Gateway health |
| `csrfToken` | query | public | Get CSRF token (also sets cookie) |
| `register` | mutation | public | Create account, send verification e-mail |
| `verifyEmail` | mutation | public | Verify with link token |
| `login` | mutation | public | `platform: web` (refresh in cookie) or `mobile` (refresh in body) |
| `refreshToken` | mutation | public | New token pair; web needs `X-CSRF-Token` |
| `forgotPassword` | mutation | public | Send reset link (same answer for unknown users) |
| `passwordChange` | mutation | public | Set new password using reset link token |
| `me` | query | **token** | Current user and session |
| `logout` | mutation | **token** | Revoke session |
| `securePasswordChange` | mutation | link token | Change password from the login-alert e-mail |
| `logoutNotification` | subscription | token | Real-time logout event |
| `allUploads`, `upload(id)` | query | public | List / read posts |
| `myUploads` | query | **token** | Own posts |
| `createUpload`, `updateUpload`, `deleteUpload` | mutation | **token** | Manage own posts (multipart for images) |

**Example**

```bash
curl -X POST http://localhost:9001/graphql \
  -H "Content-Type: application/json" \
  -d '{"query":"mutation($i: LoginInput!){ login(input:$i){ access user{ userId email } } }",
       "variables":{"i":{"userId":"demo_user","password":"Passw0rd!123","platform":"mobile"}}}'
```

**Errors:** expected errors carry `extensions.code`: `VALIDATION_ERROR`, `BAD_REQUEST`, `UNAUTHENTICATED`, `FORBIDDEN`, `RATE_LIMITED`, `EMAIL_NOT_VERIFIED`. Unexpected errors are masked.
**Rate limits:** register 3/min, login 5/min, forgot password 3/min per IP; gateway 120/min per IP.

---

## 9. Frontend–Backend Workflow & Step-by-Step Functional Testing

### 9.1 How frontend and backend communicate (theory)
The frontend is a single-page app served as static files. It never talks to a database. It sends **GraphQL documents**
(a query string plus variables) as `POST /graphql` requests to the gateway. The server answers with JSON shaped exactly like the query,
plus an `errors` list when something fails. Because GraphQL uses one endpoint, the gateway decides where to send each request by looking at the operation's root field.
Real-time events use a **WebSocket** with the `graphql-transport-ws` protocol.

### 9.2 Frontend workflow
1. `ProtectedRoute` guards the dashboard; unauthenticated users go to `/login`.
2. On page load the app fetches a CSRF token, then silently refreshes the session using the HttpOnly refresh cookie.
3. The **access token is kept in memory only** (never in `localStorage`).
4. If a request returns `UNAUTHENTICATED`, the client refreshes once and retries; if that fails it logs the user out.
5. A WebSocket subscription listens for logout events and checks the session every 30 seconds and on tab focus.
6. Redux Toolkit holds auth and uploads state; pages: **Login, Register, Forgot Password, Dashboard**.

### 9.3 Backend workflow
1. **Gateway:** request-id, rate limit, JWT and blacklist check, route by root field, copy cookies back.
2. **auth_service:** validate input (Pydantic), talk to PostgreSQL and Redis, queue e-mails to Celery, publish logout events.
3. **blog_service:** verify the JWT, enforce ownership (only the owner may edit or delete), store documents in MongoDB and files in `media/`.
4. **Celery worker:** sends verification, new-login and password-changed e-mails in the background with retries.

### 9.4 API request and response flow (create a post with images)

```mermaid
sequenceDiagram
  autonumber
  actor U as Browser
  participant G as API Gateway
  participant R as Redis
  participant B as blog_service
  participant M as MongoDB

  U->>G: POST /graphql multipart<br/>(createUpload + files + Bearer token)
  G->>G: rate limit, verify JWT signature and expiry
  G->>R: blacklist and token-version check
  G->>B: forward the same multipart request
  B->>B: verify JWT, save image files
  B->>M: insert upload document
  B-->>G: success + upload data + image URLs
  G-->>U: GraphQL JSON response
  U->>B: GET image URL (static media)
```

### 9.5 Database interaction

| Action | Database | What happens |
|---|---|---|
| Register / verify / login | PostgreSQL | Insert or update `users` and `devices` |
| One-time tokens, blacklist, rate limits | Redis | Keys with expiry |
| Logout event | Redis pub/sub | `auth_service` publishes, WebSocket client receives |
| Create / edit / delete post | MongoDB | Insert, update or delete an `uploads` document; image files on disk |
| Send e-mail | Redis (Celery queue) | Task queued, worker delivers |

### 9.6 Step-by-step functional testing
Start the stack first ([How to Run](#13-how-to-run-the-project)), then open **http://localhost:9000**.

| # | Action | Expected result |
|---|---|---|
| 1 | Open the app while logged out | Redirected to the **Login** page |
| 2 | **Register** with a new User ID, e-mail and password (≥ 6 characters) | "Check your email" message |
| 3 | Try to log in before verifying | Error: e-mail not verified (a new verification mail is sent) |
| 4 | Click the link in the verification e-mail | Verification success page |
| 5 | **Login** with the same credentials | Dashboard opens; a "New login detected" e-mail arrives |
| 6 | **Create a post** with a title, description and one or more images | Post appears in **All posts** and **My posts** with images |
| 7 | In **My posts**, **edit** the title and replace the image | Card shows the new title and image |
| 8 | **Delete** the post | It disappears from both lists |
| 9 | Log in with a wrong password | "Invalid credentials" (same message for unknown users) |
| 10 | Make 6 wrong login attempts within a minute | Rate-limit error |
| 11 | Reload the page while logged in | Still logged in (session restored from the refresh cookie) |
| 12 | Open the app in two tabs, change the password via **Forgot password** and the e-mail link | The logged-in tab is logged out automatically (subscription) |
| 13 | **Logout** and open `/` | Redirected to Login; old token no longer works |
| 14 | In Postman, try to edit or delete another user's post | Permission error; the post is unchanged |

Automated version of all of this: `cd tests && pytest -v`.

---

## 10. Demo Video

▶ **Demo video:** https://youtu.be/mglxXbSv95Q?si=G_QB9e11WgIV6N0-

---

## 11. Future Scope
- Validate uploaded files (real image type check, size limits, safe extensions) and reject empty titles.
- Enable MongoDB authentication and run services behind HTTPS.
- Pagination and search for posts, likes and comments.
- Subscriptions for new posts (real-time feed).
- Centralised logging and metrics (Loki/Grafana, Prometheus), request tracing across services.
- Deployment pipeline (CD) and Kubernetes manifests; object storage (S3) for images.
- Test coverage reports in CI and a smoke test of the React UI.
- GraphQL federation as an alternative to the routing gateway.

---

## 12. Installation & Setup

**Requirements:** Docker with **Docker Compose v2** (`docker compose`), Git. For local frontend development also Node.js 18+.

```bash
git clone https://github.com/PritpalSingh786/MicroServicesPlatform-.git
cd MicroServicesPlatform-
cp .env.example .env
```

Open `.env` and fill every value (ports start from 9000):
- Database, Redis and pgAdmin passwords.
- `JWT_SECRET_KEY`, `CSRF_SECRET_KEY`, `BLOG_DJANGO_SECRET_KEY`, `GATEWAY_DJANGO_SECRET_KEY`: long random strings (`openssl rand -hex 32`).
- E-mail: for Gmail set `EMAIL_HOST_USER` and an **App Password** in `EMAIL_HOST_PASSWORD`.
  Without SMTP, signup still works but the verification e-mail cannot be sent.

> `.env` holds real secrets and is git-ignored. Never commit it. (`.env.ci` is different: dummy values for CI only.)

---

## 13. How to Run the Project

```bash
docker compose up -d --build        # start everything
docker compose ps                   # check status
docker compose logs -f api_gateway auth_service auth_worker blog_service
docker compose down                 # stop (add -v to delete database volumes)
```

| Open | URL |
|---|---|
| App | http://localhost:9000 |
| Gateway GraphiQL | http://localhost:9001/graphql |
| pgAdmin | http://localhost:9007 |

**Frontend without Docker**
```bash
cd frontend && npm install && npm run dev      # talks to the gateway on :9001
```

**Run the API tests locally** (temporary databases, fake SMTP)
```bash
docker compose --env-file .env.ci -f docker-compose.yml -f docker-compose.ci.yml up -d --build --wait \
  postgres_auth mongo_blog redis mailpit auth_service auth_worker blog_service api_gateway
set -a; . ./.env.ci; set +a
pip install -r tests/requirements.txt
cd tests && pytest -v
cd .. && docker compose --env-file .env.ci -f docker-compose.yml -f docker-compose.ci.yml down -v
```

More commands (migrations, rebuild one service, nginx single-origin mode) are in [`COMMANDS.md`](COMMANDS.md); design details are in [`NOTES.md`](NOTES.md).

---

## 14. Author / Contact

**Pritpal Singh**
- GitHub: [@PritpalSingh786](https://github.com/PritpalSingh786)
- E-mail: singhpritpal225@gmail.com
