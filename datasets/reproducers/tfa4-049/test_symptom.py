"""The reported symptom."""

def test_a_hopeless_job_gets_every_configured_try(rig, caplog):
    rig.send(66, "5.05")
    rig.run()
    tries = [r for r in caplog.records if "; retrying in" in r.getMessage()]
    assert len(tries) == 3
