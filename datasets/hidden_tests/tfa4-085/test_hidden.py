"""Further behaviour the contract promises."""

import worker.main


def test_a_list_name_from_the_environment_is_used(rig, monkeypatch):
    monkeypatch.setenv("ORDER_QUEUE", "jobs:confirm")
    worker.main.get_settings.cache_clear()
    rig.order(85)
    rig.send(85, "8.50", target="jobs:confirm")
    rig.run()
    assert rig.status(85) == "confirmed"
