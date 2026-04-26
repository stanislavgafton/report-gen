from pathlib import Path

import pandas as pd

from app.config import settings
from app.connectors import cleaning
from app.models import DataSource


class FileConnector:
    """Loads a CSV or Excel file uploaded into storage/uploads, applying the
    DataSource's cleaning rules.

    `query` may be empty (return entire cleaned frame) or a pandas expression
    evaluated against `df` in a restricted namespace.
    """

    def __init__(self, data_source: DataSource | str) -> None:
        if isinstance(data_source, DataSource):
            relative_path = data_source.uri
            self.cfg = cleaning.merge_config(data_source.cleaning_config)
        else:
            relative_path = data_source
            self.cfg = cleaning.merge_config(None)

        if not relative_path:
            raise ValueError("File data source path is empty")
        path = (settings.uploads_dir / relative_path).resolve()
        if not str(path).startswith(str(settings.uploads_dir.resolve())):
            raise ValueError("Path escapes uploads directory")
        if not path.exists():
            raise FileNotFoundError(f"Uploaded file missing: {relative_path}")
        self.path = path
        self.warnings: list[str] = []

    def _clean(self) -> pd.DataFrame:
        df, w1 = cleaning.read_file(self.path, self.cfg)
        df, w2 = cleaning.apply_rules(df, self.cfg)
        self.warnings = w1 + w2
        return df

    def load(self, query: str) -> pd.DataFrame:
        df = self._clean()
        expr = (query or "").strip()
        if not expr:
            return df
        result = eval(expr, {"__builtins__": {}}, {"df": df, "pd": pd})  # noqa: S307
        if not isinstance(result, pd.DataFrame):
            result = pd.DataFrame(result)
        return result

    def preview(self, n: int = 20) -> tuple[pd.DataFrame, list[str]]:
        df = self._clean()
        return df.head(n), list(self.warnings)

    def test(self) -> None:
        cleaning.read_file(self.path, self.cfg)
