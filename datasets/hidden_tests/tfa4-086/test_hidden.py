"""Further behaviour the contract promises."""

def test_a_healthy_job_is_not_parked(rig):
    rig.order(86)
    rig.send(86, "8.60")
    rig.run()
    assert rig.listed("orders:confirm:dead") == []


def test_one_blip_is_retried(rig):
    rig.order(87)
    rig.send(87, "8.70")
    rig.run(failing_commits=1)
    assert rig.status(87) == "confirmed"
