from collections.abc import Iterator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(settings.metadata_db_url, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


_NEW_COLUMNS: list[tuple[str, str, str]] = [
    ("data_sources", "cleaning_config", "TEXT NOT NULL DEFAULT '{}'"),
    ("runs", "warnings", "TEXT NOT NULL DEFAULT ''"),
    ("runs", "parameters", "TEXT NOT NULL DEFAULT '{}'"),
    ("reports", "kind", "TEXT NOT NULL DEFAULT 'custom'"),
    ("reports", "analysis_config", "TEXT NOT NULL DEFAULT '{}'"),
]


def _add_missing_columns() -> None:
    inspector = inspect(engine)
    existing = {t: {c["name"] for c in inspector.get_columns(t)} for t in inspector.get_table_names()}
    with engine.begin() as conn:
        for table, column, ddl in _NEW_COLUMNS:
            if table in existing and column not in existing[table]:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))


def init_db() -> None:
    from app.models import data_source, report, run, schedule  # noqa: F401

    Base.metadata.create_all(engine)
    _add_missing_columns()
