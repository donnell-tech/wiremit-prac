from decimal import Decimal

import pytest

from app.fees import calculate_fee


@pytest.mark.parametrize(
    "amount, expected_fee",
    [
        ("10.00", "2.00"),  # from the brief
        ("50.00", "2.00"),  # from the brief
        ("66.67", "2.00"),  # from the brief: 3% is 2.0001
        ("100.00", "3.00"),  # from the brief
        ("1000.00", "30.00"),  # from the brief
        ("66.83", "2.00"),  # 3% is 2.0049: just below where the minimum stops applying
        ("66.84", "2.01"),  # 3% is 2.0052: just above it
        ("83.50", "2.51"),  # 3% is 2.505: half-up gives 2.51; float round() gives 2.50
    ],
)
def test_fee(amount, expected_fee):
    assert calculate_fee(Decimal(amount)) == Decimal(expected_fee)


def test_fee_is_a_decimal_with_two_decimal_places():
    fee = calculate_fee(Decimal("100.00"))
    assert isinstance(fee, Decimal)
    assert fee.as_tuple().exponent == -2
