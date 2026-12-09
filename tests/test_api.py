from datetime import datetime, timedelta, timezone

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


def add_transfer(db, customer_id, recipient_id, status, created_at=None):
    """Insert a USD 100.00 transfer (fee 3.00) with the given status and return its id.

    The API only creates PENDING transfers, so this is how a test gets a PAID or FAILED one.
    `created_at` is now unless a test passes a time, to control the order of a list.
    """
    if created_at is None:
        created_at = datetime.now(timezone.utc)
    row = db.execute(
        """
        INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at)
        VALUES (%s, %s, 100.00, 3.00, 103.00, %s, %s)
        RETURNING id
        """,
        (customer_id, recipient_id, status, created_at),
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


# GET /customers/<id>/transfers


def test_list_customer_transfers_newest_first(client, db):
    customer_id = add_customer(db, "sender@example.com")
    recipient_id = add_recipient(db, customer_id)
    noon = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    # Inserted out of time order, so neither id order matches the expected order.
    middle_id = add_transfer(db, customer_id, recipient_id, "PAID", noon - timedelta(hours=1))
    newest_id = add_transfer(db, customer_id, recipient_id, "PENDING", noon)
    oldest_id = add_transfer(db, customer_id, recipient_id, "FAILED", noon - timedelta(hours=2))

    response = client.get(f"/customers/{customer_id}/transfers")

    assert response.status_code == 200
    transfers = response.get_json()["transfers"]
    assert [t["id"] for t in transfers] == [newest_id, middle_id, oldest_id]
    # Each item is the same transfer object that GET /transfers/<id> returns.
    assert transfers[0] == client.get(f"/transfers/{newest_id}").get_json()


def test_transfers_with_the_same_created_at_list_the_higher_id_first(client, db):
    customer_id = add_customer(db, "sender@example.com")
    recipient_id = add_recipient(db, customer_id)
    same_time = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    first_id = add_transfer(db, customer_id, recipient_id, "PENDING", same_time)
    second_id = add_transfer(db, customer_id, recipient_id, "PENDING", same_time)

    response = client.get(f"/customers/{customer_id}/transfers")

    assert [t["id"] for t in response.get_json()["transfers"]] == [second_id, first_id]


@pytest.mark.parametrize("status", ["PENDING", "pending"])
def test_list_customer_transfers_by_status(client, db, status):
    customer_id = add_customer(db, "sender@example.com")
    recipient_id = add_recipient(db, customer_id)
    pending_id = add_transfer(db, customer_id, recipient_id, "PENDING")
    add_transfer(db, customer_id, recipient_id, "PAID")
    add_transfer(db, customer_id, recipient_id, "CANCELLED")

    response = client.get(f"/customers/{customer_id}/transfers?status={status}")

    assert response.status_code == 200
    assert [t["id"] for t in response.get_json()["transfers"]] == [pending_id]


@pytest.mark.parametrize("status", ["DONE", ""], ids=["unknown status", "empty"])
def test_list_with_invalid_status_gives_400(client, status):
    # The status is checked before the customer is looked up, so customer 1 doesn't need to exist.
    response = client.get(f"/customers/1/transfers?status={status}")

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "Validation failed",
        "details": {"status": "must be one of PENDING, PAID, FAILED, CANCELLED"},
    }


def test_list_for_unknown_customer_gives_404(client):
    response = client.get("/customers/999999/transfers")

    assert response.status_code == 404
    assert response.get_json() == {"error": "Customer 999999 not found"}


def test_customer_with_no_transfers_gets_an_empty_list(client, db):
    customer_id = add_customer(db, "new.customer@example.com")
    # Someone else's transfer, which must not appear in this customer's list.
    other_customer_id = add_customer(db, "someone.else@example.com")
    other_recipient_id = add_recipient(db, other_customer_id)
    add_transfer(db, other_customer_id, other_recipient_id, "PENDING")

    response = client.get(f"/customers/{customer_id}/transfers")

    assert response.status_code == 200
    assert response.get_json() == {"transfers": []}
