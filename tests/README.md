# API tests + CI

Sirf **API tests** (gateway ke through, GraphQL over HTTP + WebSocket). Koi unit/UI test nahi.

| File | Kya cover karta hai |
|---|---|
| `test_01_gateway.py` | health, routing, 400/405, request-id, CORS, rate limit (429) |
| `test_02_auth_register_verify.py` | register, validation, duplicates, e-mail verify |
| `test_03_auth_login_session.py` | login (web/mobile), `me`, JWT (expired/forged/alg=none), refresh rotation, logout, CSRF |
| `test_04_auth_password.py` | forgot password, reset link, secure password change |
| `test_05_auth_websocket.py` | `logoutNotification` subscription |
| `test_06_blog_crud.py` | create/read/update/delete, ownership, token revoke at gateway |
| `test_07_blog_file_upload.py` | single/multiple upload, replace, delete cleanup, invalid files |
| `test_08_negative_security.py` | injection payloads, bad content-types, spoofed headers, error masking |

## CI flow (`.github/workflows/ci.yml`)
PR -> `main` ya push -> GitHub Actions: stack start (`docker-compose.ci.yml`) -> `pytest` -> pass/fail.
- Saare databases **tmpfs (RAM)** me chalte hain aur job ke end me `down -v` hota hai: kuch bhi real DB me save nahi hota.
- E-mails **Mailpit** (fake SMTP) me jati hain; tests wahin se verification/reset link padhte hain.
- Secrets sirf `.env.ci` me (throw-away values). Real `.env` CI me use nahi hota.

## Local run
```bash
docker compose --env-file .env.ci -f docker-compose.yml -f docker-compose.ci.yml up -d --build --wait \
  postgres_auth mongo_blog redis mailpit auth_service auth_worker blog_service api_gateway
set -a; . ./.env.ci; set +a
pip install -r tests/requirements.txt && cd tests && pytest -v
docker compose --env-file .env.ci -f docker-compose.yml -f docker-compose.ci.yml down -v
```

## Branch protection (screenshot wala flow)
GitHub repo -> Settings -> Rules -> Rulesets -> New branch ruleset: target `main`, enable
*Restrict updates / Require a pull request / Require status checks to pass* -> check **API Tests** add karo,
*Block force pushes*, aur Bypass list khali rakho (admin bypass OFF). Pehle ek baar workflow chala lo
taaki "API Tests" check search me dikhe.

## Known gaps (xfail, `-m known_gap`)
Ye tests dikhate hain ki API abhi kya galat karti hai; fix hone par automatically XPASS dikhenge:
1. non-image / fake-image file upload accept ho jati hai, extension (`.html`) as-is rehta hai
2. empty title (`""`) accept hota hai
3. `\x00` wale userId par "Unexpected error" (BAD_REQUEST hona chahiye)
