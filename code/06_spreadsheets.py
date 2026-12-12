"""06_spreadsheets.py -- writes editable spreadsheets with the data of each table and figure of the article, and
Excel versions of the panel and of the dispute file with their codebooks.
Run from the replication package root, after 04_models.R and 07_after_2019.py:  python code/06_spreadsheets.py
Reads tables/*.csv, data/*.csv and codebook.md; writes spreadsheets/*.xlsx and data/*.xlsx.
Requires: pandas, openpyxl."""
from pathlib import Path

import pandas as pd

T, OUT, DATA = Path("tables"), Path("spreadsheets"), Path("data")
OUT.mkdir(exist_ok=True)
LAB = {"High": "High income", "UM_upper": "Upper-middle, upper half", "UM_lower": "Upper-middle, lower half",
       "LM_upper": "Lower-middle, upper half", "LM_lower": "Lower-middle, lower half", "Low": "Low income", "All": "All"}

# Table 1
d = pd.read_csv(T / "descriptives_by_income_group.csv")
d = d[d.period == "1995-2019"].copy()
d["income_group"] = d.income_group.map(LAB)
d.to_excel(OUT / "Table1_litigation_by_income_group.xlsx", index=False, sheet_name="Table 1")

# Table 2 (all coefficients of M1-M4, both poles)
e = pd.read_csv(T / "estimates_all_models.csv")
e = e[~e.term.str.startswith("year_f")]
with pd.ExcelWriter(OUT / "Table2_ratios_of_expected_counts.xlsx") as w:
    e.to_excel(w, index=False, sheet_name="Estimates")
    pd.read_csv(T / "model_fit.csv").to_excel(w, index=False, sheet_name="Model fit")
    pd.read_csv(T / "random_effects.csv").to_excel(w, index=False, sheet_name="Random effects")
    pd.read_csv(T / "wald_income_groups.csv").to_excel(w, index=False, sheet_name="Wald tests")

# Table 3
with pd.ExcelWriter(OUT / "Table3_zeros_and_model_comparison.xlsx") as w:
    pd.read_csv(T / "model_fit.csv").to_excel(w, index=False, sheet_name="Model fit")
    pd.read_csv(T / "zeros_totals.csv").to_excel(w, index=False, sheet_name="Zeros")
    pd.read_csv(T / "zero_inflation_by_sample.csv").to_excel(w, index=False, sheet_name="Zero inflation by period")

# Table 4
with pd.ExcelWriter(OUT / "Table4_periods.xlsx") as w:
    pd.read_csv(T / "periods_income_groups.csv").to_excel(w, index=False, sheet_name="Income ratios")
    pd.read_csv(T / "periods_wald.csv").to_excel(w, index=False, sheet_name="Wald tests")
    pd.read_csv(T / "period_interaction.csv").to_excel(w, index=False, sheet_name="Post-2012 interaction")

# Figure 1: income ratios of M1-M3
f1 = e[e.term.str.startswith("income_group") & e.model.isin(["M1 raw gap", "M2 pooled NB", "M3 multilevel NB"])].copy()
f1["income_group"] = f1.term.str.replace("income_group", "", regex=False).map(LAB)
f1[["pole", "model", "income_group", "ratio", "lo", "hi", "p"]].to_excel(OUT / "Figure1_data.xlsx", index=False, sheet_name="Figure 1")

# Figure 2: zeros by income group
z = pd.read_csv(T / "zeros_by_group.csv")
z["income_group"] = z.income_group.map(LAB)
z.to_excel(OUT / "Figure2_data.xlsx", index=False, sheet_name="Figure 2")

# Figure 3: requests per year and reports appealed into the void
with pd.ExcelWriter(OUT / "Figure3_data.xlsx") as w:
    pd.read_csv(T / "requests_by_year.csv").to_excel(w, index=False, sheet_name="Requests by year")
    pd.read_csv(T / "appeals_pending.csv").to_excel(w, index=False, sheet_name="Reports under appeal")
    pd.read_csv(T / "after_2019_summary.csv").to_excel(w, index=False, sheet_name="Summary")


# Excel versions of the panel and of the dispute file, with the codebook tables of codebook.md
def codebook_table(md_text, heading):
    """The markdown table that follows a level-2 heading of codebook.md, as a data frame."""
    block = md_text.split("## " + heading, 1)[1].split("\n## ", 1)[0]
    rows = [r.strip().strip("|").split("|") for r in block.splitlines() if r.startswith("| ") and not r.startswith("|---")]
    head, body = [c.strip() for c in rows[0]], [[c.strip() for c in r] for r in rows[1:]]
    return pd.DataFrame(body, columns=head)


md = Path("codebook.md").read_text(encoding="utf-8")
for stem, heading in (("wto_ds_members_1995_2019", "Panel: wto_ds_members_1995_2019"),
                      ("wto_disputes_1995_2026", "Disputes: wto_disputes_1995_2026")):
    with pd.ExcelWriter(DATA / f"{stem}.xlsx") as w:
        pd.read_csv(DATA / f"{stem}.csv").to_excel(w, index=False, sheet_name="Data")
        codebook_table(md, heading).to_excel(w, index=False, sheet_name="Codebook")
print("spreadsheets written:", sorted(p.name for p in OUT.glob("*.xlsx")), "| data:", sorted(p.name for p in DATA.glob("*.xlsx")))
