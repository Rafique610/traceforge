"""Further behaviour the contract promises."""

def test_an_invoice_for_an_unknown_customer_is_not_found(desk):
    assert desk.http.post("/accounts/777/invoices", json={"period": "2026-11"}).status_code == 404


def test_storage_for_an_unknown_customer_is_not_kept(desk):
    assert desk.use(9090, 12, meter="storage_gb").status_code == 404
