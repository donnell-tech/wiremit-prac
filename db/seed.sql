-- Sample data for local runs and the demo. The tests never use it.
-- Runs right after schema.sql on an empty database, so ids start at 1.
-- Every timestamp is relative to now(), so the queries find rows on whatever day they run.
-- Fees follow the rule: 3% of the amount, rounded half-up to cents, minimum 2.00.

INSERT INTO customers (full_name, email, created_at) VALUES
    ('Tendai Moyo',    'tendai.moyo@example.com',    now() - interval '90 days'),  -- id 1
    ('Rudo Chikwanha', 'rudo.chikwanha@example.com', now() - interval '90 days'),  -- id 2
    ('Farai Ncube',    'farai.ncube@example.com',    now() - interval '90 days'),  -- id 3
    ('Nyasha Dube',    'nyasha.dube@example.com',    now() - interval '5 days');   -- id 4: no transfers, for query (c)

INSERT INTO recipients (customer_id, full_name, created_at) VALUES
    (1, 'Chipo Moyo',         now() - interval '90 days'),  -- id 1
    (1, 'Tatenda Moyo',       now() - interval '90 days'),  -- id 2
    (2, 'Blessing Chikwanha', now() - interval '90 days'),  -- id 3
    (3, 'Kudzai Ncube',       now() - interval '90 days'),  -- id 4
    (4, 'Simba Dube',         now() - interval '5 days');   -- id 5: saved, never paid

-- Listed oldest first, so ids follow time.
INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    (2, 3,  500.00, 15.00,  515.00, 'PAID',      now() - interval '60 days'),    -- id 1: PAID but old, not in (b)
    (3, 4,  200.00,  6.00,  206.00, 'PAID',      now() - interval '45 days'),    -- id 2: PAID but old, not in (b)
    (1, 1,   75.00,  2.25,   77.25, 'FAILED',    now() - interval '3 days'),     -- id 3
    (2, 3,   10.00,  2.00,   12.00, 'CANCELLED', now() - interval '2 days'),     -- id 4: 3% is 0.30, so the 2.00 minimum applies
    (3, 4,   66.84,  2.01,   68.85, 'PAID',      now() - interval '12 hours'),   -- id 5: 3% is 2.0052, just above the minimum
    (1, 1,   83.50,  2.51,   86.01, 'PAID',      now() - interval '6 hours'),    -- id 6: 3% is 2.505, rounds half-up to 2.51
    (1, 2,  100.00,  3.00,  103.00, 'PENDING',   now() - interval '4 hours'),    -- id 7: in (a)
    (1, 2, 1000.00, 30.00, 1030.00, 'PAID',      now() - interval '3 hours'),    -- id 8: the maximum amount
    (2, 3,  250.00,  7.50,  257.50, 'PENDING',   now() - interval '2 hours'),    -- id 9: in (a)
    (2, 3,  400.00, 12.00,  412.00, 'PAID',      now() - interval '90 minutes'), -- id 10
    (3, 4,  150.00,  4.50,  154.50, 'CANCELLED', now() - interval '30 minutes'), -- id 11
    (3, 4,   50.00,  2.00,   52.00, 'PENDING',   now() - interval '10 minutes'); -- id 12: too recent for (a)
