"""Further behaviour the contract promises."""

from datetime import date

from app import coupons


def test_the_final_day_still_counts(shop):
    last = date(2027, 3, 31)
    assert coupons.discount_pct("SAVE5", {"SAVE5": 5}, 30, last, last) == 5


def test_the_day_after_is_refused(shop):
    last = date(2027, 6, 30)
    try:
        coupons.discount_pct("SAVE5", {"SAVE5": 5}, 30, last, date(2027, 7, 1))
    except coupons.ExpiredCoupon:
        return
    raise AssertionError("a promotion past its end date was accepted")
