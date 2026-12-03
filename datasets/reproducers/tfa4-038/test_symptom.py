"""The reported symptom."""

def test_a_job_for_an_unseen_order_is_parked(rig):
    rig.send(81, "7.05")
    rig.run()
    parked = next((v for k, v in rig.broker.lists.items() if k.endswith("dead")), [])
    assert len(parked) == 1
