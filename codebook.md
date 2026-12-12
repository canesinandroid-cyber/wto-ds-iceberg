# Codebook

## Panel: wto_ds_members_1995_2019

Unit of observation: WTO member-year, from 1995 or accession to 2019, the year in which the Appellate Body lost its quorum. The file holds 3,148 member-years of 149 members, all with complete data for the models. The European Union (EU) is one member made of the states that belong to it in each year (the fifteen of 1995; Cyprus, Czechia, Estonia, Hungary, Latvia, Lithuania, Malta, Poland, Slovakia and Slovenia from 2004; Bulgaria and Romania from 2007; Croatia from 2013); a state that joined the EU after 1995 is a member in its own right until the year before its accession. Hong Kong, China, Macao, China, and Chinese Taipei are separate members. `wto_ds_members_1995_2019_eufixed2012.csv` is the variant in which the EU is made of its 27 member states of 2012 throughout (3,049 member-years), used in a robustness check.

| Variable | Type | Definition | Unit | Source |
|---|---|---|---|---|
| member_id | integer | Member identifier (alphabetical order of ISO codes) | — | derived |
| member | text | Member name | — | WTO |
| iso3 | text | ISO 3166-1 alpha-3 code (EUU for the European Union, TWN for Chinese Taipei) | — | — |
| year | integer | Calendar year | — | — |
| complaints | integer | Standard complaints: requests for consultations DS1–DS593 decomposed into complainant–respondent pairs, one pair per complainant and request, counted for the complainant; member states count as the EU from their accession, and requests that would put the same member on both sides are dropped | count | WTO, dispute case array |
| respondent | integer | The same pairs, counted for the respondent | count | WTO, dispute case array |
| third_party | integer | Requests joined as a third party in the year | count | WTO, dispute case array |
| third_party_cum | integer | Cumulative third-party participations up to and including the year | count | derived |
| third_party_cum_lag | integer | Cumulative third-party participations up to the previous year (used in the models) | count | derived |
| gdp_musd2015 | number | Gross domestic product at constant 2015 prices (NY.GDP.MKTP.KD); where missing, UNCTADstat GDP at constant 2020 prices linked to the WDI series by the member's ratio in the nearest year with both, or rebased to 2015 prices; EU: sum over its member states of the year | US$ million | World Development Indicators; UNCTADstat |
| gdp_source | text | WDI; UNCTADstat, linked to WDI; UNCTADstat | — | derived |
| openness_pct | number | Exports plus imports of goods and services as a share of GDP (NE.TRD.GNFS.ZS); where missing or zero, balance-of-payments flows (BX.GSR.GNFS.CD, BM.GSR.GNFS.CD) over GDP at current prices, then UNCTADstat trade in goods and services, then UNCTADstat merchandise trade scaled by the member's ratio of the two measures; EU: sum of member-state flows (intra-EU trade included) over their GDP | % | World Development Indicators; UNCTADstat |
| openness_source | text | WDI national accounts; WDI balance of payments; UNCTADstat goods and services; UNCTADstat merchandise, scaled; income-group median | — | derived |
| agri_share_pct | number | Agricultural products (food, SITC 0, 1, 22 and 4, plus agricultural raw materials, SITC 2 less 22, 27 and 28) as a share of merchandise exports plus imports | % | World Development Indicators (TX/TM.VAL.FOOD.ZS.UN, TX/TM.VAL.AGRI.ZS.UN, TX/TM.VAL.MRCH.CD.WT) |
| agri_source | text | WDI; interpolated; nearest year; income-group median | — | derived |
| net_oda_pct_gdp | number | Net ODA disbursed (OECD DAC1, measure 1010, net disbursements) minus net ODA received (DT.ODA.ODAT.CD), as a share of GDP at current prices; missing flows count as zero; EU: member states plus EU institutions | % of GDP | OECD; World Development Indicators |
| gov_eff_0to5 | number | Government effectiveness, Worldwide Governance Indicators (2023 update), estimate + 2.5; 1995 takes the 1996 value and 1997, 1999 and 2001 are interpolated; EU: mean of its member states of the year | index, 0–5 | Kaufmann, Kraay and Mastruzzi (2011) |
| gov_eff_source | text | WGI; nearest year | — | derived |
| fh_status | text | Freedom House status for the year under review: Free, Partly free, Not free; Hong Kong, China, and Macao, China, take China's status; EU: Free | category | Freedom House (2024) |
| wb_class_official | text | World Bank analytical classification for the data year: L, LM, UM, H (EU assigned H) | category | World Bank, OGHIST |
| gni_pc_usd | number | GNI per capita, Atlas method, current US$ (NY.GNP.PCAP.CD); where missing, UNCTADstat GDP per capita linked to it; used to split the middle-income bands | US$ | World Development Indicators; UNCTADstat |
| gni_source | text | WDI; UNCTADstat GDP per capita, linked; UNCTADstat GDP per capita; empty where the official class alone decides | — | derived |
| income_group | text | High, UM_upper, UM_lower, LM_upper, LM_lower, Low: World Bank classification with each middle-income band split at the arithmetic midpoint of the year's thresholds (a member at the midpoint falls in the lower half) | category | derived |
| filled | boolean | At least one model variable of the member-year comes from interpolation, the nearest observed year or the income-group median | — | derived |
| complete | boolean | All model variables are available | — | derived |
| in_earlier_studies | boolean | The member belongs to the 119 members of the earlier analysis (1995–2012); used in a robustness check | — | derived |
| eu_rule | text | yearly (EU of each year) or fixed2012 | — | derived |

Model transformations (03_prepare.R): ln_gdp = ln(gdp_musd2015 / 1000); ln_open = ln(openness_pct); agri10 = agri_share_pct / 10; oda10 = net_oda_pct_gdp / 10; gov_eff = gov_eff_0to5; ln_tp_lag = ln(1 + third_party_cum_lag); year fixed effects.

## Disputes: wto_disputes_1995_2026

One row per request for consultations, DS1 to DS646 (10 January 1995 to 27 July 2026), as in the WTO dispute file downloaded on 12 December 2026, after the EU rule above.

| Variable | Type | Definition | Unit | Source |
|---|---|---|---|---|
| ds | text | Dispute number (DS1 to DS646) | — | WTO |
| number | integer | Dispute number as an integer | — | WTO |
| start_date | date | Date of the request for consultations | — | WTO |
| year | integer | Year of the request | — | derived |
| complainants | text | ISO codes of the complainants, separated by # | — | WTO |
| respondents | text | ISO codes of the respondents, separated by # | — | WTO |
| third_parties | text | ISO codes of the third parties, separated by # | — | WTO |
| status_code | text | Code of the dispute's current status in the WTO file | — | WTO |
| status_name | text | Current status (for example, "Panel report under appeal") | — | WTO |
| status_date | date | Date of the current status | — | WTO |

## Counts: dispute_counts_by_member_year

Complaints, respondent events and third-party participations for every member code and year of the dispute file, 1995–2026, by the same pair rule (iso3, year, complaints, respondent, third_party).

## Tables of the years after 2019 (tables/)

`requests_by_year.csv` gives, for each year from 1995 to 2026, the number of requests and the complainant and respondent participations by World Bank income group of the request year (the latest classification, for data year 2023, is used for 2024–2026). `appeals_pending.csv` lists the panel reports whose current status is under appeal, with `appealed_into_the_void` marking those whose appeal was notified after 10 December 2019. `after_2019_summary.csv` gives the summary figures quoted in the article.
