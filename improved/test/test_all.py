"""Tests of the chain on made-up files: python3 test/test_all.py [--planted]

Makes two made-up sets (test/make_fake.py), runs code/run_all.py on them, and compares with the generator's set values and
with a separate version of the chain (test/independent.py). With --planted, runs five planted errors and requires each to
turn at least one check to FAILED. Writes out/checks.txt (and out/planted.txt)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import independent as IND  # noqa: E402

PY = sys.executable


def run_chain(inputs, out, code_dir=os.path.join(ROOT, "code"), settings=None):
    cmd = [PY, os.path.join(code_dir, "run_all.py"), inputs, out]
    if settings:
        cmd += ["--settings", settings]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stdout + r.stderr)
    t = pd.read_csv(os.path.join(out, "tables.tsv"), sep="\t")
    k = pd.read_csv(os.path.join(out, "cross_section.tsv"), sep="\t")
    return t, k


def get(t, table, col, term):
    r = t[(t["table"] == table) & (t["column"] == col) & (t["term"] == term)]
    return r.iloc[0] if len(r) else None


def checks_realistic(t, k, truth, ind):
    out = []
    n_dev, n_em = int((k["group"] == "developed").sum()), int((k["group"] == "emerging").sum())
    out.append(("C1 kept cells developed", truth["kept"]["developed"], n_dev, n_dev == truth["kept"]["developed"]))
    out.append(("C1 kept cells emerging", truth["kept"]["emerging"], n_em, n_em == truth["kept"]["emerging"]))
    n_chn = int((k["country"] == "CHN").sum())
    out.append(("C1 China cells kept (EMPE blank, EMP stands in)", "> 0", n_chn, n_chn > 0))
    m = k.merge(ind, on=["country", "sector"], suffixes=("", "_i"), how="outer", indicator=True)
    same = bool((m["_merge"] == "both").all())
    out.append(("C2 same cells as the separate version", len(ind), len(k), same))
    for v in ("dN", "dR", "dVA", "dW", "li", "weight"):
        d = float(np.nanmax(np.abs(m[v] - m[v + "_i"]))) if same else np.inf
        out.append((f"C2 cell values {v}, largest difference", 0.0, d, d < 1e-8 * (1 if v != "weight" else 1e6)))
    for grp, name in (("developed", "Developed"), ("emerging", "Emerging")):
        for inter in (False, True):
            coef, n = IND.ols(ind[ind["group"] == grp], inter)
            col = name + (" x li" if inter else "")
            row = get(t, "3 OLS", col, "dR")
            ok = row is not None and abs(row["coef"] - coef["dR"][0]) < 1e-8 and abs(row["se"] - coef["dR"][1]) < 1e-8 \
                and int(row["N"]) == n
            out.append((f"C3 Table 3 {col}, robot stock (coef, se) against statsmodels", (round(coef["dR"][0], 6),
                        round(coef["dR"][1], 6)), (round(row["coef"], 6), round(row["se"], 6)) if row is not None else None, ok))
    row = get(t, "3 OLS", "Emerging x li", "dR")
    # band widened after the first run (it was 0.03, below the made-up sampling error of about 0.035): two standard errors
    out.append(("C4 recovery, made-up set value -0.34 (within two standard errors)", -0.34,
                (round(row["coef"], 4), round(row["se"], 4)), abs(row["coef"] + 0.34) < 2 * row["se"]))
    return out


def checks_exact(t, truth, t_noFE):
    out = []
    for grp, name in (("developed", "Developed"), ("emerging", "Emerging")):
        for term, b in (("dR", "b1"), ("dRxli", "b2"), ("li", "b3")):
            row = get(t, "3 OLS", name + " x li", term)
            v = truth["true"][grp][b]
            out.append((f"C5 exact set, Table 3 {name} x li, {term}", v, round(row["coef"], 10), abs(row["coef"] - v) < 1e-6))
    notes = t[t["table"] == "4 IV"]["note"].fillna("")
    out.append(("C6 IV as printed (country fixed effects): not identified in all six columns", 6,
                int(notes.str.contains("not identified").sum()), int(notes.str.contains("not identified").sum()) == 6))
    for grp, name in (("developed", "Developed"), ("emerging", "Emerging")):
        for term, b in (("dR", "b1"), ("dRxli", "b2")):
            row = get(t_noFE, "4 IV", name + " x li", term)
            v = truth["true"][grp][b]
            ok = row is not None and "coef" in row and abs(row["coef"] - v) < 1e-6
            out.append((f"C7 exact set, IV without country fixed effects, {name} x li, {term}", v,
                        None if row is None else round(row["coef"], 10), ok))
    return out


def write(lines, path):
    with open(path, "w") as f:
        for name, want, got, ok in lines:
            f.write(f"{'passed' if ok else 'FAILED'}\t{name}\twanted {want}\tgot {got}\n")


def settings_variant(tmp, name, change):
    s = json.load(open(os.path.join(ROOT, "code", "settings.json")))
    change(s)
    p = os.path.join(tmp, f"settings-{name}.json")
    json.dump(s, open(p, "w"))
    return p


def main():
    planted = "--planted" in sys.argv
    tmp = tempfile.mkdtemp(prefix="t1724-")
    try:
        real, exact = os.path.join(tmp, "real"), os.path.join(tmp, "exact")
        for d, mode, seed in ((real, "realistic", "11"), (exact, "exact", "7")):
            subprocess.run([PY, os.path.join(HERE, "make_fake.py"), d, mode, seed], check=True, capture_output=True)
        truth_r = json.load(open(os.path.join(real, "truth.json")))
        truth_e = json.load(open(os.path.join(exact, "truth.json")))
        ind = IND.cross_section(real)
        t, k = run_chain(real, os.path.join(tmp, "o_real"))
        lines = checks_realistic(t, k, truth_r, ind)
        te, _ = run_chain(exact, os.path.join(tmp, "o_exact"))
        nofe = settings_variant(tmp, "nofe", lambda s: s["iv_country_fe"].update(value="excluded"))
        te2, _ = run_chain(exact, os.path.join(tmp, "o_exact2"), settings=nofe)
        lines += checks_exact(te, truth_e, te2)
        os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
        write(lines, os.path.join(ROOT, "out", "checks.txt"))
        n_fail = sum(1 for x in lines if not x[3])
        print(f"{len(lines)} checks, {n_fail} failed -> out/checks.txt")
        if not planted:
            return n_fail
        res = []

        def swap(s):
            m = s["ifr_country_to_wiod"]["value"]
            m["Slovakia"], m["Slovenia"] = m["Slovenia"], m["Slovakia"]

        def metal(s):
            sm_ = s["sector_map"]["value"]
            sm_["Basic metals"]["ifr"] = ["24", "25"]
            sm_["Metal products"]["ifr"] = []

        variants = {
            "P1 wrong filter (Korea among the emerging countries)":
                lambda s: s["developed"].update(value=[c for c in s["developed"]["value"] if c != "KOR"]),
            "P2 wrong weight (employment in 2014)": lambda s: s["weight_year"].update(value=2014),
            "P3 wrong aggregation (metal products robots added to basic metals)": metal,
            "P4 wrong merge key (Slovakia and Slovenia swapped)": swap,
        }
        for name, ch in variants.items():
            p = settings_variant(tmp, name[:2], ch)
            tv, kv = run_chain(real, os.path.join(tmp, "o_" + name[:2]), settings=p)
            ls = checks_realistic(tv, kv, truth_r, ind)
            res.append((name, [x[0] for x in ls if not x[3]]))
        # P5: a code change, trends from end points instead of the OLS slope
        cdir = os.path.join(tmp, "code_p5")
        shutil.copytree(os.path.join(ROOT, "code"), cdir, ignore=shutil.ignore_patterns("__pycache__"))
        src = open(os.path.join(cdir, "pipeline.py")).read()
        src = src.replace("def ols_slope(y, t):", "def ols_slope(y, t):\n    return float((np.asarray(y)[-1] - np.asarray(y)[0]) / "
                          "(np.asarray(t)[-1] - np.asarray(t)[0]))\n\n\ndef _unused(y, t):")
        open(os.path.join(cdir, "pipeline.py"), "w").write(src)
        tv, kv = run_chain(real, os.path.join(tmp, "o_P5"), code_dir=cdir)
        ls = checks_realistic(tv, kv, truth_r, ind)
        res.append(("P5 wrong trend (end points, not the OLS slope)", [x[0] for x in ls if not x[3]]))
        # P6 (added by the second check): a code change, the wage over persons engaged (EMP) instead of employees
        cdir6 = os.path.join(tmp, "code_p6")
        shutil.copytree(os.path.join(ROOT, "code"), cdir6, ignore=shutil.ignore_patterns("__pycache__"))
        src = open(os.path.join(cdir6, "pipeline.py")).read()
        src = src.replace('agg["W"] = agg["COMP"] * usd / agg["EMPE"]', 'agg["W"] = agg["COMP"] * usd / agg["EMP"]')
        open(os.path.join(cdir6, "pipeline.py"), "w").write(src)
        tv, kv = run_chain(real, os.path.join(tmp, "o_P6"), code_dir=cdir6)
        ls = checks_realistic(tv, kv, truth_r, ind)
        res.append(("P6 wrong variable (wage over persons engaged, not employees)", [x[0] for x in ls if not x[3]]))
        with open(os.path.join(ROOT, "out", "planted.txt"), "w") as f:
            for name, failed in res:
                f.write(f"{'caught' if failed else 'NOT CAUGHT'}\t{name}\t{len(failed)} checks failed: {'; '.join(failed[:4])}\n")
        n_miss = sum(1 for _, f in res if not f)
        print(f"{len(res)} planted errors, {len(res) - n_miss} caught -> out/planted.txt")
        return n_fail + n_miss
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
