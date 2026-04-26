from pathlib import Path

import pandas as pd

from app.config import settings


class FileConnector:
    """Loads a CSV or Excel file uploaded into storage/uploads.

    `query` may be empty (return entire file) or a pandas expression evaluated
    against `df` in a restricted namespace (e.g. `df.groupby("cat").sum()`).
    """

    def __init__(self, relative_path: str) -> None:
        if not relative_path:
            raise ValueError("File data source path is empty")
        path = (settings.uploads_dir / relative_path).resolve()
        if not str(path).startswith(str(settings.uploads_dir.resolve())):
            raise ValueError("Path escapes uploads directory")
        if not path.exists():
            raise FileNotFoundError(f"Uploaded file missing: {relative_path}")
        self.path = path

    def _read(self) -> pd.DataFrame:
        suffix = self.path.suffix.lower()
        if suffix == ".csv":
            return pd.read_csv(self.path)
        if suffix in {".xlsx", ".xls"}:
            return pd.read_excel(self.path)
        raise ValueError(f"Unsupported file type: {suffix}")

    def load(self, query: str) -> pd.DataFrame:
        df = self._read()
        expr = query.strip()
        if not expr:
            return df
        # Evaluate a pandas expression with `df` as the only name available.
        # Single-user/local tool — restrict builtins to keep the surface small.
        result = eval(expr, {"__builtins__": {}}, {"df": df, "pd": pd})  # noqa: S307
        if not isinstance(result, pd.DataFrame):
            result = pd.DataFrame(result)
        return result

    def test(self) -> None:
        self._read()
