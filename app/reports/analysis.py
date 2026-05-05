"""Structured analysis of a cleaned dataframe.

Reads an `analysis_config` and produces:
- summary: KPI dict (total, average, count, min, max)
- by_category: aggregated dataframe (one row per category)
- by_time: time-series dataframe (one row per period)
- chart_specs: list of plotly figures as JSON-serializable dicts
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

DEFAULT_CONFIG: dict[str, Any] = {
    "kind": "custom",
    "date_column": "",
    "amount_column": "",
    "category_column": "",
    "filters": {
        "date_from": "",
        "date_to": "",
        "categories": [],
    },
    "groupby": [],
    "time_grain": "M",  # D | W | M | Q | Y
    "metrics": ["sum", "mean", "count"],
    "charts": ["trend_line", "category_bar"],
    "top_n": 10,
}

GRAIN_MAP = {"day": "D", "week": "W", "month": "M", "quarter": "Q", "year": "Y",
             "D": "D", "W": "W", "M": "M", "Q": "Q", "Y": "Y"}


@dataclass
class AnalysisResult:
    summary: dict[str, Any] = field(default_factory=dict)
    by_category: pd.DataFrame = field(default_factory=pd.DataFrame)
    by_time: pd.DataFrame = field(default_factory=pd.DataFrame)
    chart_specs: list[dict] = field(default_factory=list)
    effective: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def merge_config(raw: dict | str | None) -> dict:
    if raw is None or raw == "":
        return _deep_copy_default()
    if isinstance(raw, str):
        try:
            raw = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError:
            raw = {}
    cfg = _deep_copy_default()
    cfg.update(raw or {})
    cfg["filters"] = {**DEFAULT_CONFIG["filters"], **(raw.get("filters") or {})} if raw else DEFAULT_CONFIG["filters"]
    return cfg


def _deep_copy_default() -> dict:
    return {
        **DEFAULT_CONFIG,
        "filters": dict(DEFAULT_CONFIG["filters"]),
        "metrics": list(DEFAULT_CONFIG["metrics"]),
        "charts": list(DEFAULT_CONFIG["charts"]),
        "groupby": list(DEFAULT_CONFIG["groupby"]),
    }


def apply_overrides(cfg: dict, overrides: dict) -> dict:
    """Merge run-time filter overrides into a saved config."""
    out = merge_config(cfg)
    if not overrides:
        return out
    f = dict(out["filters"])
    for k in ("date_from", "date_to"):
        if k in overrides and overrides[k] != "":
            f[k] = overrides[k]
    if "categories" in overrides:
        f["categories"] = overrides["categories"] or []
    out["filters"] = f
    if "time_grain" in overrides and overrides["time_grain"]:
        out["time_grain"] = overrides["time_grain"]
    return out


def _filter_df(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, list[str]]:
    notes: list[str] = []
    f = cfg.get("filters") or {}
    date_col = cfg.get("date_column") or ""
    cat_col = cfg.get("category_column") or ""

    if date_col and date_col in df.columns:
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
        if f.get("date_from"):
            try:
                df = df[df[date_col] >= pd.to_datetime(f["date_from"])]
            except Exception:  # noqa: BLE001
                notes.append(f"invalid date_from: {f['date_from']}")
        if f.get("date_to"):
            try:
                df = df[df[date_col] <= pd.to_datetime(f["date_to"])]
            except Exception:  # noqa: BLE001
                notes.append(f"invalid date_to: {f['date_to']}")

    cats = f.get("categories") or []
    if cat_col and cat_col in df.columns and cats:
        df = df[df[cat_col].astype(str).isin([str(c) for c in cats])]

    return df, notes


def _summary(df: pd.DataFrame, cfg: dict) -> dict[str, Any]:
    amt = cfg.get("amount_column")
    out: dict[str, Any] = {"row_count": int(len(df))}
    if amt and amt in df.columns:
        s = pd.to_numeric(df[amt], errors="coerce")
        out.update(
            total=float(s.sum(skipna=True)),
            average=float(s.mean(skipna=True)) if s.notna().any() else 0.0,
            minimum=float(s.min(skipna=True)) if s.notna().any() else 0.0,
            maximum=float(s.max(skipna=True)) if s.notna().any() else 0.0,
            count=int(s.notna().sum()),
        )
    return out


def _by_category(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    cat = cfg.get("category_column")
    amt = cfg.get("amount_column")
    if not cat or cat not in df.columns or not amt or amt not in df.columns:
        return pd.DataFrame()
    s = pd.to_numeric(df[amt], errors="coerce")
    grouped = df.assign(_amt=s).groupby(cat, dropna=False)["_amt"]
    metrics = cfg.get("metrics") or ["sum"]
    cols: dict[str, pd.Series] = {}
    if "sum" in metrics:
        cols["total"] = grouped.sum(min_count=1)
    if "mean" in metrics:
        cols["average"] = grouped.mean()
    if "count" in metrics:
        cols["count"] = grouped.count()
    res = pd.DataFrame(cols).reset_index().rename(columns={cat: "category"})
    if "total" in res.columns:
        res = res.sort_values("total", ascending=False)
    top = int(cfg.get("top_n") or 0)
    if top > 0:
        res = res.head(top)
    return res.reset_index(drop=True)


def _by_time(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    date_col = cfg.get("date_column")
    amt = cfg.get("amount_column")
    if not date_col or date_col not in df.columns or not amt or amt not in df.columns:
        return pd.DataFrame()
    grain = GRAIN_MAP.get(cfg.get("time_grain", "M"), "M")
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    df = df.dropna(subset=[date_col])
    if df.empty:
        return pd.DataFrame()
    df["_amt"] = pd.to_numeric(df[amt], errors="coerce")
    res = (
        df.set_index(date_col)
        .resample(grain)["_amt"]
        .agg(total="sum", average="mean", count="count")
        .reset_index()
        .rename(columns={date_col: "period"})
    )
    return res


def _charts(by_cat: pd.DataFrame, by_time: pd.DataFrame, cfg: dict) -> list[dict]:
    """Return list of {title, kind, html, png_b64} via plotly. Lazy-imported."""
    requested = cfg.get("charts") or []
    if not requested:
        return []

    import plotly.graph_objects as go
    import plotly.io as pio

    out: list[dict] = []

    def _to_artifacts(fig: go.Figure, title: str, kind: str) -> dict:
        html = pio.to_html(fig, full_html=False, include_plotlyjs="cdn",
                           config={"displaylogo": False})
        png_b64 = ""
        try:
            img_bytes = fig.to_image(format="png", width=900, height=420, scale=2)
            import base64
            png_b64 = base64.b64encode(img_bytes).decode("ascii")
        except Exception:  # noqa: BLE001
            png_b64 = ""
        return {"title": title, "kind": kind, "html": html, "png_b64": png_b64}

    if "trend_line" in requested and not by_time.empty:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=by_time["period"], y=by_time["total"],
                                 mode="lines+markers", name="Total"))
        fig.update_layout(title="Trend over time", margin=dict(l=40, r=20, t=50, b=40),
                          xaxis_title="Period", yaxis_title="Total")
        out.append(_to_artifacts(fig, "Trend over time", "trend_line"))

    if "category_bar" in requested and not by_cat.empty and "total" in by_cat.columns:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=by_cat["category"].astype(str), y=by_cat["total"],
                             name="Total"))
        fig.update_layout(title="By category", margin=dict(l=40, r=20, t=50, b=40),
                          xaxis_title="Category", yaxis_title="Total")
        out.append(_to_artifacts(fig, "By category", "category_bar"))

    if "category_pie" in requested and not by_cat.empty and "total" in by_cat.columns:
        fig = go.Figure()
        fig.add_trace(go.Pie(labels=by_cat["category"].astype(str),
                             values=by_cat["total"]))
        fig.update_layout(title="Category share", margin=dict(l=40, r=20, t=50, b=40))
        out.append(_to_artifacts(fig, "Category share", "category_pie"))

    return out


def analyze(df: pd.DataFrame, cfg: dict | str | None) -> AnalysisResult:
    cfg = merge_config(cfg)
    if cfg.get("kind") == "custom" or not cfg.get("amount_column"):
        return AnalysisResult(effective=cfg, notes=["analysis skipped (no amount_column)"])

    df = df.copy()
    df, notes = _filter_df(df, cfg)

    summary = _summary(df, cfg)
    by_cat = _by_category(df, cfg)
    by_time = _by_time(df, cfg)
    charts = _charts(by_cat, by_time, cfg)

    return AnalysisResult(
        summary=summary,
        by_category=by_cat,
        by_time=by_time,
        chart_specs=charts,
        effective=cfg,
        notes=notes,
    )


def distinct_categories(df: pd.DataFrame, cfg: dict | str | None) -> list[str]:
    cfg = merge_config(cfg)
    cat = cfg.get("category_column")
    if not cat or cat not in df.columns:
        return []
    s = df[cat].dropna().astype(str).unique().tolist()
    s.sort()
    return s[:200]
