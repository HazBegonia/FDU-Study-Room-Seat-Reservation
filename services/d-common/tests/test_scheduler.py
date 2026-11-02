from app.scheduler import build_scheduler


def test_scheduler_registers_notification_job():
    scheduler = build_scheduler()
    scheduler.start(paused=True)
    try:
        assert scheduler.get_job("d-notification-jobs") is not None
    finally:
        scheduler.shutdown(wait=False)
