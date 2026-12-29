"""Made-up input files in the layout of the real ones, with coefficients we set. They never give a number of the paper.

python3 test/make_fake.py <out folder> <realistic|exact> [seed]

WIOD files: the layout of the 2016 release (sheet DATA: country, variable, description, code, 2000..2014; 43 countries,
16 variables, 56 industries, 38,528 rows; sheet EXR with its title rows). IFR files: one row per country, year and code,
integer stocks (realistic), North America as one record before 2011, two IFR countries outside WIOD, codes outside the 15
sectors, an unspecified code. Cells with a zero stock in early years are set so that 360 developed and 117 emerging cells
remain, the sizes of Tables 3 and 4. "exact": no noise and no rounding, so the chain recovers the set coefficients exactly.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SET = {k: v["value"] for k, v in json.load(open(os.path.join(HERE, "..", "code", "settings.json"))).items() if k[0] != "_"}

TRUE = {"developed": {"b1": -0.03, "b2": 0.01, "b3": 0.002}, "emerging": {"b1": -0.34, "b2": -0.02, "b3": -0.01},
        "b4": 0.5, "b5": -0.4}
TARGET_KEPT = {"developed": 360, "emerging": 117}
VARS = ["CAP", "COMP", "EMP", "EMPE", "GO", "GO_PI", "GO_QI", "H_EMPE", "II", "II_PI", "II_QI", "K", "LAB", "VA", "VA_PI", "VA_QI"]
WIOD_CODES = ["A01", "A02", "A03", "B", "C10-C12", "C13-C15", "C16", "C17", "C18", "C19", "C20", "C21", "C22", "C23", "C24",
              "C25", "C26", "C27", "C28", "C29", "C30", "C31_C32", "C33", "D35", "E36", "E37-E39", "F", "G45", "G46", "G47",
              "H49", "H50", "H51", "H52", "H53", "I", "J58", "J59_J60", "J61", "J62_J63", "K64", "K65", "K66", "L68",
              "M69_M70", "M71", "M72", "M73", "M74_M75", "N", "O84", "P85", "Q", "R_S", "T", "U"]
APPS = ["111", "112", "113", "114", "115", "116", "117", "118", "119", "161", "162", "163", "164", "165", "166", "171",
        "179", "191", "192", "193", "198", "201", "202", "203", "208", "211", "212", "213", "219"]
YEARS_SEA = list(range(2000, 2015))
YEARS_IFR = list(range(2004, 2016))
SPLIT = 2011  # first year with separate records for Mexico and Canada in the made-up IFR file


def main(out, mode, seed=7):
    exact = mode == "exact"
    rng = np.random.default_rng(seed)
    rng_emp = np.random.default_rng(int(seed) + 1000)  # separate stream: the other made-up values do not change
    os.makedirs(out, exist_ok=True)
    name_of = {v: k for k, v in SET["ifr_country_to_wiod"].items()}
    sample = sorted(name_of)
    sea_c = sorted(sample + ["CYP", "LUX"])
    sectors = list(SET["sector_map"])
    dev = set(SET["developed"])
    t05 = np.arange(2005, 2015) - 2005

    # country sizes and exchange rates
    size = {c: float(np.exp(rng.normal(9.0, 1.3))) for c in sea_c}
    for c, s in {"CHN": 8.6e5, "IND": 3.1e5, "USA": 1.4e5, "JPN": 5.3e4, "MLT": 170}.items():
        size[c] = s
    rate = {}
    for c in sea_c:
        r0 = 1.0 if c == "USA" else float(np.exp(rng.normal(-1, 2)))
        rate[c] = {y: (1.0 if c == "USA" else r0 * float(np.exp(0.03 * rng.standard_normal() + 0.01 * (y - 2000))))
                   for y in YEARS_SEA}
    sec_share = {s: float(w) for s, w in zip(sectors, rng.dirichlet(np.ones(len(sectors)) * 2))}

    # TP: application shares that even out at a country rate
    tp_rate = {c: float(rng.uniform(0.0, 0.08)) for c in sample}
    base_app = {c: rng.dirichlet(np.ones(len(APPS)) * 0.4) for c in sample}

    def app_shares(c, y):
        lam = 1 - np.exp(-tp_rate[c] * (y - 2000))
        return (1 - lam) * base_app[c] + lam / len(APPS)

    gtp = {}
    for c in sample:  # the generator's own TP trend (not the chain's function)
        v = [np.log(1 / np.std(app_shares(c, y), ddof=1)) for y in range(2005, 2015)]
        gtp[c] = float(np.polyfit(t05, v, 1)[0])

    # cells: which drop (zero robots in early years), smallest first within each group
    cells = [(c, s) for c in sample for s in sectors]
    small = {cs: np.log(size[cs[0]]) + np.log(sec_share[cs[1]]) + rng.normal(0, 0.5) for cs in cells}
    dropped = set()
    for grp, n_keep in TARGET_KEPT.items():
        # North American cells never drop: their early years are imputed from later growth (p. 2), never zero
        gcells = sorted([cs for cs in cells if (cs[0] in dev) == (grp == "developed")
                         and cs[0] not in ("USA", "MEX", "CAN")], key=lambda cs: small[cs])
        n_drop = sum(1 for cs in cells if (cs[0] in dev) == (grp == "developed")) - n_keep
        left = {c: len(sectors) for c in sample}
        for cs in gcells:
            if n_drop == 0:
                break
            if left[cs[0]] > 3:  # every country keeps at least three cells
                dropped.add(cs)
                left[cs[0]] -= 1
                n_drop -= 1

    # robots per thousand employees: high in automotive and electronics, low outside manufacturing (Table 2)
    dens = {s: (2.5 if s in ("Automotive", "Electronics") else 1.0 if s in ("Rubber, plastic and mineral products",
            "Basic metals", "Metal products", "Industrial machinery", "Chemicals", "Food and beverages") else -2.5)
            for s in sectors}
    # cell values in 2005 and trends
    rec = {}
    for c, s in cells:
        e05 = size[c] * sec_share[s] * float(np.exp(rng.normal(0, 0.3)))
        k05 = e05 / float(np.exp(rng.normal(-5, 0.6)))  # employees per million dollars of capital
        rec[(c, s)] = {"E05": e05, "K05usd": k05, "gVA": float(rng.normal(0.04, 0.04)), "gW": float(rng.normal(0.03, 0.03)),
                       "gR": 0.6 * gtp[c] + float(rng.normal(0.08, 0.06)), "R05": e05 * float(np.exp(rng.normal(-1.0, 1.2) + dens[s])) + 20,
                       "VA05": e05 * float(np.exp(rng.normal(-3, 0.4))), "W05": float(np.exp(rng.normal(-4, 0.5)))}
    # labour intensity, computed here from the 2005 values of the kept cells (mean of ratios within the country)
    for c in sample:
        kept = [(c, s) for s in sectors if (c, s) not in dropped]
        m = np.mean([rec[cs]["E05"] / rec[cs]["K05usd"] for cs in kept])
        for cs in kept:
            rec[cs]["li"] = float(rec[cs]["E05"] / rec[cs]["K05usd"] > m)
    cfx = {c: (0.0 if exact else float(rng.normal(0, 0.01))) for c in sample}
    sfx = {s: float(rng.normal(0, 0.01)) for s in sectors}
    for (c, s), r in rec.items():
        if (c, s) in dropped:
            r["gN"] = float(rng.normal(0.01, 0.02))
            continue
        b = TRUE["developed" if c in dev else "emerging"]
        u = 0.0 if exact else float(rng.normal(0, 0.01))
        r["gN"] = (b["b1"] * r["gR"] + b["b2"] * r["gR"] * r["li"] + b["b3"] * r["li"] + TRUE["b4"] * r["gVA"]
                   + TRUE["b5"] * r["gW"] + cfx[c] + sfx[s] + u)

    def noise():
        return 0.0 if exact else float(rng.normal(0, 0.02))

    # ---------------- SEA
    code2sec = {w: s for s, m in SET["sector_map"].items() for w in m["wiod"]}
    rows = []
    emp_ratio = {(c, code): float(rng_emp.uniform(1.0, 2.0)) for c in sea_c for code in WIOD_CODES}
    emp_trend = {(c, code): float(rng_emp.normal(-0.01, 0.01)) for c in sea_c for code in WIOD_CODES}
    for c in sea_c:
        for code in WIOD_CODES:
            sec = code2sec.get(code)
            n_codes = len(SET["sector_map"][sec]["wiod"]) if sec else 1
            sh = float(rng.uniform(0.5, 1.5)) if sec else None
            vals = {v: [] for v in VARS}
            for y in YEARS_SEA:
                t = y - 2005
                if sec and c in sample:
                    r = rec[(c, sec)]
                    # constant shares within a sector (shares normalised below)
                    empe = r["E05"] * np.exp(r["gN"] * t + (noise() if y != 2005 else 0.0))
                    va_usd = r["VA05"] * np.exp(r["gVA"] * t + noise())
                    w_usd = r["W05"] * np.exp(r["gW"] * t + noise())
                    k_usd = r["K05usd"] * np.exp(0.03 * t)
                else:
                    empe = size[c] * 0.02 * np.exp(0.01 * t + noise())
                    va_usd = empe * 0.05 * np.exp(0.03 * t)
                    w_usd = 0.02 * np.exp(0.02 * t)
                    k_usd = empe * 150
                vals["EMPE"].append(empe)
                vals["VA"].append(va_usd / rate[c][y])
                vals["COMP"].append(w_usd * empe / rate[c][y])
                vals["K"].append(k_usd / rate[c][y])
            for y_i, y in enumerate(YEARS_SEA):
                empe = vals["EMPE"][y_i]
                # persons engaged over employees varies by country, industry and year, as in WIOD (1.0 to 2.4 in 2014);
                # China keeps a fixed ratio, since its EMP stands in for the blank EMPE (second check, 28 December 2026)
                vals["EMP"].append(empe * (1.15 if c == "CHN" else emp_ratio[(c, code)] * float(np.exp(emp_trend[(c, code)] * (y - 2005)))))
                vals["H_EMPE"].append(empe * 1800)
                vals["LAB"].append(vals["COMP"][y_i] * 1.1)
                vals["CAP"].append(vals["VA"][y_i] - vals["LAB"][y_i] * 0.9)
                vals["GO"].append(vals["VA"][y_i] * 2.2)
                vals["II"].append(vals["VA"][y_i] * 1.2)
                for v in ("GO_PI", "II_PI", "VA_PI", "GO_QI", "II_QI", "VA_QI"):
                    vals[v].append(100 * (1 + 0.02 * (y - 2010)))
            for v in VARS:
                rows.append((c, v, code, sh, n_codes, vals[v]))
    # normalise the within-sector shares so that the codes of a sector add up to the sector series (extensive vars only)
    shares = {}
    for c, v, code, sh, n, _ in rows:
        sec = code2sec.get(code)
        if sec:
            shares.setdefault((c, sec, v), []).append(sh)
    desc = {code: f"Industry {code} (made up)" for code in WIOD_CODES}
    out_rows = []
    for c, v, code, sh, n, series in rows:
        sec = code2sec.get(code)
        f = sh / sum(shares[(c, sec, v)]) if (sec and not v.endswith(("_PI", "_QI"))) else 1.0
        out_rows.append([c, v, desc[code], code] + [x * f for x in series])
    sea = pd.DataFrame(out_rows, columns=["country", "variable", "description", "code"] + YEARS_SEA)
    sea.loc[(sea["country"] == "CHN") & sea["variable"].isin(["EMPE", "H_EMPE"]), YEARS_SEA] = np.nan  # blank, as in WIOD
    sea = sea.sort_values(["country", "variable"], kind="stable")
    with pd.ExcelWriter(os.path.join(out, "Socio_Economic_Accounts.xlsx")) as w:
        pd.DataFrame({"WIOD Socio Economic Accounts": ["Made-up file in the layout of the 2016 release"]}).to_excel(
            w, sheet_name="Notes", index=False)
        sea.to_excel(w, sheet_name="DATA", index=False)
    head = [["Exchange rates used in constructing the International SUTs and WIOTs"] + [None] * 16,
            ["US$ per Unit of Local currency"] + [None] * 16, [None] * 17,
            ["Country", "Acronym"] + [f"_{y}" for y in YEARS_SEA]]
    body = [[f"Country {c}", c] + [rate[c][y] for y in YEARS_SEA] for c in sea_c]
    with pd.ExcelWriter(os.path.join(out, "Exchange_Rates.xlsx")) as w:
        pd.DataFrame({"Exchange rates": ["Source: made up, layout of the WIOD November 2016 release"]}).to_excel(
            w, sheet_name="Notes", index=False)
        pd.DataFrame(head + body).to_excel(w, sheet_name="EXR", index=False, header=["Exchange rates used in constructing "
                                                                                       "the International SUTs and WIOTs"] + [f"Unnamed: {i}" for i in range(1, 17)])

    # ---------------- IFR, industries
    sec2ifr = {s: m["ifr"] for s, m in SET["sector_map"].items()}
    ifr = {}  # (country name, year, code) -> stock
    for c in sample:
        f_uns = float(rng.uniform(0.05, 0.3))
        if exact and c in ("USA", "MEX", "CAN"):
            f_uns = 0.0  # a sum of sectors is not log-linear, so its back-cast is not exact; keep "exact" exact
        ifr_sh = {s: rng.dirichlet(np.ones(len(sec2ifr[s])) * 3) for s in sectors}
        other = {k: float(np.exp(rng.normal(4, 1))) for k in ("30", "91", "90")}
        for y in YEARS_IFR:
            t = y - 2005
            kept_raw = 0.0
            for s in sectors:
                r = rec[(c, s)]
                star = r["R05"] * np.exp(r["gR"] * t + noise())
                if (c, s) in dropped and y <= 2007:
                    star = 0.0
                raw = star / (1 + f_uns)
                for code, sh in zip(sec2ifr[s], ifr_sh[s]):
                    ifr[(name_of[c], y, code)] = raw * sh
                kept_raw += raw
            ifr[(name_of[c], y, "99")] = f_uns * kept_raw
            for k, v in other.items():
                ifr[(name_of[c], y, k)] = v * np.exp(0.05 * t)
            manuf = [k for k in ("10-12", "13-15", "16", "17-18", "19", "20-21", "22", "23", "24", "25", "26-27", "28", "29",
                                 "30", "91")]
            ifr[(name_of[c], y, "D")] = sum(ifr[(name_of[c], y, k)] for k in manuf)  # aggregate rows, as in IFR files
            ifr[(name_of[c], y, "TOTAL")] = sum(v for (n, yy, k), v in list(ifr.items()) if n == name_of[c] and yy == y
                                                and k not in ("D", "TOTAL"))
    for nm in ("Thailand", "Argentina"):
        for y in YEARS_IFR:
            for code in ["A-B", "C", "10-12", "24", "29", "99"]:
                ifr[(nm, y, code)] = float(np.exp(rng.normal(5, 1)))
    app = {}
    for c in sample:
        for y in YEARS_IFR:
            tot = ifr[(name_of[c], y, "TOTAL")]
            sh = app_shares(c, y)
            for a, s_ in zip(APPS, sh):
                app[(name_of[c], y, a)] = tot * s_ * 0.9
            for cls in sorted({a[:2] + "0" for a in APPS}):  # class totals, as in IFR files
                app[(name_of[c], y, cls)] = sum(app[(name_of[c], y, a)] for a in APPS if a[:2] + "0" == cls)
            app[(name_of[c], y, "900")] = tot * 0.1
            app[(name_of[c], y, "TOTAL")] = tot
    for nm in ("Thailand", "Argentina"):
        for y in YEARS_IFR:
            for a in APPS[:5] + ["900"]:
                app[(nm, y, a)] = float(np.exp(rng.normal(5, 1)))

    def to_frame(d, key):
        df = pd.DataFrame([(n, y, k, v) for (n, y, k), v in d.items()], columns=["country", "year", key, "operational_stock"])
        if not exact:
            df["operational_stock"] = df["operational_stock"].round().astype(int)
        # North America as one record before the split
        na = SET["north_america"]
        early = df["country"].isin(na["members"]) & (df["year"] < SPLIT)
        agg = df[early].groupby(["year", key], as_index=False)["operational_stock"].sum()
        agg.insert(0, "country", na["label"])
        df = pd.concat([df[~early], agg], ignore_index=True)
        return df.sort_values(["country", "year", key], kind="stable")

    to_frame(ifr, "industry_code").to_csv(os.path.join(out, "ifr_industry.csv"), index=False)
    to_frame(app, "application_code").to_csv(os.path.join(out, "ifr_application.csv"), index=False)

    truth = {"mode": mode, "seed": seed, "true": TRUE, "kept": TARGET_KEPT, "cells_after_merge": len(cells),
             "dropped": sorted(f"{c}|{s}" for c, s in dropped),
             "cells": {f"{c}|{s}": {k: rec[(c, s)].get(k) for k in ("gN", "gR", "gVA", "gW", "li")}
                       for c, s in cells if (c, s) not in dropped}}
    json.dump(truth, open(os.path.join(out, "truth.json"), "w"), indent=1)
    print(f"made-up {mode} files in {out}: {len(cells)} cells, {len(dropped)} with zero robots in early years")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 7)
