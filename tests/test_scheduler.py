from app.scheduler.jobs import validate_cron


def test_validate_cron_ok():
    assert validate_cron("0 8 * * 1")
    assert validate_cron("*/5 * * * *")


def test_validate_cron_bad():
    assert not validate_cron("nope")
    assert not validate_cron("0 8 * *")
