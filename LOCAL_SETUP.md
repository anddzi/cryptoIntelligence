# Local Setup Guide

Everything needed to run the Crypto Intelligence Terminal backend locally.

## Prerequisites

- Docker + Docker Compose v2 (`docker compose version`)
- Python 3.12 and [uv](https://docs.astral.sh/uv/) — only needed to run tests
  or the backend outside Docker (`pip install uv`)
- Git

## 1. Clone the repository

```bash
git clone <your-repo-url> crypto-intelligence-terminal
cd crypto-intelligence-terminal
```

## 2. Create your .env

```bash
cp .env.example .env
```

`.env` is gitignored. Never commit it, and never paste real keys into Claude
or any AI tool.

## 3. Generate required secrets

Two values are mandatory before the backend will start.

**AUTH_TOKEN** (min 32 characters — protects every route except `/api/health`):

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

**SECRET_ENCRYPTION_KEY** (Fernet key — encrypts stored provider API keys):

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Paste both into `.env`:

```text
AUTH_TOKEN=<generated token>
SECRET_ENCRYPTION_KEY=<generated key>
```

## 4. Start the infrastructure

```bash
docker compose up -d postgres redis
```

Wait for health (a few seconds):

```bash
docker compose ps
```

## 5. Run database migrations

```bash
docker compose --profile tools run --rm migrate
```

Expected output ends with `Running upgrade  -> 0001`. This also verifies the
TimescaleDB extension is available.

Running outside Docker instead:

```bash
cd backend
uv sync
uv run alembic upgrade head       # uses DATABASE_URL from ../.env or env
```

## 6. Start the backend, worker and beat

```bash
docker compose up -d backend worker beat
```

## 6b. Start the frontend

Via Docker (built into the compose stack):

```bash
docker compose up -d frontend
# open http://localhost:3000
```

Or in dev mode outside Docker:

```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
# open http://localhost:3000
```

The UI asks for your `AUTH_TOKEN` on first load. It is kept in memory only
(never localStorage/cookies), so you re-enter it after a refresh.

## 6c. Populate market data

The `sync_markets` job runs every 15 minutes via beat. To trigger it
immediately:

```bash
docker compose exec worker celery -A app.workers.celery_app call app.workers.tasks.market_sync.sync_markets
# then candles (tier-aware, may take a while for the full universe):
docker compose exec worker celery -A app.workers.celery_app call app.workers.tasks.market_sync.sync_candles
```

CoinGecko works without a key on the free tier; add a demo key in
Settings → Integrations to raise rate limits.

## 6d. Compute technical scores

Runs automatically every 15 minutes after candles exist; to trigger now:

```bash
docker compose exec worker celery -A app.workers.celery_app call app.workers.tasks.technical.calculate_technical
```

## 6e. News and combined scores

```bash
docker compose exec worker celery -A app.workers.celery_app call app.workers.tasks.news_scoring.sync_news
docker compose exec worker celery -A app.workers.celery_app call app.workers.tasks.news_scoring.calculate_scores
```

RSS needs no key. Feed list is editable via
`PATCH /api/integrations/rss` (`config.feeds = [{name,url,credibility}]`).

## 6f. Deep Analysis and alerts

Deep Analysis needs an Anthropic key (Settings → Integrations → Anthropic).
Then open any coin page and press "Run Deep Analysis", or:

```bash
curl -X POST http://localhost:8000/api/ai/deep-analysis \
  -H "Authorization: Bearer $YOUR_AUTH_TOKEN" -H "Content-Type: application/json" \
  -d '{"symbol": "btc"}'
curl -H "Authorization: Bearer $YOUR_AUTH_TOKEN" http://localhost:8000/api/ai/usage
```

Alerts evaluate every 5 minutes; trigger manually:

```bash
docker compose exec worker celery -A app.workers.celery_app call app.workers.tasks.alerts.evaluate_alerts
```

## 7. Check health

```bash
curl http://localhost:8000/api/health
# {"status":"ok","database":"ok","redis":"ok","version":"0.1.0"}
```

Authenticated request example:

```bash
curl -H "Authorization: Bearer $YOUR_AUTH_TOKEN" http://localhost:8000/api/integrations
```

## 8. Run tests

Tests use SQLite + fakeredis — no running services required:

```bash
cd backend
uv sync
uv run pytest
```

Lint / type-check:

```bash
uv run ruff check .
uv run mypy app
```

Optional migration test against a real TimescaleDB (uses a **separate**
throwaway database):

```bash
export TEST_DATABASE_URL=postgresql://crypto_user:crypto_password@localhost:5432/crypto_terminal_test
uv run pytest tests/test_migrations.py
```

## 9. Managing provider API keys

Add keys through the API (they are Fernet-encrypted in the database and only
ever returned masked):

```bash
curl -X POST http://localhost:8000/api/integrations/coingecko/key \
  -H "Authorization: Bearer $YOUR_AUTH_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"key": "<your CoinGecko key>"}'

curl -X POST http://localhost:8000/api/integrations/coingecko/test \
  -H "Authorization: Bearer $YOUR_AUTH_TOKEN"
```

## Troubleshooting

**Backend refuses to start: "AUTH_TOKEN must be set..."**
You skipped step 3, or the token is under 32 characters. Generate and set it.

**"SECRET_ENCRYPTION_KEY is not a valid Fernet key"**
The key must be the exact output of `Fernet.generate_key()` (44-char
base64). Do not invent one by hand.

**Migration fails on `CREATE EXTENSION timescaledb`**
You are running plain PostgreSQL. Use the pinned image from
docker-compose.yml (`timescale/timescaledb:2.17.2-pg16`). If you switched
images on an existing volume, reset it (see below).

**Port already in use (5432 / 6379 / 8000)**
Another local Postgres/Redis/app is running. Stop it, or change the host
port in docker-compose.yml (left side of the mapping).

**401 Unauthorized on every request**
Send `Authorization: Bearer <AUTH_TOKEN>` with the exact token from `.env`.
Note: `AUTH_ENABLED=false` only works when `APP_ENV=development`.

**"connection refused" to Postgres/Redis when running the backend outside Docker**
Your `.env` points at `localhost` — make sure `docker compose up -d postgres
redis` is running, or adjust `DATABASE_URL`/`REDIS_URL`.

**Wrong database state / want a clean slate**

```bash
docker compose down -v      # WARNING: deletes the pgdata volume
docker compose up -d postgres redis
docker compose --profile tools run --rm migrate
```

**Changed SECRET_ENCRYPTION_KEY after saving keys**
Stored provider keys can no longer be decrypted. Delete and re-add them via
`DELETE /api/integrations/{provider}/key` + `POST .../key`.
