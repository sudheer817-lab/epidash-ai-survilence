"""Spatial statistics: Getis-Ord Gi* hotspots and global Moran's I on a k-nearest-neighbour graph."""
import numpy as np

from .. import store


def _haversine(lat, lon):
    lat, lon = np.radians(lat), np.radians(lon)
    dlat = lat[:, None] - lat[None, :]
    dlon = lon[:, None] - lon[None, :]
    a = np.sin(dlat / 2) ** 2 + np.cos(lat)[:, None] * np.cos(lat)[None, :] * np.sin(dlon / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def knn(k: int = 5):
    d = store.load_districts()
    D = _haversine(d["lat"].to_numpy(float), d["lon"].to_numpy(float))
    np.fill_diagonal(D, np.inf)
    return np.argsort(D, axis=1)[:, :k], D


def gi_star(x: np.ndarray, nbrs: np.ndarray) -> np.ndarray:
    n = len(x)
    W = nbrs.shape[1] + 1
    xbar, s = x.mean(), x.std()
    if s == 0:
        return np.zeros(n)
    denom = s * np.sqrt((n * W - W ** 2) / (n - 1))
    out = np.empty(n)
    for i in range(n):
        out[i] = (x[i] + x[nbrs[i]].sum() - xbar * W) / denom
    return out


def morans_i(x: np.ndarray, nbrs: np.ndarray, perms: int = 499, seed: int = 0):
    n = len(x)
    z = x - x.mean()
    denom = (z ** 2).sum()
    if denom == 0:
        return 0.0, 1.0

    def stat(v):
        zz = v - v.mean()
        lag = zz[nbrs].mean(axis=1)
        return float((zz * lag).sum() / (zz ** 2).sum())

    obs = stat(x)
    rng = np.random.default_rng(seed)
    sims = np.array([stat(rng.permutation(x)) for _ in range(perms)])
    p = float((1 + (sims >= obs).sum()) / (perms + 1))
    return obs, p


def _incidence(disease: str, end_offset: int = 0, window: int = 2) -> np.ndarray:
    m = store.matrix(disease)
    dist = store.load_districts().set_index("id").loc[m.columns]
    stop = len(m) - end_offset
    cases = m.iloc[stop - window:stop].sum().to_numpy(float)
    return cases / (dist["pop_k"].to_numpy(float) / 100.0)


@store.memo
def hotspots(disease: str, k: int = 5) -> dict:
    nbrs, _ = knn(k)
    dist = store.load_districts()
    inc_now = np.log1p(_incidence(disease))
    inc_before = np.log1p(_incidence(disease, end_offset=4))
    z_now, z_before = gi_star(inc_now, nbrs), gi_star(inc_before, nbrs)
    moran, p = morans_i(inc_now, nbrs)
    raw = _incidence(disease)
    rows = []
    for i, r in dist.iterrows():
        z = float(z_now[i])
        status = "Not significant"
        if z >= 2.58:
            status = "Hotspot (99%)"
        elif z >= 1.96:
            status = "Hotspot (95%)"
        elif z <= -1.96:
            status = "Coldspot (95%)"
        trend = None
        if z >= 1.96:
            trend = "New hotspot" if z_before[i] < 1.65 else "Persistent hotspot"
        rows.append({
            "district_id": r["id"], "district": r["name"], "state": r["state"], "lat": float(r["lat"]),
            "lon": float(r["lon"]), "incidence_2wk_per_100k": round(float(raw[i]), 2), "gi_z": round(z, 2),
            "status": status, "trend": trend,
            "neighbours": [dist.iloc[j]["name"] for j in nbrs[i]],
        })
    rows.sort(key=lambda r: -r["gi_z"])
    return {"disease": disease, "k_neighbours": k, "moran_i": round(moran, 3), "moran_p": round(p, 3),
            "clustered": bool(p < 0.05 and moran > 0), "districts": rows}
