"""The reported symptom."""

def test_a_confirmed_order_sends_its_message(rig, caplog):
    rig.order(48)
    rig.send(48, "15.90")
    rig.run()
    assert rig.status(48) == "confirmed"
    assert [r for r in caplog.records if r.getMessage().startswith("email to=")]
