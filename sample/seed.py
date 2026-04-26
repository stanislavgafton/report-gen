"""Create a sample SQLite database with some orders to play with."""
from datetime import datetime, timedelta
from pathlib import Path
import random
import sqlite3

HERE = Path(__file__).resolve().parent
DB = HERE / "sample.db"


def main() -> None:
    if DB.exists():
        DB.unlink()
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE orders (
            id INTEGER PRIMARY KEY,
            customer TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    customers = ["Acme", "Globex", "Initech", "Umbrella", "Stark"]
    categories = ["hardware", "software", "services"]
    rng = random.Random(42)
    base = datetime.utcnow() - timedelta(days=60)
    rows = []
    for i in range(120):
        rows.append(
            (
                i + 1,
                rng.choice(customers),
                rng.choice(categories),
                round(rng.uniform(50, 5000), 2),
                (base + timedelta(days=rng.randint(0, 60), hours=rng.randint(0, 23))).isoformat(),
            )
        )
    cur.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", rows)
    conn.commit()
    conn.close()
    print(f"Wrote {len(rows)} rows to {DB}")


if __name__ == "__main__":
    main()
