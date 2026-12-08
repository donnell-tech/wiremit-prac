-- Reporting queries. Run them with:
--   docker compose exec -T db psql -U wiremit -d wiremit -a -f /db/queries.sql
-- -a echoes each query before its result, so the comment above a query labels its output.

-- (a) PENDING transfers older than 1 hour, oldest first
SELECT t.id,
       t.created_at,
       c.full_name AS customer,
       r.full_name AS recipient,
       t.amount,
       t.fee,
       t.total
FROM transfers t
JOIN customers c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < now() - interval '1 hour'
ORDER BY t.created_at, t.id;

-- (b) Total amount and fees per customer this month, highest total first.
-- Counts PAID transfers only: that is the money that actually moved.
-- "This month" starts at midnight on the 1st, Harare time.
SELECT c.id AS customer_id,
       c.full_name AS customer,
       COUNT(*) AS paid_transfers,
       SUM(t.amount) AS total_amount,
       SUM(t.fee) AS total_fees
FROM transfers t
JOIN customers c ON c.id = t.customer_id
WHERE t.status = 'PAID'
  AND t.created_at >= date_trunc('month', now(), 'Africa/Harare')
GROUP BY c.id, c.full_name
ORDER BY total_amount DESC, c.id;

-- (c) Customers who have never sent a transfer.
-- NOT EXISTS rather than NOT IN: if the NOT IN list ever contains a NULL, it matches no rows at all.
SELECT c.id,
       c.full_name,
       c.email
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM transfers t
    WHERE t.customer_id = c.id
)
ORDER BY c.id;
