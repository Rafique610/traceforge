"""The reported symptom."""

from datetime import date

import app.db


def test_a_promotion_still_works_on_its_last_day(shop, monkeypatch):
    monkeypatch.setenv("COUPONS_VALID_UNTIL", date.today().isoformat())
    app.db.get_settings.cache_clear()
    order = shop.order(shop.product("25.00"), 1).json()
    reply = shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": "BULK20"})
    assert reply.status_code == 200
