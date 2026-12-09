from flask import Blueprint, request
from psycopg.errors import ForeignKeyViolation

from app.db import get_connection
from app.fees import calculate_fee
from app.validation import parse_status, validate_new_transfer

bp = Blueprint("routes", __name__)


@bp.get("/health")
def health():
    # If the database is down, get_connection() raises psycopg.OperationalError
    # and the handler in app/__init__.py answers 503.
    with get_connection() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@bp.post("/transfers")
def create_transfer():
    # silent=True: a missing or malformed body gives None, instead of Flask's own 415 or HTML 400.
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return {"error": "Request body must be a JSON object"}, 400

    values, errors = validate_new_transfer(body)
    if errors:
        return {"error": "Validation failed", "details": errors}, 400

    customer_id = values["customer_id"]
    recipient_id = values["recipient_id"]
    amount = values["amount"]
    fee = calculate_fee(amount)
    total = amount + fee

    with get_connection() as conn:
        customer = conn.execute(
            "SELECT id FROM customers WHERE id = %s", (customer_id,)
        ).fetchone()
        if customer is None:
            return {"error": f"Customer {customer_id} does not exist"}, 400

        # Search only this customer's own recipients. Someone else's recipient gets
        # the same answer as one that doesn't exist, so we reveal nothing about it.
        recipient = conn.execute(
            "SELECT id FROM recipients WHERE id = %s AND customer_id = %s",
            (recipient_id, customer_id),
        ).fetchone()
        if recipient is None:
            return {"error": f"Recipient {recipient_id} not found for customer {customer_id}"}, 400

        try:
            transfer = conn.execute(
                """
                INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status)
                VALUES (%s, %s, %s, %s, %s, 'PENDING')
                RETURNING *
                """,
                (customer_id, recipient_id, amount, fee, total),
            ).fetchone()
        except ForeignKeyViolation:
            # A race: the recipient was deleted between the check above and this insert.
            # A customer can't be deleted while it has recipients, so this message fits both.
            return {"error": f"Recipient {recipient_id} not found for customer {customer_id}"}, 400

    return transfer_to_json(transfer), 201


@bp.get("/transfers/<int:transfer_id>")
def get_transfer(transfer_id):
    with get_connection() as conn:
        transfer = conn.execute(
            "SELECT * FROM transfers WHERE id = %s", (transfer_id,)
        ).fetchone()
    if transfer is None:
        return {"error": f"Transfer {transfer_id} not found"}, 404
    return transfer_to_json(transfer)


@bp.patch("/transfers/<int:transfer_id>/cancel")
def cancel_transfer(transfer_id):
    with get_connection() as conn:
        # One statement both checks the status and changes it. With a SELECT first,
        # the transfer could be paid, or cancelled by another request, between our
        # check and our UPDATE. Here Postgres locks the row while it updates it, so
        # of two requests at once, only one can find the transfer still PENDING.
        transfer = conn.execute(
            """
            UPDATE transfers SET status = 'CANCELLED'
            WHERE id = %s AND status = 'PENDING'
            RETURNING *
            """,
            (transfer_id,),
        ).fetchone()

        if transfer is None:
            # No row changed, so the transfer is missing or not PENDING. Look it up to say which.
            existing = conn.execute(
                "SELECT status FROM transfers WHERE id = %s", (transfer_id,)
            ).fetchone()
            if existing is None:
                return {"error": f"Transfer {transfer_id} not found"}, 404
            status = existing["status"]
            message = f"Transfer {transfer_id} is {status}; only PENDING transfers can be cancelled"
            return {"error": message}, 409

    # Answer only after the with block has committed the UPDATE.
    return transfer_to_json(transfer)


@bp.get("/customers/<int:customer_id>/transfers")
def list_customer_transfers(customer_id):
    # ?status= is optional; None means "every status". Like the body of POST /transfers,
    # it is checked before the database is touched.
    status = None
    if "status" in request.args:
        status, error = parse_status(request.args["status"])
        if error:
            return {"error": "Validation failed", "details": {"status": error}}, 400

    with get_connection() as conn:
        # Without this check, an unknown customer would get 200 and an empty list,
        # the same answer as a real customer who hasn't sent anything yet.
        customer = conn.execute(
            "SELECT id FROM customers WHERE id = %s", (customer_id,)
        ).fetchone()
        if customer is None:
            return {"error": f"Customer {customer_id} not found"}, 404

        # Two complete queries, one per case, so each reads exactly as Postgres runs it.
        # id DESC breaks ties: rows inserted in one transaction share created_at,
        # because now() is the time the transaction started.
        if status is None:
            rows = conn.execute(
                """
                SELECT * FROM transfers
                WHERE customer_id = %s
                ORDER BY created_at DESC, id DESC
                """,
                (customer_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM transfers
                WHERE customer_id = %s AND status = %s
                ORDER BY created_at DESC, id DESC
                """,
                (customer_id, status),
            ).fetchall()

    return {"transfers": [transfer_to_json(row) for row in rows]}


def transfer_to_json(row):
    """Turn a row of the transfers table into the transfer object the API returns."""
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        # Money goes out as strings with 2 decimals ("103.00"), never as floats.
        "amount": str(row["amount"]),
        "fee": str(row["fee"]),
        "total": str(row["total"]),
        "status": row["status"],
        # Flask would write a datetime as an HTTP date ("Wed, 09 Dec 2026 ..."), not ISO 8601.
        "createdAt": row["created_at"].isoformat(),
    }
