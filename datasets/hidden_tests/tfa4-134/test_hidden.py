"""Further behaviour the contract promises."""

from decimal import Decimal

from app.pricing import line_total, money


def test_half_a_cent_goes_up():
    assert money(Decimal("2.345")) == Decimal("2.35")


def test_a_line_of_thirds_rounds_to_the_nearest_cent():
    assert line_total(Decimal("0.335"), 3) == Decimal("1.01")
