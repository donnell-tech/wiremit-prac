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

## What I'd do next
