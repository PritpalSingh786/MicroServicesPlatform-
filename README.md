# microservices-platform

```
browser ──► frontend (React+Vite, :9000)
   │
   └──────► api_gateway (Django, thin GraphQL proxy, :9001) ──► auth_service (FastAPI+Strawberry, :9002) ── PostgreSQL + Redis (+ auth_worker: Celery, sends e-mails)
                         │ rate limit / JWT check / logging        └── GraphQL subscription (Redis pub/sub)
                         └────────────────────────► blog_service (Django+Graphene, :9003) ── MongoDB
```

| What | Port | | What | Port |
|---|---|---|---|---|
| frontend | 9000 | | pgAdmin | 9007 |
| api_gateway | 9001 | | nginx (optional single origin) | 9008 |
| auth_service | 9002 | | | |
| blog_service | 9003 | | | |
| PostgreSQL / MongoDB / Redis | 9004 / 9005 / 9006 | | | |

All secrets live in `.env` (template `.env.example`); `docker-compose.yml` injects them. Commands: `COMMANDS.md`. Design notes: `NOTES.md`.

## Quick start
```bash
cp .env.example .env        # (a ready-made .env with random secrets is already included)
# put your Gmail App Password in EMAIL_HOST_PASSWORD (needed for verification e-mails)
docker compose up -d --build
```
Open http://localhost:9000, register, click the link in the e-mail, log in.
Try the APIs without the UI: import `collections/*.postman_collection.json` into Postman.

## Layout
`frontend/` `api_gateway/` `auth_service/` `blog_service/` `tests/` `collections/` `infrastructure/` `logs/` — as in your tree.
