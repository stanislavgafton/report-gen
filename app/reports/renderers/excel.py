import base64
import io
from pathlib import Path

import pandas as pd


def render_excel(df: pd.DataFrame, *, title: str, output_path: Path, analysis=None) -> Path:
    sheet = (title or "Report")[:31] or "Report"
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet)
        if analysis is not None and getattr(analysis, "summary", None):
            s = analysis.summary
            pd.DataFrame(
                [[k, s.get(k)] for k in ("total", "average", "minimum", "maximum", "count", "row_count")],
                columns=["metric", "value"],
            ).to_excel(writer, index=False, sheet_name="Summary")
            if not analysis.by_category.empty:
                analysis.by_category.to_excel(writer, index=False, sheet_name="By category")
            if not analysis.by_time.empty:
                analysis.by_time.to_excel(writer, index=False, sheet_name="By time")

            try:
                from openpyxl.drawing.image import Image as XlImage

                wb = writer.book
                if "Charts" not in wb.sheetnames:
                    wb.create_sheet("Charts")
                ws = wb["Charts"]
                row = 1
                for chart in (analysis.chart_specs or []):
                    png_b64 = chart.get("png_b64")
                    if not png_b64:
                        continue
                    img = XlImage(io.BytesIO(base64.b64decode(png_b64)))
                    ws.cell(row=row, column=1, value=chart.get("title", ""))
                    ws.add_image(img, f"A{row + 1}")
                    row += 24
            except Exception:  # noqa: BLE001
                pass
    return output_path
