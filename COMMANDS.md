# Commands (`docker compose`, not `docker-compose`)

```bash
docker compose up -d --build      # start everything
docker compose ps                 # status / health
docker compose logs -f api_gateway auth_service auth_worker blog_service   # auth_worker = Celery (e-mails)
docker compose down               # stop   (add -v to also delete DB volumes)
docker compose up -d --build auth_service      # rebuild + restart one service
```

## URLs
| What | URL |
|---|---|
| App | http://localhost:9000 |
| Gateway GraphiQL | http://localhost:9001/graphql |
| auth_service GraphiQL | http://localhost:9002/graphql |
| blog_service GraphiQL | http://localhost:9003/graphql/ |
| pgAdmin | http://localhost:9007 (login from `.env`; Add Server: host `postgres_auth`, port `5432`, user/password/db from `.env`) |

## Migrations
```bash
# auth_service (PostgreSQL / Alembic) - also runs automatically on container start
docker compose exec auth_service alembic revision --autogenerate -m "add field"
docker compose exec auth_service alembic upgrade head
docker compose exec auth_service alembic downgrade -1
# blog_service (MongoDB, own runner) - also runs automatically on container start
docker compose exec blog_service python -m migrations.migration_runner status
docker compose exec blog_service python -m migrations.migration_runner up
docker compose exec blog_service python -m migrations.migration_runner down
```
New Mongo migration = new file `blog_service/migrations/versions/0003_name.py` with `upgrade(db)` (+ optional `downgrade(db)`).

## Tests (no Docker needed: SQLite + fakeredis + mongomock)
Run each service separately (they have different Django/GraphQL dependency sets):
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r tests/requirements-test.txt
cd tests && pytest auth_service && pytest api_gateway        # 30 + 27 tests

python -m venv .venv-blog && source .venv-blog/bin/activate
pip install -r blog_service/requirements.txt pytest mongomock
cd tests && pytest blog_service -p no:asyncio                # 13 tests
```

## Frontend without Docker
```bash
cd frontend && npm install && npm run dev        # http://localhost:9000, talks to the gateway on :9001
```

## Same-origin mode through nginx (http://localhost:9008)
In `.env` set `VITE_API_URL=http://localhost:9008`, `VITE_WS_URL=ws://localhost:9008`, `BLOG_PUBLIC_URL=http://localhost:9008`,
then `docker compose up -d --build frontend api_gateway nginx`. No CORS involved in this mode.


# 1. All running containers forcefully stop
docker stop $(docker ps -aq)

# 2. All containers remove
docker rm $(docker ps -aq)

# 3. All images remove
docker rmi $(docker images -q) -f

# 4. Unused volumes remove
docker volume prune -f

# 5. Unused networks remove
docker network prune -f

# 6. Aakhri saaf-safai (build cache waghaira)
docker system prune -a --volumes -f

docker ps -a
docker images
