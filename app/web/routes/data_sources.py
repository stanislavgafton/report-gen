import json

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.connectors import cleaning, get_connector
from app.connectors.file import FileConnector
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


def _parse_lines(value: str) -> list[str]:
    return [ln.strip() for ln in (value or "").splitlines() if ln.strip()]


def _parse_kv_lines(value: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in _parse_lines(value):
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip()
        if k:
            out[k] = v
    return out


def _parse_cleaning_form(form: dict) -> dict:
    def _int(v: str, default: int = 0) -> int:
        try:
            return int(v)
        except (TypeError, ValueError):
            return default

    return {
        "encoding": (form.get("encoding") or "auto").strip() or "auto",
        "delimiter": (form.get("delimiter") or "auto").strip() or "auto",
        "header_row": _int(form.get("header_row", "0")),
        "skip_rows": _int(form.get("skip_rows", "0")),
        "na_tokens": _parse_lines(form.get("na_tokens", "")),
        "trim_whitespace": form.get("trim_whitespace") == "on",
        "drop_empty_rows": form.get("drop_empty_rows") == "on",
        "dedupe_rows": form.get("dedupe_rows") == "on",
        "rename": _parse_kv_lines(form.get("rename", "")),
        "columns_keep": _parse_lines(form.get("columns_keep", "")),
        "dtypes": _parse_kv_lines(form.get("dtypes", "")),
        "date_formats": _parse_kv_lines(form.get("date_formats", "")),
    }


def _render_clean(request: Request, ds: DataSource, *, message=None):
    cfg = cleaning.merge_config(ds.cleaning_config)
    preview_df = None
    columns: list[str] = []
    rows: list[list] = []
    warnings: list[str] = []
    error: str | None = None
    try:
        connector = FileConnector(ds)
        preview_df, warnings = connector.preview(20)
        columns = [str(c) for c in preview_df.columns]
        rows = preview_df.astype(object).where(preview_df.notna(), "").values.tolist()
    except Exception as e:  # noqa: BLE001
        error = f"{type(e).__name__}: {e}"
    return templates.TemplateResponse(
        request,
        "data_sources/clean.html",
        {
            "ds": ds,
            "cfg": cfg,
            "cfg_lines": {
                "na_tokens": "\n".join(cfg.get("na_tokens") or []),
                "columns_keep": "\n".join(cfg.get("columns_keep") or []),
                "rename": "\n".join(f"{k}={v}" for k, v in (cfg.get("rename") or {}).items()),
                "dtypes": "\n".join(f"{k}={v}" for k, v in (cfg.get("dtypes") or {}).items()),
                "date_formats": "\n".join(
                    f"{k}={v}" for k, v in (cfg.get("date_formats") or {}).items()
                ),
            },
            "columns": columns,
            "rows": rows,
            "warnings": warnings,
            "error": error,
            "message": message,
        },
    )


@router.get("/{ds_id}/clean")
def clean_view(ds_id: int, request: Request, session: Session = Depends(get_session)):
    ds = session.get(DataSource, ds_id)
    if ds is None or ds.kind != "file":
        return RedirectResponse("/data-sources", status_code=303)
    return _render_clean(request, ds)


@router.post("/{ds_id}/clean")
async def clean_save(ds_id: int, request: Request, session: Session = Depends(get_session)):
    ds = session.get(DataSource, ds_id)
    if ds is None or ds.kind != "file":
        return RedirectResponse("/data-sources", status_code=303)
    form = dict(await request.form())
    new_cfg = _parse_cleaning_form(form)
    ds.cleaning_config = json.dumps(new_cfg)
    session.commit()
    session.refresh(ds)
    return _render_clean(request, ds, message=("ok", "Cleaning rules saved."))


@router.post("/{ds_id}/clean/reset")
def clean_reset(ds_id: int, request: Request, session: Session = Depends(get_session)):
    ds = session.get(DataSource, ds_id)
    if ds is None or ds.kind != "file":
        return RedirectResponse("/data-sources", status_code=303)
    ds.cleaning_config = "{}"
    session.commit()
    session.refresh(ds)
    return _render_clean(request, ds, message=("ok", "Reset to defaults."))
