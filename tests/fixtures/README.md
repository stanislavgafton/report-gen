# Messy-data CSV fixtures

Manual test inputs for the cleaning pipeline (`/data-sources/{id}/clean`) and the analysis layer (Sales / Expense reports).

| File | What's wrong | Cleaning options to set |
|---|---|---|
| `empty.csv` | Zero bytes. | None — verify the page doesn't crash; warning lists empty parse. |
| `missing_columns.csv` | Header has 3 fields, several rows have only 1–2. | Default rules already skip ragged rows (`on_bad_lines="skip"`); check the warning count. |
| `wrong_column_names.csv` | UTF-8 BOM, leading/trailing spaces in header, awkward names (`revenue ($)`), duplicate `Notes` column, currency formatted with `$` and thousands separators. | Rename: `Order Date=order_date`, `Prod_Name=product`, `revenue ($)=total`. Dtypes: `total=currency`. Columns to keep (optional): `order_date`, `product`, `total`. |
| `huge.csv` | 50 000 rows of well-formed sales data with currency totals. Performance check. | Dtypes: `total=currency`, `quantity=int`, `order_date=date`. |
| `corrupted_rows.csv` | Mixed bag: 2 title rows above the header, cp1252 (`é`) bytes mid-file, unbalanced quotes, a row with too many fields, ragged rows, blank rows, NA tokens (`-`, `N/A`, `null`), parens-negative (`(123.45)`). | Skip rows: `2`. Encoding: `auto` (falls back through utf-8-sig → cp1252). NA tokens default already covers `-`, `N/A`, `null`. Dtypes: `total=currency`, `quantity=int`, `order_date=date`. |

## Regenerating `huge.csv`
```
python tests/fixtures/generate_huge.py 200000   # any row count
```

## Suggested Sales report config (after cleaning `huge.csv` or `corrupted_rows.csv`)
- Type: `Sales`
- Date column: `order_date`
- Amount column: `total`
- Category column: `product` (or `region`)
- Time grain: `Month`
- Charts: trend_line, category_bar
