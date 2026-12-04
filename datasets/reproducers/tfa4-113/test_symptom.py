"""The reported symptom."""

def test_the_health_page_names_the_broker_as_down(shop):
    shop.broker.down = True
    parts = shop.http.get("/health").json()
    assert parts["redis"].startswith("down") and parts["db"] == "ok"
