"""The reported symptom."""

def test_a_redelivered_job_sends_one_message(rig, caplog):
    rig.order(14)
    rig.send(14, "6.20")
    rig.send(14, "6.20")
    rig.run()
    sent = [r for r in caplog.records if r.getMessage().startswith("email to=")]
    assert len(sent) == 1
