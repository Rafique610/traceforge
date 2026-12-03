"""The reported symptom."""

import app.db


def test_a_newly_listed_code_is_accepted(shop, monkeypatch):
    monkeypatch.setenv("COUPON_CODES", "WELCOME10=10, SPRING15=15")
    app.db.get_settings.cache_clear()
    order = shop.order(shop.product("30.00"), 1).json()
    reply = shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": "SPRING15"})
    assert reply.status_code == 200
