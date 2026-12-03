"""The reported symptom."""

def test_one_blip_does_not_lose_the_order(rig):
    rig.order(8)
    rig.send(8, "2.00")
    rig.run(failing_commits=1)
    assert rig.status(8) == "confirmed"
