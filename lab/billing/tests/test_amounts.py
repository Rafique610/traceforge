"""How a month of quantities becomes money (CONTRACT.md: Money, Schemes, Invoice)."""

from decimal import Decimal

import pytest
from billing.invoicing.lines import priced_lines
from billing.plans import Charge, Plan
from billing.schemes import UnknownScheme

TIERS = [{"up_to": 10, "unit": "1.00"}, {"up_to": 20, "unit": "0.50"}, {"unit": "0.10"}]


def _amount(kind, qty, tiers=TIERS):
    plan = Plan(charges=[Charge(meter="m", scheme=kind, tiers=tiers)])
    return priced_lines(plan, {"m": qty})[0].amt


@pytest.mark.parametrize(
    ("qty", "expected"),
    [(0, "0.00"), (10, "10.00"), (11, "10.50"), (20, "15.00"), (25, "15.50")],
)
def test_stepped_tiers_charge_each_slice_at_its_own_rate(qty, expected):
    assert _amount("graduated", qty) == Decimal(expected)


@pytest.mark.parametrize(
    ("qty", "expected"), [(10, "10.00"), (11, "5.50"), (20, "10.00"), (25, "2.50")]
)
def test_the_tier_the_total_lands_in_covers_every_unit(qty, expected):
    assert _amount("volume", qty) == Decimal(expected)


def test_half_a_cent_rounds_upward():
    assert _amount("flat", 5, [{"unit": "0.001"}]) == Decimal("0.01")


def test_a_fee_line_comes_first_and_idle_meters_are_listed():
    plan = Plan(
        base_fee=Decimal("5"),
        charges=[Charge(meter="seats", scheme="flat", tiers=[{"unit": "12"}])],
    )
    rows = priced_lines(plan, {})
    assert [(r.label, r.qty, r.amt) for r in rows] == [
        ("base fee", 1, Decimal("5.00")),
        ("seats", 0, Decimal("0.00")),
    ]


def test_an_unknown_pricing_method_is_refused():
    with pytest.raises(UnknownScheme):
        _amount("mystery", 1)
