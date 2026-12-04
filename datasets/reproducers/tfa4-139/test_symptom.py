"""The reported symptom."""


def test_an_existing_order_is_confirmed(rig):
    rig.order(12)
    rig.send(12, "5.00")
    rig.run()
    assert rig.status(12) == "confirmed"
