"""The reported symptom."""

def test_the_worker_starts_with_its_usual_variables(rig):
    rig.order(23)
    rig.send(23, "2.30")
    rig.run()
    assert rig.status(23) == "confirmed"
