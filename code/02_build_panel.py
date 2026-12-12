"""02_build_panel.py -- builds the member-year panel of all WTO members, 1995-2019, from public sources.

Inputs (all downloaded by 00_get_sources.sh into data_raw/):
  --counts        member-year dispute counts written by 01_build_counts.py
  --wto-members   WTO list of members and accession dates (news_vars_e.js)
  --wdi           World Development Indicators, full CSV archive (WDI_CSV.zip)
  --unctad-gdp    UNCTADstat US.GDPTotal (7z)
  --unctad-gs     UNCTADstat US.GoodsAndServicesBpm6 (7z)
  --unctad-merch  UNCTADstat US.TradeMerchTotal (7z)
  --dac1          OECD DAC1, Official Development Assistance (measure 1010), all providers (CSV)
  --wgi           Worldwide Governance Indicators, 2023 update (wgidataset.xlsx)
  --fh            Freedom House, Country and Territory Ratings and Statuses 1973-2024 (xlsx)
  --oghist        World Bank historical income classification (OGHIST.xlsx)
  --earlier       data/wto_ds_members_1995_2012.csv, the panel of the earlier studies (119 members,
                  1995-2012), used only to mark its members and for the continuity report
  --out           output CSV, one row per member-year
  --report-dir    folder for the coverage and continuity reports (optional)
  --eu-rule       yearly (default) or fixed2012
  --end-year      last year of the panel (default 2019, the year the Appellate Body lost its quorum)

Construction rules (documented in the codebook and the online appendix):
  * members: every WTO member, from its accession (1995 for original members) to the end year. The EU
    is one member made of the states that belong to it in each year (the fifteen of 1995; Cyprus,
    Czechia, Estonia, Hungary, Latvia, Lithuania, Malta, Poland, Slovakia and Slovenia from 2004;
    Bulgaria and Romania from 2007; Croatia from 2013); a state that joined the EU after 1995 is a
    member in its own right until the year before its accession. Variant fixed2012: the EU is made of
    its 27 member states of 2012 throughout and Croatia leaves after 2012, as in the earlier studies;
  * GDP: constant 2015 US$ (WDI NY.GDP.MKTP.KD); where it is missing, UNCTADstat GDP at constant 2020
    prices, linked to the WDI series by the member's ratio in the nearest year with both or, for a
    member absent from that WDI series, rebased to 2015 prices with UNCTADstat's ratio of current to
    constant GDP in 2015;
  * openness: exports plus imports of goods and services, % of GDP (WDI NE.TRD.GNFS.ZS); where it is
    missing or zero, balance-of-payments flows over GDP (WDI BX/BM.GSR.GNFS.CD), then UNCTADstat trade
    in goods and services (from 2005), then UNCTADstat merchandise trade scaled by the member's ratio of
    the two measures in the nearest year with both;
  * agricultural share of merchandise trade: food (SITC 0, 1, 22, 4) plus agricultural raw materials
    (SITC 2 less 22, 27, 28), weighted by merchandise exports and imports (WDI);
  * net ODA: ODA given (OECD DAC1, net disbursements) minus net ODA received (WDI DT.ODA.ODAT.CD),
    % of GDP at current prices; government effectiveness: WGI estimate + 2.5 (0-5), 1995 taken from
    1996 and 1997, 1999 and 2001 interpolated between survey years; Freedom House status of the year
    under review (Hong Kong, China, and Macao, China, take China's status, as in the earlier studies);
    income group: World Bank analytical classification of the data year, middle-income bands split at
    the arithmetic midpoint of the year's thresholds with GNI per capita, Atlas method (WDI
    NY.GNP.PCAP.CD; where it is missing, UNCTADstat GDP per capita linked to it); the EU is high income;
  * the EU aggregates its member states of each year: sums for GDP, trade flows and ODA (member
    states plus EU institutions), trade-weighted agricultural share, simple mean of government
    effectiveness;
  * remaining gaps: linear interpolation within the member, the nearest observed value at the ends of
    a series and, for a member never observed, the median of the members of its income group in that
    year; each such value is flagged in <variable>_source, and `filled` marks the member-years with any.

Usage: see run_all.sh. Run with python -I.
"""
import argparse
import glob
import html
import os
import re
import tempfile
import zipfile

import numpy as np
import pandas as pd

EU15 = ["AUT", "BEL", "DEU", "DNK", "ESP", "FIN", "FRA", "GBR", "GRC", "IRL", "ITA", "LUX", "NLD", "PRT", "SWE"]
EU_JOIN = {**{c: 1995 for c in EU15},
           **{c: 2004 for c in ["CYP", "CZE", "EST", "HUN", "LTU", "LVA", "MLT", "POL", "SVK", "SVN"]},
           "BGR": 2007, "ROU": 2007, "HRV": 2013}
EU_LEAVE = {"GBR": 2020}
EU27_2012 = sorted(set(EU15) | {"BGR", "CYP", "CZE", "EST", "HUN", "LTU", "LVA", "MLT", "POL", "ROU", "SVK", "SVN"})
WDI_IND = ["NY.GDP.MKTP.KD", "NY.GDP.MKTP.CD", "NE.TRD.GNFS.ZS", "NE.EXP.GNFS.CD", "NE.IMP.GNFS.CD",
           "TX.VAL.MRCH.CD.WT", "TM.VAL.MRCH.CD.WT", "TX.VAL.FOOD.ZS.UN", "TX.VAL.AGRI.ZS.UN",
           "TM.VAL.FOOD.ZS.UN", "TM.VAL.AGRI.ZS.UN", "NY.GNP.PCAP.CD", "DT.ODA.ODAT.CD",
           "BX.GSR.GNFS.CD", "BM.GSR.GNFS.CD"]
# Freedom House names where they differ from the WTO's member names
FH_NAMES = {"BHR": "Bahrain", "BOL": "Bolivia", "BRN": "Brunei", "COG": "Congo (Brazzaville)",
            "CIV": "Cote d'Ivoire", "COD": "Congo (Kinshasa)", "GMB": "The Gambia", "HKG": "China",
            "KOR": "South Korea", "KWT": "Kuwait", "KGZ": "Kyrgyzstan", "LAO": "Laos", "MAC": "China",
            "MDA": "Moldova", "RUS": "Russia", "KNA": "St. Kitts and Nevis", "LCA": "St. Lucia",
            "VCT": "St. Vincent and the Grenadines", "SAU": "Saudi Arabia", "SVK": "Slovakia",
            "TWN": "Taiwan", "TUR": "Turkey", "VEN": "Venezuela"}
FH_STATUS = {"F": "Free", "PF": "Partly free", "NF": "Not free"}


# ---------------------------------------------------------------------------------------- sources
def read_text(path):
    raw = open(path, "rb").read()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def norm_name(s):
    import unicodedata
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


def read_members(path):
    t = read_text(path)
    rows = []
    for m in re.finditer(r"country\[country\.length\]\s*=\s*\{(.*?)\};", t, flags=re.S):
        rec = dict(re.findall(r"(\w+):\s*\"(.*?)\"", m.group(1)))
        if rec.get("status") == "MBR" and rec.get("joindate"):
            rows.append({"wto_code": rec["code"], "member": html.unescape(rec["name"]),
                         "join_year": int(rec["joindate"][:4])})
    mem = pd.DataFrame(rows)
    mem["iso3"] = mem.wto_code.replace({"EEC": "EUU", "CHT": "TWN", "ROM": "ROU"})
    return mem


def read_wdi(path):
    zf = zipfile.ZipFile(path)
    name = [n for n in zf.namelist() if n.upper().endswith("WDICSV.CSV")][0]
    parts = []
    with zf.open(name) as fh:
        for ch in pd.read_csv(fh, chunksize=50000):
            parts.append(ch[ch["Indicator Code"].isin(WDI_IND)])
    wide = pd.concat(parts)
    ycols = [c for c in wide.columns if c.isdigit()]
    long = wide.melt(id_vars=["Country Code", "Indicator Code"], value_vars=ycols, var_name="year", value_name="v")
    long["year"] = long.year.astype(int)
    out = long.pivot_table(index=["Country Code", "year"], columns="Indicator Code", values="v").reset_index()
    out.columns.name = None
    return out.rename(columns={"Country Code": "iso3"})


def read_7z_csv(path):
    import py7zr
    with tempfile.TemporaryDirectory() as tmp:
        with py7zr.SevenZipFile(path, "r") as z:
            z.extractall(tmp)
        return pd.read_csv(glob.glob(os.path.join(tmp, "*.csv"))[0])


def m49_to_iso3(code):
    import pycountry
    c = pycountry.countries.get(numeric=f"{int(code):03d}")
    return c.alpha_3 if c else None


def read_unctad(gdp_path, gs_path, merch_path):
    g = read_7z_csv(gdp_path)
    g["iso3"] = g.Economy.map(m49_to_iso3)
    g = g.dropna(subset=["iso3"]).rename(columns={"Year": "year"})
    g = g[["iso3", "year", "Millions of US$ at current prices", "Millions of US$ at constant prices (2020)",
           "US$ per capita at current prices"]]
    g.columns = ["iso3", "year", "gdp_cur_u", "gdp_k2020_u", "gdp_pc_cur_u"]
    r15 = g[g.year == 2015].set_index("iso3").eval("gdp_cur_u / gdp_k2020_u")
    g["gdp_k2015_u"] = g.gdp_k2020_u * g.iso3.map(r15)

    def flows(df, value="Millions of US$ at current prices"):
        df = df.copy()
        df["iso3"] = df.Economy.map(m49_to_iso3)
        df = df.dropna(subset=["iso3"])
        return df.pivot_table(index=["iso3", "Year"], columns="Flow Label", values=value, aggfunc="sum").reset_index()
    s = read_7z_csv(gs_path)
    s = flows(s[s.Series == 2106])
    s["gs_xm_u"] = s.Exports + s.Imports
    m = flows(read_7z_csv(merch_path))
    m["merch_xm_u"] = m.Exports + m.Imports
    out = g.merge(s[["iso3", "Year", "gs_xm_u"]].rename(columns={"Year": "year"}), on=["iso3", "year"], how="left")
    return out.merge(m[["iso3", "Year", "merch_xm_u"]].rename(columns={"Year": "year"}), on=["iso3", "year"], how="left")


def read_dac1(path):
    d = pd.read_csv(path)
    d = d[(d.MEASURE.astype(str) == "1010") & (d.FLOW_TYPE.astype(str) == "1140") &
          (d.UNIT_MEASURE == "USD") & (d.PRICE_BASE == "V")]
    d = d[["DONOR", "TIME_PERIOD", "OBS_VALUE", "UNIT_MULT"]].dropna(subset=["OBS_VALUE"])
    d["oda_given_usd"] = d.OBS_VALUE * 10.0 ** d.UNIT_MULT.astype(float)
    return d.rename(columns={"DONOR": "iso3", "TIME_PERIOD": "year"})[["iso3", "year", "oda_given_usd"]]


def read_wgi_ge(path):
    ge = pd.read_excel(path, sheet_name="GovernmentEffectiveness", header=None)
    hdr = ge.index[ge.iloc[:, 1].astype(str).str.strip() == "Code"][0]
    yrs, fld = ge.iloc[hdr - 1].ffill(), ge.iloc[hdr]
    recs = []
    for j, (y, f) in enumerate(zip(yrs, fld)):
        if str(f).strip() == "Estimate" and pd.notna(y):
            recs.append(pd.DataFrame({"iso3": ge.iloc[hdr + 1:, 1].values, "year": int(y),
                                      "ge": pd.to_numeric(ge.iloc[hdr + 1:, j], errors="coerce").values}))
    long = pd.concat(recs).dropna()
    long["iso3"] = long.iso3.replace({"ROM": "ROU", "ZAR": "COD"})   # older World Bank codes used by the WGI
    wide = long.pivot_table(index="iso3", columns="year", values="ge")
    out = []
    for c in wide.index:
        s = wide.loc[c].reindex(range(1995, wide.columns.max() + 1))
        s2 = s.interpolate(limit_area="inside")
        s2.loc[1995] = s.loc[1996]
        out.append(pd.DataFrame({"iso3": c, "year": s2.index, "ge_est": s2.values}))
    return pd.concat(out).dropna()


def read_fh(path):
    recs = []
    for sheet in ["Country Ratings, Statuses ", "Territory Ratings, Statuses"]:
        d = pd.read_excel(path, sheet_name=sheet, header=None)
        yrs, fl = d.iloc[1], d.iloc[2]
        for j in range(1, d.shape[1]):
            if str(fl.iloc[j]).strip() == "Status":
                y = str(yrs.iloc[j - 2]).strip()
                if re.fullmatch(r"\d{4}", y):
                    recs.append(pd.DataFrame({"fh_name": d.iloc[3:, 0].astype(str).str.strip().values,
                                              "year": int(y), "status": d.iloc[3:, j].astype(str).str.strip().values}))
    fh = pd.concat(recs)
    fh = fh[fh.status.isin(FH_STATUS)]
    fh["fh_status"] = fh.status.map(FH_STATUS)
    return fh[["fh_name", "year", "fh_status"]].drop_duplicates(["fh_name", "year"])


def read_oghist(path):
    cah = pd.read_excel(path, sheet_name="Country Analytical History", header=None)
    lab = cah.iloc[:, 1].astype(str)
    r_dy = lab.index[lab.str.contains("Data for calendar year")][0]
    r_l = lab.index[lab.str.strip().str.startswith("Low income")][0]

    def num(s):
        return float(str(s).replace(",", "").replace("<=", "").replace(">", "").strip())
    thr, recs = {}, []
    rows = cah.iloc[r_l + 5:]
    rows = rows[rows.iloc[:, 0].notna() & rows.iloc[:, 0].astype(str).str.fullmatch(r"[A-Z]{3}")]
    for j in range(2, cah.shape[1]):
        dy = cah.iloc[r_dy, j]
        if pd.isna(dy):
            continue
        dy = int(dy)
        thr[dy] = dict(L=num(cah.iloc[r_l, j]), LM=num(str(cah.iloc[r_l + 1, j]).split("-")[1]),
                       UM=num(str(cah.iloc[r_l + 2, j]).split("-")[1]))
        recs.append(pd.DataFrame({"iso3": rows.iloc[:, 0].values, "year": dy,
                                  "wb_class_official": rows.iloc[:, j].astype(str).str.strip().values}))
    og = pd.concat(recs)
    og.loc[~og.wb_class_official.isin(["L", "LM", "UM", "H"]), "wb_class_official"] = np.nan
    return og, thr


# ------------------------------------------------------------------------------------- building
def income_group(cls, gni, t):
    if cls == "H":
        return "High"
    if cls == "L":
        return "Low"
    if pd.isna(cls) or pd.isna(gni) or t is None:
        return np.nan
    if cls == "UM":
        return "UM_upper" if gni > (t["LM"] + t["UM"]) / 2 else "UM_lower"
    if cls == "LM":
        return "LM_upper" if gni > (t["L"] + t["LM"]) / 2 else "LM_lower"
    return np.nan


def nearest_ratio(df, num, den):
    """For each row, num/den in the member's nearest year where both exist (earlier year on ties)."""
    out = pd.Series(np.nan, index=df.index)
    for _, g in df.groupby("iso3"):
        both = g[g[num].notna() & g[den].notna() & (g[den] != 0)]
        if both.empty:
            continue
        for i, y in g.year.items():
            k = (both.year - y).abs()
            a = both.loc[k[k == k.min()].index].sort_values("year").iloc[0]
            out.loc[i] = a[num] / a[den]
    return out


def first_available(df, candidates):
    """candidates: list of (series, label); the first non-missing value and its label."""
    val = pd.Series(np.nan, index=df.index)
    src = pd.Series("", index=df.index, dtype=object)
    for s, lab in candidates:
        take = val.isna() & s.notna()
        val[take] = s[take]
        src[take] = lab
    return val, src


def fill_gaps(p, var, src):
    """Interpolation within the member, nearest value at the ends; the rest is left for fill_median."""
    for _, g in p.groupby("iso3"):
        s = g.set_index("year")[var]
        if s.notna().sum() == 0 or s.notna().all():
            continue
        inner = s.interpolate(method="index", limit_area="inside")
        outer = inner.ffill().bfill()
        for y in s.index[s.isna()]:
            i = g.index[g.year == y][0]
            if pd.notna(inner.loc[y]):
                p.loc[i, var], p.loc[i, src] = inner.loc[y], "interpolated"
            else:
                p.loc[i, var], p.loc[i, src] = outer.loc[y], "nearest year"


def fill_median(p, var, src):
    obs = p[~p[src].isin(["interpolated", "nearest year", "income-group median"])]
    med = obs.groupby(["income_group", "year"])[var].median()
    for i in p.index[p[var].isna()]:
        key = (p.at[i, "income_group"], p.at[i, "year"])
        if key in med.index and pd.notna(med.loc[key]):
            p.loc[i, var], p.loc[i, src] = med.loc[key], "income-group median"


def main(a):
    end = a.end_year
    mem = read_members(a.wto_members)
    mem = mem[mem.join_year <= end]
    # units and years
    rows = []
    for m in mem.itertuples():
        first = max(1995, m.join_year)
        if m.iso3 == "EUU":
            last = end
        elif a.eu_rule == "yearly":
            last = EU_JOIN[m.iso3] - 1 if m.iso3 in EU_JOIN else end
        else:
            last = -1 if m.iso3 in EU27_2012 else (2012 if m.iso3 == "HRV" else end)
        for y in range(first, min(last, end) + 1):
            rows.append((m.member if m.iso3 != "EUU" else "European Union", m.iso3, y))
    p = pd.DataFrame(rows, columns=["member", "iso3", "year"])
    ids = {iso: k + 1 for k, iso in enumerate(sorted(p.iso3.unique()))}
    p.insert(0, "member_id", p.iso3.map(ids))

    # dispute counts and third-party experience
    cnt = pd.read_csv(a.counts)
    p = p.merge(cnt, on=["iso3", "year"], how="left")
    for c in ["complaints", "respondent", "third_party"]:
        p[c] = p[c].fillna(0).astype(int)
    tp = (cnt[cnt.year <= end].pivot_table(index="iso3", columns="year", values="third_party", aggfunc="sum")
          .reindex(columns=range(1995, end + 1)).fillna(0).cumsum(axis=1).stack().rename("third_party_cum").reset_index())
    p = p.merge(tp, on=["iso3", "year"], how="left")
    p["third_party_cum"] = p.third_party_cum.fillna(0).astype(int)
    p["third_party_cum_lag"] = p.third_party_cum - p.third_party

    # country covariates: WDI first, then UNCTADstat
    w = read_wdi(a.wdi)
    w = w[(w.year >= 1995) & (w.year <= end)]
    X, M = w["TX.VAL.MRCH.CD.WT"], w["TM.VAL.MRCH.CD.WT"]
    w["agri_num"] = (w["TX.VAL.FOOD.ZS.UN"] + w["TX.VAL.AGRI.ZS.UN"]) * X + (w["TM.VAL.FOOD.ZS.UN"] + w["TM.VAL.AGRI.ZS.UN"]) * M
    w["agri_den"] = X + M
    dac = read_dac1(a.dac1)
    u = read_unctad(a.unctad_gdp, a.unctad_gs, a.unctad_merch)
    u = u[(u.year >= 1995) & (u.year <= end)]
    assert not u.duplicated(["iso3", "year"]).any(), u[u.duplicated(["iso3", "year"], keep=False)]
    c = w.merge(u, on=["iso3", "year"], how="outer").merge(dac, on=["iso3", "year"], how="left")
    c["oda_given_usd"] = c.oda_given_usd.fillna(0)
    c["oda_recv_usd"] = c["DT.ODA.ODAT.CD"].fillna(0)
    c["gdp_wdi"] = c["NY.GDP.MKTP.KD"] / 1e6
    c["gdp_link"] = nearest_ratio(c, "gdp_wdi", "gdp_k2015_u")
    c["gdp_musd2015"], c["gdp_source"] = first_available(c, [
        (c.gdp_wdi, "WDI"),
        (c.gdp_k2015_u * c.gdp_link, "UNCTADstat, linked to WDI"),
        (c.gdp_k2015_u, "UNCTADstat")])
    c["gdp_cur"], _ = first_available(c, [(c["NY.GDP.MKTP.CD"] / 1e6, "WDI"), (c.gdp_cur_u, "UNCTADstat")])
    pos = lambda x: x.where(x > 0)                   # zero trade is a missing value (WDI reports zeros for Venezuela, 1995-2011)
    o_na = pos(c["NE.TRD.GNFS.ZS"])
    o_bop = pos((c["BX.GSR.GNFS.CD"] + c["BM.GSR.GNFS.CD"]) / 1e6 / c.gdp_cur * 100)
    o_gs = pos(c.gs_xm_u / c.gdp_cur * 100)
    c["o_main"], c["o_main_src"] = first_available(c, [(o_na, "WDI national accounts"),
                                                      (o_bop, "WDI balance of payments"),
                                                      (o_gs, "UNCTADstat goods and services")])
    c["o_merch"] = pos(c.merch_xm_u / c.gdp_cur * 100)
    c["o_link"] = nearest_ratio(c, "o_main", "o_merch")
    c["openness_pct"] = c.o_main
    c["openness_source"] = c.o_main_src.where(c.o_main.notna(), "")
    for s, lab in [(c.o_merch * c.o_link, "UNCTADstat merchandise, scaled"), (c.o_merch, "UNCTADstat merchandise")]:
        take = c.openness_pct.isna() & s.notna()
        c.loc[take, "openness_pct"] = s[take]
        c.loc[take, "openness_source"] = lab
    c["agri_share_pct"] = c.agri_num / c.agri_den
    c["net_oda_pct_gdp"] = (c.oda_given_usd - c.oda_recv_usd) / (c.gdp_cur * 1e6) * 100
    c["gni_link"] = nearest_ratio(c, "NY.GNP.PCAP.CD", "gdp_pc_cur_u")
    c["gni_pc"], c["gni_source"] = first_available(c, [(c["NY.GNP.PCAP.CD"], "WDI"),
                                                      (c.gdp_pc_cur_u * c.gni_link, "UNCTADstat GDP per capita, linked"),
                                                      (c.gdp_pc_cur_u, "UNCTADstat GDP per capita")])

    # the EU of each year
    eu_rows = []
    for y in range(1995, end + 1):
        st = (EU27_2012 if a.eu_rule == "fixed2012"
              else [s for s, j in EU_JOIN.items() if j <= y < EU_LEAVE.get(s, 10 ** 4)])
        g = c[(c.year == y) & c.iso3.isin(st)]
        assert len(g) == len(st), (y, sorted(set(st) - set(g.iso3)))
        inst = dac[(dac.iso3 == "4EU001") & (dac.year == y)].oda_given_usd.sum()
        eu_rows.append(dict(iso3="EUU", year=y, gdp_musd2015=g["NY.GDP.MKTP.KD"].sum(min_count=len(st)) / 1e6,
                            gdp_source="WDI",
                            openness_pct=(g["NE.EXP.GNFS.CD"].sum(min_count=len(st)) + g["NE.IMP.GNFS.CD"].sum(min_count=len(st)))
                            / g["NY.GDP.MKTP.CD"].sum(min_count=len(st)) * 100,
                            openness_source="WDI national accounts",
                            agri_share_pct=g.agri_num.sum(min_count=len(st)) / g.agri_den.sum(min_count=len(st)),
                            net_oda_pct_gdp=(g.oda_given_usd.sum() + inst) / g["NY.GDP.MKTP.CD"].sum(min_count=len(st)) * 100,
                            gni_pc=np.nan, gni_source="", eu_states=len(st)))
    keep = ["iso3", "year", "gdp_musd2015", "gdp_source", "openness_pct", "openness_source", "agri_share_pct",
            "net_oda_pct_gdp", "gni_pc", "gni_source"]
    cov = pd.concat([c[c.iso3 != "EUU"][keep], pd.DataFrame(eu_rows)], ignore_index=True)
    p = p.merge(cov, on=["iso3", "year"], how="left")
    p["agri_source"] = np.where(p.agri_share_pct.notna(), "WDI", "")

    # governance, political regime, income group
    ge = read_wgi_ge(a.wgi)
    eu_ge = []
    for y in range(1995, end + 1):
        st = (EU27_2012 if a.eu_rule == "fixed2012"
              else [s for s, j in EU_JOIN.items() if j <= y < EU_LEAVE.get(s, 10 ** 4)])
        eu_ge.append(dict(iso3="EUU", year=y, ge_est=ge[(ge.year == y) & ge.iso3.isin(st)].ge_est.mean()))
    ge = pd.concat([ge[ge.iso3 != "EUU"], pd.DataFrame(eu_ge)])
    ge["gov_eff_0to5"] = ge.ge_est + 2.5
    p = p.merge(ge[["iso3", "year", "gov_eff_0to5"]], on=["iso3", "year"], how="left")
    p["gov_eff_source"] = np.where(p.gov_eff_0to5.notna(), "WGI", "")
    fh = read_fh(a.fh)
    by_norm = {norm_name(n): n for n in fh.fh_name.unique()}
    p["fh_name"] = [FH_NAMES.get(r.iso3) or by_norm.get(norm_name(r.member), r.member) for r in p.itertuples()]
    p = p.merge(fh, on=["fh_name", "year"], how="left").drop(columns="fh_name")
    p.loc[p.iso3 == "EUU", "fh_status"] = "Free"
    og, thr = read_oghist(a.oghist)
    p = p.merge(og, on=["iso3", "year"], how="left")
    p.loc[p.iso3 == "EUU", "wb_class_official"] = "H"
    fill_gaps(p, "gni_pc", "gni_source")
    p["income_group"] = [income_group(r.wb_class_official, r.gni_pc, thr.get(r.year)) for r in p.itertuples()]

    # remaining gaps in the covariates
    for v, s in [("gdp_musd2015", "gdp_source"), ("openness_pct", "openness_source"), ("agri_share_pct", "agri_source"),
                 ("gov_eff_0to5", "gov_eff_source")]:
        fill_gaps(p, v, s)
        fill_median(p, v, s)
    filled_labels = ["interpolated", "nearest year", "income-group median"]
    p["filled"] = p[["gdp_source", "openness_source", "agri_source", "gov_eff_source", "gni_source"]].isin(filled_labels).any(axis=1)
    model_vars = ["gdp_musd2015", "openness_pct", "agri_share_pct", "net_oda_pct_gdp", "gov_eff_0to5", "fh_status", "income_group"]
    p["complete"] = p[model_vars].notna().all(axis=1) & (p.openness_pct > 0) & (p.gdp_musd2015 > 0)
    earlier = pd.read_csv(a.earlier)
    p["in_earlier_studies"] = p.iso3.isin(set(earlier.iso3))
    p["eu_rule"] = a.eu_rule
    cols = ["member_id", "member", "iso3", "year", "complaints", "respondent", "third_party", "third_party_cum",
            "third_party_cum_lag", "gdp_musd2015", "gdp_source", "openness_pct", "openness_source", "agri_share_pct",
            "agri_source", "net_oda_pct_gdp", "gov_eff_0to5", "gov_eff_source", "fh_status", "wb_class_official",
            "gni_pc", "gni_source", "income_group", "filled", "complete", "in_earlier_studies", "eu_rule"]
    out = p[cols].rename(columns={"gni_pc": "gni_pc_usd"}).sort_values(["member_id", "year"]).reset_index(drop=True)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    out.to_csv(a.out, index=False)
    inc = out[~out.complete]
    print(f"{a.eu_rule}: {len(out)} member-years, {out.iso3.nunique()} members; {int(out.complete.sum())} complete; "
          f"{int(out.filled.sum())} with a filled value; incomplete: {sorted(inc.iso3.unique())}")

    if a.report_dir:
        os.makedirs(a.report_dir, exist_ok=True)
        rep = []
        for v, s in [("gdp_musd2015", "gdp_source"), ("openness_pct", "openness_source"), ("agri_share_pct", "agri_source"),
                     ("gov_eff_0to5", "gov_eff_source"), ("income_group", "gni_source")]:
            t = out.assign(period=np.where(out.year <= 2012, "1995-2012", f"2013-{end}")).groupby(["period", s]).size()
            rep.append(t.rename("member_years").reset_index().rename(columns={s: "source"}).assign(variable=v))
        pd.concat(rep)[["variable", "period", "source", "member_years"]].to_csv(
            os.path.join(a.report_dir, "coverage_and_filling.csv"), index=False)
        # continuity with the data of the earlier studies, 1995-2012 (common members; the EU, whose
        # composition differs before 2007, is left out)
        e = earlier.rename(columns={k: k + "_e" for k in earlier.columns if k not in ("iso3", "year")})
        j = out.merge(e, on=["iso3", "year"]).query("iso3 != 'EUU'")
        checks = [("complaints", "complaints_e", "count"), ("respondent", "respondent_e", "count"),
                  ("third_party_cum", "third_party_cum_e", "count"), ("gdp_musd2015", "gdp_musd2005_e", "log"),
                  ("openness_pct", "openness_pct_e", "level"), ("agri_share_pct", "agri_share_pct_e", "level"),
                  ("net_oda_pct_gdp", "net_oda_pct_gdp_e", "level"), ("gov_eff_0to5", "gov_eff_0to5_e", "level"),
                  ("fh_status", "fh_status_e", "category"), ("income_group", "income_group_e", "category")]
        cr = []
        for new, old, kind in checks:
            s = j[[new, old, "iso3"]].dropna()
            if kind == "category":
                cr.append(dict(variable=new, n=len(s), measure="agreement", value=float((s[new] == s[old]).mean())))
                continue
            x, y = s[new].astype(float), s[old].astype(float)
            if kind == "log":
                keep = (x > 0) & (y > 0)
                x, y = np.log(x[keep]), np.log(y[keep])
            within = pd.DataFrame({"x": x, "y": y, "iso3": s.iso3}).dropna().groupby("iso3").apply(
                lambda g: np.corrcoef(g.x, g.y)[0, 1] if len(g) > 2 and g.x.std() > 0 and g.y.std() > 0 else np.nan,
                include_groups=False)
            cr.append(dict(variable=new, n=len(x), measure="pearson_r" + ("_logs" if kind == "log" else ""),
                           value=float(np.corrcoef(x, y)[0, 1]), median_within_member_r=float(np.nanmedian(within))))
        pd.DataFrame(cr).to_csv(os.path.join(a.report_dir, "continuity_with_earlier_data.csv"), index=False)
        print(pd.DataFrame(cr).round(4).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ["counts", "wto-members", "wdi", "unctad-gdp", "unctad-gs", "unctad-merch", "dac1", "wgi", "fh", "oghist",
              "earlier", "out"]:
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--report-dir", default="")
    ap.add_argument("--eu-rule", default="yearly", choices=["yearly", "fixed2012"])
    ap.add_argument("--end-year", type=int, default=2019)
    main(ap.parse_args())
