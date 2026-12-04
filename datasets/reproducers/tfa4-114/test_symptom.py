"""The reported symptom."""

def test_the_worker_state_cannot_be_read(shop):
    shop.broker.down = True
    assert shop.http.get("/health").json()["worker"] == "unknown"
