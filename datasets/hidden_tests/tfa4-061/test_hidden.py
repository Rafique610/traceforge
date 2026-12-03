"""Further behaviour the contract promises."""

import json


def test_a_single_team_seat_costs_twelve(desk):
    who = desk.account("team")
    desk.use(who, 1, meter="seats")
    assert desk.line(desk.invoice(who), "seats")["amt"] == "12.00"


def test_a_custom_same_rate_charge_counts_every_unit(desk):
    card = {"pro": {"base_fee": "0", "charges": [
        {"meter": "seats", "scheme": "flat", "tiers": [{"unit": "2.50"}]}]}}
    desk.configure({"BILLING_PLANS": json.dumps(card)})
    who = desk.account("pro")
    desk.use(who, 4, meter="seats")
    assert desk.line(desk.invoice(who), "seats")["amt"] == "10.00"
