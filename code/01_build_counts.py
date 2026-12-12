"""01_build_counts.py -- dispute counts per WTO member and year, and a dispute-level file, from the
WTO's dispute records.

Inputs : the WTO's dispute case array (dispute_case_arrays_e.js) and the WTO's list of dispute status
         names (dispute_arrays_e.js), both downloaded by 00_get_sources.sh from
         https://www.wto.org/library/disputes/
Outputs: (1) one row per member code and year with a request: iso3, year, complaints, respondent,
             third_party (disputes joined as a third party that year);
         (2) one row per request for consultations: ds, number, start_date, year, complainants,
             respondents and third_parties (member codes after the EU rule below, '#'-separated),
             status_code, status_name and status_date (the dispute's current status in the WTO file).

Counting rule:
  * each request for consultations (DSn) is dated by its start date;
  * complainants and respondents are crossed into complainant-respondent pairs, and each pair is one
    standard case for the complainant and one for the respondent;
  * the European Union acts as one member for the states that belong to it in the year of the request
    (the fifteen members of 1995; Cyprus, Czechia, Estonia, Hungary, Latvia, Lithuania, Malta, Poland,
    Slovakia and Slovenia from 2004; Bulgaria and Romania from 2007; Croatia from 2013; the United
    Kingdom until 2019); before its accession, a state counts as itself;
  * duplicate pairs created by this rule are dropped (one pair per dispute, complainant and respondent),
    and so are pairs that would put the EU on both sides;
  * a member counts once per dispute as a third party.

A robustness variant keeps the EU fixed at its 27 member states of 2012 for the whole period (Croatia
apart, as in the earlier studies): add the option --eu-rule fixed2012.

Usage: python -I code/01_build_counts.py <dispute_case_arrays_e.js> <dispute_arrays_e.js> <counts.csv> <disputes.csv> [--eu-rule fixed2012]
"""
import csv
import re
import sys
from collections import defaultdict

EU15 = ["AUT", "BEL", "DEU", "DNK", "ESP", "FIN", "FRA", "GBR", "GRC", "IRL", "ITA", "LUX", "NLD", "PRT", "SWE"]
EU_JOIN = {**{c: 1995 for c in EU15},
           **{c: 2004 for c in ["CYP", "CZE", "EST", "HUN", "LTU", "LVA", "MLT", "POL", "SVK", "SVN"]},
           "BGR": 2007, "ROU": 2007, "HRV": 2013}
EU_LEAVE = {"GBR": 2020}             # the United Kingdom left the EU on 31 January 2020
EU27_2012 = set(EU15) | {"BGR", "CYP", "CZE", "EST", "HUN", "LTU", "LVA", "MLT", "POL", "ROU", "SVK", "SVN"}
RECODE = {"EEC": "EUU", "CHT": "TWN", "ROM": "ROU"}
RULE = "yearly"


def member(code, year):
    code = RECODE.get(code.strip(), code.strip())
    if RULE == "fixed2012":
        return "EUU" if code in EU27_2012 else code
    if code in EU_JOIN and EU_JOIN[code] <= year < EU_LEAVE.get(code, 10 ** 4):
        return "EUU"
    return code


def codes(field, year):
    """Member codes listed in a '#'-separated field; anything that is not three capital letters
    (one malformed entry, 'OR', occurs in the file) is dropped."""
    out = []
    for c in field.split("#"):
        if re.fullmatch(r"[A-Z]{3}", c.strip()):
            m = member(c, year)
            if m not in out:
                out.append(m)
    return out


def parse(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    rows = []
    for m in re.finditer(r"ds_array\[(\d+)\]\s*=\s*\{(.*?)\};", text, flags=re.S):
        rec = dict(re.findall(r"(\w+)\s*:\s*\"(.*?)\"\s*,?\s*\n", m.group(2)))
        rec["n"] = int(m.group(1))
        rows.append(rec)
    return rows


def status_names(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    names = {}
    for m in re.finditer(r"^\s*ds_status\[ds_status\.length\]\s*=\s*\{(.*?)\};", text, flags=re.S | re.M):
        d = dict(re.findall(r"(\w+)\s*:\s*\"(.*?)\"", m.group(1)))
        if "status_code" in d:
            names[d["status_code"]] = d.get("status_name", "")
    return names


def main(src, legend, out_counts, out_disputes):
    disputes = parse(src)
    names = status_names(legend)
    comp, resp, third = defaultdict(int), defaultdict(int), defaultdict(int)
    pairs_seen = set()
    rows = []
    for d in disputes:
        year = int(d["start_date"][:4])
        cs, rs = codes(d.get("origin", ""), year), codes(d.get("destination", ""), year)
        ts = [t for t in codes(d.get("third_party", ""), year) if t not in cs + rs]
        for c in cs:
            for r in rs:
                key = (d["code"], c, r)
                if c == r or key in pairs_seen:
                    continue
                pairs_seen.add(key)
                comp[(c, year)] += 1
                resp[(r, year)] += 1
        for t in set(codes(d.get("third_party", ""), year)):
            third[(t, year)] += 1
        cur = d.get("status", "").split("|")[0]
        st_code, _, st_date = cur.partition("#")
        rows.append({"ds": d["code"], "number": d["n"], "start_date": d["start_date"].replace("/", "-"),
                     "year": year, "complainants": "#".join(cs), "respondents": "#".join(rs),
                     "third_parties": "#".join(ts), "status_code": st_code,
                     "status_name": names.get(st_code, ""), "status_date": st_date.replace("_", "-")})
    keys = sorted(set(comp) | set(resp) | set(third))
    with open(out_counts, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["iso3", "year", "complaints", "respondent", "third_party"])
        for k in keys:
            w.writerow([k[0], k[1], comp.get(k, 0), resp.get(k, 0), third.get(k, 0)])
    with open(out_disputes, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["number"]))
    first, last = min(rows, key=lambda r: r["number"]), max(rows, key=lambda r: r["number"])
    print(f"{len(rows)} requests for consultations ({first['ds']} {first['start_date']} to {last['ds']} "
          f"{last['start_date']}); {len(pairs_seen)} complainant-respondent pairs; {len(keys)} member-year rows; "
          f"{len(names)} status names")


if __name__ == "__main__":
    if "--eu-rule" in sys.argv:
        RULE = sys.argv[sys.argv.index("--eu-rule") + 1]
        assert RULE in ("yearly", "fixed2012"), RULE
    main(*sys.argv[1:5])
