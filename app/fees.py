from decimal import ROUND_HALF_UP, Decimal

FEE_RATE = Decimal("0.03")  # 3%
MINIMUM_FEE = Decimal("2.00")  # USD


def calculate_fee(amount):
    """Return the fee for a transfer of `amount` USD.

    The fee is 3% of the amount, rounded half-up to the cent, and never less
    than USD 2.00. `amount` must be a Decimal: passing a float raises TypeError.
    """
    fee = (amount * FEE_RATE).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if fee < MINIMUM_FEE:
        fee = MINIMUM_FEE
    return fee
