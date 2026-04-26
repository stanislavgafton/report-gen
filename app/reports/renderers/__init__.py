from app.reports.renderers.excel import render_excel
from app.reports.renderers.html import render_html


def render_pdf(*args, **kwargs):  # lazy import so reportlab is only loaded on demand
    from app.reports.renderers.pdf import render_pdf as _impl

    return _impl(*args, **kwargs)


__all__ = ["render_excel", "render_html", "render_pdf"]
