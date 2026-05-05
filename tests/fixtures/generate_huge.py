"""Generate a large sales-shaped CSV for performance testing.

Usage:
    python tests/fixtures/generate_huge.py [rows] [output]

Defaults: 50_000 rows -> tests/fixtures/huge.csv
"""

from __future__ import annotations

import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

PRODUCTS = ["Widget A", "Widget B", "Widget C", "Widget D", "Gadget X", "Gadget Y"]
REGIONS = ["North", "South", "East", "West", "Central"]


def main(rows: int, out: Path) -> None:
    rng = random.Random(42)
    start = date(2024, 1, 1)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["order_date", "product", "region", "quantity", "total"])
        for _ in range(rows):
            d = start + timedelta(days=rng.randint(0, 700))
            product = rng.choice(PRODUCTS)
            region = rng.choice(REGIONS)
            qty = rng.randint(1, 50)
            unit = rng.uniform(5.0, 500.0)
            total = qty * unit
            w.writerow([
                d.isoformat(),
                product,
                region,
                qty,
                f"${total:,.2f}",
            ])


if __name__ == "__main__":
    rows = int(sys.argv[1]) if len(sys.argv) > 1 else 50_000
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent / "huge.csv"
    main(rows, out)
    print(f"wrote {rows} rows to {out}")
