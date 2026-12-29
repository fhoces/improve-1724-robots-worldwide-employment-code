"""A second, separate version of the chain for the tests: written apart from code/pipeline.py, with loops over
dictionaries, numpy.polyfit for the trends and statsmodels for the regressions. Always reads the default choices of
code/settings.json (planted errors are passed to the chain only), so that a wrong setting in the chain shows up."""
import json
import os

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
S = {k: v["value"] for k, v in json.load(open(os.path.join(HERE, "..", "code", "settings.json"))).items() if k[0] != "_"}
Y = list(range(S["years"][0], S["years"][1] + 1))


def robots(folder):
    d = pd.read_csv(os.path.join(folder, "ifr_industry.csv"), dtype={"industry_code": str})
    st = {(r.country, int(r.year), r.industry_code): float(r.operational_stock) for r in d.itertuples()}
    na = S["north_america"]
    split = {c: min(y for (cc, y, k) in st if cc == c) for c in na["impute"]}
    codes = sorted({k for (_, _, k) in st})
    for c in na["impute"]:
        f = split[c]
        for k in codes:
            a, b = st.get((c, f, k)), st.get((c, Y[-1], k))
            if a and b and a > 0 and b > 0:
                g = np.log(b / a) / (Y[-1] - f)
                for y in range(Y[0], f):
                    st[(c, y, k)] = a * np.exp(g * (y - f))
    for y in range(Y[0], min(split.values())):
        for k in codes:
            if (na["label"], y, k) in st:
                v = st[(na["label"], y, k)] - sum(st.get((c, y, k), 0.0) for c in na["impute"])
                st[("United States", y, k)] = max(v, 0.0)
    out = {}
    for c_name, iso in S["ifr_country_to_wiod"].items():
        for y in Y:
            sec = {s: sum(st.get((c_name, y, k), 0.0) for k in m["ifr"]) for s, m in S["sector_map"].items()}
            tot = sum(sec.values())
            u = sum(st.get((c_name, y, k), 0.0) for k in S["unspecified_codes"])
            for s, v in sec.items():
                out[(iso, s, y)] = v * (1 + u / tot) if tot > 0 else v
    return out


def wiod(folder):
    sea = pd.read_excel(os.path.join(folder, "Socio_Economic_Accounts.xlsx"), sheet_name="DATA")
    raw = pd.read_excel(os.path.join(folder, "Exchange_Rates.xlsx"), sheet_name="EXR", header=None)
    r0 = [i for i in range(len(raw)) if str(raw.iat[i, 0]).strip() == "Country"][0]
    rate = {}
    for i in range(r0 + 1, len(raw)):
        for j in range(2, raw.shape[1]):
            rate[(raw.iat[i, 1], int(str(raw.iat[r0, j])[1:]))] = float(raw.iat[i, j])
    c2s = {w: s for s, m in S["sector_map"].items() for w in m["wiod"]}
    # China: EMPE blank in WIOD; EMP stands in (Table 1, part A)
    no_empe = {c for c, g in sea[sea["variable"] == "EMPE"].groupby("country") if g[list(range(2000, 2015))].isna().all().all()}
    sea = sea[~((sea["variable"] == "EMPE") & sea["country"].isin(no_empe))].copy()
    sea.loc[(sea["variable"] == "EMP") & sea["country"].isin(no_empe), "variable"] = "EMPE"
    sea = sea[sea["code"].isin(c2s) & sea["variable"].isin(["EMPE", "VA", "COMP", "K"])]
    tot = {}
    for r in sea.itertuples(index=False):
        for y in Y:
            key = (r[0], c2s[r[3]], y, r[1])
            tot[key] = tot.get(key, 0.0) + float(getattr(r, f"_{4 + y - 2000}"))
    return tot, rate


def cross_section(folder):
    R = robots(folder)
    T, rate = wiod(folder)
    rows = []
    for (c, s) in sorted({(c, s) for (c, s, y) in R}):
        if (c, s, Y[0], "EMPE") not in T:
            continue
        r = np.array([R[(c, s, y)] for y in Y])
        if not np.all(r > 0):
            continue
        n = np.array([T[(c, s, y, "EMPE")] for y in Y])
        va = np.array([T[(c, s, y, "VA")] * rate[(c, y)] for y in Y])
        w = np.array([T[(c, s, y, "COMP")] * rate[(c, y)] / T[(c, s, y, "EMPE")] for y in Y])
        rows.append({"country": c, "sector": s, "dN": np.polyfit(Y, np.log(n), 1)[0], "dR": np.polyfit(Y, np.log(r), 1)[0],
                     "dVA": np.polyfit(Y, np.log(va), 1)[0], "dW": np.polyfit(Y, np.log(w), 1)[0], "weight": n[0],
                     "ratio": n[0] / (T[(c, s, Y[0], "K")] * rate[(c, Y[0])])})
    k = pd.DataFrame(rows)
    k["li"] = (k["ratio"] > k.groupby("country")["ratio"].transform("mean")).astype(float)
    k["dRxli"] = k["dR"] * k["li"]
    k["group"] = np.where(k["country"].isin(S["developed"]), "developed", "emerging")
    return k


def ols(k, inter):
    regs = ["dR", "dRxli", "li"] if inter else ["dR", "li"]
    X = pd.concat([k[regs + ["dVA", "dW"]], pd.get_dummies(k["country"], drop_first=True, dtype=float),
                   pd.get_dummies(k["sector"], drop_first=True, dtype=float)], axis=1)
    X = sm.add_constant(X)
    m = sm.WLS(k["dN"], X, weights=k["weight"]).fit(cov_type="HC1")
    return {r: (m.params[r], m.bse[r]) for r in regs}, int(m.nobs)
