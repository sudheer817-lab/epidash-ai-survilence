"""SQLite storage plus small cached read helpers.

Every write calls bump(), which invalidates all memoised results so that
alerts, forecasts and risk scores always reflect the latest data.
"""
import functools
import sqlite3

import numpy as np
import pandas as pd

from .config import DB_PATH

_state = {"version": 0}
_cache: dict = {}


def version() -> int:
    return _state["version"]


def bump() -> None:
    _state["version"] += 1
    _cache.clear()


def memo(fn):
    """Memoise on (function, args, kwargs) until the data changes. Args must be hashable."""

    @functools.wraps(fn)
    def wrapper(*args, **kw):
        key = (fn.__module__, fn.__name__, args, tuple(sorted(kw.items())))
        if key not in _cache:
            _cache[key] = fn(*args, **kw)
        return _cache[key]

    return wrapper


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def table_exists(name: str) -> bool:
    with connect() as c:
        r = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()
    return r is not None


@memo
def load_districts() -> pd.DataFrame:
    with connect() as c:
        return pd.read_sql_query("SELECT * FROM districts ORDER BY id", c)


@memo
def load_cases() -> pd.DataFrame:
    with connect() as c:
        df = pd.read_sql_query("SELECT * FROM cases", c)
    df["week_start"] = pd.to_datetime(df["week_start"])
    return df


def write_cases(df: pd.DataFrame) -> None:
    out = df.copy()
    out["week_start"] = pd.to_datetime(out["week_start"]).dt.strftime("%Y-%m-%d")
    with connect() as c:
        out.to_sql("cases", c, if_exists="replace", index=False)
        c.execute("CREATE INDEX IF NOT EXISTS ix_cases ON cases(disease, district_id, week_start)")
    bump()


def diseases() -> list:
    from .diseases import DISEASES
    present = set(load_cases()["disease"].unique())
    return [d for d in DISEASES if d in present]


@memo
def week_index() -> pd.DatetimeIndex:
    cs = load_cases()
    return pd.date_range(cs["week_start"].min(), cs["week_start"].max(), freq="7D")


@memo
def _matrix(disease: str, what: str) -> pd.DataFrame:
    """weeks x district matrix for one disease."""
    cs = load_cases()
    sub = cs[cs["disease"] == disease]
    m = sub.pivot_table(index="week_start", columns="district_id", values=what, aggfunc="sum")
    m = m.reindex(week_index()).fillna(0.0)
    dist = load_districts()
    for d in dist["id"]:
        if d not in m.columns:
            m[d] = 0.0
    return m[sorted(m.columns)]


def matrix(disease: str, what: str = "cases") -> pd.DataFrame:
    return _matrix(disease, what)


def resolve_region(region: str):
    """Return (district ids, population in thousands, label) for ALL / state / district id."""
    dist = load_districts()
    if region in (None, "", "ALL", "India"):
        return list(dist["id"]), float(dist["pop_k"].sum()), "India"
    if region in set(dist["id"]):
        r = dist[dist["id"] == region].iloc[0]
        return [region], float(r["pop_k"]), r["name"]
    sub = dist[dist["state"].str.lower() == str(region).lower()]
    if len(sub):
        return list(sub["id"]), float(sub["pop_k"].sum()), sub.iloc[0]["state"]
    sub = dist[dist["name"].str.lower() == str(region).lower()]
    if len(sub):
        r = sub.iloc[0]
        return [r["id"]], float(r["pop_k"]), r["name"]
    raise KeyError(f"Unknown region: {region}")


@memo
def series(disease: str, region: str = "ALL", what: str = "cases"):
    """Weekly series for a disease in a region -> (pd.Series, population_k, label)."""
    ids, pop, label = resolve_region(region)
    m = matrix(disease, what)
    s = m[ids].sum(axis=1)
    s.name = label
    return s, pop, label


def get_meta(key: str, default: str = "") -> str:
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
        r = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return r[0] if r else default


def set_meta(key: str, value: str) -> None:
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
        c.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, value))
