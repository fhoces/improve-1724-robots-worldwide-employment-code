"""Run everything: python3 code/run_all.py <inputs folder> [<output folder>] [--settings <file>]

Inputs folder: Socio_Economic_Accounts.xlsx and Exchange_Rates.xlsx (WIOD 2016 release, public), and, for the
regressions, ifr_industry.csv and ifr_application.csv (IFR World Robotics, sold; see the report, section 7).
Without the IFR files, part A runs (WIOD employees by country, 2014) and the regressions stop with a message.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline as P  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs")
    ap.add_argument("out", nargs="?", default="out")
    ap.add_argument("--settings", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json"))
    a = ap.parse_args()
    cfg = P.load_settings(a.settings)
    os.makedirs(a.out, exist_ok=True)
    f = lambda n: os.path.join(a.inputs, n)  # noqa: E731

    sea = P.read_sea(f("Socio_Economic_Accounts.xlsx"))
    exr = P.read_exr(f("Exchange_Rates.xlsx"))
    yr = cfg["years"][1]
    e = P.employees_by_country(sea, yr, "EMPE").rename("EMPE_thousands")
    m = P.employees_by_country(sea, yr, "EMP").rename("EMP_thousands")
    e.to_frame().join(m).to_csv(os.path.join(a.out, f"partA_employees_{yr}.tsv"), sep="\t")
    print(f"part A: employees by country, {yr}, {len(e)} countries -> partA_employees_{yr}.tsv")

    if not (os.path.exists(f("ifr_industry.csv")) and os.path.exists(f("ifr_application.csv"))):
        print("STOP: ifr_industry.csv and ifr_application.csv (IFR World Robotics, sold) are not in the inputs folder; "
              "the regressions of Tables 3 and 4 were not run.")
        sys.exit(3)

    ifr = P.read_ifr(f("ifr_industry.csv"), cfg["ifr_industry_columns"], "industry")
    app = P.read_ifr(f("ifr_application.csv"), cfg["ifr_application_columns"], "application")
    ifr = P.impute_north_america(ifr, cfg, "industry")
    app = P.impute_north_america(app, cfg, "application")
    wiod = P.wiod_sector_panel(sea, exr, cfg)
    rob = P.ifr_sector_panel(ifr, cfg)
    k, cs = P.cross_section(wiod, rob, cfg)
    k = P.add_tp(k, P.tp_index(app, cfg), cfg)
    k.to_csv(os.path.join(a.out, "cross_section.tsv"), sep="\t", index=False)
    print(f"cells: {len(cs)} after the merge, {len(k)} kept ({(k['group'] == 'developed').sum()} developed, "
          f"{(k['group'] == 'emerging').sum()} emerging); countries kept: {k['country'].nunique()}")
    t = P.tables(k, cfg, with_iv=True)
    t.to_csv(os.path.join(a.out, "tables.tsv"), sep="\t", index=False, float_format="%.12g")
    main = t[(t["table"] == "3 OLS") & (t["column"] == "Emerging") & (t["term"] == "dR")].iloc[0]
    print(f"Table 3, emerging, robot stock: {main['coef']:.4f} ({main['se']:.4f}), N {int(main['N'])}, R2 {main['R2']:.2f}")
    iv = t[(t["table"] == "4 IV") & (t["column"] == "Emerging") & (t["term"] == "dR")].iloc[0]
    print("Table 4, emerging, robot stock: " + (f"{iv['coef']:.4f} ({iv['se']:.4f}), N {int(iv['N'])}"
                                               if "coef" in iv and iv["coef"] == iv["coef"] else str(iv.get("note"))))


if __name__ == "__main__":
    main()
