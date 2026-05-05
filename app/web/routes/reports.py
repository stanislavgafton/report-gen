import json
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.connectors import get_connector
from app.db import get_session
from app.models import DataSource, Report, Run
from app.reports import analysis as analysis_mod
from app.reports.runner import run_report
from app.web.templating import templates

router = APIRouter(prefix="/reports")


def _parse_csv_field(value: str) -> list[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def _build_analysis_config(form: dict) -> dict:
    metrics = form.getlist("metrics") if hasattr(form, "getlist") else (form.get("metrics") or [])
    charts = form.getlist("charts") if hasattr(form, "getlist") else (form.get("charts") or [])
    return {
        "kind": form.get("kind") or "custom",
        "date_column": (form.get("date_column") or "").strip(),
        "amount_column": (form.get("amount_column") or "").strip(),
        "category_column": (form.get("category_column") or "").strip(),
        "filters": {
            "date_from": (form.get("date_from") or "").strip(),
            "date_to": (form.get("date_to") or "").strip(),
            "categories": _parse_csv_field(form.get("categories") or ""),
        },
        "groupby": _parse_csv_field(form.get("groupby") or ""),
        "time_grain": (form.get("time_grain") or "M").strip() or "M",
        "metrics": list(metrics) or ["sum", "mean", "count"],
        "charts": list(charts) or ["trend_line", "category_bar"],
        "top_n": int(form.get("top_n") or 10),
    }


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
async def create(request: Request, session: Session = Depends(get_session)):
    form = await request.form()
    cfg = _build_analysis_config(form)
    r = Report(
        name=form.get("name") or "",
        title=form.get("title") or "",
        data_source_id=int(form.get("data_source_id")),
        query=form.get("query") or "",
        template_name=form.get("template_name") or "",
        output_format=form.get("output_format") or "pdf",
        kind=cfg["kind"],
        analysis_config=json.dumps(cfg),
    )
    session.add(r)
    session.commit()
    return RedirectResponse("/reports", status_code=303)


@router.get("/{report_id}/run")
def run_form(report_id: int, request: Request, session: Session = Depends(get_session)):
    report = session.get(Report, report_id)
    if report is None:
        raise HTTPException(404)
    cfg = analysis_mod.merge_config(report.analysis_config)
    categories: list[str] = []
    error: str | None = None
    if report.kind != "custom" and cfg.get("category_column"):
        try:
            connector = get_connector(report.data_source)
            df = connector.load("")
            categories = analysis_mod.distinct_categories(df, cfg)
        except Exception as e:  # noqa: BLE001
            error = f"{type(e).__name__}: {e}"
    return templates.TemplateResponse(
        request,
        "reports/run_form.html",
        {"report": report, "cfg": cfg, "categories": categories, "error": error},
    )


@router.post("/{report_id}/run")
async def run_now(report_id: int, request: Request, session: Session = Depends(get_session)):
    if session.get(Report, report_id) is None:
        raise HTTPException(404)
    form = await request.form()
    overrides: dict = {}
    df = form.get("date_from")
    dt = form.get("date_to")
    if df:
        overrides["date_from"] = df
    if dt:
        overrides["date_to"] = dt
    cats = form.getlist("categories") if hasattr(form, "getlist") else form.get("categories")
    if cats:
        overrides["categories"] = list(cats)
    grain = form.get("time_grain")
    if grain:
        overrides["time_grain"] = grain
    run = run_report(report_id, triggered_by="manual", overrides=overrides or None)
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
