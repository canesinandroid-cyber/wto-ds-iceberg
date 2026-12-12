# WTO dispute settlement participation, 1995–2026: code to build the data and estimate the iceberg model

Version 1.0.0. Code that builds data on the participation of all WTO members in dispute settlement and estimates the iceberg model of developing-country participation.

**Authors:** Carlos Henrique Canesin (ORCID: https://orcid.org/0000-0001-6956-7548) and Felype Ferreira Ernesto (ORCID: https://orcid.org/0009-0006-3780-5621), Universidade Católica de Brasília (UCB), Stricto Sensu Graduate Program in Governance, Technology and Innovation (MGTI).

**DOI:** https://doi.org/10.5281/zenodo.25129872 (this code, Zenodo). Dataset: https://doi.org/10.7910/DVN/XLNV0A (Harvard Dataverse).

The code downloads the public sources, builds an annual panel of all 149 WTO members from 1995 to 2019 and a file of every request for consultations from DS1 to DS646 (1995–2026), estimates the count models of the iceberg approach, describes requests and appeals after 2019, and draws the figures and spreadsheets. The dataset that it produces is archived in the Harvard Dataverse.

## Contents

| File | Content |
|---|---|
| `code/00_get_sources.sh` | Downloads the public sources into `data_raw/` and compares them with `data_raw_checksums.txt` |
| `code/01_build_counts.py` | Builds the dispute counts and the dispute file from the WTO dispute records |
| `code/02_build_panel.py` | Builds the panel and writes the coverage and continuity reports |
| `code/03_prepare.R` | Builds the model variables (sourced by 04_models.R) |
| `code/04_models.R` | Estimates the count models and writes `tables/` |
| `code/07_after_2019.py` | Describes requests and reports under appeal after 2019 |
| `code/05_figures.py` | Draws Figures 1 to 3 from `tables/` |
| `code/06_spreadsheets.py` | Writes the spreadsheets of each table and figure and the Excel versions of the data |
| `code/run_all.sh` | Runs the whole sequence |
| `data/wto_ds_members_1995_2012.csv` | Panel of the earlier analysis (1995–2012), an input of 02_build_panel.py |
| `codebook.md` | Definition, unit and source of every variable (also read by 06_spreadsheets.py) |
| `data_raw_checksums.txt` | SHA-256 checksums of the source files used for version 1.0.0 (downloaded on 12 December 2026) |
| `requirements.txt` | Python packages |

## Requirements

- bash, curl and sha256sum (Linux or macOS)
- Python 3 with the packages in `requirements.txt`: `pip install -r requirements.txt`
- R with glmmTMB, pscl, sandwich and lmtest (MASS comes with R): `Rscript -e 'install.packages(c("glmmTMB", "pscl", "sandwich", "lmtest"))'`

Version 1.0.0 was run with Python 3.13 and R 4.5.3 with glmmTMB 1.1.14, pscl 1.5.9, MASS 7.3-66, sandwich 3.1-3 and lmtest 0.9-40.

## How to run

From the root of the repository:

```
bash code/run_all.sh                 # downloads about 300 MB of public data and rebuilds everything
bash code/run_all.sh --models-only   # re-estimates from a panel already in data/
```

The full run writes `data/`, `validation/`, `tables/`, `figures/` and `spreadsheets/`. To re-estimate without downloading the sources, copy the files of the dataset's `data/` folder (Harvard Dataverse) into `data/` and use `--models-only`. `run_all.sh` also builds the variant with the European Union fixed at its 2012 composition (option `--eu-rule fixed2012` of 01_build_counts.py and 02_build_panel.py).

Step by step:

```
bash code/00_get_sources.sh
python -I code/01_build_counts.py data_raw/wto/dispute_case_arrays_e.js data_raw/wto/dispute_arrays_e.js \
    data/dispute_counts_by_member_year.csv data/wto_disputes_1995_2026.csv
python -I code/02_build_panel.py --counts data/dispute_counts_by_member_year.csv \
    --wto-members data_raw/wto/news_vars_e.js --wdi data_raw/wdi/WDI_CSV.zip \
    --unctad-gdp data_raw/unctad/US_GDPTotal.7z --unctad-gs data_raw/unctad/US_GoodsAndServicesBpm6.7z \
    --unctad-merch data_raw/unctad/US_TradeMerchTotal.7z --dac1 data_raw/oecd/dac1_oda_1010.csv \
    --wgi data_raw/wgi/wgidataset.xlsx \
    --fh data_raw/fh/Country_and_Territory_Ratings_and_Statuses_FIW_1973-2024.xlsx \
    --oghist data_raw/oghist/OGHIST.xlsx --earlier data/wto_ds_members_1995_2012.csv \
    --out data/wto_ds_members_1995_2019.csv --report-dir validation
Rscript code/04_models.R
python -I code/07_after_2019.py data/wto_disputes_1995_2026.csv data_raw/oghist/OGHIST.xlsx tables data_raw/wto/news_vars_e.js
python code/05_figures.py
python code/06_spreadsheets.py
```

01_build_counts.py reads every request in the WTO records, so a new download extends the dispute file to the latest request; the panel and the models cover 1995–2019.

## Data sources and revisions

Dispute counts come from the WTO dispute records and member list; covariates come from the World Development Indicators, the Worldwide Governance Indicators (2023 update), the World Bank historical income classification (OGHIST), the OECD DAC1 table, Freedom House and UNCTADstat (for members and years absent from the World Development Indicators). These sources are revised over time: `00_get_sources.sh` compares the downloaded files with `data_raw_checksums.txt` and reports any difference, in which case the panel, and therefore the estimates, may differ slightly from the published ones. The source files are not redistributed. The panel of the earlier analysis comes from the first author's doctoral dissertation (Canesin, Carlos Henrique. 2016. "Uma proposta metodológica de modelagem multinível para o tratamento da participação dos países em desenvolvimento no Órgão de Solução de Controvérsias da OMC." PhD diss., Universidade de Brasília).

## How to cite

Cite this software with the metadata in `CITATION.cff` (GitHub shows it under "Cite this repository").

## License

The code and its documentation are released under the MIT license (`LICENSE`). The file `data/wto_ds_members_1995_2012.csv` is released under the Creative Commons Attribution 4.0 International license (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/). The source data downloaded by the scripts remain subject to the terms of their providers.

## Use of generative AI

The code was written with support of generative artificial intelligence (Claude, Anthropic) under the supervision of the first author, who reviewed it and takes responsibility for it.
