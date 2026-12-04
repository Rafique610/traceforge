"""Further behaviour the contract promises."""

def test_a_quote_reads_the_usual_variables(shop):
    order = shop.order(shop.product("15.00"), 2).json()
    assert shop.http.get(f"/orders/{order['id']}/quote").status_code == 200


def test_the_reorder_report_answers(shop):
    assert shop.http.get("/products/low-stock").status_code == 200
