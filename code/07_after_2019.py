"""07_after_2019.py -- describes WTO dispute settlement after the Appellate Body lost its quorum
(11 December 2019): requests for consultations by year and income group, and panel reports that
remain under appeal. Descriptive only; no model is estimated after 2019.

Inputs : data/wto_disputes_1995_2026.csv (written by 01_build_counts.py: one row per request, members
         after the EU rule, the dispute's current status in the WTO file), the World Bank's historical
         income classification (OGHIST.xlsx) and, optionally, the WTO list of members (news_vars_e.js).
Outputs: tables/requests_by_year.csv, tables/appeals_pending.csv, tables/after_2019_summary.csv and, with
         the list of members, tables/mpia_participants.csv and tables/wto_members_by_income_group.csv

Income groups are the World Bank's four official groups for the year of the request (the latest
classification, for data year 2023, is used for 2024-2026); the EU is high income.
A report counts as appealed into the void when its current status is "Panel report under appeal" or
"Compliance Panel (Article 21.5 of the DSU) Report under appeal" and the appeal was notified after
10 December 2019, the last day on which the Appellate Body had three members.

The participants in the Multi-Party Interim Appeal Arbitration Arrangement (MPIA) are those listed by the
European Commission on 9 September 2026, when Cambodia joined ("EU welcomes Cambodia to WTO appeal
arrangement"); the EU counts as one participant.

Usage: python -I code/07_after_2019.py <wto_disputes_1995_2026.csv> <OGHIST.xlsx> <tables_dir> [<news_vars_e.js>]
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from importlib import import_module  # noqa: E402

_bp = import_module("02_build_panel")
read_oghist, read_members, EU_JOIN = _bp.read_oghist, _bp.read_members, _bp.EU_JOIN

MPIA = ["AUS", "BRB", "BEN", "BRA", "KHM", "CAN", "CHN", "CHL", "COL", "CRI", "ECU", "EUU", "GTM", "HKG", "ISL", "JPN",
        "LIE", "MAC", "MYS", "MEX", "MDA", "MNE", "NZL", "NIC", "NOR", "PAK", "PRY", "PER", "PHL", "SGP", "CHE", "UKR",
        "GBR", "URY", "VNM"]

GROUPS = {"H": "High income", "UM": "Upper-middle income", "LM": "Lower-middle income", "L": "Low income"}
VOID_FROM = pd.Timestamp("2019-12-11")


def main(disputes_csv, oghist_path, out_dir, members_js=None):
    ds = pd.read_csv(disputes_csv, keep_default_na=False)
    ds["start_date"] = pd.to_datetime(ds.start_date)
    ds["status_date"] = pd.to_datetime(ds.status_date, errors="coerce")
    og, _ = read_oghist(oghist_path)
    cls = og.dropna().set_index(["iso3", "year"]).wb_class_official
    last = og.year.max()

    def group(code, year):
        if code == "EUU":
            return "H"
        return cls.get((code, min(year, last)), np.nan)

    rows = []
    for d in ds.itertuples():
        for side in ("complainants", "respondents"):
            for c in [x for x in str(getattr(d, side)).split("#") if x]:
                rows.append({"ds": d.ds, "year": d.year, "side": side[:-1], "member": c, "group": group(c, d.year)})
    parts = pd.DataFrame(rows)
    os.makedirs(out_dir, exist_ok=True)

    # requests per year, and complainant and respondent participations by income group
    req = ds.groupby("year").size().rename("requests")
    tab = parts.pivot_table(index="year", columns=["side", "group"], values="ds", aggfunc="count", fill_value=0)
    tab.columns = [f"{s}_{GROUPS.get(g, g).split()[0].lower().replace('-', '_')}" for s, g in tab.columns]
    dev_c = parts[(parts.side == "complainant") & (parts.group != "H")].groupby("year").ds.nunique()
    out = pd.concat([req, tab], axis=1).fillna(0).astype(int)
    out["requests_with_developing_complainant"] = dev_c.reindex(out.index).fillna(0).astype(int)
    out = out.reset_index().rename(columns={"index": "year"})
    out.to_csv(os.path.join(out_dir, "requests_by_year.csv"), index=False)

    # panel reports still under appeal
    ap = ds[ds.status_code.isin(["ST4", "ST24"])].copy()
    ap["appealed_into_the_void"] = ap.status_date >= VOID_FROM
    ap["complainant_groups"] = [";".join(sorted({str(group(c, r.year)) for c in r.complainants.split("#") if c})) for r in ap.itertuples()]
    ap["respondent_groups"] = [";".join(sorted({str(group(c, r.year)) for c in r.respondents.split("#") if c})) for r in ap.itertuples()]
    ap = ap[["ds", "start_date", "complainants", "respondents", "complainant_groups", "respondent_groups",
             "status_name", "status_date", "appealed_into_the_void"]].sort_values("status_date")
    ap.to_csv(os.path.join(out_dir, "appeals_pending.csv"), index=False)

    # summary
    pre, post = out[(out.year >= 1995) & (out.year <= 2019)], out[(out.year >= 2020) & (out.year <= 2025)]
    void = ap[ap.appealed_into_the_void]
    arb = ds[ds.status_code.isin(["ST29", "ST30"])]
    s = {
        "requests_1995_2019": int(pre.requests.sum()), "mean_requests_per_year_1995_2019": pre.requests.mean(),
        "requests_2020_2025": int(post.requests.sum()), "mean_requests_per_year_2020_2025": post.requests.mean(),
        "requests_2026_to_date": int(out[out.year == 2026].requests.sum()),
        "last_request": ds.loc[ds.number.idxmax(), "ds"] + " " + ds.start_date.max().strftime("%Y-%m-%d"),
        "pct_requests_with_developing_complainant_1995_2019": 100 * pre.requests_with_developing_complainant.sum() / pre.requests.sum(),
        "pct_requests_with_developing_complainant_2020_2025": 100 * post.requests_with_developing_complainant.sum() / post.requests.sum(),
        "reports_under_appeal": len(ap), "appealed_into_the_void": len(void),
        "appealed_into_the_void_by_high_income_respondent": int(void.respondent_groups.str.contains("H").sum()),
        "appealed_into_the_void_by_developing_respondent": int(void.respondent_groups.str.contains("UM|LM|L").sum()),
        "appealed_into_the_void_with_us_respondent": int(void.respondents.str.contains("USA").sum()),
        "disputes_with_article25_arbitration_status": len(arb),
        "article25_disputes": ";".join(arb.ds),
        "income_classification_last_data_year": int(last)}
    # WTO members (the EU as one) and MPIA participants by the latest World Bank classification
    if members_js:
        mem = read_members(members_js)
        eu_states = {c for c in EU_JOIN if c != "GBR"}
        units = mem[~mem.iso3.isin(eu_states)].copy()
        units["income_group_latest"] = [group(c, last) for c in units.iso3]
        units["mpia"] = units.iso3.isin(MPIA)
        units[["iso3", "member", "income_group_latest", "mpia"]].sort_values("iso3").to_csv(
            os.path.join(out_dir, "wto_members_by_income_group.csv"), index=False)
        mp = units[units.mpia][["iso3", "member", "income_group_latest"]].sort_values("member")
        assert len(mp) == len(MPIA), "an MPIA participant is missing from the WTO list of members"
        mp.to_csv(os.path.join(out_dir, "mpia_participants.csv"), index=False)
        cnt = units.groupby("income_group_latest", dropna=False).size()
        for g in ["H", "UM", "LM", "L"]:
            s[f"wto_members_{g}"] = int(cnt.get(g, 0))
            s[f"mpia_participants_{g}"] = int((mp.income_group_latest == g).sum())
        s["wto_members_unclassified"] = int(units.income_group_latest.isna().sum())
        s["wto_members_eu_as_one"] = len(units)
        s["mpia_participants"] = len(mp)
    pd.DataFrame([s]).T.rename(columns={0: "value"}).to_csv(os.path.join(out_dir, "after_2019_summary.csv"))
    print(pd.DataFrame([s]).T.to_string())


if __name__ == "__main__":
    main(*sys.argv[1:5])
