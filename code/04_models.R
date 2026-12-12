# 04_models.R -- estimates every model reported in the article and the online appendix
# and writes the tables (CSV) used by the manuscript and by 05_figures.py.
# Requires: glmmTMB (>= 1.1), MASS, pscl, sandwich, lmtest.
# Run from the root of the replication package:  Rscript code/04_models.R

suppressPackageStartupMessages({
  library(glmmTMB); library(MASS); library(pscl); library(sandwich); library(lmtest)
})
source(file.path("code", "03_prepare.R"))
dir.create("tables", showWarnings = FALSE)

poles <- c(complaints = "Complainant pole", respondent = "Respondent pole")
grp_terms <- paste0("income_group", grp_levels[-1])

## helpers -------------------------------------------------------------------
vc_cl <- function(m, dat) vcovCL(m, cluster = dat$member_id, type = "HC0")   # member-clustered
tidy_ct <- function(ct, model, pole, part = "count") {
  data.frame(pole = pole, model = model, part = part, term = rownames(ct),
             estimate = ct[, 1], se = ct[, 2], p = ct[, 4],
             ratio = exp(ct[, 1]), lo = exp(ct[, 1] - 1.96 * ct[, 2]),
             hi = exp(ct[, 1] + 1.96 * ct[, 2]), row.names = NULL)
}
fitrow <- function(m, model, pole) {
  ll <- logLik(m)
  n <- if (inherits(m, c("zeroinfl", "hurdle"))) m$n else nobs(m)
  data.frame(pole = pole, model = model, n = n, k = attr(ll, "df"),
             logLik = as.numeric(ll), AIC = AIC(m), BIC = BIC(m))
}
p0_nb <- function(mu, theta) (theta / (theta + mu))^theta
nb <- function(f, data) glm.nb(f, data = data, control = glm.control(maxit = 200))     # pooled NB
ok_tmb <- function(m) isTRUE(m$fit$convergence == 0) && isTRUE(m$sdr$pdHess)
wald <- function(b, V, terms) {
  b <- b[terms]; V <- V[terms, terms]
  w <- as.numeric(t(b) %*% solve(V) %*% b)
  c(chi2 = w, df = length(terms), p = pchisq(w, length(terms), lower.tail = FALSE))
}

est <- list(); fits <- list(); zeros <- list(); vu <- list(); rob <- list(); re_sd <- list()

## main models, 1995-2019 ---------------------------------------------------------
for (y in names(poles)) {
  pole <- poles[[y]]
  f_raw  <- as.formula(paste(y, "~ income_group + year_f"))
  f_full <- as.formula(paste(y, "~", rhs_full))
  f_mlv  <- as.formula(paste(y, "~", rhs_full, "+ (1 | member_id)"))

  # (1) raw gap: income groups and year effects only (member-clustered SEs)
  m_raw <- nb(f_raw, d)
  est[[paste(y, "raw")]] <- tidy_ct(coeftest(m_raw, vcov = vc_cl(m_raw, d)), "M1 raw gap", pole)

  # (2) conditional gap, pooled negative binomial (member-clustered SEs)
  m_full <- nb(f_full, d)
  est[[paste(y, "full")]] <- tidy_ct(coeftest(m_full, vcov = vc_cl(m_full, d)), "M2 pooled NB", pole)

  # (3) conditional gap, multilevel negative binomial (random member intercepts)
  m_mlv <- glmmTMB(f_mlv, data = d, family = nbinom2)
  est[[paste(y, "mlv")]] <- tidy_ct(summary(m_mlv)$coefficients$cond, "M3 multilevel NB", pole)

  # (4) zero-inflated variants: zero state driven by economic size
  m_z  <- zeroinfl(as.formula(paste(y, "~", rhs_full, "| ln_gdp")), data = d, dist = "negbin",
                   control = zeroinfl.control(maxit = 10000, reltol = 1e-10))
  m_z1 <- zeroinfl(as.formula(paste(y, "~", rhs_full, "| 1")), data = d, dist = "negbin",
                   control = zeroinfl.control(maxit = 10000, reltol = 1e-10))
  m_zm <- glmmTMB(f_mlv, ziformula = ~ ln_gdp, data = d, family = nbinom2)
  m_h  <- hurdle(as.formula(paste(y, "~", rhs_full, "|", rhs_zero)), data = d,
                 dist = "negbin", zero.dist = "binomial")

  ok_zm <- ok_tmb(m_zm)
  if (ok_zm) {
    sz <- summary(m_zm)$coefficients
    est[[paste(y, "zm_c")]] <- tidy_ct(sz$cond, "M4 multilevel ZINB", pole, "count")
    est[[paste(y, "zm_z")]] <- tidy_ct(sz$zi,   "M4 multilevel ZINB", pole, "zero")
  }
  re_sd[[y]] <- data.frame(pole = pole, model = c("M3 multilevel NB", "M4 multilevel ZINB"),
                           sd_member_intercept = c(sqrt(as.numeric(VarCorr(m_mlv)$cond$member_id)),
                                                   if (ok_zm) sqrt(as.numeric(VarCorr(m_zm)$cond$member_id)) else NA),
                           converged = c(ok_tmb(m_mlv), ok_zm))

  fits[[y]] <- rbind(fitrow(m_raw, "M1 raw gap (NB)", pole),
                     fitrow(m_full, "M2 pooled NB", pole),
                     fitrow(m_z1, "Pooled ZINB, constant zero state", pole),
                     fitrow(m_z, "Pooled ZINB, zero state ~ ln GDP", pole),
                     fitrow(m_h, "Pooled hurdle NB", pole),
                     fitrow(m_mlv, "M3 multilevel NB", pole),
                     fitrow(m_zm, "M4 multilevel ZINB, zero state ~ ln GDP", pole))
  fits[[y]]$converged <- c(TRUE, TRUE, m_z1$converged, m_z$converged, m_h$converged, ok_tmb(m_mlv), ok_zm)
  fits[[y]]$zero_coef <- c(NA, NA, paste(round(coef(m_z1, model = "zero"), 2), collapse = "; "),
                           paste(round(coef(m_z, model = "zero"), 2), collapse = "; "), NA, NA,
                           paste(round(fixef(m_zm)$zi, 2), collapse = "; "))

  # Vuong tests, NB vs ZINB (zero state ~ ln GDP); raw, AIC- and BIC-corrected
  vt <- capture.output(v <- vuong(m_full, m_z))
  vline <- grep("^(Raw|AIC-corrected|BIC-corrected)", vt, value = TRUE)
  vu[[y]] <- data.frame(pole = pole, line = vline)

  # observed vs expected zeros, by income group
  e_pool <- p0_nb(fitted(m_full), m_full$theta)
  e_mlv  <- p0_nb(predict(m_mlv, type = "response"), sigma(m_mlv))
  zt <- data.frame(pole = pole, income_group = d$income_group, obs0 = as.numeric(d[[y]] == 0),
                   e_pool = e_pool, e_mlv = e_mlv)
  if (ok_zm) {
    pz <- predict(m_zm, type = "zprob"); mu <- predict(m_zm, type = "conditional")
    f0 <- p0_nb(mu, sigma(m_zm))
    zt$p_struct  <- pz
    zt$post_struct_if_zero <- ifelse(d[[y]] == 0, pz / (pz + (1 - pz) * f0), NA)
  } else { zt$p_struct <- NA; zt$post_struct_if_zero <- NA }
  zeros[[y]] <- zt
}

est_all <- do.call(rbind, est); rownames(est_all) <- NULL
write.csv(est_all, file.path("tables", "estimates_all_models.csv"), row.names = FALSE)
write.csv(do.call(rbind, fits), file.path("tables", "model_fit.csv"), row.names = FALSE)
write.csv(do.call(rbind, vu), file.path("tables", "vuong_tests.csv"), row.names = FALSE)
write.csv(do.call(rbind, re_sd), file.path("tables", "random_effects.csv"), row.names = FALSE)

z_all <- do.call(rbind, zeros)
zero_tab <- do.call(rbind, lapply(unique(z_all$pole), function(p) {
  s <- z_all[z_all$pole == p, ]
  g <- split(s, s$income_group)
  rbind(do.call(rbind, lapply(names(g), function(k) data.frame(
    pole = p, income_group = k, n = nrow(g[[k]]),
    observed_zero_share = mean(g[[k]]$obs0),
    expected_zero_share_pooledNB = mean(g[[k]]$e_pool),
    expected_zero_share_multilevelNB = mean(g[[k]]$e_mlv),
    mean_prob_structural_zero = mean(g[[k]]$p_struct),
    share_of_zeros_structural = mean(g[[k]]$post_struct_if_zero, na.rm = TRUE)))),
    data.frame(pole = p, income_group = "All", n = nrow(s), observed_zero_share = mean(s$obs0),
               expected_zero_share_pooledNB = mean(s$e_pool), expected_zero_share_multilevelNB = mean(s$e_mlv),
               mean_prob_structural_zero = mean(s$p_struct),
               share_of_zeros_structural = mean(s$post_struct_if_zero, na.rm = TRUE)))
}))
tot <- aggregate(cbind(obs0, e_pool, e_mlv) ~ pole, data = z_all, FUN = sum)
write.csv(zero_tab, file.path("tables", "zeros_by_group.csv"), row.names = FALSE)
write.csv(tot, file.path("tables", "zeros_totals.csv"), row.names = FALSE)

## joint Wald tests of the five income-group terms ----------------------------
wt <- list()
for (y in names(poles)) {
  mf <- nb(as.formula(paste(y, "~", rhs_full)), d)
  mm <- glmmTMB(as.formula(paste(y, "~", rhs_full, "+ (1 | member_id)")), data = d, family = nbinom2)
  wt[[y]] <- rbind(data.frame(pole = poles[[y]], model = "M2 pooled NB", t(wald(coef(mf), vc_cl(mf, d), grp_terms))),
                   data.frame(pole = poles[[y]], model = "M3 multilevel NB", t(wald(fixef(mm)$cond, vcov(mm)$cond, grp_terms))))
}
write.csv(do.call(rbind, wt), file.path("tables", "wald_income_groups.csv"), row.names = FALSE)

## periods: 1995-2012, 2013-2019 and 1995-2019 -------------------------------------------------
periods <- list(
  "1995-2012" = list(dat = d12, rhs = rhs_full),
  "2013-2019" = list(dat = subset(d, year > 2012), rhs = rhs_full),
  "1995-2019" = list(dat = d,   rhs = rhs_full))
per <- list(); perw <- list()
for (y in names(poles)) for (nm in names(periods)) {
  s <- periods[[nm]]
  mf <- tryCatch(nb(as.formula(paste(y, "~", s$rhs)), s$dat), error = function(e) NULL)
  mm <- tryCatch(glmmTMB(as.formula(paste(y, "~", s$rhs, "+ (1 | member_id)")), data = s$dat, family = nbinom2),
                 error = function(e) NULL)
  if (is.null(mf) || is.null(mm)) { message("not estimable: ", y, " / ", nm); next }
  # a group without any event in the sample has no finite ratio (its coefficient diverges):
  # it is reported as not estimable and left out of the joint test
  ev <- tapply(s$dat[[y]], s$dat$income_group, sum)
  ok_terms <- paste0("income_group", names(ev)[ev > 0 & names(ev) != "High"])
  cf <- coeftest(mf, vcov = vc_cl(mf, s$dat))
  cm <- summary(mm)$coefficients$cond
  r <- rbind(tidy_ct(cf[grp_terms, , drop = FALSE], "M2 pooled NB", poles[[y]]),
             tidy_ct(cm[grp_terms, , drop = FALSE], "M3 multilevel NB", poles[[y]]))
  r$estimable <- r$term %in% ok_terms
  r[!r$estimable, c("estimate", "se", "p", "ratio", "lo", "hi")] <- NA
  r$sample <- nm; r$n <- nobs(mm); r$members <- length(unique(s$dat$member_id)); r$events <- sum(s$dat[[y]])
  per[[paste(y, nm)]] <- r
  perw[[paste(y, nm)]] <- rbind(
    data.frame(pole = poles[[y]], sample = nm, model = "M2 pooled NB", t(wald(coef(mf), vc_cl(mf, s$dat), ok_terms))),
    data.frame(pole = poles[[y]], sample = nm, model = "M3 multilevel NB", t(wald(fixef(mm)$cond, vcov(mm)$cond, ok_terms))))
  perw[[paste(y, nm)]]$m3_converged <- ok_tmb(mm)
}
write.csv(do.call(rbind, per), file.path("tables", "periods_income_groups.csv"), row.names = FALSE)
write.csv(do.call(rbind, perw), file.path("tables", "periods_wald.csv"), row.names = FALSE)

## zero inflation by sample: pooled NB vs pooled ZINB and M3 vs M4, zero state ~ ln GDP ---------------
zs <- periods
zc <- list()
for (y in names(poles)) for (nm in names(zs)) {
  s <- zs[[nm]]
  fm <- as.formula(paste(y, "~", s$rhs, "+ (1 | member_id)"))
  m_nb <- nb(as.formula(paste(y, "~", s$rhs)), s$dat)
  m_zi <- zeroinfl(as.formula(paste(y, "~", s$rhs, "| ln_gdp")), data = s$dat, dist = "negbin",
                   control = zeroinfl.control(maxit = 10000, reltol = 1e-10))
  m_m3 <- glmmTMB(fm, data = s$dat, family = nbinom2)
  m_m4 <- tryCatch(glmmTMB(fm, ziformula = ~ ln_gdp, data = s$dat, family = nbinom2), error = function(e) NULL)
  if (is.null(m_m4)) m_m4 <- m_m3                     # placeholder fit; flagged as not converged below
  ok_m4 <- !identical(m_m4, m_m3) && ok_tmb(m_m4)
  zc[[paste(y, nm)]] <- data.frame(pole = poles[[y]], sample = nm, n = nrow(s$dat),
    observed_zeros = sum(s$dat[[y]] == 0), expected_zeros_pooledNB = sum(p0_nb(fitted(m_nb), m_nb$theta)),
    aic_pooledNB = AIC(m_nb), aic_pooledZINB = AIC(m_zi), bic_pooledNB = BIC(m_nb), bic_pooledZINB = BIC(m_zi),
    zero_coef_pooledZINB = paste(round(coef(m_zi, model = "zero"), 2), collapse = "; "),
    aic_M3 = AIC(m_m3), aic_M4 = AIC(m_m4), bic_M3 = BIC(m_m3), bic_M4 = BIC(m_m4),
    zero_coef_M4 = if (ok_m4) paste(round(fixef(m_m4)$zi, 2), collapse = "; ") else NA, M4_converged = ok_m4)
}
write.csv(do.call(rbind, zc), file.path("tables", "zero_inflation_by_sample.csv"), row.names = FALSE)

## did the income ratios change after 2012? interaction test in the multilevel NB ----------
for (g in grp_levels[-1]) d[[paste0("post_", g)]] <- as.integer(d$income_group == g) * d$post2012
int_terms <- paste0("post_", grp_levels[-1])
it <- list()
for (y in names(poles)) {
  mi <- glmmTMB(as.formula(paste(y, "~", rhs_full, "+", paste(int_terms, collapse = " + "), "+ (1 | member_id)")),
                data = d, family = nbinom2)
  ev_post <- tapply(d[[y]][d$post2012 == 1], d$income_group[d$post2012 == 1], sum)
  ok_int <- paste0("post_", names(ev_post)[ev_post > 0 & names(ev_post) != "High"])
  ci <- summary(mi)$coefficients$cond
  wi <- wald(fixef(mi)$cond, vcov(mi)$cond, ok_int)
  r <- tidy_ct(ci[c(grp_terms, int_terms), , drop = FALSE], "M3 with income x post-2012", poles[[y]])
  r$estimable <- !(r$term %in% setdiff(int_terms, ok_int))
  r[!r$estimable, c("estimate", "se", "p", "ratio", "lo", "hi")] <- NA
  it[[y]] <- cbind(r, data.frame(wald_chi2 = wi[["chi2"]], wald_df = wi[["df"]], wald_p = wi[["p"]], converged = ok_tmb(mi)))
}
write.csv(do.call(rbind, it), file.path("tables", "period_interaction.csv"), row.names = FALSE)

## robustness of the income-group ratios (multilevel NB unless stated) ---------
lagv <- c("ln_gdp", "ln_open", "agri10", "oda10", "gov_eff")
d_prev <- d[, c("member_id", "year", lagv)]; d_prev$year <- d_prev$year + 1
names(d_prev)[-(1:2)] <- paste0(lagv, "_l")
d_lag <- merge(d, d_prev, by = c("member_id", "year"))
rhs_lag <- "income_group + ln_gdp_l + ln_open_l + agri10_l + oda10_l + gov_eff_l + ln_tp_lag + fh_status + year_f"
specs <- list(
  "Main specification"                          = list(dat = d),
  "Without the EU and the US"                   = list(dat = subset(d, !iso3 %in% c("EUU", "USA"))),
  "Without China and India"                     = list(dat = subset(d, !iso3 %in% c("CHN", "IND"))),
  "Covariates lagged one year"                  = list(dat = d_lag, rhs = rhs_lag),
  "Observed values only"                        = list(dat = subset(d, !filled)),
  "Members of the earlier studies only"         = list(dat = subset(d, in_earlier_studies)),
  "EU fixed at its 27 member states of 2012"    = list(dat = dfix),
  "Poisson with member effects"                 = list(dat = d, fam = poisson()))
for (y in names(poles)) for (nm in names(specs)) {
  s <- specs[[nm]]; rhs <- if (is.null(s$rhs)) rhs_full else s$rhs
  m <- glmmTMB(as.formula(paste(y, "~", rhs, "+ (1 | member_id)")), data = s$dat,
               family = if (is.null(s$fam)) nbinom2 else s$fam)
  ct <- summary(m)$coefficients$cond; ct <- ct[grp_terms, , drop = FALSE]
  r <- tidy_ct(ct, nm, poles[[y]]); r$n <- nobs(m); r$converged <- ok_tmb(m)
  rob[[paste(y, nm)]] <- r
}
write.csv(do.call(rbind, rob), file.path("tables", "robustness_income_groups.csv"), row.names = FALSE)

## descriptive tables ------------------------------------------------------------
describe <- function(dd, label) {
  out <- do.call(rbind, lapply(split(dd, dd$income_group), function(s) data.frame(
    income_group = as.character(s$income_group[1]), member_years = nrow(s),
    members = length(unique(s$member_id)), complaints = sum(s$complaints),
    respondent_events = sum(s$respondent),
    pct_years_with_complaint = 100 * mean(s$complaints > 0),
    pct_years_as_respondent = 100 * mean(s$respondent > 0),
    median_gdp_usd_bn = median(s$gdp_bn), mean_gov_eff = mean(s$gov_eff_0to5),
    mean_third_party_cum_lag = mean(s$third_party_cum_lag))))
  out <- rbind(out, data.frame(income_group = "All", member_years = nrow(dd),
    members = length(unique(dd$member_id)), complaints = sum(dd$complaints),
    respondent_events = sum(dd$respondent), pct_years_with_complaint = 100 * mean(dd$complaints > 0),
    pct_years_as_respondent = 100 * mean(dd$respondent > 0),
    median_gdp_usd_bn = median(dd$gdp_bn), mean_gov_eff = mean(dd$gov_eff_0to5),
    mean_third_party_cum_lag = mean(dd$third_party_cum_lag)))
  ## activity (A) and passivity (P) indices of the earlier studies (Canesin 2016): a group's share of all
  ## complaints (respondent events) divided by its share of member-years
  out$activity_index  <- (out$complaints / sum(dd$complaints)) / (out$member_years / nrow(dd))
  out$passivity_index <- (out$respondent_events / sum(dd$respondent)) / (out$member_years / nrow(dd))
  out$period <- label
  out
}
desc <- rbind(describe(d, "1995-2019"), describe(d12, "1995-2012"), describe(subset(d, year > 2012), "2013-2019"))
write.csv(desc, file.path("tables", "descriptives_by_income_group.csv"), row.names = FALSE)

shares <- do.call(rbind, lapply(list("1995-2019" = d, "1995-2012" = d12, "2013-2019" = subset(d, year > 2012)), function(dd) {
  hi <- dd$income_group == "High"; eu <- dd$iso3 %in% c("EUU", "USA")
  data.frame(member_years = nrow(dd), complaints = sum(dd$complaints), respondent = sum(dd$respondent),
             high_share_member_years = 100 * mean(hi), high_share_complaints = 100 * sum(dd$complaints[hi]) / sum(dd$complaints),
             high_share_respondent = 100 * sum(dd$respondent[hi]) / sum(dd$respondent),
             eu_us_share_complaints = 100 * sum(dd$complaints[eu]) / sum(dd$complaints),
             eu_us_share_respondent = 100 * sum(dd$respondent[eu]) / sum(dd$respondent),
             pct_years_no_complaint = 100 * mean(dd$complaints == 0), pct_years_no_respondent = 100 * mean(dd$respondent == 0))
}))
shares$period <- rownames(shares)
write.csv(shares, file.path("tables", "descriptive_shares.csv"), row.names = FALSE)

dev <- subset(d, income_group != "High")
topdev <- do.call(rbind, lapply(list("1995-2019" = dev, "1995-2012" = subset(dev, year <= 2012), "2013-2019" = subset(dev, year > 2012)), function(dd) {
  a <- aggregate(complaints ~ member + iso3, data = dd, FUN = sum)
  a <- a[order(-a$complaints), ]; a$share_pct <- 100 * a$complaints / sum(dd$complaints)
  a$cum_share_pct <- cumsum(a$share_pct); head(a, 10)
}))
topdev$period <- sub("\\.[0-9]+$", "", rownames(topdev))
write.csv(topdev, file.path("tables", "top_developing_complainants.csv"), row.names = FALSE)

## summary statistics of the model variables (online appendix)
vlab <- c(complaints = "Complaints filed (standard cases)", respondent = "Respondent events (standard cases)",
          gdp_musd2015 = "GDP (US$ million, 2015 prices)", openness_pct = "Trade openness (% of GDP)",
          agri_share_pct = "Agricultural share of merchandise trade (%)",
          net_oda_pct_gdp = "Net ODA given (+) or received (-) (% of GDP)", gov_eff_0to5 = "Government effectiveness (0-5)",
          third_party_cum_lag = "Cumulative third-party participations up to t-1")
vs <- do.call(rbind, lapply(names(vlab), function(k) data.frame(variable = k, label = vlab[[k]], n = sum(!is.na(d[[k]])),
  mean = mean(d[[k]]), sd = sd(d[[k]]), min = min(d[[k]]), max = max(d[[k]]))))
write.csv(vs, file.path("tables", "variable_summary.csv"), row.names = FALSE)

writeLines(capture.output(sessionInfo()), file.path("tables", "sessionInfo_R.txt"))
cat("done\n")
