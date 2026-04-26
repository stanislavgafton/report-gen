from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.connectors import get_connector
from app.db import get_session
from app.models import DataSource
from app.web.templating import templates

router = APIRouter(prefix="/data-sources")


@router.get("")
def list_view(request: Request, session: Session = Depends(get_session)):
    items = session.query(DataSource).order_by(DataSource.name).all()
    return templates.TemplateResponse(request, "data_sources/list.html", {"items": items})


@router.get("/new")
def new_form(request: Request):
    return templates.TemplateResponse(request, "data_sources/form.html", {"item": None})


@router.post("/new")
def create(
    name: str = Form(...),
    kind: str = Form(...),
    uri: str = Form(""),
    notes: str = Form(""),
    session: Session = Depends(get_session),
):
    ds = DataSource(name=name, kind=kind, uri=uri, notes=notes)
    session.add(ds)
    session.commit()
    return RedirectResponse("/data-sources", status_code=303)


@router.post("/{ds_id}/test")
def test(ds_id: int, request: Request, session: Session = Depends(get_session)):
    ds = session.get(DataSource, ds_id)
    if ds is None:
        return RedirectResponse("/data-sources", status_code=303)
    try:
        get_connector(ds).test()
        message = ("ok", f"Connection to '{ds.name}' succeeded.")
    except Exception as e:  # noqa: BLE001
        message = ("error", f"Connection failed: {type(e).__name__}: {e}")
    items = session.query(DataSource).order_by(DataSource.name).all()
    return templates.TemplateResponse(
        request, "data_sources/list.html", {"items": items, "message": message}
    )


@router.post("/{ds_id}/delete")
def delete(ds_id: int, session: Session = Depends(get_session)):
    ds = session.get(DataSource, ds_id)
    if ds is not None:
        session.delete(ds)
        session.commit()
    return RedirectResponse("/data-sources", status_code=303)
