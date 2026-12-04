"""The reported symptom."""

def test_both_confirmations_are_parked(rig):
    for number in (35, 36):
        rig.order(number)
        rig.send(number, "3.50")
    rig.run(failing_commits=50)
    assert len(rig.listed("orders:confirm:dead")) == 2
