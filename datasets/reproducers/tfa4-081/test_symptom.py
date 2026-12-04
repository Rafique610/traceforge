"""The reported symptom."""

def test_a_job_failing_four_times_is_parked(rig):
    rig.order(18)
    rig.send(18, "1.80")
    rig.run(failing_commits=4)
    assert len(rig.listed("orders:confirm:dead")) == 1
