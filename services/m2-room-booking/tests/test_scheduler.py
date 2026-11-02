from app.scheduler import build_scheduler


def test_scheduler_registers_expiry_job():
    scheduler = build_scheduler()
    scheduler.start(paused=True)
    try:
        assert scheduler.get_job("m2-expiry-jobs") is not None
    finally:
        scheduler.shutdown(wait=False)
