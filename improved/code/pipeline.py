"""Chain of "Robots worldwide" (Carbonero, Ernst and Weber, ILO Research Department Working Paper 36, 2018), written from
the paper by the census project. Every open choice is read from settings.json. Our code, never run on the authors' data.

Steps (paper page in brackets): merge IFR robot stocks with the WIOD Socio Economic Accounts by country and sector [2, 6];
impute Mexico and Canada before they are separate [2]; dollars at WIOD rates [2]; trends = OLS slope of the log on a
linear year trend, 2005-2014 [7, table notes]; labour-intensity dummy in 2005 [7]; equation 2 by weighted least squares
with country and sector fixed effects, weights = employment in 2005, robust errors [8, table notes]; IV with the TP index [7].
"""
import json
import os
import sys

import numpy as np
import pandas as pd


def load_settings(path):
    with open(path) as f:
        raw = json.load(f)
    return {k: v["value"] for k, v in raw.items() if not k.startswith("_")}


def need(path):
    if not os.path.exists(path):
        sys.exit(f"STOP: input missing: {os.path.basename(path)} (see inputs/README or the report, section 7)")
    return path


# ---------------------------------------------------------------- WIOD
def read_sea(path):
    d = pd.read_excel(need(path), sheet_name="DATA")
    years = [c for c in d.columns if str(c).isdigit()]
    long = d.melt(id_vars=["country", "variable", "code"], value_vars=years, var_name="year", value_name="value")
    long["year"] = long["year"].astype(int)
    return long


def read_exr(path):
    raw = pd.read_excel(need(path), sheet_name="EXR", header=None)
    hdr = raw.index[raw.iloc[:, 0].astype(str).str.strip() == "Country"][0]
    t = raw.iloc[hdr + 1:].copy()
    t.columns = [str(c).strip() for c in raw.iloc[hdr]]
    t = t[t["Acronym"].notna()]
    ycols = [c for c in t.columns if c.startswith("_")]
    t = t.melt(id_vars=["Acronym"], value_vars=ycols, var_name="year", value_name="usd_per_lcu")
    t["year"] = t["year"].str[1:].astype(int)
    t["usd_per_lcu"] = t["usd_per_lcu"].astype(float)
    return t.rename(columns={"Acronym": "country"})


def wiod_sector_panel(sea, exr, cfg):
    """Country x sector x year: employment, VA and wage in dollars, the labour-intensity denominator, weights."""
    code2sec = {c: s for s, m in cfg["sector_map"].items() for c in m["wiod"]}
    y0, y1 = cfg["years"]
    s = sea[sea["code"].isin(code2sec) & sea["year"].between(y0, y1)].copy()
    if cfg.get("employment_fallback", "none") == "EMP":
        # a country whose EMPE is blank in every year and industry (China in the 2016 release): EMP stands in for it
        blank = s[s["variable"] == "EMPE"].groupby("country")["value"].apply(lambda v: v.isna().all())
        for c in blank[blank].index:
            emp = s[(s["country"] == c) & (s["variable"] == "EMP")].copy()
            emp["variable"] = "EMPE"
            s = pd.concat([s[~((s["country"] == c) & (s["variable"] == "EMPE"))], emp], ignore_index=True)
    s["sector"] = s["code"].map(code2sec)
    agg = s.pivot_table(index=["country", "sector", "year"], columns="variable", values="value", aggfunc="sum",
                        dropna=False).reset_index()
    # a sector with a missing component must stay missing (pivot sums of all-NaN give 0)
    miss = s[s["value"].isna()].groupby(["country", "sector", "year", "variable"]).size()
    for (c, sec, yr, var), _ in miss.items():
        agg.loc[(agg["country"] == c) & (agg["sector"] == sec) & (agg["year"] == yr), var] = np.nan
    agg = agg.merge(exr, on=["country", "year"], how="left")
    usd = agg["usd_per_lcu"]
    emp = cfg["employment"]
    agg["N"] = agg[emp]
    agg["VA"] = agg["VA"] * usd
    if cfg["wage"] == "COMP/EMPE":
        agg["W"] = agg["COMP"] * usd / agg["EMPE"]
    elif cfg["wage"] == "LAB/EMP":
        agg["W"] = agg["LAB"] * usd / agg["EMP"]
    else:
        raise ValueError("wage")
    agg["LI_DEN"] = agg[cfg["li_denominator"]] * usd
    agg["LI_NUM"] = agg["EMPE"]
    return agg[["country", "sector", "year", "N", "VA", "W", "LI_NUM", "LI_DEN"]]


def employees_by_country(sea, year, variable="EMPE"):
    """Part A: total of a SEA variable over all industries of each country in one year (thousands)."""
    s = sea[(sea["variable"] == variable) & (sea["year"] == year)]
    return s.groupby("country")["value"].sum(min_count=1)


# ---------------------------------------------------------------- IFR
def read_ifr(path, cols, key):
    d = pd.read_csv(need(path), dtype={cols[key]: str})
    d = d.rename(columns={v: k for k, v in cols.items()})
    d["year"] = d["year"].astype(int)
    d["stock"] = pd.to_numeric(d["stock"], errors="coerce")
    return d[["country", "year", key, "stock"]]


def impute_north_america(ifr, cfg, key):
    """Mexico and Canada before their first separate year: carry each sector (or application) back with its average
    yearly log growth from the first separate year to the last year (p. 2). The US before the split: North America minus
    the imputed Mexico and Canada (floored at 0), or North America as it is (settings)."""
    na = cfg["north_america"]
    y1 = cfg["years"][1]
    out = ifr[ifr["country"] != na["label"]].copy()
    first = {}
    for c in na["impute"]:
        yrs = out.loc[out["country"] == c, "year"]
        if len(yrs) == 0:
            continue
        first[c] = yrs.min()
        cur = out[out["country"] == c].set_index([key, "year"])["stock"]
        add = []
        for k in cur.index.get_level_values(0).unique():
            s = cur.loc[k]
            fy = first[c]
            a, b = s.get(fy, np.nan), s.get(y1, np.nan)
            g = (np.log(b) - np.log(a)) / (y1 - fy) if (a > 0 and b > 0 and y1 > fy) else np.nan
            for yr in range(cfg["years"][0], fy):
                add.append({"country": c, "year": yr, key: k, "stock": a * np.exp(g * (yr - fy)) if np.isfinite(g) else np.nan})
        out = pd.concat([out, pd.DataFrame(add)], ignore_index=True)
    nar = ifr[ifr["country"] == na["label"]]
    if len(nar):
        us = [m for m in na["members"] if m not in na["impute"]][0]
        nar = nar.copy()
        if cfg["us_before_split"] == "na_minus_imputed":
            imp = out[out["country"].isin(na["impute"])].groupby(["year", key])["stock"].sum()
            nar["stock"] = (nar["stock"].values - imp.reindex(list(zip(nar["year"], nar[key]))).fillna(0).values).clip(min=0)
        nar["country"] = us
        have = set(zip(out.loc[out["country"] == us, "year"], out.loc[out["country"] == us, key]))
        nar = nar[[(y, k) not in have for y, k in zip(nar["year"], nar[key])]]
        out = pd.concat([out, nar], ignore_index=True)
    return out


def ifr_sector_panel(ifr, cfg):
    code2sec = {c: s for s, m in cfg["sector_map"].items() for c in m["ifr"]}
    y0, y1 = cfg["years"]
    d = ifr[ifr["year"].between(y0, y1)].copy()
    d["sector"] = d["industry"].map(code2sec)
    kept = d[d["sector"].notna()].groupby(["country", "sector", "year"])["stock"].sum(min_count=1).reset_index()
    if cfg["unspecified"] == "proportional":
        uns = d[d["industry"].isin(cfg["unspecified_codes"])].groupby(["country", "year"])["stock"].sum()
        tot = kept.groupby(["country", "year"])["stock"].transform("sum")
        u = pd.Series(list(zip(kept["country"], kept["year"]))).map(uns).fillna(0).values
        kept["stock"] = kept["stock"] * (1 + np.where(tot > 0, u / tot, 0))
    elif cfg["unspecified"] != "drop":
        raise ValueError("unspecified")
    kept["country"] = kept["country"].map(cfg["ifr_country_to_wiod"])
    return kept[kept["country"].notna()].rename(columns={"stock": "R"})


def tp_index(app, cfg):
    """TP_jt = 1 / standard deviation of the shares of robots across applications (p. 7)."""
    y0, y1 = cfg["years"]
    a = app["application"].astype(str)
    detail = a.str.fullmatch(r"\d{3}") & ~a.str.endswith("0")
    d = app[app["year"].between(y0, y1) & detail & ~a.isin(cfg["unspecified_application_codes"])].copy()
    if cfg["tp_level"] == "main":
        d["application"] = d["application"].str[:2] + "0"
    d = d.groupby(["country", "year", "application"])["stock"].sum().reset_index()
    d["share"] = d["stock"] / d.groupby(["country", "year"])["stock"].transform("sum")
    tp = 1.0 / d.groupby(["country", "year"])["share"].std(ddof=1)
    tp = tp.reset_index(name="TP")
    tp["country"] = tp["country"].map(cfg["ifr_country_to_wiod"])
    return tp[tp["country"].notna()]


# ---------------------------------------------------------------- trends and the cross-section
def ols_slope(y, t):
    t = np.asarray(t, float)
    y = np.asarray(y, float)
    tc = t - t.mean()
    return float((tc * (y - y.mean())).sum() / (tc * tc).sum())


def cross_section(wiod, rob, cfg):
    y0, y1 = cfg["years"]
    nyear = y1 - y0 + 1
    p = wiod.merge(rob, on=["country", "sector", "year"], how="inner")
    rows = []
    for (c, s), g in p.groupby(["country", "sector"]):
        g = g.sort_values("year")
        rec = {"country": c, "sector": s}
        ok = len(g) == nyear and g[["N", "VA", "W"]].notna().all().all() and (g[["N", "VA", "W"]] > 0).all().all()
        r = g["R"].values
        if cfg["zero_robots"] == "drop_cell":
            ok = ok and np.all(np.isfinite(r)) and np.all(r > 0)
            lr = np.log(r) if ok else None
        elif cfg["zero_robots"] == "log1p":
            ok = ok and np.all(np.isfinite(r))
            lr = np.log1p(r)
        else:
            raise ValueError("zero_robots")
        rec["kept"] = bool(ok)
        if ok:
            t = g["year"].values
            rec["dN"] = ols_slope(np.log(g["N"].values), t)
            rec["dR"] = ols_slope(lr, t)
            rec["dVA"] = ols_slope(np.log(g["VA"].values), t)
            rec["dW"] = ols_slope(np.log(g["W"].values), t)
            g0 = g[g["year"] == y0].iloc[0]
            rec["ratio05"] = g0["LI_NUM"] / g0["LI_DEN"] if g0["LI_DEN"] > 0 else np.nan
            rec["num05"], rec["den05"] = g0["LI_NUM"], g0["LI_DEN"]
            gw = g[g["year"] == cfg["weight_year"]].iloc[0]
            rec["weight"] = gw["N"]
        rows.append(rec)
    cs = pd.DataFrame(rows)
    k = cs[cs["kept"]].copy()
    if cfg["li_country_mean"] == "mean_of_ratios":
        mean = k.groupby("country")["ratio05"].transform("mean")
    else:
        mean = k.groupby("country")["num05"].transform("sum") / k.groupby("country")["den05"].transform("sum")
    k["li"] = (k["ratio05"] > mean).astype(float)
    k["dRxli"] = k["dR"] * k["li"]
    k["group"] = np.where(k["country"].isin(cfg["developed"]), "developed", "emerging")
    return k, cs


def add_tp(k, tp, cfg):
    t = {}
    for c, g in tp.groupby("country"):
        g = g.sort_values("year")
        v = np.log(g["TP"].values) if cfg["tp_log"] else g["TP"].values
        t[c] = ols_slope(v, g["year"].values)
    k = k.copy()
    k["dTP"] = k["country"].map(t)
    k["dTPxli"] = k["dTP"] * k["li"]
    return k


# ---------------------------------------------------------------- estimation
def dummies(k):
    c = pd.get_dummies(k["country"], prefix="c", drop_first=True, dtype=float)
    s = pd.get_dummies(k["sector"], prefix="s", drop_first=True, dtype=float)
    return pd.concat([c, s], axis=1)


def _vcov(X, e, w, bread, kind):
    n, kx = X.shape
    Xw = X * (w * e)[:, None]
    meat = Xw.T @ Xw
    V = bread @ meat @ bread
    if kind == "HC1":
        V = V * n / (n - kx)
    return V


def _r2(y, yhat_resid, w):
    ybar = (w * y).sum() / w.sum()
    return 1 - (w * yhat_resid ** 2).sum() / (w * (y - ybar) ** 2).sum()


def wls(k, regs, cfg, fe=True):
    y = k["dN"].values
    X = pd.concat([pd.Series(1.0, index=k.index, name="const"), k[regs + ["dVA", "dW"]], dummies(k) if fe else None], axis=1)
    X = X.loc[:, (X != 0).any()]
    w = k["weight"].values.astype(float)
    Xv = X.values.astype(float)
    XtWX = Xv.T @ (Xv * w[:, None])
    if np.linalg.matrix_rank(XtWX) < Xv.shape[1]:
        raise np.linalg.LinAlgError("collinear regressors")
    bread = np.linalg.inv(XtWX)
    b = bread @ (Xv.T @ (w * y))
    e = y - Xv @ b
    V = _vcov(Xv, e, w, bread, cfg["vcov"])
    se = np.sqrt(np.diag(V))
    names = list(X.columns)
    return {r: (b[names.index(r)], se[names.index(r)]) for r in regs}, len(y), _r2(y, e, w)


def iv2sls(k, endog, excl, exog, cfg):
    """Two-stage least squares, weighted, robust errors. Stops with a message when the excluded instruments have no
    variation left after the included regressors (the case of a country-level TP with country fixed effects)."""
    fe = cfg["iv_country_fe"] == "included"
    D = dummies(k)
    if not fe:
        D = D[[c for c in D.columns if c.startswith("s_")]]
    W1 = pd.concat([pd.Series(1.0, index=k.index, name="const"), k[exog + ["dVA", "dW"]], D], axis=1)
    W1 = W1.loc[:, (W1 != 0).any()].values.astype(float)
    Z = k[excl].values.astype(float)
    w = k["weight"].values.astype(float)
    # instruments net of the included regressors
    bw = np.linalg.lstsq(W1 * np.sqrt(w)[:, None], Z * np.sqrt(w)[:, None], rcond=None)[0]
    Zr = Z - W1 @ bw
    if np.sqrt((w[:, None] * Zr ** 2).sum(0) / (w[:, None] * (Z - Z.mean(0)) ** 2).sum(0)).min() < 1e-8:
        return {"identified": False, "message": "IV not identified: the instrument is constant within country and is "
                "absorbed by the country fixed effects (as printed in the paper)"}
    X = np.column_stack([k[endog].values.astype(float), W1])
    Zall = np.column_stack([Z, W1])
    y = k["dN"].values
    PZ = Zall @ np.linalg.solve(Zall.T @ (Zall * w[:, None]), Zall.T @ (X * w[:, None]))
    bread = np.linalg.inv(PZ.T @ (X * w[:, None]))
    b = bread @ (PZ.T @ (w * y))
    e = y - X @ b
    Xw = PZ * (w * e)[:, None]
    V = bread @ (Xw.T @ Xw) @ bread.T
    if cfg["vcov"] == "HC1":
        V = V * len(y) / (len(y) - X.shape[1])
    se = np.sqrt(np.diag(V))
    return {"identified": True, "coef": {r: (b[i], se[i]) for i, r in enumerate(endog)}, "N": len(y),
            "R2": _r2(y, e, w)}


def tables(k, cfg, with_iv=False):
    out = []
    samples = [("World", k), ("Developed", k[k["group"] == "developed"]), ("Emerging", k[k["group"] == "emerging"])]
    for name, d in samples:
        for inter in (False, True):
            regs = ["dR", "dRxli", "li"] if inter else ["dR", "li"]
            col = f"{name}{' x li' if inter else ''}"
            try:
                coef, n, r2 = wls(d, regs, cfg)
                for r in regs:
                    out.append({"table": "3 OLS", "column": col, "term": r, "coef": coef[r][0], "se": coef[r][1],
                                "N": n, "R2": r2})
            except np.linalg.LinAlgError as err:
                out.append({"table": "3 OLS", "column": col, "term": "dR", "note": str(err), "N": len(d)})
            if with_iv:
                endog = ["dR", "dRxli"] if inter else ["dR"]
                excl = ["dTP", "dTPxli"] if inter else ["dTP"]
                res = iv2sls(d, endog, excl, ["li"], cfg)
                if not res["identified"]:
                    out.append({"table": "4 IV", "column": col, "term": "dR", "note": res["message"], "N": len(d)})
                else:
                    for r in endog:
                        out.append({"table": "4 IV", "column": col, "term": r, "coef": res["coef"][r][0],
                                    "se": res["coef"][r][1], "N": res["N"], "R2": res["R2"]})
    return pd.DataFrame(out)
