"""The reported symptom."""

def test_an_unreadable_job_reaches_the_monitored_list(rig):
    rig.send_raw("not json")
    rig.run()
    assert rig.listed("orders:confirm:dead") == ["not json"]
