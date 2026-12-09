from datetime import datetime

import pytest

from app import create_app


def test_health_ok_when_database_is_up(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_health_503_when_database_is_down():
    # Point the app at a port where nothing listens, instead of mocking the database.
    # 127.0.0.1, not localhost: on Windows each refused address takes about 2 seconds,
    # and localhost would try two of them (::1, then 127.0.0.1).
    app = create_app({"TESTING": True, "DB_HOST": "127.0.0.1", "DB_PORT": 1})

    response = app.test_client().get("/health")

    assert response.status_code == 503
    assert response.get_json() == {"status": "error", "error": "Database unreachable"}


def test_unknown_url_gives_json_404(client):
    response = client.get("/nope")

    assert response.status_code == 404
    assert response.get_json() == {"error": "Not found"}


def test_wrong_method_gives_json_405(client):
    response = client.post("/health")

    assert response.status_code == 405
    assert response.get_json() == {"error": "Method not allowed"}
    assert "GET" in response.headers["Allow"]


# Helpers that put rows straight into the test database.


def add_customer(db, email):
    """Insert a customer and return its id."""
    row = db.execute(
        "INSERT INTO customers (full_name, email) VALUES ('Test Customer', %s) RETURNING id",
        (email,),
    ).fetchone()
    return row[0]


def add_recipient(db, customer_id):
    """Insert a recipient saved by `customer_id` and return its id."""
    row = db.execute(
        "INSERT INTO recipients (customer_id, full_name) VALUES (%s, 'Test Recipient') RETURNING id",
        (customer_id,),
    ).fetchone()
    return row[0]


def add_transfer(db, customer_id, recipient_id, status):
    """Insert a USD 100.00 transfer (fee 3.00) with the given status and return its id.

    The API only creates PENDING transfers, so this is how a test gets a PAID or FAILED one.
    """
    row = db.execute(
        """
        INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
        VALUES (%s, %s, 100.00, 3.00, 103.00, %s)
        RETURNING id
        """,
        (customer_id, recipient_id, status),
    ).fetchone()
    return row[0]


# POST /transfers and GET /transfers/<id>: the happy path.


def test_create_transfer_then_fetch_it(client, db):
    customer_id = add_customer(db, "sender@example.com")
    recipient_id = add_recipient(db, customer_id)

    response = client.post(
        "/transfers", json={"customerId": customer_id, "recipientId": recipient_id, "amount": 100}
    )

    assert response.status_code == 201
    transfer = response.get_json()
    assert transfer["customerId"] == customer_id
    assert transfer["recipientId"] == recipient_id
    assert transfer["amount"] == "100.00"
    assert transfer["fee"] == "3.00"
    assert transfer["total"] == "103.00"
    assert transfer["status"] == "PENDING"
    # An ISO 8601 timestamp with a time zone. fromisoformat() raises on anything else.
    assert datetime.fromisoformat(transfer["createdAt"]).tzinfo is not None

    response = client.get(f"/transfers/{transfer['id']}")

    assert response.status_code == 200
    assert response.get_json() == transfer


@pytest.mark.parametrize(
    "amount, fee, total",
    [
        (10.00, "2.00", "12.00"),  # the smallest amount allowed
        (1000.00, "30.00", "1030.00"),  # the largest amount allowed
        ("83.50", "2.51", "86.01"),  # a numeric string works too
    ],
)
def test_accepted_amounts(client, db, amount, fee, total):
    customer_id = add_customer(db, "sender@example.com")
    recipient_id = add_recipient(db, customer_id)

    response = client.post(
        "/transfers", json={"customerId": customer_id, "recipientId": recipient_id, "amount": amount}
    )

    assert response.status_code == 201
    transfer = response.get_json()
    assert transfer["fee"] == fee
    assert transfer["total"] == total


# POST /transfers: bad requests. Validation runs before any database lookup,
# so in these tests customer 1 and recipient 1 don't need to exist.


def test_no_body_gives_400(client):
    response = client.post("/transfers")

    assert response.status_code == 400
    assert response.get_json() == {"error": "Request body must be a JSON object"}


@pytest.mark.parametrize("data", ["this is not JSON", "[1, 2, 3]"], ids=["not JSON", "a list"])
def test_body_that_is_not_a_json_object_gives_400(client, data):
    response = client.post("/transfers", data=data, content_type="application/json")

    assert response.status_code == 400
    assert response.get_json() == {"error": "Request body must be a JSON object"}


@pytest.mark.parametrize("field", ["customerId", "recipientId", "amount"])
def test_missing_field_gives_400(client, field):
    body = {"customerId": 1, "recipientId": 1, "amount": 100}
    del body[field]

    response = client.post("/transfers", json=body)

    assert response.status_code == 400
    assert response.get_json() == {"error": "Validation failed", "details": {field: "is required"}}


@pytest.mark.parametrize(
    "field, value, message",
    [
        ("amount", 9.99, "must be between 10.00 and 1000.00"),
        ("amount", 1000.01, "must be between 10.00 and 1000.00"),
        ("amount", 10.001, "must have at most 2 decimal places"),
        ("amount", "abc", "must be a number"),
        ("customerId", True, "must be a positive integer"),  # True is an int in Python
        ("customerId", "1", "must be a positive integer"),  # a string, even a numeric one
    ],
)
def test_invalid_field_gives_400(client, field, value, message):
    body = {"customerId": 1, "recipientId": 1, "amount": 100}
    body[field] = value

    response = client.post("/transfers", json=body)

    assert response.status_code == 400
    assert response.get_json() == {"error": "Validation failed", "details": {field: message}}


def test_amount_nan_gives_400(client):
    # NaN is not valid JSON, but Python's JSON parser accepts it, so the app must reject it.
    data = '{"customerId": 1, "recipientId": 1, "amount": NaN}'

    response = client.post("/transfers", data=data, content_type="application/json")

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "Validation failed",
        "details": {"amount": "must be a number"},
    }


def test_every_invalid_field_is_reported_at_once(client):
    response = client.post("/transfers", json={"customerId": True, "recipientId": "1", "amount": 5})

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "Validation failed",
        "details": {
            "customerId": "must be a positive integer",
            "recipientId": "must be a positive integer",
            "amount": "must be between 10.00 and 1000.00",
        },
    }


def test_unknown_customer_gives_400(client):
    response = client.post("/transfers", json={"customerId": 99, "recipientId": 1, "amount": 100})

    assert response.status_code == 400
    assert response.get_json() == {"error": "Customer 99 does not exist"}


def test_another_customers_recipient_gives_400(client, db):
    customer_id = add_customer(db, "sender@example.com")
    other_customer_id = add_customer(db, "someone.else@example.com")
    others_recipient_id = add_recipient(db, other_customer_id)

    response = client.post(
        "/transfers",
        json={"customerId": customer_id, "recipientId": others_recipient_id, "amount": 100},
    )

    assert response.status_code == 400
    # The same message as for a recipient that doesn't exist: it doesn't reveal the owner.
    assert response.get_json() == {
        "error": f"Recipient {others_recipient_id} not found for customer {customer_id}"
    }


# GET /transfers/<id>: not found.


def test_get_missing_transfer_gives_json_404(client):
    response = client.get("/transfers/999999")

    assert response.status_code == 404
    assert response.get_json() == {"error": "Transfer 999999 not found"}


# PATCH /transfers/<id>/cancel


def test_cancel_pending_transfer(client, db):
    customer_id = add_customer(db, "sender@example.com")
    recipient_id = add_recipient(db, customer_id)
    created = client.post(
        "/transfers", json={"customerId": customer_id, "recipientId": recipient_id, "amount": 100}
    ).get_json()

    response = client.patch(f"/transfers/{created['id']}/cancel")

    assert response.status_code == 200
    # The same transfer as before, with only its status changed.
    assert response.get_json() == {**created, "status": "CANCELLED"}
    # The change was saved, not just reported.
    assert client.get(f"/transfers/{created['id']}").get_json()["status"] == "CANCELLED"


def test_cancel_twice_gives_409(client, db):
    customer_id = add_customer(db, "sender@example.com")
    recipient_id = add_recipient(db, customer_id)
    transfer_id = add_transfer(db, customer_id, recipient_id, "PENDING")
    first = client.patch(f"/transfers/{transfer_id}/cancel")
    assert first.status_code == 200

    response = client.patch(f"/transfers/{transfer_id}/cancel")

    assert response.status_code == 409
    assert response.get_json() == {
        "error": f"Transfer {transfer_id} is CANCELLED; only PENDING transfers can be cancelled"
    }


@pytest.mark.parametrize("status", ["PAID", "FAILED"])
def test_cancel_transfer_that_is_not_pending_gives_409(client, db, status):
    customer_id = add_customer(db, "sender@example.com")
    recipient_id = add_recipient(db, customer_id)
    transfer_id = add_transfer(db, customer_id, recipient_id, status)

    response = client.patch(f"/transfers/{transfer_id}/cancel")

    assert response.status_code == 409
    assert response.get_json() == {
        "error": f"Transfer {transfer_id} is {status}; only PENDING transfers can be cancelled"
    }
    # A refused cancel changes nothing.
    assert client.get(f"/transfers/{transfer_id}").get_json()["status"] == status


def test_cancel_missing_transfer_gives_404(client):
    response = client.patch("/transfers/999999/cancel")

    assert response.status_code == 404
    assert response.get_json() == {"error": "Transfer 999999 not found"}
