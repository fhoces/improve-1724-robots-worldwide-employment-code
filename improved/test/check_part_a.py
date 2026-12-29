"""Part A, a side check of our WIOD reader on the real public file (does not carry the level).
python3 test/check_part_a.py <out/partA_employees_2014.tsv> <text of the paper (pages as extracted)>
Reads Table 1 ("Employees ('000s)", 2014) from the paper's text at run time; no number of the paper is typed here.
Rule (set before the run): a country passes when the sum of EMPE over all 56 WIOD industries in 2014 is within 4 percent of the printed
value. EMP is reported beside it and does not decide."""
import json
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
S = {k: v["value"] for k, v in json.load(open(os.path.join(HERE, "..", "code", "settings.json"))).items() if k[0] != "_"}


def table1(text_path):
    lines = [x.strip() for x in open(text_path, encoding="utf-8").read().splitlines()]
    i0 = next(i for i, x in enumerate(lines) if x.startswith("Table 1:"))
    i1 = next(i for i in range(i0, len(lines)) if lines[i].startswith("Source: IFR and SEA"))
    block = [x for x in lines[i0 + 1:i1] if x]
    out = {}
    i = 0
    while i < len(block) - 3:
        name, a, b, c = block[i:i + 4]
        if name in S["ifr_country_to_wiod"] and re.fullmatch(r"\d+", a) and re.fullmatch(r"\d+", b):
            out[S["ifr_country_to_wiod"][name]] = (name, int(b))
            i += 4
        else:
            i += 1
    return out


def main(tsv, text):
    ours = pd.read_csv(tsv, sep="\t", index_col=0)
    t1 = table1(text)
    rows, n_ok = [], 0
    for iso, (name, printed) in sorted(t1.items(), key=lambda x: -x[1][1]):
        e, m = ours.loc[iso, "EMPE_thousands"], ours.loc[iso, "EMP_thousands"]
        ok = abs(e / printed - 1) <= 0.04
        n_ok += ok
        rows.append(f"{'passed' if ok else 'FAILED'}\t{name}\tprinted {printed}\tEMPE {e:.0f} ({100 * (e / printed - 1):+.1f}%)"
                    f"\tEMP {m:.0f} ({100 * (m / printed - 1):+.1f}%)")
    rows.append(f"{n_ok} of {len(t1)} countries within 4 percent (EMPE, all industries, 2014)")
    print("\n".join(rows))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
