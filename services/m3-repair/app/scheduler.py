from apscheduler.schedulers.background import BackgroundScheduler

from app.order.jobs import run_once
from app.shared.config import get_settings


def build_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(
        run_once,
        "interval",
        seconds=get_settings().scheduler_interval_seconds,
        id="m3-escalation-jobs",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    return scheduler
