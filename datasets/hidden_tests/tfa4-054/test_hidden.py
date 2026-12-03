"""Further behaviour the contract promises."""

def _mail(caplog):
    return next(r.getMessage() for r in caplog.records if r.getMessage().startswith("email "))


def test_the_record_starts_with_the_address(rig, caplog):
    rig.order(71)
    rig.send(71, "7.10")
    rig.run()
    assert _mail(caplog).split(" body=")[0] == "email to=buyer@example.org"


def test_the_record_ends_with_the_message(rig, caplog):
    rig.order(72)
    rig.send(72, "7.20")
    rig.run()
    assert _mail(caplog).split(" body=")[1].startswith("Your order #72")
