from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from jinja2 import ChoiceLoader, FileSystemLoader, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

from app.config import settings

DEFAULT_TEMPLATE = "default.html.j2"

_builtin_templates = Path(__file__).resolve().parent / "builtin_templates"
_env = SandboxedEnvironment(
    loader=ChoiceLoader(
        [
            FileSystemLoader(settings.templates_dir),
            FileSystemLoader(_builtin_templates),
        ]
    ),
    autoescape=select_autoescape(["html", "xml", "j2"]),
)


def render_html(
    df: pd.DataFrame,
    *,
    title: str,
    template_name: str = "",
    analysis=None,
    kind: str = "custom",
) -> str:
    if template_name:
        name = template_name
    elif kind in {"sales", "expense"}:
        name = f"{kind}.html.j2"
    else:
        name = DEFAULT_TEMPLATE
    template = _env.get_template(name)
    ctx = dict(
        title=title,
        df=df,
        rows=df.to_dict(orient="records"),
        columns=list(df.columns),
        row_count=len(df),
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        analysis=analysis,
        kind=kind,
    )
    if analysis is not None:
        ctx.update(
            summary=analysis.summary,
            by_category=analysis.by_category.to_dict(orient="records"),
            by_category_columns=list(analysis.by_category.columns),
            by_time=analysis.by_time.to_dict(orient="records"),
            by_time_columns=list(analysis.by_time.columns),
            charts=analysis.chart_specs,
            effective=analysis.effective,
        )
    return template.render(**ctx)
