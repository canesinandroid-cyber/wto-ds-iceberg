# 03_prepare.R -- builds the analysis variables used in every model.
# Inputs : data/wto_ds_members_1995_2019.csv (all WTO members, the EU of each year, 1995-2019)
#          data/wto_ds_members_1995_2019_eufixed2012.csv (variant with the EU fixed at its 27 member states of 2012)
# Output : data frames `d` (main panel), `d12` (1995-2012), `dfix` (EU fixed) and the formula pieces used by 04_models.R.
# Run from the root of the replication package.

grp_levels <- c("High", "UM_upper", "UM_lower", "LM_upper", "LM_lower", "Low")

prep <- function(d) {
  for (v in c("complete", "filled", "in_earlier_studies")) d[[v]] <- as.logical(d[[v]])   # written as True/False
  d <- subset(d, complete)
  d$income_group <- factor(d$income_group, levels = grp_levels)
  d$fh_status    <- factor(d$fh_status, levels = c("Free", "Partly free", "Not free"))
  d$year_f    <- factor(d$year)
  d$member_f  <- factor(d$member_id)
  d$gdp_bn    <- d$gdp_musd2015 / 1000              # GDP, US$ billions at constant 2015 prices
  d$ln_gdp    <- log(d$gdp_bn)                      # ln GDP
  d$ln_open   <- log(d$openness_pct)                # ln trade openness (% of GDP)
  d$agri10    <- d$agri_share_pct / 10              # agricultural share of trade, per 10 points
  d$oda10     <- d$net_oda_pct_gdp / 10             # net ODA given (+) or received (-), per 10 points of GDP
  d$gov_eff   <- d$gov_eff_0to5                     # WGI government effectiveness, rescaled 0-5
  d$ln_tp_lag <- log1p(d$third_party_cum_lag)       # ln(1 + third-party participations up to t-1)
  d$post2012  <- as.integer(d$year > 2012)
  d[order(d$member_id, d$year), ]
}

d    <- prep(read.csv(file.path("data", "wto_ds_members_1995_2019.csv"), stringsAsFactors = FALSE))
d12  <- subset(d, year <= 2012)
dfix <- prep(read.csv(file.path("data", "wto_ds_members_1995_2019_eufixed2012.csv"), stringsAsFactors = FALSE))

rhs_struct <- "ln_gdp + ln_open + agri10 + oda10 + gov_eff + ln_tp_lag + fh_status"
rhs_full   <- paste("income_group +", rhs_struct, "+ year_f")
rhs_zero   <- "income_group + ln_gdp + ln_open + gov_eff + ln_tp_lag"
