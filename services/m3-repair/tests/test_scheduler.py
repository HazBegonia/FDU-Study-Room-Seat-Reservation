from app.scheduler import build_scheduler


def test_scheduler_registers_escalation_job():
    scheduler = build_scheduler()
    scheduler.start(paused=True)
    try:
        assert scheduler.get_job("m3-escalation-jobs") is not None
    finally:
        scheduler.shutdown(wait=False)
