from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session
from app.models import DataSource, Report, Run
from app.reports.runner import run_report
from app.web.templating import templates

router = APIRouter(prefix="/reports")


@router.get("")
def list_view(request: Request, session: Session = Depends(get_session)):
    items = session.query(Report).order_by(Report.name).all()
    return templates.TemplateResponse(request, "reports/list.html", {"items": items})


@router.get("/new")
def new_form(request: Request, session: Session = Depends(get_session)):
    sources = session.query(DataSource).order_by(DataSource.name).all()
    templates_list = sorted(p.name for p in settings.templates_dir.glob("*.j2"))
    return templates.TemplateResponse(
        request,
        "reports/form.html",
        {"item": None, "sources": sources, "templates_list": templates_list},
    )


@router.post("/new")
def create(
    name: str = Form(...),
    title: str = Form(""),
    data_source_id: int = Form(...),
    query: str = Form(""),
    template_name: str = Form(""),
    output_format: str = Form("pdf"),
    session: Session = Depends(get_session),
):
    r = Report(
        name=name,
        title=title,
        data_source_id=data_source_id,
        query=query,
        template_name=template_name,
        output_format=output_format,
    )
    session.add(r)
    session.commit()
    return RedirectResponse("/reports", status_code=303)


@router.post("/{report_id}/run")
def run_now(report_id: int, session: Session = Depends(get_session)):
    if session.get(Report, report_id) is None:
        raise HTTPException(404)
    run = run_report(report_id, triggered_by="manual")
    return RedirectResponse(f"/reports/runs/{run.id}", status_code=303)


@router.get("/runs/{run_id}")
def run_detail(run_id: int, request: Request, session: Session = Depends(get_session)):
    run = session.get(Run, run_id)
    if run is None:
        raise HTTPException(404)
    return templates.TemplateResponse(request, "reports/run.html", {"run": run})


@router.get("/runs/{run_id}/download")
def download(run_id: int, session: Session = Depends(get_session)):
    run = session.get(Run, run_id)
    if run is None or not run.output_path:
        raise HTTPException(404)
    path = Path(run.output_path)
    if not path.exists():
        raise HTTPException(410, "Output no longer available")
    return FileResponse(path, filename=path.name)


@router.post("/{report_id}/delete")
def delete(report_id: int, session: Session = Depends(get_session)):
    r = session.get(Report, report_id)
    if r is not None:
        session.delete(r)
        session.commit()
    return RedirectResponse("/reports", status_code=303)
