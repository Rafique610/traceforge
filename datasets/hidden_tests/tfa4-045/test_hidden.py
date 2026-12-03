"""Further behaviour the contract promises."""

def test_four_products_keep_catalogue_order(shop):
    ids = [shop.product(p) for p in ("8.80", "7.70", "1.10", "3.30")]
    listed = shop.http.get("/products").json()
    assert [row["id"] for row in listed] == ids


def test_the_first_listed_is_the_first_added(shop):
    first = shop.product("99.00")
    shop.product("0.01")
    assert shop.http.get("/products").json()[0]["id"] == first
