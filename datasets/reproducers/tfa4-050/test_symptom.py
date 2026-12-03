"""The reported symptom."""

def test_a_job_that_keeps_failing_is_kept_for_inspection(rig):
    rig.send(73, "8.10")
    rig.run()
    parked = next((v for k, v in rig.broker.lists.items() if k.endswith("dead")), [])
    assert len(parked) == 1
