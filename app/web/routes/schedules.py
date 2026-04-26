from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Report, Schedule
from app.scheduler import add_schedule, remove_schedule
from app.scheduler.jobs import validate_cron
from app.web.templating import templates

router = APIRouter(prefix="/schedules")


@router.get("")
def list_view(request: Request, session: Session = Depends(get_session)):
    items = session.query(Schedule).all()
    return templates.TemplateResponse(request, "schedules/list.html", {"items": items})


@router.get("/new")
def new_form(request: Request, session: Session = Depends(get_session)):
    reports = session.query(Report).order_by(Report.name).all()
    return templates.TemplateResponse(
        request, "schedules/form.html", {"item": None, "reports": reports}
    )


@router.post("/new")
def create(
    report_id: int = Form(...),
    cron_expr: str = Form(...),
    recipients: str = Form(""),
    subject: str = Form(""),
    enabled: str = Form("on"),
    session: Session = Depends(get_session),
):
    if not validate_cron(cron_expr):
        raise HTTPException(400, "Invalid cron expression")
    s = Schedule(
        report_id=report_id,
        cron_expr=cron_expr,
        recipients=recipients,
        subject=subject,
        enabled=enabled == "on",
    )
    session.add(s)
    session.commit()
    session.refresh(s)
    add_schedule(s)
    return RedirectResponse("/schedules", status_code=303)


@router.post("/{schedule_id}/toggle")
def toggle(schedule_id: int, session: Session = Depends(get_session)):
    s = session.get(Schedule, schedule_id)
    if s is None:
        raise HTTPException(404)
    s.enabled = not s.enabled
    session.commit()
    if s.enabled:
        add_schedule(s)
    else:
        remove_schedule(s.id)
    return RedirectResponse("/schedules", status_code=303)


@router.post("/{schedule_id}/delete")
def delete(schedule_id: int, session: Session = Depends(get_session)):
    s = session.get(Schedule, schedule_id)
    if s is not None:
        remove_schedule(s.id)
        session.delete(s)
        session.commit()
    return RedirectResponse("/schedules", status_code=303)
