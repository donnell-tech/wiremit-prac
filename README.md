# Transfers service

[![CI](https://github.com/donnell-tech/wiremit-prac/actions/workflows/ci.yml/badge.svg)](https://github.com/donnell-tech/wiremit-prac/actions/workflows/ci.yml)

The first version of a money-transfer service: customers send USD to recipients they have saved. Built with Flask and PostgreSQL.

## Where I focused and why

I focused on the backend: a clear, well-validated API with thorough tests. I have built and run backend tools in production, including a Flask dashboard for a network operations centre, so this is where I am strongest. There are 47 automated tests: 9 for the fee calculation and 38 for the API, which run against a real PostgreSQL database instead of mocks. I kept the Docker and CI setup simple but solid: on every push, CI runs the tests and also builds and starts the whole service.

## Quick start

You need Git and Docker with Compose v2. This starts the database and the API in Docker, with sample data loaded.

```powershell
# PowerShell
git clone https://github.com/donnell-tech/wiremit-prac.git
cd wiremit-prac
Copy-Item .env.example .env
docker compose up -d --build --wait
curl.exe http://localhost:8000/health
```

```bash
# Git Bash, macOS or Linux
git clone https://github.com/donnell-tech/wiremit-prac.git
cd wiremit-prac
cp .env.example .env
docker compose up -d --build --wait
curl http://localhost:8000/health
```

The last command prints `{"status":"ok"}`. In Windows PowerShell, type `curl.exe`: plain `curl` is another name for `Invoke-WebRequest`. If port 5432 is already in use, set `DB_PORT=5433` in `.env` and run `docker compose up -d --build --wait` again. `docker compose down` stops everything and keeps the data.

## API

| Endpoint | Success | Errors |
|---|---|---|
| `GET /health` | 200 `{"status": "ok"}` | 503 |
| `POST /transfers` | 201 + the transfer, PENDING | 400: bad body, unknown customer, or a recipient the customer hasn't saved |
| `GET /transfers/<id>` | 200 + the transfer | 404 |
| `PATCH /transfers/<id>/cancel` | 200 + the transfer, CANCELLED | 404; 409 if it isn't PENDING |
| `GET /customers/<id>/transfers` | 200 `{"transfers": [...]}`, newest first; optional `?status=` | 404 unknown customer; 400 unknown status |

Every response is JSON, errors included, and money is a string with 2 decimals. To create a transfer from customer 1 to their saved recipient 1 in the sample data, run this in Git Bash, macOS or Linux (Windows PowerShell 5.1 strips the quotes inside the JSON before curl sees them):

```bash
curl -X POST http://localhost:8000/transfers \
  -H 'Content-Type: application/json' \
  -d '{"customerId": 1, "recipientId": 1, "amount": 100}'
# 201 {"amount":"100.00","createdAt":"2026-12-09T23:05:45.295504+00:00","customerId":1,"fee":"3.00","id":13,"recipientId":1,"status":"PENDING","total":"103.00"}
```

## Reporting queries

`db/queries.sql` holds three queries: (a) PENDING transfers older than 1 hour, with customer and recipient names, oldest first; (b) total amount and total fees per customer this month, highest total first; (c) customers who have never sent a transfer. Run them in the database container. `-U` and `-d` are `DB_USER` and `DB_NAME` from `.env`, and `-a` prints each query, with the comment that names it, above its result.

```
# PowerShell, macOS or Linux
docker compose exec -T db psql -U wiremit -d wiremit -a -f /db/queries.sql
# Git Bash (MSYS_NO_PATHCONV=1 stops it turning /db/queries.sql into a Windows path)
MSYS_NO_PATHCONV=1 docker compose exec -T db psql -U wiremit -d wiremit -a -f /db/queries.sql
```

With fresh sample data, (a) lists transfers 7 and 9, (b) customers 1, 2 and 3, and (c) customer 4. The sample timestamps are relative to when the database was created, so transfer 12 joins (a) about 50 minutes later. For fresh sample data, run `docker compose down -v`, then `docker compose up -d --build --wait`.

## Running tests

The tests need Python 3.12 or newer and the Docker database from the quick start, which they find through `.env`. With a newer Python, use its version (`py -3.14`); on macOS or Linux, use `python3.12 -m venv .venv` and `.venv/bin/python`.

```powershell
# PowerShell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
docker compose up -d --wait db
.venv\Scripts\python -m pytest
```

```bash
# Git Bash
py -3.12 -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt
docker compose up -d --wait db
.venv/Scripts/python -m pytest
```

`tests/test_fees.py` unit-tests the fee rule without a database. `tests/test_api.py` calls every endpoint through Flask's test client against `wiremit_test`, a separate database the tests create, load from `db/schema.sql` and empty before each test; they refuse to run against a database whose name doesn't end in `_test`. CI runs the tests on every push and pull request, and a second job checks that the quick start works on a clean machine.

## Assumptions

- Sample data lives in `db/seed.sql`. Docker loads it after `db/schema.sql` the first time the database volume is created.
- Query (b) counts PAID transfers only, because that is money that actually moved. It dates them by `created_at`, as there is no `paid_at` column yet.
- "This month" in query (b) starts at midnight on the 1st, Harare time (`Africa/Harare`).
- Query (b) lists only customers who have at least one PAID transfer this month.
- Query (c) counts a transfer of any status as "sent".
- Customers have a name and a unique email; recipients have a name. Nothing else is needed yet.
- The fee is rounded to the cent half-up (2.505 becomes 2.51), then raised to USD 2.00 if it is lower.
- When the database can't be reached, every endpoint answers 503 with the body `/health` uses: `{"status": "error", "error": "Database unreachable"}`.
- All five `DB_*` variables are required: the app refuses to start if one is missing, rather than guess a default.
- `amount` can be a JSON number (`100.5`) or a numeric string (`"100.50"`), with at most 2 decimal places. `customerId` and `recipientId` must be JSON integers: `"1"` and `true` are rejected.
- An invalid `POST /transfers` body gets a single 400 that lists every bad field in `details`, so a client can fix them all at once.
- An unknown customer or recipient in the body gives 400, not 404: the URL `/transfers` exists, and what's wrong is the data sent to it.
- A recipient saved by a different customer gets the same 400 as one that doesn't exist, so the API never reveals other customers' recipients.
- Cancelling a transfer that is already CANCELLED gives 409, the same as PAID or FAILED, and the message names its current status.
- `?status=` on `GET /customers/<id>/transfers` ignores case (`pending` works). Any other value, an empty one included, gives 400 with the same `Validation failed` body as a bad field in `POST /transfers`.
- A bad `?status=` gives 400 even for an unknown customer: as in `POST /transfers`, input is checked before the database is queried.
- `GET /customers/<id>/transfers` returns every matching transfer. There is no pagination yet.
- In Docker the API connects to the database at `db:5432`: the compose service name, and Postgres's port inside Docker. `DB_HOST` and `DB_PORT` in `.env` are only for running the app and the tests on your own machine.
- gunicorn runs with its default of one worker process, which is enough for a first version.
- The CI database credentials are written in the workflow file, not stored as GitHub secrets: that database exists only while the job runs, so they protect nothing.

## One decision I'm proud of

The database itself makes sure a customer can only send money to their own recipients. The `transfers` table has one foreign key on `recipient_id` and `customer_id` together, pointing at the same pair in `recipients`. The API checks this too, but if a bug or a race ever got past the API, the database would still refuse the transfer. In a payments system, I want the most important rules enforced where the money records live.

Everything the brief asked for is done. With more time, I would add:

## What I'd do next

- Idempotency keys on `POST /transfers`, so a client that retries after a timeout can't create the same transfer twice.
- Rules for moving a transfer from PENDING to PAID or FAILED, with a history of every status change.
- Authentication, so customers can only see and change their own transfers.
- Pagination on the transfer list, using "older than this one" (keyset) instead of OFFSET.
- Accept amounts only as strings, so no amount ever passes through a float.
- A migrations tool instead of loading `schema.sql` at start-up, and a connection pool instead of one connection per request.

## Time spent

About five and half hours on the practical itself: planning, coding, reviewing and testing. Separately, about six hours went on installing WSL and Docker on my laptop for the first time, including slow image downloads.

## How I used AI

I planned the work in small steps with Claude, then used Claude Code to draft each step: assisting me to code, the tests and the first draft of this README. I read every change, ran the tests and checks myself, and reviewed each step before it was committed. I can explain how every part works.
