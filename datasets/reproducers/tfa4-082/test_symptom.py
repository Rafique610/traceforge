"""The reported symptom."""

def _refuse(rig, times, reason):
    left = [times]

    def ping():
        if left[0]:
            left[0] -= 1
            raise ConnectionError(reason)
        return True

    rig.monkeypatch.setattr(rig.broker, "ping", ping)


def test_one_refused_check_is_waited_out(rig):
    _refuse(rig, 1, "Connection refused")
    rig.order(19)
    rig.send(19, "1.90")
    rig.run()
    assert rig.status(19) == "confirmed"
