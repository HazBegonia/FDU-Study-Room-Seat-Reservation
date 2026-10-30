from apscheduler.schedulers.background import BackgroundScheduler

from app.booking.jobs import run_once


def build_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(
        run_once,
        "interval",
        minutes=1,
        id="m1-jobs",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    return scheduler
