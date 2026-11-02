from apscheduler.schedulers.background import BackgroundScheduler

from app.application.jobs import run_once
from app.shared.config import get_settings


def build_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(
        run_once,
        "interval",
        seconds=get_settings().scheduler_interval_seconds,
        id="m2-expiry-jobs",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    return scheduler
