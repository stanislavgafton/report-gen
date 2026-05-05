"""CSV/Excel cleaning pipeline.

Pure functions: read a file robustly, then apply a configurable cleaning
pipeline. Each step that drops rows or coerces cells appends a short
human-readable warning string.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

_CURRENCY_RE = re.compile(r"[\s,$€£¥₹₽]")


def _to_currency(series: pd.Series) -> pd.Series:
    def parse(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return pd.NA
        if isinstance(v, (int, float)):
            return float(v)
        s = str(v).strip()
        if not s:
            return pd.NA
        negative = s.startswith("(") and s.endswith(")")
        if negative:
            s = s[1:-1]
        s = _CURRENCY_RE.sub("", s)
        try:
            n = float(s)
        except ValueError:
            return pd.NA
        return -n if negative else n

    return series.map(parse).astype("Float64")


DEFAULT_CONFIG: dict[str, Any] = {
    "encoding": "auto",
    "delimiter": "auto",
    "header_row": 0,
    "skip_rows": 0,
    "na_tokens": ["-", "N/A", "n/a", "null", "NULL", "none", "None", ""],
    "trim_whitespace": True,
    "drop_empty_rows": True,
    "dedupe_rows": False,
    "rename": {},
    "columns_keep": [],
    "dtypes": {},
    "date_formats": {},
}

_ENCODINGS = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]


def merge_config(raw: dict | str | None) -> dict:
    if raw is None or raw == "":
        return dict(DEFAULT_CONFIG)
    if isinstance(raw, str):
        try:
            raw = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError:
            raw = {}
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(raw or {})
    return cfg


def _read_csv_bytes(data: bytes, cfg: dict) -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []

    # Encoding
    encoding = cfg.get("encoding", "auto")
    if encoding == "auto":
        text = None
        for enc in _ENCODINGS:
            try:
                text = data.decode(enc)
                if enc != "utf-8":
                    warnings.append(f"decoded with {enc} (utf-8 failed)")
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            text = data.decode("latin-1", errors="replace")
            warnings.append("decoded with latin-1 (lossy fallback)")
    else:
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            text = data.decode(encoding, errors="replace")
            warnings.append(f"some bytes were unreadable in {encoding}")

    # Delimiter
    delimiter = cfg.get("delimiter", "auto")
    if delimiter == "auto":
        sample = text[:8192]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
            delimiter = dialect.delimiter
        except csv.Error:
            delimiter = ","
            warnings.append("delimiter sniff failed → assumed ','")

    skip_rows = int(cfg.get("skip_rows", 0) or 0)
    header_row = int(cfg.get("header_row", 0) or 0)

    # pandas header= is relative to data after skiprows
    try:
        df = pd.read_csv(
            io.StringIO(text),
            sep=delimiter,
            skiprows=skip_rows or None,
            header=header_row,
            on_bad_lines="skip",
            engine="python",
        )
    except Exception as e:  # noqa: BLE001
        warnings.append(f"parse error: {type(e).__name__}: {e}")
        df = pd.DataFrame()
    return df, warnings


def read_file(path: Path, cfg: dict) -> tuple[pd.DataFrame, list[str]]:
    cfg = merge_config(cfg)
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _read_csv_bytes(path.read_bytes(), cfg)
    if suffix in {".xlsx", ".xls"}:
        skip_rows = int(cfg.get("skip_rows", 0) or 0)
        header_row = int(cfg.get("header_row", 0) or 0)
        df = pd.read_excel(path, skiprows=skip_rows or None, header=header_row)
        return df, []
    raise ValueError(f"Unsupported file type: {suffix}")


def _dedupe_columns(cols: list[str]) -> tuple[list[str], list[str]]:
    seen: dict[str, int] = {}
    out: list[str] = []
    warnings: list[str] = []
    for c in cols:
        c = str(c).lstrip("﻿").strip()
        if c in seen:
            seen[c] += 1
            new = f"{c}.{seen[c]}"
            warnings.append(f"duplicate column '{c}' renamed to '{new}'")
            out.append(new)
        else:
            seen[c] = 0
            out.append(c)
    return out, warnings


def apply_rules(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, list[str]]:
    cfg = merge_config(cfg)
    warnings: list[str] = []

    if df.empty:
        return df, warnings

    # 1. dedupe column names + strip BOM/whitespace
    new_cols, w = _dedupe_columns(list(df.columns))
    df.columns = new_cols
    warnings.extend(w)

    # 2. rename
    rename = cfg.get("rename") or {}
    if rename:
        df = df.rename(columns=rename)

    # 3. columns_keep whitelist
    keep = cfg.get("columns_keep") or []
    if keep:
        missing = [c for c in keep if c not in df.columns]
        if missing:
            warnings.append(f"columns_keep missing: {', '.join(missing)}")
        present = [c for c in keep if c in df.columns]
        if present:
            df = df[present]

    # 4. NA tokens
    na_tokens = cfg.get("na_tokens") or []
    if na_tokens:
        df = df.replace(list(na_tokens), pd.NA)

    # 5. trim whitespace on object columns
    if cfg.get("trim_whitespace", True):
        obj_cols = df.select_dtypes(include="object").columns
        for c in obj_cols:
            df[c] = df[c].map(lambda v: v.strip() if isinstance(v, str) else v)

    # 6. dtype coercion
    dtypes = cfg.get("dtypes") or {}
    date_formats = cfg.get("date_formats") or {}
    for col, target in dtypes.items():
        if col not in df.columns:
            warnings.append(f"dtypes: column '{col}' not found")
            continue
        before_na = df[col].isna().sum()
        if target in {"int", "float"}:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            if target == "int":
                # nullable int so NaN survives
                df[col] = df[col].astype("Int64")
        elif target == "date":
            fmt = date_formats.get(col)
            df[col] = pd.to_datetime(df[col], errors="coerce", format=fmt)
        elif target == "string":
            df[col] = df[col].astype("string")
        elif target == "currency":
            df[col] = _to_currency(df[col])
        else:
            warnings.append(f"dtypes: unknown type '{target}' for '{col}'")
            continue
        after_na = df[col].isna().sum()
        coerced = int(after_na - before_na)
        if coerced > 0:
            warnings.append(
                f"column '{col}': {coerced} value(s) failed {target} coercion → NaN"
            )

    # 7. drop empty rows
    if cfg.get("drop_empty_rows", True):
        before = len(df)
        df = df.dropna(how="all")
        dropped = before - len(df)
        if dropped > 0:
            warnings.append(f"dropped {dropped} fully-empty row(s)")

    # 8. dedupe rows
    if cfg.get("dedupe_rows", False):
        before = len(df)
        df = df.drop_duplicates()
        dropped = before - len(df)
        if dropped > 0:
            warnings.append(f"dropped {dropped} duplicate row(s)")

    return df.reset_index(drop=True), warnings
