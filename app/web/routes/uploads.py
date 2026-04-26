import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session
from app.models import DataSource

router = APIRouter(prefix="/uploads")

ALLOWED = {".csv", ".xlsx", ".xls"}
SAFE = re.compile(r"[^A-Za-z0-9._-]")


@router.post("")
async def upload(
    name: str = Form(...),
    file: UploadFile = File(...),
    notes: str = Form(""),
    session: Session = Depends(get_session),
):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(400, f"Unsupported file type: {suffix}")
    safe_name = SAFE.sub("_", Path(file.filename or "upload").stem)[:60] or "upload"
    rel_path = f"{uuid.uuid4().hex[:8]}_{safe_name}{suffix}"
    target = settings.uploads_dir / rel_path
    with target.open("wb") as f:
        while chunk := await file.read(1024 * 1024):
            f.write(chunk)
    ds = DataSource(name=name, kind="file", uri=rel_path, notes=notes)
    session.add(ds)
    session.commit()
    return RedirectResponse("/data-sources", status_code=303)
