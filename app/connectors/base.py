from typing import Protocol

import pandas as pd

from app.models import DataSource


class Connector(Protocol):
    def load(self, query: str) -> pd.DataFrame: ...

    def test(self) -> None: ...


def get_connector(data_source: DataSource) -> Connector:
    if data_source.kind == "sql":
        from app.connectors.sql import SqlConnector

        return SqlConnector(data_source.uri)
    if data_source.kind == "file":
        from app.connectors.file import FileConnector

        return FileConnector(data_source.uri)
    raise ValueError(f"Unknown data source kind: {data_source.kind}")
