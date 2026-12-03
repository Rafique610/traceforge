"""Further behaviour the contract promises."""

import app.db


def _ask(shop, monkeypatch, until, typed):
    monkeypatch.setenv("COUPONS_VALID_UNTIL", until)
    app.db.get_settings.cache_clear()
    order = shop.order(shop.product("21.00"), 1).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": typed})


def test_an_ended_promotion_names_the_reason(shop, monkeypatch):
    assert _ask(shop, monkeypatch, "2019-06-30", "STAFF50").json()["detail"] == "coupon expired"


def test_a_truly_unknown_code_is_still_unknown(shop, monkeypatch):
    reply = _ask(shop, monkeypatch, "2098-02-28", "NOPE99")
    assert reply.status_code == 404
