# Report Gen

A small, self-hosted, single-user automation tool for generating configurable reports.

You define **data sources** (SQL databases or uploaded CSV/Excel files), **reports** (a query + a Jinja2 HTML template + an output format), and **schedules** (cron expressions + email recipients). The tool executes them on demand or automatically and emails the output as an attachment.

## Stack

- FastAPI + Jinja2 (server-rendered UI, no JS build)
- SQLAlchemy + SQLite (metadata store)
- pandas (data wrangling)
- WeasyPrint (HTML → PDF), openpyxl (Excel)
- APScheduler (cron-style scheduling, in-process)

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
cp .env.example .env                # adjust SMTP / paths if needed
```

> WeasyPrint needs system libraries (Pango, GTK on Windows). See <https://doc.courtbouillon.org/weasyprint/stable/first_steps.html#installation>.

Optional drivers:
```bash
pip install -e .[postgres]   # or .[mysql]
```

## Run

```bash
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>.

## Try it end-to-end

1. Generate the sample SQLite DB:
   ```bash
   python sample/seed.py
   ```
2. In the UI: **Data sources → New SQL source**
   - Name: `Sample`
   - URI: `sqlite:///./sample/sample.db`
3. **Reports → New report**
   - Name: `Orders summary`
   - Source: `Sample`
   - Query: `SELECT customer, category, amount, created_at FROM orders ORDER BY created_at DESC LIMIT 50`
   - Template: `orders_summary.html.j2` (or leave blank for the default)
   - Format: PDF
4. Click **Run now** → download the PDF.
5. **Schedules → New schedule**: pick the report, cron `*/5 * * * *`, add a recipient.
6. Start a local mailcatcher on port 1025 and watch it receive the email:
   ```bash
   python -m smtpd -n -c DebuggingServer localhost:1025
   ```

## Project layout

```
app/
  config.py          # pydantic-settings (.env)
  db.py              # SQLAlchemy engine + Base
  models/            # DataSource, Report, Schedule, Run
  connectors/        # sql.py, file.py + base protocol
  reports/
    runner.py        # orchestrates load → render → persist
    renderers/       # pdf (WeasyPrint), excel (openpyxl), html
  scheduler/jobs.py  # APScheduler integration
  mail/sender.py     # SMTP delivery
  web/               # FastAPI routes + Jinja2 templates
storage/
  uploads/           # uploaded CSV/Excel
  outputs/           # generated reports (named by run id)
  templates/         # user-authored Jinja2 templates (.j2)
sample/seed.py       # creates sample/sample.db
```

## Notes & guardrails

- Bind to `127.0.0.1` by default — this is a single-user/local tool, not a public service.
- Jinja2 templates render through `SandboxedEnvironment` with autoescape on.
- File uploads only accept `.csv`, `.xlsx`, `.xls` and are stored under generated names.
- File-source queries evaluate as pandas expressions in a restricted namespace (`df`, `pd` only). Don't import this module against untrusted users.
- SMTP credentials live only in `.env`.

## Roadmap (out of scope for v1)

- Multi-user / auth
- Visual report builder
- REST API connector, Google Sheets connector
- Slack / webhook / S3 delivery
- Embedded charts
