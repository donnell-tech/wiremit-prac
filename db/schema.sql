-- Tables for the transfers service.
-- Must run cleanly on an empty database: Docker loads it on first start, and the tests load it too.
-- There is no ON DELETE CASCADE: deleting a customer who has transfers fails instead of erasing them.

CREATE TABLE customers (
    id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name  TEXT        NOT NULL,
    email      TEXT        NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE recipients (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT      NOT NULL REFERENCES customers (id),
    full_name   TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- id is already unique on its own. Declaring the pair unique as well is what
    -- lets transfers reference (id, customer_id) together, see transfers_recipient_fkey.
    UNIQUE (id, customer_id)
);

CREATE TABLE transfers (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT        NOT NULL REFERENCES customers (id),
    recipient_id BIGINT        NOT NULL,
    amount       NUMERIC(12,2) NOT NULL,
    fee          NUMERIC(12,2) NOT NULL,
    total        NUMERIC(12,2) NOT NULL,
    status       TEXT          NOT NULL DEFAULT 'PENDING',
    created_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT transfers_amount_check CHECK (amount BETWEEN 10 AND 1000),
    CONSTRAINT transfers_fee_check    CHECK (fee >= 0),
    CONSTRAINT transfers_total_check  CHECK (total = amount + fee),
    CONSTRAINT transfers_status_check
        CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),

    -- The recipient must be one of this customer's saved recipients. Checking the
    -- pair, not just recipient_id, means the database itself refuses a transfer
    -- to a recipient that belongs to someone else.
    CONSTRAINT transfers_recipient_fkey
        FOREIGN KEY (recipient_id, customer_id) REFERENCES recipients (id, customer_id)
);

-- A customer's transfers, newest first (GET /customers/<id>/transfers).
CREATE INDEX transfers_customer_created_idx ON transfers (customer_id, created_at DESC);

-- Holds only PENDING rows, so it stays small. Serves query (a): PENDING older than 1 hour.
CREATE INDEX transfers_pending_created_idx ON transfers (created_at) WHERE status = 'PENDING';
