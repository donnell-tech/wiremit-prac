# Transfers service

The first version of a money-transfer service: customers send USD to recipients they have saved. Built with Flask and PostgreSQL.

## Quick start

## Running tests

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

## What I'd do next
