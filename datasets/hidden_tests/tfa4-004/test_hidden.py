"""Further behaviour the contract promises."""

from app.models import Product


def _named(shop, name):
    pid = shop.product("4.10")
    shop.session.get(Product, pid).name = name
    shop.session.commit()
    return pid


def _title(shop, *pids):
    body = {
        "customer_email": "chef@example.net",
        "items": [{"product_id": p, "quantity": 1} for p in pids],
    }
    oid = shop.http.post("/orders", json=body).json()["id"]
    return shop.http.get(f"/orders/{oid}/total").json()["headline"]


def test_three_products_keep_the_first_as_title(shop):
    pids = [_named(shop, n) for n in ("Kettle", "Filters", "Beans")]
    assert _title(shop, *pids) == "Kettle"


def test_basket_order_not_catalogue_order_decides(shop):
    older, newer = _named(shop, "Dripper"), _named(shop, "Carafe")
    assert _title(shop, newer, older) == "Carafe"
