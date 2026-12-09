from decimal import Decimal, InvalidOperation

MIN_AMOUNT = Decimal("10.00")
MAX_AMOUNT = Decimal("1000.00")
# The same four values as the CHECK constraint on transfers.status in db/schema.sql.
STATUSES = ("PENDING", "PAID", "FAILED", "CANCELLED")


def validate_new_transfer(body):
    """Check the JSON object sent to POST /transfers.

    Returns (values, errors). `errors` maps each bad field to a message and
    covers every field, so the client can fix them all in one go. When `errors`
    is empty, `values` holds customer_id, recipient_id and amount (a Decimal).
    """
    errors = {}

    customer_id = body.get("customerId")
    error = check_id(customer_id)
    if error:
        errors["customerId"] = error

    recipient_id = body.get("recipientId")
    error = check_id(recipient_id)
    if error:
        errors["recipientId"] = error

    amount, error = parse_amount(body.get("amount"))
    if error:
        errors["amount"] = error

    values = {"customer_id": customer_id, "recipient_id": recipient_id, "amount": amount}
    return values, errors


def check_id(value):
    """Return an error message if `value` is not a positive JSON integer, otherwise None."""
    if value is None:
        return "is required"
    # True and False are ints in Python (True == 1), so booleans must be ruled out by name.
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return "must be a positive integer"
    return None


def parse_amount(value):
    """Turn the JSON `amount` into a Decimal.

    Returns (amount, None) if it is valid, otherwise (None, an error message).
    """
    if value is None:
        return None, "is required"
    # A JSON number or a numeric string. Booleans are ints in Python, so rule them out by name.
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None, "must be a number"
    try:
        # str() first: Decimal(0.1) would copy the float's binary error
        # (0.1000000000000000055511...), while Decimal("0.1") is exactly 0.1.
        amount = Decimal(str(value))
    except InvalidOperation:
        return None, "must be a number"
    # Python's JSON parser accepts NaN and Infinity. Check this before the comparisons
    # below: comparing a NaN Decimal raises an exception.
    if not amount.is_finite():
        return None, "must be a number"
    # The exponent counts decimal places: 10.001 is stored as 10001 with exponent -3.
    if amount.as_tuple().exponent < -2:
        return None, "must have at most 2 decimal places"
    if amount < MIN_AMOUNT or amount > MAX_AMOUNT:
        return None, "must be between 10.00 and 1000.00"
    return amount, None


def parse_status(value):
    """Turn the ?status= filter into one of the four statuses, ignoring case.

    Returns (status, None) if it is valid, otherwise (None, an error message).
    """
    status = value.upper()
    if status not in STATUSES:
        return None, "must be one of " + ", ".join(STATUSES)
    return status, None
