"""Further behaviour the contract promises."""

def test_six_failures_leave_the_order_pending(rig):
    rig.order(61)
    rig.send(61, "6.10")
    rig.run(failing_commits=6)
    assert rig.status(61) == "pending"


def test_the_give_up_message_names_three_retries(rig, caplog):
    rig.order(62)
    rig.send(62, "6.20")
    rig.run(failing_commits=9)
    assert "failed after 3 retries" in caplog.text
