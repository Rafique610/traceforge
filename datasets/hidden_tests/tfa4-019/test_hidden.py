"""Further behaviour the contract promises."""

import app.db


def _reduction(shop, monkeypatch, listed, typed):
    monkeypatch.setenv("COUPON_CODES", listed)
    app.db.get_settings.cache_clear()
    order = shop.order(shop.product("16.00"), 1).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": typed}).json()


def test_spaces_on_both_sides_of_a_listed_code(shop, monkeypatch):
    body = _reduction(shop, monkeypatch, "STAFF50=50,  AUTUMN25 =25", "AUTUMN25")
    assert body["discount_pct"] == 25


def test_a_spaced_list_still_folds_small_letters(shop, monkeypatch):
    body = _reduction(shop, monkeypatch, "WELCOME10=10, BULK20=20", "bulk20")
    assert body["discount_pct"] == 20
