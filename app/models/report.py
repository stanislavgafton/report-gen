from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.models.data_source import DataSource


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    data_source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"))
    query: Mapped[str] = mapped_column(Text, default="")  # SQL or pandas expression
    template_name: Mapped[str] = mapped_column(String(255), default="")  # filename in storage/templates, blank => default
    output_format: Mapped[str] = mapped_column(String(8), default="pdf")  # pdf | xlsx | html
    title: Mapped[str] = mapped_column(String(255), default="")
    kind: Mapped[str] = mapped_column(String(16), default="custom")  # sales | expense | custom
    analysis_config: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )

    data_source: Mapped[DataSource] = relationship()
