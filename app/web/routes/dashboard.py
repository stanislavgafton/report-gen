from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Report, Run, Schedule
from app.web.templating import templates

router = APIRouter()


@router.get("/")
def index(request: Request, session: Session = Depends(get_session)):
    reports = session.query(Report).order_by(Report.name).all()
    schedules = session.query(Schedule).all()
    runs = session.query(Run).order_by(Run.id.desc()).limit(15).all()
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {"reports": reports, "schedules": schedules, "runs": runs},
    )
