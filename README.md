# taskflow-api
A task management REST API built with Python, FastAPI, PostgreSQL and Podman/Docker Compose.

## Local PostgreSQL with Podman

On macOS, Podman runs containers inside a Linux virtual machine. Start one if you have not created it yet:

```sh
podman machine init
podman machine start
```

The repository includes a Compose file for PostgreSQL. `podman compose` requires a Compose provider (such as `podman-compose`). If you do not have one, install it with Homebrew:

```sh
brew install podman-compose
```

Copy `.env.example` to `.env` for local development, then build and start PostgreSQL:

```sh
cp .env.example .env
podman compose up -d --build db
podman compose ps
```

PostgreSQL is available on `localhost:5432`. Compose uses `LOCAL_POSTGRES_DB`, `LOCAL_POSTGRES_USER`, and `LOCAL_POSTGRES_PASSWORD` (defaulting to the local `taskflow` credentials), separate from any hosted database `POSTGRES_*` settings. The database port is bound to localhost, and data persists in the `postgres_data` volume.

Add your Supabase project URL to `.env` as `SUPABASE_URL`, apply migrations, then start the API:

```sh
podman compose run --rm api alembic upgrade head
podman compose up --build -d api
```

The API is available at `http://localhost:8000`; `/health` is a liveness check and `/ready` checks database connectivity. Tasks are stored in PostgreSQL and scoped to the Supabase user in the bearer token. Set `SUPABASE_URL` in `.env` before using task endpoints; `SUPABASE_JWKS_URL` is optional.

Stop the containers without deleting database data with `podman compose down`. To delete the database and its stored data, run `podman compose down -v`.

## Database migrations

For local development outside containers, install dependencies and apply migrations while PostgreSQL is running:

```sh
pip install -r requirements.txt
alembic upgrade head
```

Use `alembic current` to check the applied revision. If the task table is empty, the task-owner migration runs with:

```sh
alembic upgrade head
```

If existing tasks need the owner migration, first identify the Supabase user's UUID who should own those rows, then run:

```sh
alembic -x owner_uuid=YOUR_SUPABASE_USER_UUID upgrade head
```

The migration intentionally fails rather than assigning existing tasks to a made-up owner. Create a migration when the SQLAlchemy models change:

```sh
alembic revision --autogenerate -m "describe the schema change"
alembic upgrade head
```

Run migrations once as a release/deployment step before starting new API instances. Do not have every API worker independently run migrations at startup.

## Deployment configuration

The Compose setup is for local development. For production, build the included Dockerfile and deploy the API image with a managed PostgreSQL database. Set `ENVIRONMENT=production`, `DEBUG=false`, `SUPABASE_URL`, and provide `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and a strong `POSTGRES_PASSWORD` through the platform's secret/configuration manager. Production settings reject debug mode, localhost database hosts, and the local development password. Do not use the example credentials or commit `.env`.

The API container runs as a non-root user and has a `/ready` health check. `requirements.txt` pins runtime dependencies; install `requirements-dev.txt` to run the test suite with `pytest`.

Every task endpoint requires a valid Supabase access token. The task owner is taken from the verified token subject; clients cannot choose or change `user_id` in task request bodies.
