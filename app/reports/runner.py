import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.connectors import get_connector
from app.db import SessionLocal
from app.models import Report, Run, RunStatus
from app.reports import analysis as analysis_mod
from app.reports.renderers import render_excel, render_html, render_pdf


def _output_path(report: Report, run_id: int) -> Path:
    ext = {"pdf": "pdf", "xlsx": "xlsx", "html": "html"}[report.output_format]
    safe_name = "".join(c for c in report.name if c.isalnum() or c in "-_") or "report"
    return settings.outputs_dir / f"{run_id:06d}_{safe_name}.{ext}"


def run_report(
    report_id: int,
    *,
    triggered_by: str = "manual",
    overrides: dict | None = None,
) -> Run:
    """Run a report end-to-end: persist a Run row, execute, return the updated Run.

    `overrides` is a dict of run-time filter overrides (date_from, date_to,
    categories, time_grain) merged on top of the report's saved analysis_config.
    """
    session: Session = SessionLocal()
    try:
        report = session.get(Report, report_id)
        if report is None:
            raise ValueError(f"Report {report_id} not found")

        run = Run(report_id=report.id, triggered_by=triggered_by, status=RunStatus.PENDING.value)
        if overrides:
            run.parameters = json.dumps(overrides)
        session.add(run)
        session.commit()
        session.refresh(run)

        try:
            connector = get_connector(report.data_source)
            df = connector.load(report.query)
            warns = list(getattr(connector, "warnings", []) or [])

            kind = (report.kind or "custom")
            cfg = analysis_mod.apply_overrides(report.analysis_config, overrides or {})
            result = analysis_mod.analyze(df, cfg) if kind != "custom" else None
            if result is not None:
                warns.extend(result.notes)

            if warns:
                run.warnings = "\n".join(warns)
            out = _output_path(report, run.id)
            title = report.title or report.name

            if report.output_format == "pdf":
                render_pdf(
                    df,
                    title=title,
                    template_name=report.template_name,
                    output_path=out,
                    analysis=result,
                )
            elif report.output_format == "xlsx":
                render_excel(df, title=title, output_path=out, analysis=result)
            elif report.output_format == "html":
                out.write_text(
                    render_html(
                        df,
                        title=title,
                        template_name=report.template_name,
                        analysis=result,
                        kind=kind,
                    ),
                    encoding="utf-8",
                )
            else:
                raise ValueError(f"Unknown output format: {report.output_format}")

            run.output_path = str(out)
            run.status = RunStatus.SUCCESS.value
        except Exception as e:  # noqa: BLE001
            run.status = RunStatus.FAILED.value
            run.error = f"{type(e).__name__}: {e}"
        finally:
            run.finished_at = datetime.now(timezone.utc)
            session.commit()
            session.refresh(run)

        return run
    finally:
        session.close()
