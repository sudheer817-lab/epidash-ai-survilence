"""Forecasting with automatic model selection, backtesting and explainability.

Candidates: recent-mean baseline, seasonal-naive (level adjusted), Ridge and
Gradient Boosting on lag/seasonal features, and a Ridge+GBM ensemble. Each is
scored by rolling-origin backtests on the latest weeks; the lowest-MAE model is
used for the forecast. Reports forecast skill versus the naive baseline,
approximate 80% intervals from backtest errors, and permutation-based drivers.
"""
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge

from .. import store
from . import surveillance

warnings.filterwarnings("ignore", category=UserWarning)

FEATURES = [f"lag{i}" for i in range(1, 9)] + ["roll4", "roll13", "last_year", "sin1", "cos1", "sin2", "cos2", "momentum"]
GROUPS = {
    "Recent weeks (lags)": [f"lag{i}" for i in range(1, 9)],
    "Recent average level": ["roll4", "roll13"],
    "Same weeks last year": ["last_year"],
    "Seasonality (time of year)": ["sin1", "cos1", "sin2", "cos2"],
    "Short-term momentum": ["momentum"],
}
MIN_ML_WEEKS = 90
MIN_ANY_WEEKS = 20


def _row(hist: np.ndarray, d: pd.Timestamp) -> list:
    L = np.log1p(hist)
    n = len(L)
    lags = [L[-i] if n >= i else L[0] for i in range(1, 9)]
    roll4, roll13 = L[-4:].mean(), L[-13:].mean()
    ly = L[n - 53:n - 50].mean() if n >= 53 else roll13
    ang = 2 * np.pi * float(d.isocalendar().week) / 52.18
    return lags + [roll4, roll13, ly, np.sin(ang), np.cos(ang), np.sin(2 * ang), np.cos(2 * ang), lags[0] - lags[3]]


def _train_matrix(y, dates):
    X, T = [], []
    for t in range(60, len(y)):
        X.append(_row(y[:t], dates[t]))
        T.append(np.log1p(y[t]))
    return np.asarray(X), np.asarray(T)


def _next_dates(last: pd.Timestamp, h: int):
    return [last + pd.Timedelta(days=7 * (i + 1)) for i in range(h)]


def _ml_predict(models, y, dates, h):
    hist = list(y)
    out = []
    for d in _next_dates(dates[-1], h):
        row = np.asarray([_row(np.asarray(hist), d)])
        p = float(np.mean([m.predict(row)[0] for m in models]))
        v = max(np.expm1(p), 0.0)
        out.append(v)
        hist.append(v)
    return np.asarray(out)


def _fit(kind, y, dates):
    X, T = _train_matrix(y, dates)
    models = []
    if kind in ("ridge", "ensemble"):
        models.append(Ridge(alpha=1.0).fit(X, T))
    if kind in ("gbm", "ensemble"):
        models.append(GradientBoostingRegressor(n_estimators=120, max_depth=3, learning_rate=0.05,
                                                subsample=0.8, random_state=0).fit(X, T))
    return models


def _forecast_with(name, y, dates, h):
    if name == "recent_mean":
        return np.full(h, float(np.mean(y[-4:])))
    if name == "damped_trend":
        ly = np.log1p(np.asarray(y[-5:], float))
        slope = float(np.polyfit(np.arange(len(ly)), ly, 1)[0])
        slope = float(np.clip(slope, -0.35, 0.35))
        out, level = [], ly[-1]
        for i in range(h):
            level += slope * (0.6 ** (i + 1))
            out.append(max(np.expm1(level), 0.0))
        return np.asarray(out)
    if name == "seasonal_naive":
        n = len(y)
        if n < 56:
            return np.full(h, float(np.mean(y[-4:])))
        last = np.mean(y[n - 4:])
        ly = np.mean(y[n - 56:n - 52])
        adj = float(np.clip((last + 1) / (ly + 1), 0.5, 2.0))
        out = []
        for i in range(h):
            idx = n + i - 52
            out.append(np.mean(y[max(idx - 1, 0):idx + 2]) * adj)
        return np.asarray(out)
    return _ml_predict(_fit(name, y, dates), y, dates, h)


def _metrics(actual, pred):
    actual, pred = np.asarray(actual, float), np.asarray(pred, float)
    mae = float(np.mean(np.abs(actual - pred)))
    smape = float(np.mean(2 * np.abs(actual - pred) / (np.abs(actual) + np.abs(pred) + 1e-9)) * 100)
    return mae, smape


def _candidates(n):
    c = ["recent_mean", "damped_trend", "seasonal_naive"]
    if n >= MIN_ML_WEEKS:
        c += ["ridge", "gbm", "ensemble"]
    return c


def _backtest(y, dates, h=4, origins=(16, 12, 8, 4)):
    n = len(y)
    res = {c: {"act": [], "pred": [], "logerr": []} for c in _candidates(n - max(origins))}
    for o in origins:
        cut = n - o
        if cut < MIN_ANY_WEEKS:
            continue
        yt, dt, actual = y[:cut], dates[:cut], y[cut:cut + h]
        for name in list(res):
            try:
                p = _forecast_with(name, yt, dt, len(actual))
            except Exception:
                continue
            res[name]["act"] += list(actual)
            res[name]["pred"] += list(p)
            res[name]["logerr"] += list(np.log1p(actual) - np.log1p(p))
    return res


def _outbreak_override(y, pred, h):
    """If the latest week is a confirmed alert, use a damped-trend outbreak projection."""
    n = len(y)
    if n >= 12 and surveillance.evaluate(np.asarray(y, float), n - 1)["flagged"]:
        return _forecast_with("damped_trend", y, None, h), True
    return pred, False


def _drivers(y, dates):
    X, T = _train_matrix(y, dates)
    gbm = GradientBoostingRegressor(n_estimators=120, max_depth=3, learning_rate=0.05, subsample=0.8, random_state=0).fit(X, T)
    k = min(80, len(X))
    imp = permutation_importance(gbm, X[-k:], T[-k:], n_repeats=5, random_state=0).importances_mean
    imp = np.clip(imp, 0, None)
    tot = imp.sum() or 1.0
    by_feat = dict(zip(FEATURES, imp))
    out = [{"driver": g, "share_pct": round(float(100 * sum(by_feat[f] for f in fs) / tot), 1)} for g, fs in GROUPS.items()]
    return sorted(out, key=lambda r: -r["share_pct"])


@store.memo
def forecast(disease: str, region: str = "ALL", horizon: int = 4, explain: bool = True) -> dict:
    s, pop, label = store.series(disease, region)
    y = s.to_numpy(float)
    dates = list(s.index)
    n = len(y)
    if n < MIN_ANY_WEEKS:
        raise ValueError("Not enough history to forecast (need at least 20 weeks).")
    bt = _backtest(y, dates)
    scores = {}
    for name, r in bt.items():
        if r["act"]:
            mae, smape = _metrics(r["act"], r["pred"])
            scores[name] = {"mae": round(mae, 2), "smape_pct": round(smape, 1), "n_points": len(r["act"])}
    best = min(scores, key=lambda k: scores[k]["mae"]) if scores else "recent_mean"
    naive_mae = scores.get("recent_mean", {}).get("mae")
    skill = None
    if naive_mae and best in scores and naive_mae > 0:
        skill = round(1 - scores[best]["mae"] / naive_mae, 3)
    pred = _forecast_with(best, y, dates, horizon)
    pred, outbreak = _outbreak_override(y, pred, horizon)
    errs = np.asarray(bt.get(best, {}).get("logerr", []), float)
    sigma = max(float(errs.std()) if len(errs) > 3 else 0.25, 0.08)
    if outbreak:
        sigma = max(sigma * 1.5, 0.3)
    lp = np.log1p(pred)
    widths = 1.2816 * sigma * (1 + 0.25 * np.arange(horizon))
    lo, hi = np.expm1(lp - widths), np.expm1(lp + widths)
    fut = _next_dates(dates[-1], horizon)
    out = {
        "disease": disease, "region": label, "population_k": pop, "horizon": horizon,
        "model": "damped_trend (outbreak mode)" if outbreak else best, "outbreak_mode": outbreak,
        "backtest": [{"model": k, **v, "selected": k == best} for k, v in sorted(scores.items(), key=lambda kv: kv[1]["mae"])],
        "skill_vs_naive": skill,
        "interval_note": ("Approximate 80% interval from backtest errors" + (", widened because an outbreak is in progress." if outbreak else ".")),
        "history": [{"week_start": str(d.date()), "cases": int(v)} for d, v in zip(dates[-52:], y[-52:])],
        "forecast": [{"week_start": str(d.date()), "predicted": round(float(p), 1),
                      "lower": round(float(max(l, 0)), 1), "upper": round(float(u), 1)}
                     for d, p, l, u in zip(fut, pred, lo, hi)],
    }
    last4 = float(np.mean(y[-4:]))
    out["change_vs_last4wk_pct"] = round(100 * (float(np.mean(pred)) - last4) / max(last4, 1.0), 1)
    if explain and n >= MIN_ML_WEEKS:
        try:
            out["drivers"] = _drivers(y, dates)
        except Exception:
            out["drivers"] = []
    else:
        out["drivers"] = []
    return out


def quick_forecast(y: np.ndarray, dates, horizon: int = 4) -> np.ndarray:
    """Fast single-model (Ridge) forecast used for portfolio-wide views."""
    if len(y) < MIN_ML_WEEKS:
        pred = _forecast_with("recent_mean", y, dates, horizon)
    else:
        pred = _forecast_with("ridge", y, dates, horizon)
    return _outbreak_override(y, pred, horizon)[0]
