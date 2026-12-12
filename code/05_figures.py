"""05_figures.py -- draws Figures 1 to 3 of the article from the tables written by 04_models.R and 07_after_2019.py.

Run from the replication package root, after 04_models.R and 07_after_2019.py:
    python code/05_figures.py
Writes figures/figure1_income_ratios, figure2_zeros and figure3_after_2019, each as EPS, SVG and PNG.
Requires: Python 3.8+, numpy, pandas, matplotlib.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

GROUPS = ["High", "UM_upper", "UM_lower", "LM_upper", "LM_lower", "Low"]
LABELS = {"High": "High income", "UM_upper": "Upper-middle, upper half",
          "UM_lower": "Upper-middle, lower half", "LM_upper": "Lower-middle, upper half",
          "LM_lower": "Lower-middle, lower half", "Low": "Low income"}
POLES = [("Complainant pole", "Complaints filed"), ("Respondent pole", "Respondent events")]
MODELS = [("M1 raw gap", "Raw gap (M1)", "0.35", "o"),
          ("M2 pooled NB", "Conditional, pooled NB (M2)", "#0072B2", "s"),
          ("M3 multilevel NB", "Conditional, multilevel NB (M3)", "#D55E00", "D")]


def set_style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8,
        "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
        "axes.spines.top": False, "axes.spines.right": False, "axes.titlelocation": "left",
        "xtick.direction": "out", "ytick.direction": "out", "legend.frameon": False,
        "ps.fonttype": 42, "pdf.fonttype": 42, "svg.fonttype": "none",
        "savefig.bbox": "tight", "savefig.pad_inches": 0.05})


def letter(ax, text, dx):
    ax.text(dx, 1.02, text, transform=ax.transAxes, fontweight="bold", fontsize=9, va="bottom", ha="left")


def figure1(est):
    """Raw (M1) and conditional (M2, M3) ratios of each developing group to high-income members."""
    order = GROUPS[1:]
    fig, axes = plt.subplots(1, 2, figsize=(5.9, 3.0), sharey=True)
    for ax, (pole, title) in zip(axes, POLES):
        for j, (mname, mlab, col, mk) in enumerate(MODELS):
            s = est[(est.pole == pole) & (est.model == mname) & (est.part == "count")
                    & est.term.str.startswith("income_group")].copy()
            s["g"] = s.term.str.replace("income_group", "", regex=False)
            s = s.set_index("g").loc[order]
            y = np.arange(len(order))[::-1] + (1 - j) * 0.22
            ax.errorbar(s.ratio, y, xerr=[s.ratio - s.lo, s.hi - s.ratio], fmt=mk, color=col,
                        ms=4, lw=1, capsize=0, label=mlab)
        ax.axvline(1, color="0.4", ls="--", lw=0.8, zorder=0)
        ax.set_xscale("log")
        ax.set_xlim(0.004, 30)
        ax.set_xticks([0.01, 0.1, 1, 10])
        ax.set_xticklabels(["0.01", "0.1", "1", "10"])
        ax.minorticks_off()
        ax.set_title(title)
        ax.set_xlabel("Ratio to high-income members")
    axes[0].set_yticks(np.arange(len(order))[::-1])
    axes[0].set_yticklabels([LABELS[g] for g in order])
    letter(axes[0], "a", -0.66)
    letter(axes[1], "b", -0.08)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.03), frameon=False)
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    return fig


def figure2(zeros):
    """Observed and expected zeros (complaints) and the decomposition of respondent-pole member-years."""
    zc = zeros[zeros.pole == "Complainant pole"].set_index("income_group").loc[GROUPS]
    zr = zeros[zeros.pole == "Respondent pole"].set_index("income_group").loc[GROUPS]
    tip = 1 - zr.observed_zero_share.values
    struct = zr.observed_zero_share.values * zr.share_of_zeros_structural.values
    cond = zr.observed_zero_share.values - struct
    fig, (axa, axb) = plt.subplots(1, 2, figsize=(6.0, 3.3), sharey=True)
    y = np.arange(len(GROUPS))[::-1]
    axa.scatter(zc.observed_zero_share, y, s=22, color="black", zorder=3, label="Observed")
    axa.scatter(zc.expected_zero_share_pooledNB, y + 0.2, s=22, facecolors="none", edgecolors="#0072B2",
                lw=1.1, zorder=3, label="Expected, pooled NB")
    axa.scatter(zc.expected_zero_share_multilevelNB, y - 0.2, s=22, marker="D", facecolors="none",
                edgecolors="#D55E00", lw=1.1, zorder=3, label="Expected, multilevel NB")
    axa.set_xlim(0.68, 1.0)
    axa.set_xticks([0.7, 0.8, 0.9, 1.0])
    axa.set_xlabel("Share of years without a complaint")
    axa.set_title("Complaints filed")
    axa.set_yticks(y)
    axa.set_yticklabels([LABELS[g] for g in GROUPS])
    axa.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1)
    axb.barh(y, tip, color="#0072B2", height=0.6, label="At least one respondent event")
    axb.barh(y, cond, left=tip, color="#9ecae1", height=0.6, label="Zero, targetable (conditional)")
    axb.barh(y, struct, left=tip + cond, color="0.75", height=0.6, label="Zero, outside the target set (structural)")
    axb.set_xlim(0, 1)
    axb.set_xlabel("Share of member-years")
    axb.set_title("Respondent events")
    axb.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1)
    letter(axa, "a", -0.66)
    letter(axb, "b", -0.08)
    fig.tight_layout(w_pad=1.5)
    return fig


def figure3(req, ap):
    """Requests per year with and without a developing complainant, and reports appealed into the void."""
    r = req[(req.year >= 1995) & (req.year <= 2025)]
    dev = r.requests_with_developing_complainant.values
    high = r.requests.values - dev
    v = ap[ap.appealed_into_the_void].copy()
    v["year"] = pd.to_datetime(v.status_date).dt.year
    v["developing"] = ~v.respondent_groups.astype(str).str.fullmatch("H")
    years_b = np.arange(2020, 2027)
    vb_high = np.array([((v.year == y) & ~v.developing).sum() for y in years_b])
    vb_dev = np.array([((v.year == y) & v.developing).sum() for y in years_b])
    c_high, c_dev = "#0072B2", "#E69F00"
    fig, (axa, axb) = plt.subplots(1, 2, figsize=(6.0, 3.0), gridspec_kw={"width_ratios": [3.0, 1.4]})
    axa.bar(r.year, high, color=c_high, width=0.8, label="High-income members")
    axa.bar(r.year, dev, bottom=high, color=c_dev, width=0.8, label="Developing members")
    top = int(np.ceil(r.requests.max() / 10.0) * 10)
    axa.axvline(2019.5, color="0.35", ls="--", lw=0.8, zorder=0)
    axa.text(2019.2, top * 0.97, "Appellate Body\nwithout quorum", ha="right", va="top", fontsize=7, color="0.25")
    axa.set_xlim(1994.2, 2025.8)
    axa.set_ylim(0, top)
    axa.set_xticks([1995, 2000, 2005, 2010, 2015, 2020, 2025])
    axa.set_ylabel("Requests per year")
    axa.set_title("Requests for consultations")
    axb.bar(years_b, vb_high, color=c_high, width=0.7)
    axb.bar(years_b, vb_dev, bottom=vb_high, color=c_dev, width=0.7)
    axb.set_xticks([2020, 2023, 2026])
    axb.set_xlim(2019.4, 2026.6)
    axb.set_ylim(0, max(4, int((vb_high + vb_dev).max()) + 1))
    axb.yaxis.get_major_locator().set_params(integer=True)
    axb.set_ylabel("Reports appealed")
    axb.set_title("Appeals into the void")
    letter(axa, "a", -0.13)
    letter(axb, "b", -0.33)
    h, lab = axa.get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.01), frameon=False)
    fig.tight_layout(rect=(0, 0.08, 1, 1), w_pad=2.0)
    return fig

def main(root="."):
    root = Path(root)
    set_style()
    est = pd.read_csv(root / "tables" / "estimates_all_models.csv")
    zeros = pd.read_csv(root / "tables" / "zeros_by_group.csv")
    req = pd.read_csv(root / "tables" / "requests_by_year.csv")
    ap = pd.read_csv(root / "tables" / "appeals_pending.csv")
    out = root / "figures"
    out.mkdir(exist_ok=True)
    figs = (("figure1_income_ratios", figure1(est)), ("figure2_zeros", figure2(zeros)),
            ("figure3_after_2019", figure3(req, ap)))
    for name, fig in figs:
        for ext in ("eps", "svg", "png"):
            fig.savefig(out / f"{name}.{ext}", dpi=400 if ext == "png" else None)
        plt.close(fig)


if __name__ == "__main__":
    main()
