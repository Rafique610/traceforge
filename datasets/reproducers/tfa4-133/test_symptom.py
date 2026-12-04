"""The reported symptom."""


def test_an_order_that_cannot_be_saved_ends_in_the_failure_list(rig):
    rig.order(41)
    rig.send(41, "9.50")
    rig.run(failing_commits=10)
    assert rig.status(41) == "pending"
    assert len(rig.listed("orders:confirm:dead")) == 1
