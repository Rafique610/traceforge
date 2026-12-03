"""The reported symptom."""

def test_a_brief_relay_hiccup_is_retried(desk):
    who = desk.account()
    desk.act(desk.invoice(who)["id"], "issue")
    desk.later(20)
    desk.relay_failures = 1
    reply = desk.http.post("/dunning/run")
    assert reply.status_code == 200 and reply.json()["sent"] == 1
