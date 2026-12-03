"""The reported symptom."""

def test_confirmations_are_parked_while_saving_keeps_failing(rig):
    rig.order(5)
    rig.send(5, "7.00")
    rig.run(failing_commits=50)
    assert rig.status(5) == "pending"
    assert len(rig.listed("orders:confirm:dead")) == 1
