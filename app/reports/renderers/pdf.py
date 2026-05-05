import base64
import io
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def render_pdf(
    df: pd.DataFrame,
    *,
    title: str,
    template_name: str,
    output_path: Path,
    analysis=None,
) -> Path:
    """Render a DataFrame to PDF using ReportLab (pure Python, no GTK).

    `template_name` is accepted for API compatibility but ignored; styling here
    is built-in. For heavily branded output, switch back to WeasyPrint.
    """
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
        title=title,
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph(title, styles["Title"]),
        Spacer(1, 8),
    ]

    if analysis is not None and getattr(analysis, "summary", None):
        s = analysis.summary
        kpi_rows = [
            ["Total", _fmt_num(s.get("total"))],
            ["Average", _fmt_num(s.get("average"))],
            ["Count", str(s.get("count", ""))],
            ["Rows", str(s.get("row_count", ""))],
        ]
        kpi = Table(kpi_rows, hAlign="LEFT")
        kpi.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ]))
        story.append(kpi)
        story.append(Spacer(1, 10))

        for chart in (analysis.chart_specs or []):
            png_b64 = chart.get("png_b64")
            if not png_b64:
                continue
            try:
                img = Image(io.BytesIO(base64.b64decode(png_b64)),
                            width=170 * mm, height=80 * mm)
                story.append(Paragraph(chart.get("title", ""), styles["Heading3"]))
                story.append(img)
                story.append(Spacer(1, 8))
            except Exception:  # noqa: BLE001
                pass

        if not analysis.by_category.empty:
            story.append(Paragraph("By category", styles["Heading3"]))
            story.append(_make_table(analysis.by_category))
            story.append(Spacer(1, 10))
        if not analysis.by_time.empty:
            story.append(Paragraph("Trend over time", styles["Heading3"]))
            story.append(_make_table(analysis.by_time))
            story.append(Spacer(1, 10))
    else:
        story.append(_make_table(df))

    footer_text = (
        f"{len(df)} rows · generated "
        f"{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
    )

    def _footer(canvas, doc_):  # noqa: ANN001
        canvas.saveState()
        canvas.setFont("Helvetica-Oblique", 8)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawCentredString(doc_.pagesize[0] / 2.0, 12 * mm, footer_text)
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return output_path


def _fmt(v: object) -> str:
    if v is None:
        return ""
    return str(v)


def _fmt_num(v) -> str:
    if v is None:
        return ""
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return str(v)


def _make_table(df: pd.DataFrame) -> Table:
    columns = [str(c) for c in df.columns]
    data = [columns] + [[_fmt(v) for v in row] for row in df.itertuples(index=False, name=None)]
    table = Table(data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#003366")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#fafafa")]),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#dddddd")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table
