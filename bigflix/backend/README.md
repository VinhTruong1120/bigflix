# BigFlix backend — Task 1

Python 3.13; run commands from `bigflix/backend`:

```sh
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt
export DATABASE_URL='postgresql+psycopg://bigflix:bigflix@127.0.0.1:54329/bigflix_test'
.venv/bin/alembic upgrade head
# Set ADMIN_USERNAME and ADMIN_PASSWORD in your shell before seeding.
.venv/bin/python -m scripts.seed
.venv/bin/pytest -q
./scripts/export_openapi.sh
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Settings read process environment only. Local DATA_DIR defaults to
`../../bigdata/data/processed`, relative to the working directory. Compose sets
`/data` and mounts the source read-only. Seed runs in one transaction and upserts
catalog, genre links, ALS similarities and metrics. Existing posters are preserved;
the configured admin is promoted and its password is synchronized with the supplied
environment. Tests generate an ephemeral admin password without printing it.

Compose has only db and backend. Set POSTGRES_PASSWORD and DATABASE_URL (with host
`db`, port `5432`, matching credentials) in the environment before starting it;
backend also receives `bigflix/.env` via env_file. Fill the names in `.env.example`
with your own values; do not export empty optional settings. Startup applies
migrations; seeding is an explicit command after startup.

For validation without reading `.env`:

```sh
POSTGRES_PASSWORD=validation-only \
DATABASE_URL=postgresql+psycopg://bigflix:validation-only@db:5432/bigflix \
docker compose --env-file /dev/null -f bigflix/docker-compose.yml \
  -f bigflix/backend/compose.validation.yml config -q
```

Run that validation command from the repository root. The override clears env_file
for validation only. Docker build and runtime still need review on a Docker host.

All business routes are intentional 501 stubs. SSE success schemas describe event
data under `text/event-stream`; streaming, auth and cluster clients belong to later
tasks. Empty services/repositories/security/deps/kafka_io files reserve those paths.
