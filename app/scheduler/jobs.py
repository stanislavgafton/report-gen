from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from croniter import croniter

from app.config import settings
from app.db import SessionLocal
from app.mail.sender import send_report
from app.models import Report, RunStatus, Schedule
from app.reports.runner import run_report

scheduler = BackgroundScheduler(timezone=settings.timezone)


def _job_id(schedule_id: int) -> str:
    return f"schedule-{schedule_id}"


def validate_cron(expr: str) -> bool:
    return croniter.is_valid(expr)


def _trigger_from_cron(expr: str) -> CronTrigger:
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError("Cron expression must have 5 fields: 'min hour dom month dow'")
    minute, hour, day, month, dow = parts
    return CronTrigger(
        minute=minute,
        hour=hour,
        day=day,
        month=month,
        day_of_week=dow,
        timezone=settings.timezone,
    )


def _execute_scheduled(schedule_id: int) -> None:
    session = SessionLocal()
    try:
        sched = session.get(Schedule, schedule_id)
        if sched is None or not sched.enabled:
            return
        report = session.get(Report, sched.report_id)
        if report is None:
            return
        recipients = [r.strip() for r in sched.recipients.split(",") if r.strip()]
        subject = sched.subject or f"Report: {report.name}"
        report_id = report.id
    finally:
        session.close()

    run = run_report(report_id, triggered_by="schedule")
    if run.status != RunStatus.SUCCESS.value or not run.output_path:
        return
    if not recipients:
        return
    send_report(
        recipients=recipients,
        subject=subject,
        body=f"Automated report '{report.name}' attached.",
        attachment=Path(run.output_path),
    )


def add_schedule(schedule: Schedule) -> None:
    remove_schedule(schedule.id)
    if not schedule.enabled:
        return
    scheduler.add_job(
        _execute_scheduled,
        trigger=_trigger_from_cron(schedule.cron_expr),
        args=[schedule.id],
        id=_job_id(schedule.id),
        replace_existing=True,
    )


def remove_schedule(schedule_id: int) -> None:
    job_id = _job_id(schedule_id)
    if scheduler.get_job(job_id) is not None:
        scheduler.remove_job(job_id)


def sync_all_schedules() -> None:
    session = SessionLocal()
    try:
        for sched in session.query(Schedule).all():
            add_schedule(sched)
    finally:
        session.close()


def start_scheduler() -> None:
    if not scheduler.running:
        scheduler.start()
    sync_all_schedules()


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
