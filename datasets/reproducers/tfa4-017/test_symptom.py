"""The reported symptom."""

def test_a_hopeless_job_is_retried_the_configured_number_of_times(rig, caplog):
    rig.send(61, "2.00")
    rig.run()
    retried = [r for r in caplog.records if r.getMessage().startswith("attempt ")]
    assert len(retried) == 3
