"""The reported symptom."""

def test_the_health_page_is_green(shop):
    parts = shop.http.get("/health").json()
    assert parts["db"] == "ok" and parts["redis"] == "ok"
