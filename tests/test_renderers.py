import pandas as pd

from app.reports.renderers import render_excel, render_html


def test_render_html_default(tmp_path):
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    html = render_html(df, title="T", template_name="")
    assert "<table" in html
    assert "<th>a</th>" in html
    assert ">x<" in html


def test_render_excel(tmp_path):
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    out = tmp_path / "x.xlsx"
    render_excel(df, title="T", output_path=out)
    assert out.exists() and out.stat().st_size > 0
