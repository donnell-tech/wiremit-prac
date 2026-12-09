# The colleague's original function, ported exactly as written, bugs included.
# tests/test_fees.py shows it failing; the next commit fixes it.
def calculate_fee(amount):
    fee = amount * 0.3
    if fee < 2:
        fee == 2
    return round(fee)
