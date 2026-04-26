from pathlib import Path

import pandas as pd

from app.reports.renderers.html import render_html


def render_pdf(df: pd.DataFrame, *, title: str, template_name: str, output_path: Path) -> Path:
    from weasyprint import HTML  # imported lazily — heavy dependency

    html = render_html(df, title=title, template_name=template_name)
    HTML(string=html).write_pdf(str(output_path))
    return output_path
