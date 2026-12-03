"""Further behaviour the contract promises."""

from datetime import date

import app.db
from app import coupons


def test_an_early_spring_end_date_reads_as_written(shop):
    assert coupons.valid_until("2031-04-09") == date(2031, 4, 9)


def test_a_configured_mid_month_end_date_works(shop, monkeypatch):
    monkeypatch.setenv("COUPONS_VALID_UNTIL", "2030-01-15")
    app.db.get_settings.cache_clear()
    order = shop.order(shop.product("9.40"), 1).json()
    body = shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": "BULK20"}).json()
    assert body["discount_pct"] == 20
