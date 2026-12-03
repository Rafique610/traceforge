"""The reported symptom."""

import app.db


def test_an_ended_promotion_says_it_has_ended(shop, monkeypatch):
    monkeypatch.setenv("COUPONS_VALID_UNTIL", "2020-01-01")
    app.db.get_settings.cache_clear()
    order = shop.order(shop.product("14.00"), 1).json()
    reply = shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": "WELCOME10"})
    assert reply.status_code == 410
