"""Further behaviour the contract promises."""

from worker.settings import WorkerSettings


def test_name_and_login_stay_separate(rig):
    url = WorkerSettings(db_name="shop_eu", db_user="eu_worker").database_url
    assert (url.database, url.username) == ("shop_eu", "eu_worker")


def test_the_default_database_is_shop(rig):
    assert WorkerSettings(db_user="reporting").database_url.database == "shop"
