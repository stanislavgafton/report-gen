from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.db import init_db
from app.scheduler import start_scheduler, stop_scheduler
from app.web.routes import dashboard, data_sources, reports, schedules, uploads


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="Report Gen", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="app/web/static"), name="static")

app.include_router(dashboard.router)
app.include_router(data_sources.router)
app.include_router(reports.router)
app.include_router(schedules.router)
app.include_router(uploads.router)
