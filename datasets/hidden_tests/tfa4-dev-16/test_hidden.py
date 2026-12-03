"""Further behaviour the contract promises."""

def test_three_blips_are_survived(rig):
    rig.order(31)
    rig.send(31, "5.50")
    rig.run(failing_commits=3)
    assert rig.status(31) == "confirmed"


def test_a_fourth_failure_gives_up(rig):
    rig.order(33)
    rig.send(33, "6.60")
    rig.run(failing_commits=4)
    assert rig.status(33) == "pending"
    assert len(rig.listed("orders:confirm:dead")) == 1
