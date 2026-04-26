from pathlib import Path

import pandas as pd


def render_excel(df: pd.DataFrame, *, title: str, output_path: Path) -> Path:
    sheet = (title or "Report")[:31] or "Report"
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet)
    return output_path
