"""The reported symptom."""

def test_one_bad_payload_does_not_stop_the_queue(rig):
    rig.order(23)
    rig.send_raw('{"type": "order_confirmation", "order_id": null}')
    rig.send(23, "4.40")
    rig.run()
    assert rig.status(23) == "confirmed"
