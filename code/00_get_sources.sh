#!/usr/bin/env bash
# 00_get_sources.sh -- downloads the public sources used to build the panel of all WTO members, 1995-2019,
# and the dispute file to 2026, into data_raw/.
# Run from the root of the replication package:  bash code/00_get_sources.sh
# The sources are revised over time; data_raw_checksums.txt lists the checksums of the files used for
# the article (downloaded on 12 December 2026), and the script reports any file that differs.
set -euo pipefail
R=data_raw
mkdir -p "$R"/wto "$R"/wdi "$R"/wgi "$R"/oghist "$R"/fh "$R"/oecd "$R"/unctad
get() { curl -sS -L --fail --retry 3 --max-time 1800 -A "Mozilla/5.0" -o "$1" "$2"; echo "downloaded $1"; }

# WTO: requests for consultations (dispute case array), dispute status names and members with accession dates
get "$R/wto/dispute_case_arrays_e.js" "https://www.wto.org/library/disputes/dispute_case_arrays_e.js"
get "$R/wto/dispute_arrays_e.js"      "https://www.wto.org/library/disputes/dispute_arrays_e.js"
get "$R/wto/news_vars_e.js"           "https://www.wto.org/library/news/news_vars_e.js"
# World Bank: World Development Indicators (full CSV archive, about 280 MB)
get "$R/wdi/WDI_CSV.zip"              "https://databankfiles.worldbank.org/public/ddpext_download/WDI_CSV.zip"
# World Bank: Worldwide Governance Indicators, 2023 update
get "$R/wgi/wgidataset.xlsx"          "https://www.worldbank.org/content/dam/sites/govindicators/doc/wgidataset.xlsx"
# World Bank: historical income classification
get "$R/oghist/OGHIST.xlsx"           "https://datacatalogfiles.worldbank.org/ddh-published/0037712/DR0090754/OGHIST.xlsx"
# Freedom House: country and territory ratings and statuses, 1973-2024
get "$R/fh/Country_and_Territory_Ratings_and_Statuses_FIW_1973-2024.xlsx" \
    "https://freedomhouse.org/sites/default/files/2024-02/Country_and_Territory_Ratings_and_Statuses_FIW_1973-2024.xlsx"
# OECD: DAC1, Official Development Assistance (measure 1010) by provider, US$ at current prices
get "$R/oecd/dac1_oda_1010.csv" \
    "https://sdmx.oecd.org/public/rest/data/OECD.DCD.FSD,DSD_DAC1@DF_DAC1,1.8/..1010...USD.V?startPeriod=1995&endPeriod=2019&format=csvfilewithlabels"
# UNCTADstat: GDP, trade in goods and services and merchandise trade (for members and years absent from the WDI)
get "$R/unctad/US_GDPTotal.7z"             "https://unctadstat-api.unctad.org/bulkdownload/US.GDPTotal/US_GDPTotal"
get "$R/unctad/US_GoodsAndServicesBpm6.7z" "https://unctadstat-api.unctad.org/bulkdownload/US.GoodsAndServicesBpm6/US_GoodsAndServicesBpm6"
get "$R/unctad/US_TradeMerchTotal.7z"      "https://unctadstat-api.unctad.org/bulkdownload/US.TradeMerchTotal/US_TradeMerchTotal"

if [ -f data_raw_checksums.txt ]; then
  echo "Comparing with the files used for the article (data_raw_checksums.txt):"
  sha256sum -c data_raw_checksums.txt || echo "Some sources were revised after 12 December 2026; results may differ slightly."
fi
