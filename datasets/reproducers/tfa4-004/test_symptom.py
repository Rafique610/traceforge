"""The reported symptom."""

from app.models import Product


def test_summary_title_is_the_first_product_ordered(shop):
    first, second = shop.product("3.00"), shop.product("5.00")
    shop.session.get(Product, first).name = "Grinder"
    shop.session.get(Product, second).name = "Scale"
    shop.session.commit()
    body = {
        "customer_email": "buyer@example.org",
        "items": [{"product_id": first, "quantity": 1}, {"product_id": second, "quantity": 2}],
    }
    order = shop.http.post("/orders", json=body).json()
    assert shop.http.get(f"/orders/{order['id']}/total").json()["headline"] == "Grinder"
