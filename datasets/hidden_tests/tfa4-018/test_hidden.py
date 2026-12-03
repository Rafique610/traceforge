"""Further behaviour the contract promises."""

def test_a_list_payload_is_parked_and_work_goes_on(rig):
    rig.order(36)
    rig.send_raw("[17, 18]")
    rig.send(36, "2.25")
    rig.run()
    assert rig.status(36) == "confirmed"


def test_an_object_as_order_number_is_parked(rig):
    rig.send_raw('{"type": "order_confirmation", "order_id": {"n": 9}}')
    rig.run()
    parked = next((v for k, v in rig.broker.lists.items() if k.endswith("dead")), [])
    assert len(parked) == 1
