#!/usr/bin/env bash
# run_all.sh -- downloads the public sources, builds the panel and the dispute file, re-estimates every model of
# the article and the online appendix, describes the years after 2019 and draws the figures and spreadsheets.
# Run from the root of the replication package:  bash code/run_all.sh
# To re-estimate from the panel included in data/ without downloading the sources:  bash code/run_all.sh --models-only
set -euo pipefail
if [ "${1:-}" != "--models-only" ]; then
  bash code/00_get_sources.sh
  python -I code/01_build_counts.py data_raw/wto/dispute_case_arrays_e.js data_raw/wto/dispute_arrays_e.js \
      data/dispute_counts_by_member_year.csv data/wto_disputes_1995_2026.csv
  python -I code/01_build_counts.py data_raw/wto/dispute_case_arrays_e.js data_raw/wto/dispute_arrays_e.js \
      data/dispute_counts_by_member_year_eufixed2012.csv /dev/null --eu-rule fixed2012
  for RULE in yearly fixed2012; do
    if [ "$RULE" = yearly ]; then SUFFIX=""; COUNTS=data/dispute_counts_by_member_year.csv; REPORT="--report-dir validation";
    else SUFFIX="_eufixed2012"; COUNTS=data/dispute_counts_by_member_year_eufixed2012.csv; REPORT=""; fi
    python -I code/02_build_panel.py --counts "$COUNTS" --wto-members data_raw/wto/news_vars_e.js \
        --wdi data_raw/wdi/WDI_CSV.zip --unctad-gdp data_raw/unctad/US_GDPTotal.7z \
        --unctad-gs data_raw/unctad/US_GoodsAndServicesBpm6.7z --unctad-merch data_raw/unctad/US_TradeMerchTotal.7z \
        --dac1 data_raw/oecd/dac1_oda_1010.csv --wgi data_raw/wgi/wgidataset.xlsx \
        --fh data_raw/fh/Country_and_Territory_Ratings_and_Statuses_FIW_1973-2024.xlsx \
        --oghist data_raw/oghist/OGHIST.xlsx --earlier data/wto_ds_members_1995_2012.csv \
        --out "data/wto_ds_members_1995_2019${SUFFIX}.csv" --eu-rule "$RULE" $REPORT
  done
fi
Rscript code/04_models.R
if [ -f data_raw/oghist/OGHIST.xlsx ]; then
  python -I code/07_after_2019.py data/wto_disputes_1995_2026.csv data_raw/oghist/OGHIST.xlsx tables data_raw/wto/news_vars_e.js
else
  echo "07_after_2019.py needs data_raw/oghist/OGHIST.xlsx (run without --models-only); keeping the tables in tables/"
fi
python code/05_figures.py
python code/06_spreadsheets.py
echo "done"
