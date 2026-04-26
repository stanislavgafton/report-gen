import pandas as pd
from sqlalchemy import create_engine, text


class SqlConnector:
    def __init__(self, uri: str) -> None:
        if not uri:
            raise ValueError("SQL data source URI is empty")
        self.engine = create_engine(uri, future=True)

    def load(self, query: str) -> pd.DataFrame:
        if not query.strip():
            raise ValueError("Query is empty")
        with self.engine.connect() as conn:
            return pd.read_sql_query(text(query), conn)

    def test(self) -> None:
        with self.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
