## --------------------------------------------------------------------------------------------------------------------------------------------
# Explainable Artificial Intelligence in Exposomics
# Hands-on session
# Author: María Arteaga Jover
# December 2026
#
# Workshop Series: Multi-Omics Data Integration
# in Human Exposome Studies 2026
# ISGlobal - Session 10
#
# Provided for non-commercial educational and research use.
# Redistribution and reuse in other training activities
# require prior permission from the author.
# Third-party code remains subject to its respective licences.


## ----setup, include=FALSE--------------------------------------------------------------------------------------------------------------------
knitr::opts_chunk$set(message = FALSE, fig.align = "center", dpi = 120,
                      class.source = "fold-hide")


## ----packages, include=FALSE-----------------------------------------------------------------------------------------------------------------
packages <- c(
  "tidyverse", "readxl", "naniar", "corrplot", "themis",
  "RWeka", "rpart", "rpart.plot", "ranger", "xgboost",
  "missForestPredict", "IRon", "shapviz"
)
missing_packages <- setdiff(packages, rownames(installed.packages()))
if (length(missing_packages) > 0) {
  install.packages(missing_packages, repos = "https://cran.rstudio.com")
}
if (!requireNamespace("mixOmics", quietly = TRUE)) {
  if (!requireNamespace("BiocManager", quietly = TRUE)) {
    install.packages("BiocManager", repos = "https://cran.rstudio.com")
  }
  BiocManager::install("mixOmics", ask = FALSE, update = FALSE)
}
if (!requireNamespace("UBL", quietly = TRUE)) {
  stop("Experiment 02 requires UBL. Install it from the CRAN archive (e.g. remotes::install_version('UBL', version = '0.0.9')) before knitting.")
}
packages <- c(packages, "UBL")
library(tidyverse)
theme_set(theme_minimal(base_size = 14))
stopifnot(all(vapply(c(packages, "mixOmics"), requireNamespace,
                     logical(1), quietly = TRUE)))
stopifnot("smogn" %in% getNamespaceExports("themis"))
# Relevance and SERA: IRon.
# SMOGN: themis. SMOTER: UBL.
# Regression F1: adapted from uba.

thr_rel <- 0.8  # Relevance threshold
k <- 10         # ASER/ASERA exponential weighting intensity
t_w <- thr_rel  # Relevance at which the ASER/ASERA weight equals 1
seed <- 42      # Random seed for reproducibility

# Computational settings.
num_threads <- 4L
show_progress <- TRUE
imputation_verbose <- TRUE
stopifnot(length(num_threads) == 1L, is.finite(num_threads),
          num_threads >= 1L, num_threads == as.integer(num_threads))
relevance_colours <- c("Relevant" = "#47847e", "Non-relevant" = "grey65")
models <- c("LM", "CART", "M5Rules", "sPLS", "kNN", "XGBoost")
strategies <- c("Baseline", "SMOGN", "SMOTER")
knn_k <- 5L     # Fixed number of neighbours for kNN regression
approve_mixed_smogn <- TRUE
discrete_numeric <- character(0)


## ----checkpoint-helpers, include=FALSE-------------------------------------------------------------------------------------------------------
dir.create("cache", showWarnings = FALSE)
progress_file <- file.path("cache", "progress.log")
if (show_progress) cat("", file = progress_file)

# Write to the render console and a plain-text log, not to the HTML report.
progress_note <- function(...) {
  if (!show_progress) return(invisible(NULL))
  line <- paste0(format(Sys.time(), "%H:%M:%S"), " | ", paste0(..., collapse = ""), "\n")
  cat(line, file = stderr())
  cat(line, file = progress_file, append = TRUE)
  flush.console()
  invisible(NULL)
}
elapsed_clock <- function() unname(proc.time()["elapsed"])
format_duration <- function(seconds) {
  if (!is.finite(seconds)) return("--")
  seconds <- round(max(0, seconds))
  sprintf("%02d:%02d:%02d", seconds %/% 3600, (seconds %% 3600) %/% 60, seconds %% 60)
}
new_progress <- function(stage, total) {
  p <- new.env(parent = emptyenv())
  p$stage <- stage; p$total <- total; p$done <- 0L
  p$computed <- 0L; p$loaded <- 0L; p$compute_seconds <- 0
  p$start <- elapsed_clock()
  p
}
progress_done <- function(p, label, cached, seconds) {
  p$done <- p$done + 1L
  if (cached) {
    p$loaded <- p$loaded + 1L
  } else {
    p$computed <- p$computed + 1L
    p$compute_seconds <- p$compute_seconds + seconds
  }
  ratio <- p$done / p$total
  filled <- floor(20 * ratio)
  bar <- paste0(strrep("=", filled), strrep("-", 20 - filled))
  eta <- if (p$done == p$total) 0 else if (p$computed > 0) {
    (p$total - p$done) * p$compute_seconds / p$computed
  } else NA_real_
  progress_note(p$stage, " [", bar, "] ", p$done, "/", p$total,
    sprintf(" (%d%%)", round(100 * ratio)), " | ", label,
    if (cached) " | loaded" else " | saved", " in ", format_duration(seconds),
    " | elapsed ", format_duration(elapsed_clock() - p$start),
    " | ETA* ", format_duration(eta), " | cached ", p$loaded)
}

# Commit only completed tasks. An interrupted write leaves a temporary file,
# never a partially written final .rds. No automatic cache invalidation.
# Raw imputation checkpoints remain reusable. If common discrete-code projection
# changes the cached data, keep the old downstream results separate.
derived_cache <- ""
checkpoint <- function(path, label, progress, work, announce = TRUE) {
  downstream <- sub("/.*$", "", path) %in%
    c("tuning", "models", "smogn_splits", "smoter_splits", "examples", "shap")
  path <- if (downstream && nzchar(derived_cache)) {
    file.path("cache", derived_cache, path)
  } else {
    file.path("cache", path)
  }
  dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
  start <- elapsed_clock()
  cached <- file.exists(path)
  if (cached) {
    if (announce) progress_note(progress$stage, " | Loading ", label)
    record <- tryCatch(readRDS(path), error = function(e) {
      stop("Cannot read checkpoint ", path, ". Delete it and its dependents: ", conditionMessage(e))
    })
    stopifnot(is.list(record), all(c("value", "seconds", "rng", "versions") %in% names(record)))
    # Preserve the RNG state reached by this task when it was first computed.
    if (!is.null(record$rng)) assign(".Random.seed", record$rng, envir = .GlobalEnv)
  } else {
    if (announce) progress_note(progress$stage, " | Computing ", label,
                                " (", progress$done + 1L, "/", progress$total, ")")
    value <- force(work)
    rng <- if (exists(".Random.seed", envir = .GlobalEnv, inherits = FALSE)) {
      get(".Random.seed", envir = .GlobalEnv, inherits = FALSE)
    } else NULL
    record <- list(value = value, seconds = elapsed_clock() - start, rng = rng,
                   versions = software_versions)
    tmp <- tempfile(pattern = ".partial-", tmpdir = dirname(path))
    on.exit(unlink(tmp), add = TRUE)
    saveRDS(record, tmp)
    if (!file.rename(tmp, path)) stop("Could not commit checkpoint: ", path)
  }
  progress_done(progress, label, cached, elapsed_clock() - start)
  record$value
}
software_versions <- c(R = R.version.string, vapply(c(packages, "mixOmics"),
  function(p) as.character(utils::packageVersion(p)), character(1)))
progress_note("Checkpoint reuse enabled. Threads: ", num_threads,
              ". ETA* assumes remaining tasks have similar cost and need computation.")
progress_note("xgboost version: ", software_versions[["xgboost"]])


## ----load-data, include=FALSE----------------------------------------------------------------------------------------------------------------
stopifnot(file.exists("data/exposome_NA.RData"), file.exists("data/codebook.xlsx"))
load("data/exposome_NA.RData")
exposome <- as.data.frame(exposomeNA)
phenotype <- as.data.frame(phenotypeNA)
covariates <- as.data.frame(covariatesNA)

blocks <- list(Exposome = exposome, Phenotype = phenotype, Covariates = covariates)
stopifnot(all(vapply(blocks, function(b) {
  "ID" %in% names(b) && !anyNA(b$ID) && !anyDuplicated(b$ID)
}, logical(1))))
stopifnot(setequal(exposome$ID, phenotype$ID), setequal(exposome$ID, covariates$ID))
phenotype <- phenotype[match(exposome$ID, phenotype$ID), , drop = FALSE]
covariates <- covariates[match(exposome$ID, covariates$ID), , drop = FALSE]
stopifnot(identical(exposome$ID, phenotype$ID), identical(exposome$ID, covariates$ID))


## ----codebook, include=FALSE-----------------------------------------------------------------------------------------------------------------
codebook <- readxl::read_excel("data/codebook.xlsx")
if ("...1" %in% names(codebook) &&
    identical(as.character(codebook$...1), as.character(codebook$variable_name))) {
  codebook <- dplyr::select(codebook, -...1)
}
head(codebook)

# Only participants with an observed BMI z-score enter supervised learning.
stopifnot(is.numeric(phenotype$hs_zbmi_who))
keep <- !is.na(phenotype$hs_zbmi_who)
cat("Participants without outcome:", sum(!keep), "\n")
participant_id <- exposome$ID[keep]
y_reference <- phenotype$hs_zbmi_who[keep]
stopifnot(all(is.finite(y_reference)))
exposome_predictors <- dplyr::select(exposome[keep, , drop = FALSE], -ID)
stopifnot(!anyDuplicated(names(exposome_predictors)),
          !"hs_zbmi_who" %in% names(exposome_predictors))


## ----codebook-table, include = FALSE---------------------------------------------------------------------------------------------------------
metadata <- codebook |>
  filter(variable_name %in% names(exposome_predictors)) |>
  arrange(domain, family, variable_name)
stopifnot(!anyDuplicated(metadata$variable_name),
          setequal(metadata$variable_name, names(exposome_predictors)),
          !anyNA(metadata$family), !anyNA(metadata$domain))
exposome_predictors <- exposome_predictors[, metadata$variable_name, drop = FALSE]


## ----download-omics, eval=FALSE--------------------------------------------------------------------------------------------------------------
# omics_urls <- c(
#   "proteome.Rdata" = "https://github.com/isglobal-brge/brge_data_large/raw/master/data/ExposomeDataChallenge2021/proteome.Rdata",
#   "genexpr.Rdata" = "https://api.figshare.com/v2/file/download/26540969",
#   "methy.Rdata" = "https://api.figshare.com/v2/file/download/26540753"
# )
# for (filename in names(omics_urls)) {
#   target <- file.path("data", filename)
#   if (!file.exists(target) || file.size(target) == 0) {
#     tmp <- paste0(target, ".partial")
#     status <- download.file(omics_urls[[filename]], tmp, mode = "wb")
#     stopifnot(status == 0, file.size(tmp) > 0)
#     if (file.exists(target)) unlink(target)
#     stopifnot(file.rename(tmp, target))
#   }
# }


## ----omics-availability, class.source="fold-hide", fig.height=4------------------------------------------------------------------------------
# Read only participant metadata for the availability analysis.
# Cache the extracted IDs separately; never change predictive-model checkpoints.
omics_spec <- tibble(
  Layer = c("DNA methylation", "Gene expression", "Proteomics"),
  File = c("methy.Rdata", "genexpr.Rdata", "proteome.Rdata"),
  Object = c("methy", "genexpr", "proteome")
)
read_omics_ids <- function(filename, object_name) {
  paths <- c(file.path("data", filename), filename)
  paths <- paths[file.exists(paths) & file.size(paths) > 0]
  id_cache <- file.path("cache", "omics_ids", paste0(object_name, ".rds"))
  if (length(paths) == 0L) {
    if (file.exists(id_cache)) return(readRDS(id_cache)$ids)
    return(NULL)
  }
  path <- paths[1]
  fingerprint <- list(size = file.size(path), mtime = file.mtime(path))
  if (file.exists(id_cache)) {
    old <- readRDS(id_cache)
    if (identical(old$fingerprint, fingerprint)) return(old$ids)
  }
  e <- new.env(parent = baseenv())
  load(path, envir = e)
  stopifnot(exists(object_name, envir = e, inherits = FALSE))
  obj <- get(object_name, envir = e, inherits = FALSE)
  # Read the saved sample metadata without attaching the full omics packages.
  # ExpressionSet stores phenoData; GenomicRatioSet stores colData.
  if (object_name == "methy") {
    if (!requireNamespace("S4Vectors", quietly = TRUE)) {
      stop("Install Bioconductor package S4Vectors to read methylation sample metadata.")
    }
    pd <- as.data.frame(attr(obj, "colData", exact = TRUE))
  } else {
    pd <- attr(attr(obj, "phenoData", exact = TRUE), "data", exact = TRUE)
  }
  stopifnot("ID" %in% names(pd), !anyNA(pd$ID), !anyDuplicated(pd$ID))
  ids <- as.character(pd$ID)
  stopifnot(all(nzchar(ids)))
  dir.create(dirname(id_cache), recursive = TRUE, showWarnings = FALSE)
  saveRDS(list(ids = ids, fingerprint = fingerprint), id_cache)
  ids
}

omics_ids <- setNames(lapply(seq_len(nrow(omics_spec)), function(i) {
  tryCatch(read_omics_ids(omics_spec$File[i], omics_spec$Object[i]),
    error = function(e) {
      warning(omics_spec$Layer[i], ": ", conditionMessage(e), call. = FALSE)
      NULL
    })
}), omics_spec$Layer)

# Use the exposure + observed BMI cohort, without filtering on covariates.
ref_ids <- as.character(participant_id)
omics_n <- length(ref_ids)
omics_availability <- tibble(ID = ref_ids)
for (layer in names(omics_ids)) {
  omics_availability[[layer]] <- if (is.null(omics_ids[[layer]])) {
    rep(NA, omics_n)  # unavailable source is unknown, not an absent sample
  } else ref_ids %in% omics_ids[[layer]]
}

omics_summary <- bind_rows(
  tibble(Layer = "Exposome", Available_N = omics_n,
         Absent_N = 0L, Available_pct = 100),
  map_dfr(names(omics_ids), function(layer) {
    available <- omics_availability[[layer]]
    tibble(Layer = layer, Available_N = if (anyNA(available)) NA_integer_ else sum(available),
           Absent_N = if (anyNA(available)) NA_integer_ else sum(!available),
           Available_pct = if (anyNA(available)) NA_real_ else 100 * mean(available))
  })
)
omics_summary |> mutate(Available_pct = round(Available_pct, 1))

if (all(vapply(omics_ids, Negate(is.null), logical(1)))) {
  available <- as.matrix(omics_availability[, names(omics_ids), drop = FALSE])
  n_layers <- rowSums(available)
  all_layers_n <- sum(n_layers == ncol(available))
  tibble(
    All_layers_available = all_layers_n,
    At_least_one_layer_absent = omics_n - all_layers_n,
    All_layers_available_pct = round(100 * all_layers_n / omics_n, 1)
  ) |> print()
  omics_availability |>
    mutate(across(-ID, ~ if_else(.x, "Available", "Absent"))) |>
    count(`DNA methylation`, `Gene expression`, Proteomics, name = "N", sort = TRUE) |> print()
  availability_plot <- ggplot(tibble(Layers = factor(n_layers, levels = 0:3)), aes(Layers)) +
    geom_bar(fill = "#47847e") + scale_x_discrete(drop = FALSE) +
    labs(x = "Additional omics layers available per participant", y = "Participants")
  print(availability_plot)
} else {
  cat("Full overlap cannot be calculated until all three omics sources are available.\n")
}


## ----structure-------------------------------------------------------------------------------------------------------------------------------
tibble(
  block = names(blocks),
  participants = vapply(blocks, nrow, integer(1)),
  variables = vapply(blocks, ncol, integer(1)) - 1L,
  missing_cells = vapply(blocks, function(b) sum(is.na(b)), integer(1))
)
metadata |> count(domain, family, name = "variables")


## ----predictor-types, include=FALSE----------------------------------------------------------------------------------------------------------
# Preserve categorical semantics indicated by storage type or the codebook.
X <- as.data.frame(exposome_predictors)
for (v in names(X)) {
  declared <- metadata$var_type[match(v, metadata$variable_name)]
  categorical <- !is.na(declared) &&
    grepl("factor|categor|nominal|ordinal|binary", declared, ignore.case = TRUE)
  if (categorical || is.factor(X[[v]]) || is.character(X[[v]]) || is.logical(X[[v]])) {
    X[[v]] <- factor(X[[v]])
  }
}
stopifnot(all(vapply(X, function(x) is.numeric(x) || is.factor(x), logical(1))))
stopifnot(all(vapply(X, function(x) !is.numeric(x) || all(is.finite(x[!is.na(x)])), logical(1))))
# Keep a mapping in case a source variable name is not syntactically valid in R.
name_map <- tibble(variable_name = names(X), feature = make.names(names(X), unique = TRUE))
names(X) <- name_map$feature
metadata <- left_join(metadata, name_map, by = "variable_name")


## ----mixed_candidates-table, include = FALSE-------------------------------------------------------------------------------------------------
mixed_candidates <- names(X)[vapply(X, function(v) {
  is.factor(v) || (is.numeric(v) && n_distinct(v, na.rm = TRUE) == 2)
}, logical(1))]
metadata |> filter(feature %in% mixed_candidates) |>
  dplyr::select(variable_name, feature, var_type, description)
if (length(c(mixed_candidates, discrete_numeric)) && !approve_mixed_smogn) {
  progress_note("Mixed-data SMOGN approval is still FALSE. Review candidates before resampling; completed baseline checkpoints will be retained.")
}


## ----exposure-boxplots, fig.width=12, fig.height=28------------------------------------------------------------------------------------------
X |>
  dplyr::select(where(~ is.numeric(.x) &&
                        n_distinct(.x, na.rm = TRUE) > 2)) |>
  pivot_longer(everything(),
               names_to = "Exposure",
               values_to = "Value") |>
  ggplot(aes(x = "", y = Value)) +
  geom_boxplot(fill = "#47847e", outlier.colour = "red", outlier.size = 0.6) +
  facet_wrap(~ Exposure, scales = "free_y", ncol = 6) +
  labs(x = NULL, y = NULL) +
  theme_minimal(base_size = 10) +
  theme(
    axis.text.x = element_blank(),
    panel.grid.major.x = element_blank(),
    strip.text = element_text(size = 7)
  )


## ----correlations, fig.height=6--------------------------------------------------------------------------------------------------------------
num <- vapply(X, is.numeric, logical(1)) &
  vapply(X, function(x) n_distinct(x, na.rm = TRUE) > 1, logical(1))
if (sum(num) > 1) {
  cor_exposome <- cor(X[, num, drop = FALSE], method = "spearman",
                     use = "pairwise.complete.obs")
  corrplot::corrplot(cor_exposome, method = "color", tl.pos = "n",
                     col = colorRampPalette(c("#233b4d", "white", "#47847e"))(100))
  pairs <- which(abs(cor_exposome) > 0.9 & upper.tri(cor_exposome), arr.ind = TRUE)
  tibble(exposure_1 = rownames(cor_exposome)[pairs[, 1]],
         exposure_2 = colnames(cor_exposome)[pairs[, 2]],
         rho = cor_exposome[pairs]) |> arrange(desc(abs(rho))) |> head(10)
}


## ----missingness-----------------------------------------------------------------------------------------------------------------------------
cat("Original missing cells (%):", round(100 * mean(is.na(X)), 2), "\n")
naniar::vis_miss(X, sort_miss = FALSE) + 
    labs(x = "Exposure variables (n = 222)") +
    theme(axis.text.x = element_blank())


## ----simulate-missingness--------------------------------------------------------------------------------------------------------------------
set.seed(seed)
individual_mask <- matrix(runif(nrow(X) * ncol(X)) < .10, nrow(X), ncol(X))
block_mask <- matrix(FALSE, nrow(X), ncol(X))
families <- split(seq_len(ncol(X)), interaction(metadata$domain, metadata$family, drop = TRUE))
for (cols in families) {
  rows <- sample.int(nrow(X), round(.10 * nrow(X)))
  block_mask[rows, cols] <- TRUE
}
X_missing <- X
for (j in seq_len(ncol(X))) {
  X_missing[individual_mask[, j] | block_mask[, j], j] <- NA
}
stopifnot(all(is.na(X_missing)[is.na(X)]))
tibble(individual_pct = 100 * mean(individual_mask),
       block_pct = 100 * mean(block_mask), overlap_pct = 100 * mean(individual_mask & block_mask),
       final_missing_pct = 100 * mean(is.na(X_missing)))
naniar::vis_miss(X_missing, sort_miss = FALSE) +
  theme(axis.text.x = element_blank()) + labs(title = "Individual and family-wise missingness")


## ----relevance-figure, echo=FALSE, out.width="85%"-------------------------------------------------------------------------------------------
# knitr::include_graphics("figures/relevance_function.svg")


## ----relevance-------------------------------------------------------------------------------------------------------------------------------
pc <- IRon::phi.control(y_reference, method = "extremes", extr.type = "both",
                        asym = FALSE, coef = 1.5)
stopifnot(length(pc$control.pts) == 9L)
relevance <- IRon::phi(y_reference, pc)
stopifnot(all(is.finite(relevance)), all(relevance >= 0 & relevance <= 1))
relevance_data <- tibble(y = y_reference, relevance = relevance,
  group = if_else(relevance >= thr_rel, "Relevant", "Non-relevant"))
relevance_data |> summarise(n = n(), n_relevant = sum(relevance >= thr_rel),
                            relevant_pct = round(100 * mean(relevance >= thr_rel), 2))


## ----relevance-plot, fig.height=3.8----------------------------------------------------------------------------------------------------------
centre <- pc$control.pts[4]
# Solve for the actual crossings, not the nearest observed values.
lower_limit <- uniroot(function(z) IRon::phi(z, pc) - thr_rel,
                       c(pc$control.pts[1], centre), tol = 1e-10)$root
upper_limit <- uniroot(function(z) IRon::phi(z, pc) - thr_rel,
                       c(centre, pc$control.pts[7]), tol = 1e-10)$root
shade <- data.frame(xmin = c(-Inf, upper_limit), xmax = c(lower_limit, Inf))
ggplot(relevance_data, aes(y)) +
  geom_rect(data = shade, aes(xmin = xmin, xmax = xmax, ymin = 0, ymax = Inf),
            fill = "#47847e", alpha = .20, inherit.aes = FALSE) +
  geom_histogram(bins = 30, fill = "grey65", colour = "white") +
  geom_vline(xintercept = c(lower_limit, upper_limit), colour = "#47847e", linetype = 2) +
  labs(x = "BMI z-score", y = "Participants", subtitle = "Shaded: relevant outcome regions")
curve_y <- seq(min(y_reference), max(y_reference), length.out = 1001)
ggplot(tibble(y = curve_y, phi = IRon::phi(curve_y, pc)), aes(y, phi)) +
  geom_rect(data = shade, aes(xmin = xmin, xmax = xmax, ymin = 0, ymax = 1),
            fill = "#47847e", alpha = .15, inherit.aes = FALSE) +
  geom_line(colour = "#233b4d", linewidth = 1) +
  geom_hline(yintercept = thr_rel, colour = "#47847e", linetype = 2) +
  labs(x = "BMI z-score", y = "Relevance")


## ----f1-figure, echo=FALSE, out.width="85%"--------------------------------------------------------------------------------------------------
# knitr::include_graphics("figures/f1_regression_example.svg")


## ----sera-figure, echo=FALSE, out.width="85%"------------------------------------------------------------------------------------------------
# knitr::include_graphics("figures/sera.svg")


## ----weight-figure, echo=FALSE, out.width="85%"----------------------------------------------------------------------------------------------
# knitr::include_graphics("figures/aser_weights.svg")


## ----asera-figure, echo=FALSE, out.width="85%"-----------------------------------------------------------------------------------------------
# knitr::include_graphics("figures/asera.svg")


## ----aser-t-figure, echo=FALSE, out.width="85%"----------------------------------------------------------------------------------------------
# knitr::include_graphics("figures/aser-t.svg")


## ----f1-function, class.source="fold-hide", include=FALSE------------------------------------------------------------------------------------
# Adapted from uba 0.7.7 (Rita P. Ribeiro, contributions by Luis Torgo).
# Source: https://github.com/rpribeiro/uba ; GPL-2. See LICENSE-uba.txt.
f1_regression <- function(y, y_pred, pc, threshold = 0.8,
                          p = 0.5) {

  phi_y <- IRon::phi(y, pc)
  phi_pred <- IRon::phi(y_pred, pc)

  lower <- pc$control.pts[1]
  centre <- pc$control.pts[4]
  upper <- pc$control.pts[7]

  left <- y < centre
  downward <- y_pred <= y

  bloss <- ifelse(left,
                  2 * (centre - lower),
                  2 * (upper - centre))

  lb <- pmin(bloss,
             ifelse(left & !downward | !left & downward,
                    abs(y - centre), Inf))

  lc <- pmin(bloss,
             ifelse(left & !downward, abs(y - upper),
                    ifelse(!left & downward,
                           abs(y - lower), Inf)))

  error <- abs(y - y_pred)

  benefit <- ifelse(lb == 0 | error > lb, 0, 1 - error / lb)
  cost <- ifelse(lc == 0 | error > lc, 1, error / lc)

  joint_phi <- p * phi_y + (1 - p) * phi_pred
  utility <- phi_y * benefit - joint_phi * cost

  relevant_y <- phi_y >= threshold
  relevant_pred <- phi_pred >= threshold

  precision <- if (any(relevant_pred)) {
    sum(abs(1 + utility[relevant_pred])) /
      sum(abs(1 + phi_pred[relevant_pred]))
  } else {
    1e-5
  }

  recall <- if (any(relevant_y)) {
    sum(abs(1 + utility[relevant_y])) /
      sum(abs(1 + phi_y[relevant_y]))
  } else {
    1e-5
  }

  if (precision == 0 || recall == 0) return(0)

  2 * precision * recall / (precision + recall)
}


## ----metric-functions, class.source="fold-hide", include=FALSE-------------------------------------------------------------------------------
relevance_errors <- function(error2, phi, threshold = thr_rel, k = 10, t_w = thr_rel) {
  stopifnot(length(error2) == length(phi), all(is.finite(error2)),
            all(error2 >= 0), all(is.finite(phi)), all(phi >= 0 & phi <= 1))
  w <- exp(k * (phi - t_w))
  r <- phi >= threshold
  c(SER_t = sum(error2[r]), SERA_exact = sum(phi * error2),
    ASER_t = sum(w[r] * error2[r]), ASERA = sum(w * phi * error2))
}

# Controlled checks: the analytical areas and a trapezoidal approximation.
check_relevance_errors <- function(error2, phi) {
  a <- relevance_errors(error2, phi, k = k, t_w = t_w)
  z <- relevance_errors(error2, phi, k = 0, t_w = t_w)
  stopifnot(all(relevance_errors(rep(0, length(phi)), phi) == 0),
            z["ASER_t"] == z["SER_t"], z["ASERA"] == z["SERA_exact"],
            relevance_errors(error2, rep(1, length(phi)))["SERA_exact"] == sum(error2),
            relevance_errors(error2, rep(0, length(phi)))["ASER_t"] == 0)
  w <- exp(k * (phi - t_w))
  stopifnot(all(is.finite(w)), all(w > 0), all(diff(w[order(phi)]) >= 0))
  stopifnot(relevance_errors(4, thr_rel)["SER_t"] == 4,
            isTRUE(all.equal(unname(relevance_errors(4, thr_rel)["ASER_t"]), 4)))
  map_dfr(c(.01, .001, .0001), function(step) {
    t <- seq(0, 1, by = step)
    ser <- vapply(t, function(v) sum(error2[phi >= v]), numeric(1))
    aser <- vapply(t, function(v) sum(w[phi >= v] * error2[phi >= v]), numeric(1))
    stopifnot(all(diff(ser) <= 1e-10), all(diff(aser) <= 1e-10))
    trap <- function(x) sum(diff(t) * (head(x, -1) + tail(x, -1)) / 2)
    # At discontinuities, the approximation error is bounded by step times total error.
    stopifnot(abs(trap(ser) - a["SERA_exact"]) <= step * sum(error2) + 1e-8,
              abs(trap(aser) - a["ASERA"]) <= step * sum(w * error2) + 1e-8)
    tibble(step = step, SERA_difference = abs(trap(ser) - a["SERA_exact"]),
           ASERA_difference = abs(trap(aser) - a["ASERA"]))
  })
}
score_predictions <- function(y, pred) {
  stopifnot(length(y) == length(pred), all(is.finite(y)), all(is.finite(pred)))
  phi <- IRon::phi(y, pc)
  e2 <- (y - pred)^2
  r <- phi >= thr_rel
  if (!any(r) || all(r)) stop("A relevance subgroup is empty in this evaluation fold.")
  a <- relevance_errors(e2, phi, k = k, t_w = t_w)
  # IRon uses numerical integration; keep its reference implementation for SERA.
  sera <- as.numeric(IRon::sera(trues = y, preds = pred, phi.trues = phi,
                              step = .001, norm = FALSE))
  stopifnot(length(sera) == 1, is.finite(sera),
            abs(sera - a["SERA_exact"]) <= .001 * sum(e2) + 1e-8)
  tibble(MSE = mean(e2), F1 = f1_regression(y, pred, pc, threshold = thr_rel),
         SER_t = unname(a["SER_t"]), SERA = sera,
         SERA_exact = unname(a["SERA_exact"]), ASERA = unname(a["ASERA"]),
         ASER_t = unname(a["ASER_t"]), `MSE-R` = mean(e2[r]), `MSE-NR` = mean(e2[!r]),
         `MAE-R` = mean(abs(y[r] - pred[r])), `MAE-NR` = mean(abs(y[!r] - pred[!r])),
         n_relevant = sum(r), n_non_relevant = sum(!r))
}
metric_names <- c("MSE", "F1", "SER_t", "SERA", "ASERA", "ASER_t", "MSE-R", "MSE-NR")
score_folds <- function(predictions) {
  predictions |> group_by(Model, Strategy, Fold) |>
    group_modify(~ score_predictions(.x$y, .x$prediction)) |> ungroup()
}
metric_summary <- function(scores) {
  scores |> group_by(Model, Strategy) |>
    summarise(across(all_of(metric_names), mean), .groups = "drop") |>
    mutate(Model = factor(Model, levels = models)) |> arrange(Model, Strategy)
}


## ----metric-validation, include=FALSE--------------------------------------------------------------------------------------------------------
check_relevance_errors(c(1, 4, 4, 2), c(0, .6, .9, .8))
set.seed(seed)
check_relevance_errors(rnorm(length(y_reference), sd = .5)^2, relevance)


## ----cv-figure, echo=FALSE, out.width="100%"-------------------------------------------------------------------------------------------------
# knitr::include_graphics("figures/5_fold_cv_visual.svg")


## ----folds, include=FALSE--------------------------------------------------------------------------------------------------------------------
make_folds <- function(y, nfold = 5, seed = 42) {
  set.seed(seed)
  breaks <- unique(quantile(y, probs = seq(0, 1, length.out = 6)))
  stopifnot(length(breaks) >= 3)
  strata <- cut(y, breaks, include.lowest = TRUE)
  fold <- integer(length(y))
  for (s in levels(strata)) {
    idx <- which(strata == s)
    # Randomly distribute residual observations across folds.
    allocation <- rep(sample.int(nfold), length.out = length(idx))
    fold[idx] <- allocation[sample.int(length(idx))]
  }
  stopifnot(all(fold %in% seq_len(nfold)), all(tabulate(fold, nfold) > 0))
  fold
}
fold_id <- make_folds(y_reference, seed = seed)
fold_summary <- map_dfr(1:5, function(f) {
  is_test <- fold_id == f
  r <- relevance >= thr_rel

  tibble(
    fold = f,
    train = sum(!is_test),
    test = sum(is_test),
    train_low = sum(!is_test & r & y_reference < centre),
    train_high = sum(!is_test & r & y_reference > centre),
    test_low = sum(is_test & r & y_reference < centre),
    test_high = sum(is_test & r & y_reference > centre)
  )
})

fold_summary
stopifnot(sum(fold_summary$test) == length(y_reference))
if (any(fold_summary$test_low == 0 | fold_summary$test_high == 0)) {
  stop("A test fold lacks a relevant tail. Review the split; do not silently change the threshold.")
}


## ----model-helpers, class.source="fold-hide", include=FALSE----------------------------------------------------------------------------------
# Full dummy encoding for numeric-only models and SMOGN.
# Retain a reversible mapping from encoded columns to original exposures.
fit_encoding <- function(x) {
  specs <- lapply(names(x), function(v) {
    if (is.factor(x[[v]])) levels(x[[v]]) else NULL
  })
  names(specs) <- names(x)
  keys <- lapply(names(x), function(v) {
    if (is.null(specs[[v]])) v else paste(v, specs[[v]], sep = "__")
  })
  names(keys) <- names(x)
  unique_keys <- make.names(unlist(keys, use.names = FALSE), unique = TRUE)
  keys <- split(unique_keys, factor(rep(names(x), lengths(keys)), levels = names(x)))
  list(levels = specs, keys = keys)
}
encode_x <- function(x, enc) {
  parts <- lapply(names(enc$keys), function(v) {
    lev <- enc$levels[[v]]
    if (is.null(lev)) {
      z <- matrix(as.numeric(x[[v]]), ncol = 1)
    } else {
      val <- as.character(x[[v]])
      if (any(!is.na(val) & !val %in% lev)) stop("Unseen level in ", v)
      z <- outer(val, lev, FUN = "==") * 1
    }
    colnames(z) <- enc$keys[[v]]
    z
  })
  do.call(cbind, parts)
}

# Standard kNN regression: exact Euclidean neighbours, equal weights.
# No external package or missing-aware distance is required.
knn_neighbours <- function(object, newdata) {
  fit <- object$fit
  if (anyNA(newdata)) stop("kNN requires complete predictor profiles.")
  z <- encode_x(newdata, object$encoding)[, object$used, drop = FALSE]
  z <- sweep(sweep(z, 2, fit$centre, "-"), 2, fit$scale, "/")
  stopifnot(all(is.finite(z)))
  d2 <- outer(rowSums(z^2), rowSums(fit$x^2), "+") - 2 * tcrossprod(z, fit$x)
  d2 <- pmax(d2, 0) # guard against tiny negative round-off errors
  index <- t(vapply(seq_len(nrow(z)), function(i) {
    order(d2[i, ], method = "radix")[seq_len(fit$k)]
  }, integer(fit$k)))
  distance <- matrix(sqrt(d2[cbind(rep(seq_len(nrow(index)), times = ncol(index)),
                                  as.vector(index))]), nrow = nrow(index))
  list(index = index, distance = distance,
       prediction = rowMeans(matrix(fit$y[as.vector(index)], nrow = nrow(index))))
}

fit_model <- function(model, x, y, ncomp = 2L, keepX = 20L, seed = 42) {
  set.seed(seed)
  dat <- data.frame(x, hs_zbmi_who = y, check.names = FALSE)
  enc <- NULL
  used <- NULL
  fit <- switch(model,
    M5Rules = RWeka::M5Rules(hs_zbmi_who ~ ., data = dat, na.action = na.pass),
    LM = stats::lm(hs_zbmi_who ~ ., data = dat, na.action = na.exclude),
    CART = rpart::rpart(hs_zbmi_who ~ ., data = dat, method = "anova",
                       control = rpart::rpart.control(xval = 0)),
    sPLS = {
      enc <- fit_encoding(x)
      m <- encode_x(x, enc)
      # Constant columns cannot be scaled by sPLS.
      s <- apply(m, 2, sd, na.rm = TRUE)
      used <- names(s)[is.finite(s) & s > 0]
      stopifnot(length(used) >= ncomp)
      mixOmics::spls(X = m[, used, drop = FALSE], Y = matrix(y, ncol = 1),
                    ncomp = ncomp, keepX = rep(min(keepX, length(used)), ncomp),
                    mode = "regression", scale = TRUE)
    },
    kNN = {
      if (anyNA(x)) stop("kNN requires complete predictor profiles.")
      enc <- fit_encoding(x)
      m <- encode_x(x, enc)
      sc <- apply(m, 2, sd)
      used <- names(sc)[is.finite(sc) & sc > 0]
      stopifnot(length(used) > 0, nrow(m) >= knn_k)
      m <- m[, used, drop = FALSE]
      mu <- colMeans(m)
      sc <- sc[used]
      list(x = sweep(sweep(m, 2, mu, "-"), 2, sc, "/"),
           y = y, centre = mu, scale = sc, k = knn_k)
    },
    XGBoost = {
      enc <- fit_encoding(x)
      m <- encode_x(x, enc)
      xgboost::xgb.train(data = xgboost::xgb.DMatrix(m, label = y),
        params = list(objective = "reg:squarederror", max_depth = 3L,
                      eta = .1, nthread = num_threads, seed = seed),
        nrounds = 100L, verbose = 0)
    }, stop("Unknown model: ", model))
  list(model = model, fit = fit, encoding = enc, used = used, ncomp = ncomp)
}

predict_model <- function(object, newdata) {
  fit <- object$fit
  pred <- switch(object$model,
    kNN = knn_neighbours(object, newdata)$prediction,
    XGBoost = predict(fit, xgboost::xgb.DMatrix(encode_x(newdata, object$encoding))),
    sPLS = predict(fit, newdata = encode_x(newdata, object$encoding)[, object$used, drop = FALSE])$predict[, 1, object$ncomp],
    predict(fit, newdata = newdata))
  as.numeric(pred)
}

# Weka Java references need an R-side serialized cache. Store XGBoost boosters
# as their native raw bytes rather than an external pointer in the RDS.
pack_model <- function(object) {
  if (object$model == "M5Rules") {
    rJava::.jcache(object$fit$classifier)
    stopifnot(is.raw(rJava::.jcache(object$fit$classifier, update = FALSE)))
  } else if (object$model == "XGBoost") {
    object$fit <- xgboost::xgb.save.raw(object$fit)
    stopifnot(is.raw(object$fit))
  }
  object
}
unpack_model <- function(object) {
  if (object$model == "XGBoost") {
    object$fit <- xgboost::xgb.load.raw(object$fit)
  }
  object
}


## ----smoke-tests, class.source="fold-hide", include = FALSE----------------------------------------------------------------------------------
# Verify model interfaces and RDS round trips before the expensive experiment.
smoke_x <- mtcars[, c("disp", "hp", "wt", "qsec")]
smoke_y <- mtcars$mpg
smoke_progress <- new_progress("Software checks", length(models))
for (m in models) {
  checkpoint(file.path("checks", paste0(m, ".rds")), m, smoke_progress, {
    fit <- fit_model(m, smoke_x[1:24, , drop = FALSE], smoke_y[1:24],
                     ncomp = 1L, keepX = 3L)
    test <- smoke_x[25:32, , drop = FALSE]
    pred <- predict_model(fit, test)
    stopifnot(length(pred) == 8L, all(is.finite(pred)))
    # Exercise serialization before committing a full model checkpoint.
    roundtrip <- function(fit) {
      tmp <- tempfile(fileext = ".rds")
      on.exit(unlink(tmp))
      saveRDS(pack_model(fit), tmp)
      unpack_model(readRDS(tmp))
    }
    restored <- roundtrip(fit)
    stopifnot(isTRUE(all.equal(pred, predict_model(restored, test), tolerance = 1e-7)))
    TRUE
  })
}
cat("All six smoke tests returned finite predictions; model serialization checked.\n")


## ----native-missing, class.source="fold-hide"------------------------------------------------------------------------------------------------
native_fold <- function(model, f) {
  a <- which(fold_id != f)
  b <- which(fold_id == f)
  xtr <- X_missing[a, , drop = FALSE]
  xte <- X_missing[b, , drop = FALSE]
  ytr <- y_reference[a]
  yte <- y_reference[b]
  complete_train <- complete.cases(xtr)
  complete_test <- complete.cases(xte)
  # For complete-case learners, only complete profiles can be supplied.
  # For the others, this is the number supplied, not necessarily the number used internally.
  requires_complete <- model %in% c("LM", "kNN")
  train_rows <- if (requires_complete) which(complete_train) else seq_len(nrow(xtr))
  test_rows <- if (requires_complete) which(complete_test) else seq_len(nrow(xte))
  pred <- rep(NA_real_, length(b))
  note <- ""
  if (!length(train_rows)) {
    note <- "No complete training profiles"
  } else {
    fit <- tryCatch(fit_model(model, xtr[train_rows, , drop = FALSE], ytr[train_rows],
                              seed = seed + f), error = identity)
    if (inherits(fit, "error")) {
      note <- paste("Training:", conditionMessage(fit))
    } else if (!length(test_rows)) {
      note <- "No complete test profiles"
    } else {
      result <- tryCatch(predict_model(fit, xte[test_rows, , drop = FALSE]), error = identity)
      if (inherits(result, "error")) {
        note <- paste("Prediction:", conditionMessage(result))
      } else if (length(result) != length(test_rows)) {
        note <- "Unexpected prediction length"
      } else {
        pred[test_rows] <- result
        if (!all(is.finite(pred))) note <- "Incomplete or non-finite test predictions"
      }
    }
  }
  list(Model = model, Fold = f, train_id = a, test_id = b,
       ID = participant_id[b], y = yte, prediction = pred,
       Training_N = length(train_rows), Note = note)
}

native_progress <- new_progress("Native missingness CV", 5L * length(models))
native_cv <- lapply(1:5, function(f) {
  lapply(models, function(m) {
    z <- checkpoint(file.path("native_cv", sprintf("fold%02d", f), paste0(m, ".rds")),
                    paste("fold", f, m), native_progress, native_fold(m, f))
    stopifnot(identical(z$Model, m), identical(z$Fold, f),
              identical(z$train_id, which(fold_id != f)), identical(z$test_id, which(fold_id == f)),
              identical(z$ID, participant_id[z$test_id]), identical(z$y, y_reference[z$test_id]),
              length(z$prediction) == length(z$y))
    z
  })
})
native_fold_scores <- map_dfr(native_cv, function(records) {
  map_dfr(records, function(z) {
    n_finite <- sum(is.finite(z$prediction))
    tibble(Model = z$Model, Fold = z$Fold, Training_N = z$Training_N,
           Test_N = length(z$y), Predicted_N = n_finite,
           Fold_MSE = if (n_finite == length(z$y)) mean((z$y - z$prediction)^2) else NA_real_,
           Note = z$Note)
  })
})
native_summary <- native_fold_scores |>
  group_by(Model) |>
  summarise(Training_N = if (min(Training_N) == max(Training_N)) as.character(min(Training_N))
                        else paste0(min(Training_N), "–", max(Training_N)),
            Test_predictions = sum(Predicted_N),
            Expected_test_N = sum(Test_N),
            MSE = if (n() == 5L && all(is.finite(Fold_MSE))) mean(Fold_MSE) else NA_real_,
            SD = if (n() == 5L && all(is.finite(Fold_MSE))) sd(Fold_MSE) else NA_real_,
            .groups = "drop") |>
  mutate(Model = factor(Model, levels = models)) |> arrange(Model)
native_summary |> transmute(Model, `Training N (per fold)` = Training_N,
  `Test predictions` = paste0(Test_predictions, " / ", Expected_test_N),
  MSE = ifelse(is.na(MSE), "—", sprintf("%.3f", MSE)),
  SD = ifelse(is.na(SD), "—", sprintf("%.3f", SD)))


## ----native-diagnostics, include=FALSE-------------------------------------------------------------------------------------------------------
native_fold_scores |> filter(nzchar(Note))


## ----native-mse-plot, fig.height=3.6---------------------------------------------------------------------------------------------------------
native_summary |> filter(is.finite(MSE)) |>
  ggplot(aes(Model, MSE)) + geom_col(fill = "#47847e", width = .65) +
  geom_errorbar(aes(ymin = pmax(0, MSE - SD), ymax = MSE + SD), width = .18) +
  scale_x_discrete(drop = FALSE) + labs(x = NULL, y = "MSE (↓)", title = "Without external imputation")


## ----imputation-cv, echo=FALSE, out.width="100%"---------------------------------------------------------------------------------------------
# knitr::include_graphics("figures/imputation_cv.svg")


## ----imputation-helper, class.source="fold-hide", include=FALSE------------------------------------------------------------------------------
impute_split <- function(train, test, seed = 42) {
  # Remove only columns with fewer than two distinct observed training values.
  # This is fitted separately in every outer/inner training partition.
  good <- vapply(train, function(x) n_distinct(x, na.rm = TRUE) > 1, logical(1))
  removed <- names(train)[!good]
  train <- train[, good, drop = FALSE]
  test <- test[, names(train), drop = FALSE]
  for (v in names(train)) {
    if (is.factor(train[[v]])) {
      train[[v]] <- droplevels(train[[v]])
      val <- as.character(test[[v]])
      if (any(!is.na(val) & !val %in% levels(train[[v]]))) {
        stop("Unseen test category in ", v, "; review encoding before proceeding.")
      }
      test[[v]] <- factor(val, levels = levels(train[[v]]))
    }
  }
  # Record discrete support from observed training values, not from imputed/test values.
  binary <- names(train)[vapply(train, function(x) {
    is.numeric(x) && n_distinct(x, na.rm = TRUE) == 2
  }, logical(1))]
  discrete <- intersect(unique(c(binary, discrete_numeric)), names(train))
  stopifnot(all(vapply(train[discrete], is.numeric, logical(1))))
  support <- lapply(train[discrete], function(x) sort(unique(x[!is.na(x)])))
  set.seed(seed)
  # missForest prints iteration progress to stdout. Route only this call to
  # stderr while knitting so those lines do not enter the teaching document.
  fit_imputer <- function() {
    verbose <- show_progress && imputation_verbose
    if (verbose) {
      sink(stderr(), type = "output")
      on.exit(sink(type = "output"), add = TRUE)
    }
    missForestPredict::missForest(xmis = train, save_models = TRUE,
                                 verbose = verbose, num.threads = num_threads,
                                 num.trees = 100, maxiter = 5)
  }
  mf <- fit_imputer()
  progress_note("Imputation training complete; applying saved forests to held-out predictors")
  tr <- as.data.frame(mf$ximp)
  te <- as.data.frame(missForestPredict::missForestPredict(missForestObj = mf,
                                                           newdata = test))
  stopifnot(identical(names(tr), names(te)), identical(names(tr), names(train)),
            nrow(tr) == nrow(train), nrow(te) == nrow(test), !anyNA(tr), !anyNA(te))
  for (v in names(train)) {
    if (is.factor(train[[v]])) {
      tr[[v]] <- factor(as.character(tr[[v]]), levels = levels(train[[v]]))
      te[[v]] <- factor(as.character(te[[v]]), levels = levels(train[[v]]))
    }
    # Store raw imputations and restore discrete codes
    # consistently across all strategies.
    # Preserve observed values and row order.
    a <- !is.na(train[[v]]); b <- !is.na(test[[v]])
    stopifnot(isTRUE(all.equal(tr[[v]][a], train[[v]][a], check.attributes = FALSE)),
              isTRUE(all.equal(te[[v]][b], test[[v]][b], check.attributes = FALSE)))
  }
  stopifnot(!anyNA(tr), !anyNA(te))
  list(train = tr, test = te, removed = removed, discrete_support = support)
}

# Restore valid numeric discrete codes using training-only support.
# Apply only to originally missing cells; preserve observed measurements.
# This runs on the raw imputed splits after checkpoint retrieval, not on forests.
project_discrete_split <- function(s) {
  changed <- c(train = 0L, test = 0L)
  for (v in intersect(names(s$discrete_support), names(s$x_train))) {
    allowed <- s$discrete_support[[v]]
    stopifnot(length(allowed) >= 2L, all(is.finite(allowed)))
    for (part in c("train", "test")) {
      field <- paste0("x_", part)
      ids <- s[[paste0(part, "_id")]]
      z <- s[[field]][[v]]
      missing <- is.na(X_missing[[v]][ids])
      invalid <- !z %in% allowed
      stopifnot(length(z) == length(missing), all(is.finite(z)))
      if (any(invalid & !missing)) {
        stop("Observed code outside training support: ", v, " (", part, ")")
      }
      if (any(invalid)) {
        z[invalid] <- vapply(z[invalid], function(value) {
          allowed[which.min(abs(allowed - value))]
        }, numeric(1))
        s[[field]][[v]] <- z
        changed[part] <- changed[part] + sum(invalid)
      }
      stopifnot(all(z %in% allowed))
    }
  }
  s$discrete_projected <- changed
  s
}


## ----outer-imputation, class.source="fold-hide", include=FALSE-------------------------------------------------------------------------------
outer_progress <- new_progress("Outer imputation", 5L)
outer <- lapply(1:5, function(f) {
  train <- which(fold_id != f); test <- which(fold_id == f)
  stopifnot(!length(intersect(train, test)))
  o <- checkpoint(file.path("outer", sprintf("fold%02d.rds", f)),
                  paste("fold", f), outer_progress, {
    imp <- impute_split(X_missing[train, , drop = FALSE], X_missing[test, , drop = FALSE], seed + f)
    list(train_id = train, test_id = test, x_train = imp$train,
         x_test = imp$test, y_train = y_reference[train], y_test = y_reference[test],
         removed = imp$removed, discrete_support = imp$discrete_support,
         train_participant_id = participant_id[train], test_participant_id = participant_id[test])
  })
  stopifnot(identical(o$train_id, train), identical(o$test_id, test),
            identical(o$train_participant_id, participant_id[train]),
            identical(o$test_participant_id, participant_id[test]),
            identical(o$y_train, y_reference[train]), identical(o$y_test, y_reference[test]))
  project_discrete_split(o)
})


## ----inner-imputation, class.source="fold-hide", include=FALSE-------------------------------------------------------------------------------
# Hyperparameter grid for nested cross-validation.
# spls_grid <- expand.grid(ncomp = 1:3, keepX = c(10L, 30L))

# Fixed sPLS hyperparameters for all three strategies.
spls_grid <- expand.grid(ncomp = 2L, keepX = 20L)

# Only perform inner cross-validation when tuning is required.
tune_spls_enabled <- nrow(spls_grid) > 1L

inner <- NULL

if (tune_spls_enabled) {
  inner_progress <- new_progress("Inner imputation", 15L)

  inner <- lapply(seq_along(outer), function(f) {
    o <- outer[[f]]
    ix <- o$train_id
    inner_id <- make_folds(y_reference[ix], nfold = 3, seed = seed + f)

    lapply(1:3, function(g) {
      a <- ix[inner_id != g]
      b <- ix[inner_id == g]

      stopifnot(!length(intersect(a, b)),
                !length(intersect(c(a, b), o$test_id)))

      z <- checkpoint(
        file.path("inner", sprintf("fold%02d_inner%02d.rds", f, g)),
        sprintf("outer %d, inner %d", f, g), inner_progress, {
          imp <- impute_split(
            X_missing[a, , drop = FALSE],
            X_missing[b, , drop = FALSE],
            seed + 100*f + g
          )

          list(x_train = imp$train, x_test = imp$test,
               y_train = y_reference[a], y_test = y_reference[b],
               removed = imp$removed,
               discrete_support = imp$discrete_support,
               train_id = a, test_id = b,
               train_participant_id = participant_id[a],
               test_participant_id = participant_id[b])
        })

      stopifnot(identical(z$train_id, a),
                identical(z$test_id, b),
                identical(z$train_participant_id, participant_id[a]),
                identical(z$test_participant_id, participant_id[b]),
                identical(z$y_train, y_reference[a]),
                identical(z$y_test, y_reference[b]))
      project_discrete_split(z)
    })
  })
} else {
  progress_note("Fixed sPLS hyperparameters. Skipping inner imputation.")
}

# Use a separate downstream cache only if the raw imputed data needed correction.
# The original cache/outer and cache/inner files are never overwritten here.
projection_count <- sum(vapply(outer, function(s) sum(s$discrete_projected), numeric(1)))
if (tune_spls_enabled) {
  projection_count <- projection_count + sum(vapply(inner, function(splits) {
    sum(vapply(splits, function(s) sum(s$discrete_projected), numeric(1)))
  }, numeric(1)))
}
if (projection_count > 0) {
  derived_cache <- "projected"
  progress_note("Restored ", projection_count, " imputed discrete cells across splits. ",
                "Raw imputations retained; downstream checkpoints: cache/projected/.")
} else {
  progress_note("All imputed discrete codes already valid. Existing model checkpoints can be reused.")
}

# Cache each individual inner validation score, not only the winning setting.
# Retain the original grid order, seed and arithmetic mean across inner folds.
tune_spls <- function(splits, f, strategy, progress, grid = spls_grid) {
  scores <- vapply(seq_len(nrow(grid)), function(i) {
    h <- grid[i, , drop = FALSE]

    mean(vapply(seq_along(splits), function(g) {
      s <- splits[[g]]
      label <- sprintf("fold %d, inner %d, ncomp=%d, keepX=%d",
                       f, g, h$ncomp, h$keepX)
      path <- file.path("tuning", strategy, sprintf("fold%02d", f),
                       sprintf("ncomp%d_keepX%d_inner%02d.rds",
                               h$ncomp, h$keepX, g))

      record <- checkpoint(path, label, progress, {
        progress_note(progress$stage, " | Computing ", label)

        fit <- fit_model("sPLS", s$x_train, s$y_train,
                         ncomp = as.integer(h$ncomp),
                         keepX = as.integer(h$keepX))

        pred <- predict_model(fit, s$x_test)

        stopifnot(length(pred) == length(s$y_test),
                  all(is.finite(pred)))

        list(MSE = mean((s$y_test - pred)^2),
             prediction = pred,
             y = s$y_test,
             ID = s$test_participant_id,
             h = h)
      }, announce = FALSE)

      stopifnot(identical(record$h, h),
                identical(record$y, s$y_test),
                identical(record$ID, s$test_participant_id))

      record$MSE
    }, numeric(1)))
  }, numeric(1))

  grid$inner_MSE <- scores
  grid[which.min(scores), , drop = FALSE]
}

fit_strategy <- function(splits, tuning_splits, strategy) {
  predictions <- vector("list", 5)
  fits <- vector("list", 5)
  tuning <- vector("list", 5)

  tuning_progress <- if (tune_spls_enabled) {
    new_progress(paste(strategy, "sPLS tuning"),
                 5L * 3L * nrow(spls_grid))
  } else {
    NULL
  }

  model_progress <- new_progress(
    paste(strategy, "training"), 5L * length(models)
  )

  for (f in 1:5) {
    s <- splits[[f]]

    # Select hyperparameters only when the grid has multiple combinations.
    h <- if (tune_spls_enabled) {
      tune_spls(tuning_splits[[f]], f, strategy, tuning_progress)
    } else {
      mutate(spls_grid, inner_MSE = NA_real_)
    }

    tuning[[f]] <- mutate(h, fold = f, Strategy = strategy)

    fit1 <- setNames(vector("list", length(models)), models)
    pred1 <- setNames(vector("list", length(models)), models)

    for (m in models) {
      path <- file.path("models", strategy,
                       sprintf("fold%02d", f), paste0(m, ".rds"))

      # Retain all final models on disk, only fold 1 models in active memory.
      record <- checkpoint(path, paste("fold", f, m), model_progress, {
        fit <- fit_model(m, s$x_train, s$y_train,
                         ncomp = h$ncomp,
                         keepX = h$keepX,
                         seed = seed + f)

        if (m == "LM" && anyNA(coef(fit$fit))) {
          progress_note("LM aliased coefficients in ", strategy,
                        ", fold ", f, ": ",
                        sum(is.na(coef(fit$fit))))
        }

        pred <- predict_model(fit, s$x_test)

        stopifnot(length(pred) == length(s$y_test),
                  all(is.finite(pred)))

        list(model = pack_model(fit),
             tuning = h,
             predictions = tibble(
               Fold = f,
               Model = m,
               Strategy = strategy,
               ID = participant_id[s$test_id],
               y = s$y_test,
               prediction = pred
             ))
      })

      stopifnot(identical(record$predictions$ID,
                          participant_id[s$test_id]),
                identical(record$predictions$y, s$y_test),
                all(is.finite(record$predictions$prediction)))

      if (m == "sPLS") {
        stopifnot(identical(record$tuning, h))
      }
      if (m == "kNN") {
        stopifnot(identical(record$model$fit$k, knn_k))
      }

      pred1[[m]] <- record$predictions

      if (f == 1) {
        fit1[[m]] <- unpack_model(record$model)

        # Verify Java/native booster restoration on actual held-out rows.
        if (m %in% c("M5Rules", "XGBoost")) {
          ix <- seq_len(min(5L, nrow(s$x_test)))

          stopifnot(isTRUE(all.equal(
            predict_model(fit1[[m]], s$x_test[ix, , drop = FALSE]),
            record$predictions$prediction[ix],
            tolerance = 1e-6
          )))
        }
      }
    }

    predictions[[f]] <- bind_rows(pred1)

    if (f == 1) fits[[f]] <- fit1
  }

  list(predictions = bind_rows(predictions),
       models = fits[[1]],
       tuning = bind_rows(tuning))
}


## ----baseline-training, class.source="fold-hide", include=FALSE------------------------------------------------------------------------------
baseline <- fit_strategy(outer, inner, "Baseline")
if (tune_spls_enabled) print(baseline$tuning)

baseline_fold_mse <- baseline$predictions |> group_by(Model, Fold) |>
  summarise(Fold_MSE = mean((y - prediction)^2), .groups = "drop")
stopifnot(all((baseline_fold_mse |> count(Model))$n == 5L),
          all(is.finite(baseline_fold_mse$Fold_MSE)))
baseline_mse_summary <- baseline_fold_mse |> group_by(Model) |>
  summarise(MSE = mean(Fold_MSE), SD = sd(Fold_MSE), .groups = "drop") |>
  mutate(Model = factor(Model, levels = models)) |> arrange(Model)


## ----imputation-comparison, fig.width=10, fig.height=4.5-------------------------------------------------------------------------------------
imputation_scores <- bind_rows(
  native_summary |> dplyr::select(Model, MSE, SD) |>
    mutate(Input = "Without imputation"),
  baseline_mse_summary |> dplyr::select(Model, MSE, SD) |>
    mutate(Input = "With imputation")
) |>
  mutate(Model = factor(Model, levels = models),
         Input = factor(Input, levels = c("Without imputation", "With imputation")))

imputation_scores |>
  mutate(`MSE ± SD` = ifelse(is.finite(MSE) & is.finite(SD),
                              sprintf("%.3f ± %.3f", MSE, SD), "—")) |>
  dplyr::select(Model, Input, `MSE ± SD`) |>
  pivot_wider(names_from = Input, values_from = `MSE ± SD`) |>
  arrange(Model)

ggplot(imputation_scores, aes(Model, fill = Input, group = Input)) +
  geom_col(aes(y = ifelse(is.finite(MSE), MSE, 0)),
           position = position_dodge(width = .8), width = .7) +
  geom_errorbar(aes(ymin = pmax(0, MSE - SD), ymax = MSE + SD),
                position = position_dodge(width = .8), width = .16, na.rm = TRUE) +
  geom_text(aes(y = 0, label = ifelse(is.finite(MSE), "", "—")),
            position = position_dodge(width = .8), vjust = -.5, size = 4) +
  scale_fill_manual(values = c("Without imputation" = "grey65",
                               "With imputation" = "#47847e")) +
  labs(x = NULL, y = "MSE (↓)", fill = NULL,
       title = "Predictive performance with and without imputation",
       caption = "Mean ± fold SD; — indicates unavailable predictions. SD is descriptive.") +
  theme(legend.position = "top")


## ----baseline-metrics------------------------------------------------------------------------------------------------------------------------
baseline_scores <- score_folds(baseline$predictions)
baseline_mean <- metric_summary(baseline_scores)
baseline_mean |> mutate(across(where(is.numeric), ~ round(.x, 3)))


## ----result-plot-helpers, include=FALSE------------------------------------------------------------------------------------------------------
strategy_colours <- c(Baseline = "grey65", SMOGN = "#47847e", SMOTER = "#c78c42")
regional_colours <- c(MSE = "#233b4d", `MSE-NR` = "grey65", `MSE-R` = "#47847e")

plot_regional_mse <- function(scores) {
  scores |>
    dplyr::select(Model, Strategy, MSE, `MSE-NR`, `MSE-R`) |>
    pivot_longer(c(MSE, `MSE-NR`, `MSE-R`), names_to = "Metric", values_to = "Value") |>
    mutate(Model = factor(Model, levels = models),
           Metric = factor(Metric, levels = c("MSE", "MSE-NR", "MSE-R")),
           Strategy = factor(Strategy, levels = strategies)) |>
    ggplot(aes(Model, Value, fill = Metric)) +
    geom_col(position = position_dodge(width = .85), width = .75) +
    facet_wrap(~ Strategy, nrow = 1) +
    scale_fill_manual(values = regional_colours,
                      labels = c(MSE = "Overall", `MSE-NR` = "Non-relevant", `MSE-R` = "Relevant")) +
    labs(x = NULL, y = "MSE (↓)", fill = NULL,
         title = "Prediction error by outcome region") +
    theme(axis.text.x = element_text(angle = 35, hjust = 1), legend.position = "top")
}

plot_f1 <- function(scores) {
  scores |>
    mutate(Model = factor(Model, levels = models),
           Strategy = factor(Strategy, levels = strategies),
           Plot_value = ifelse(is.finite(F1), F1, 0),
           Label = case_when(
             !is.finite(F1) ~ "NA",
             F1 == 0 ~ "0",
             F1 > 0 & F1 < .001 ~ "<0.001",
             TRUE ~ sprintf("%.3f", F1)
           )) |>
    ggplot(aes(Model, Plot_value, fill = Strategy, group = Strategy)) +
    geom_col(position = position_dodge(width = .8), width = .7) +
    geom_text(aes(label = Label), position = position_dodge(width = .8),
              vjust = -.5, size = 3.5) +
    scale_y_continuous(breaks = seq(0, 1, by = .2),
                       expand = expansion(mult = c(0, 0))) +
    coord_cartesian(ylim = c(0, 1), clip = "off") +
    scale_fill_manual(values = strategy_colours) +
    labs(x = NULL, y = "F1 (↑)", fill = NULL,
         title = "Utility-based regression F1",
         caption = "0 is a zero score; NA indicates an unavailable score.") +
    theme(axis.text.x = element_text(angle = 35, hjust = 1), legend.position = "top",
          plot.margin = margin(12, 12, 6, 6))
}

plot_metrics <- function(scores) {
  area_metrics <- c("SERA", "ASERA")
  scores |>
    dplyr::select(Model, Strategy, all_of(area_metrics)) |>
    pivot_longer(all_of(area_metrics), names_to = "Metric", values_to = "Value") |>
    mutate(Model = factor(Model, levels = models),
           Metric = factor(Metric, levels = area_metrics, labels = paste0(area_metrics, " (↓)")),
           Strategy = factor(Strategy, levels = strategies)) |>
    ggplot(aes(Model, Value, fill = Strategy)) +
    geom_col(position = position_dodge(width = .8), width = .7) +
    facet_wrap(~ Metric, scales = "free_y", ncol = 2) +
    scale_fill_manual(values = strategy_colours) +
    labs(x = NULL, y = "Mean across folds", fill = NULL) +
    theme(axis.text.x = element_text(angle = 35, hjust = 1), legend.position = "top")
}

plot_observed_predicted <- function(pred, limits = NULL) {
  d <- pred |>
    mutate(Model = factor(Model, levels = models),
           Strategy = factor(Strategy, levels = strategies),
           relevance = IRon::phi(y, pc),
           group = factor(if_else(relevance >= thr_rel, "Relevant", "Non-relevant"),
                          levels = c("Non-relevant", "Relevant"))) |>
    arrange(group)
  if (is.null(limits)) limits <- range(c(d$y, d$prediction), finite = TRUE)
  ggplot(d, aes(y, prediction, colour = group)) +
    geom_abline(slope = 1, intercept = 0, linetype = 2, colour = "#233b4d") +
    geom_point(alpha = .55, size = 1) +
    scale_colour_manual(values = relevance_colours) +
    coord_equal(xlim = limits, ylim = limits) +
    labs(x = "Observed BMI z-score", y = "Held-out prediction", colour = NULL) +
    theme(legend.position = "bottom") +
    facet_wrap(~ Model, ncol = 3)
}


## ----baseline-observed-predicted, fig.width=11, fig.height=7---------------------------------------------------------------------------------
plot_observed_predicted(baseline$predictions)


## ----baseline-regional-mse, fig.width=10, fig.height=4.5-------------------------------------------------------------------------------------
plot_regional_mse(baseline_mean)


## ----baseline-f1-plot, fig.width=10, fig.height=4--------------------------------------------------------------------------------------------
plot_f1(baseline_mean) + theme(legend.position = "none")


## ----baseline-metric-plots, fig.width=11, fig.height=4.5-------------------------------------------------------------------------------------
plot_metrics(baseline_mean) + theme(legend.position = "none")


## ----smogn-figure, echo=FALSE, out.width="100%"----------------------------------------------------------------------------------------------
# knitr::include_graphics("figures/smogn.svg")


## ----smogn-relevance, include=FALSE----------------------------------------------------------------------------------------------------------
# Match the themis interpolant to IRon on observed outcomes; verify threshold membership.
# The internal themis function is used only for this numerical diagnostic.
y_grid <- sort(unique(c(y_reference, seq(min(y_reference), max(y_reference), length.out = 4001),
                        pc$control.pts[c(1, 4, 7)], lower_limit, upper_limit)))
rel_grid <- cbind(y_grid, IRon::phi(y_grid, pc))
phi_themis <- themis:::smogn_relevance(y_reference, relevance = rel_grid)
probe <- seq(min(y_reference) - 1, max(y_reference) + 1, length.out = 10001)
probe_iron <- IRon::phi(probe, pc)
probe_themis <- themis:::smogn_relevance(probe, relevance = rel_grid)
tibble(observed_max_difference = max(abs(phi_themis - relevance)),
       observed_group_disagreement = sum((phi_themis >= thr_rel) != (relevance >= thr_rel)),
       grid_max_difference = max(abs(probe_iron - probe_themis)),
       grid_group_disagreement = sum((probe_iron >= thr_rel) != (probe_themis >= thr_rel)))
stopifnot(all((phi_themis >= thr_rel) == (relevance >= thr_rel)))


## ----smogn-helper, class.source="fold-hide", include=FALSE-----------------------------------------------------------------------------------
# Mixed-predictor adaptation, not native mixed-type SMOGN:
# standardise continuous training predictors; one-hot encode factors; retain discrete codes.
# Restore scales, choose the largest dummy component (first level for ties), and map
# discrete numeric values to the nearest observed training code. This projection can
# affect neighbourhoods and synthetic profiles. approve_mixed_smogn enables the
# adaptation; discrete_numeric can list additional codebook-confirmed discrete features.
resample_split <- function(s, seed = 42) {
  x <- s$x_train
  y <- s$y_train
  enc <- fit_encoding(x)
  categorical <- names(x)[vapply(x, is.factor, logical(1))]
  discrete <- intersect(names(s$discrete_support), names(x))
  if (length(c(categorical, discrete)) && !approve_mixed_smogn) {
    stop("Review SMOGN categorical/binary projection before proceeding. Variables: ",
         paste(c(categorical, discrete), collapse = ", "))
  }
  m <- encode_x(x, enc)
  continuous <- setdiff(names(x), c(categorical, discrete))
  cont_cols <- unlist(enc$keys[continuous], use.names = FALSE)
  if (length(cont_cols)) {
    mu <- colMeans(m[, cont_cols, drop = FALSE])
    sc <- apply(m[, cont_cols, drop = FALSE], 2, sd)
    stopifnot(all(is.finite(sc)), all(sc > 0))
    m[, cont_cols] <- sweep(sweep(m[, cont_cols, drop = FALSE], 2, mu, "-"), 2, sc, "/")
  }
  # Check the sizes of the contiguous relevance regions before requesting neighbours.
  rare <- IRon::phi(y, pc) >= thr_rel
  runs <- rle(rare[order(y)])
  if (!any(rare) || all(rare) || any(runs$lengths[runs$values] <= 5)) {
    stop("SMOGN needs adequate rare-region neighbours; review fold composition.")
  }
  set.seed(seed)
  balanced <- themis::smogn(data.frame(m, hs_zbmi_who = y, check.names = FALSE),
                             var = "hs_zbmi_who", threshold = thr_rel, relevance = rel_grid,
                             neighbors = 5, perturbation = .02, distance = "euclidean")
  stopifnot(nrow(balanced) > 0, !anyNA(balanced))
  if (length(cont_cols)) {
    balanced[, cont_cols] <- sweep(sweep(as.matrix(balanced[, cont_cols, drop = FALSE]),
                                        2, sc, "*"), 2, mu, "+")
  }
  restored <- x[rep(1L, nrow(balanced)), , drop = FALSE]
  for (v in names(x)) {
    cols <- enc$keys[[v]]
    if (v %in% categorical) {
      ix <- max.col(as.matrix(balanced[, cols, drop = FALSE]), ties.method = "first")
      restored[[v]] <- factor(enc$levels[[v]][ix], levels = levels(x[[v]]))
      if (!setequal(unique(as.character(restored[[v]])), unique(as.character(x[[v]])))) {
        stop("SMOGN lost an observed training category in ", v, "; review before fitting.")
      }
    } else {
      z <- balanced[[cols]]
      if (v %in% discrete) {
        observed <- s$discrete_support[[v]]
        z <- vapply(z, function(value) observed[which.min(abs(observed - value))], numeric(1))
      }
      restored[[v]] <- z
    }
  }
  # Quantify extrapolation; no automatic biological clipping.
  numeric_cols <- names(x)[vapply(x, is.numeric, logical(1))]
  s$outside_train_range <- vapply(numeric_cols, function(v) {
    sum(restored[[v]] < min(x[[v]]) - 1e-10 | restored[[v]] > max(x[[v]]) + 1e-10)
  }, integer(1))
  stopifnot(all(vapply(restored, function(v) !is.numeric(v) || all(is.finite(v)), logical(1))),
            all(is.finite(balanced$hs_zbmi_who)))
  if (any(vapply(restored, function(v) n_distinct(v) < 2, logical(1)))) {
    stop("SMOGN created a constant predictor; review the training set before fitting.")
  }
  s$x_train <- restored
  s$y_train <- balanced$hs_zbmi_who
  synthetic_phi <- IRon::phi(s$y_train, pc)
  approx_phi <- themis:::smogn_relevance(s$y_train, relevance = rel_grid)
  s$relevance_max_difference <- max(abs(synthetic_phi - approx_phi))
  s$relevance_disagreement <- sum((synthetic_phi >= thr_rel) != (approx_phi >= thr_rel))
  if (s$relevance_disagreement > 0) stop("SMOGN outcome relevance disagreement; review interpolation.")
  s
}


## ----smogn-folds, class.source="fold-hide", include=FALSE------------------------------------------------------------------------------------
smogn_progress <- new_progress(
  "SMOGN resampling",
  if (tune_spls_enabled) 20L else 5L
)

check_resampling_approval <- function(s) {
  mixed <- c(
    names(s$x_train)[vapply(s$x_train, is.factor, logical(1))],
    intersect(names(s$discrete_support), names(s$x_train))
  )

  if (length(mixed) && !approve_mixed_smogn) {
    stop("Review SMOGN categorical/binary projection before proceeding. Variables: ",
         paste(mixed, collapse = ", "))
  }
}

outer_smogn <- lapply(1:5, function(f) {
  original <- outer[[f]]
  check_resampling_approval(original)

  checkpoint(
    file.path("smogn_splits", sprintf("outer%02d.rds", f)),
    paste("outer fold", f), smogn_progress,
    resample_split(original, seed + 1000 + f)
  )
})

# Inner resampling is only required for hyperparameter tuning.
inner_smogn <- NULL

if (tune_spls_enabled) {
  inner_smogn <- lapply(1:5, function(f) {
    lapply(1:3, function(g) {
      original <- inner[[f]][[g]]
      check_resampling_approval(original)

      z <- checkpoint(
        file.path("smogn_splits",
                  sprintf("outer%02d_inner%02d.rds", f, g)),
        sprintf("outer %d, inner %d", f, g),
        smogn_progress,
        resample_split(original, seed + 2000 + 100*f + g)
      )

      stopifnot(identical(z$x_test, original$x_test),
                identical(z$y_test, original$y_test),
                identical(z$test_id, original$test_id))

      z
    })
  })
} else {
  progress_note("Fixed sPLS hyperparameters. Skipping inner SMOGN resampling.")
}

stopifnot(all(vapply(1:5, function(f) {
  identical(outer[[f]]$x_test, outer_smogn[[f]]$x_test) &&
    identical(outer[[f]]$y_test, outer_smogn[[f]]$y_test)
}, logical(1))))



## ----smoter-helper, class.source="fold-hide", include=FALSE----------------------------------------------------------------------------------
resample_smoter <- function(s, rng_seed = 42L) {
  x <- s$x_train
  y <- s$y_train
  stopifnot(!anyNA(x), !anyNA(y), all(is.finite(y)))
  rel <- matrix(pc$control.pts, ncol = 3, byrow = TRUE)
  ubl_pc <- UBL::phi.control(y, method = "range", control.pts = rel)
  relevant <- IRon::phi(y, pc) >= thr_rel
  stopifnot(all(relevant == (UBL::phi(y, ubl_pc) >= thr_rel)),
            any(relevant), any(!relevant))
  dat <- data.frame(x, hs_zbmi_who = y, check.names = FALSE)
  categorical <- names(x)[vapply(x, is.factor, logical(1))]
  discrete <- intersect(names(x), names(s$discrete_support))
  numeric_vars <- names(x)[vapply(x, is.numeric, logical(1))]

  # If random undersampling removes an observed category or makes a predictor
  # constant, retry deterministically using training data alone, not test scores.
  for (attempt in seq_len(30L)) {
    set.seed(rng_seed + (attempt - 1L) * 10000L)
    z <- UBL::SmoteRegress(hs_zbmi_who ~ ., dat = dat, rel = rel,
                          thr.rel = thr_rel, C.perc = "balance",
                          k = 5, repl = FALSE, dist = "HEOM")
    stopifnot(setequal(names(z), names(dat)), nrow(z) > 0L, !anyNA(z),
              all(is.finite(z$hs_zbmi_who)))
    restored <- z[, names(x), drop = FALSE]
    for (v in categorical) {
      restored[[v]] <- factor(as.character(restored[[v]]),
                              levels = levels(x[[v]]), ordered = is.ordered(x[[v]]))
    }
    stopifnot(!anyNA(restored))
    for (v in discrete) {
      allowed <- s$discrete_support[[v]]
      restored[[v]] <- vapply(restored[[v]], function(value) {
        allowed[which.min(abs(allowed - value))]
      }, numeric(1))
    }
    stopifnot(all(vapply(restored[numeric_vars], function(v) {
      is.numeric(v) && all(is.finite(v))
    }, logical(1))))
    lost <- categorical[!vapply(categorical, function(v) {
      setequal(unique(as.character(restored[[v]])), unique(as.character(x[[v]])))
    }, logical(1))]
    constant <- names(restored)[vapply(restored, n_distinct, integer(1)) < 2L]
    if (!length(c(lost, constant))) break
    progress_note("SMOTER: retry ", attempt, " (lost categories/constant predictors: ",
                  paste(unique(c(lost, constant)), collapse = ", "), ")")
  }
  if (length(c(lost, constant))) {
    stop("SMOTER could not retain all observed training categories and non-constant predictors. Review the sampling settings.")
  }
  phi_iron <- IRon::phi(z$hs_zbmi_who, pc)
  phi_ubl <- UBL::phi(z$hs_zbmi_who, ubl_pc)
  stopifnot(all((phi_iron >= thr_rel) == (phi_ubl >= thr_rel)))
  s$x_train <- restored
  s$y_train <- z$hs_zbmi_who
  s$relevant_pct <- 100 * mean(phi_iron >= thr_rel)
  s$resampling_attempt <- attempt
  s$sampling_settings <- list(method = "UBL::SmoteRegress", C.perc = "balance",
                              k = 5L, dist = "HEOM", rng_seed = rng_seed,
                              threshold = thr_rel, relevance = rel)
  s$outside_train_range <- vapply(numeric_vars, function(v) {
    sum(restored[[v]] < min(x[[v]]) - 1e-10 | restored[[v]] > max(x[[v]]) + 1e-10)
  }, integer(1))
  s
}


## ----smoter-folds, class.source="fold-hide", include=FALSE-----------------------------------------------------------------------------------
smoter_progress <- new_progress("SMOTER resampling", if (tune_spls_enabled) 20L else 5L)
get_smoter_split <- function(original, path, label, rng_seed) {
  z <- checkpoint(file.path("smoter_splits", path), label, smoter_progress,
                  resample_smoter(original, rng_seed))
  stopifnot(identical(z$x_test, original$x_test),
            identical(z$y_test, original$y_test),
            identical(z$test_id, original$test_id),
            identical(names(z$x_train), names(original$x_train)),
            identical(z$sampling_settings$C.perc, "balance"),
            identical(z$sampling_settings$rng_seed, rng_seed),
            identical(z$sampling_settings$threshold, thr_rel),
            identical(z$sampling_settings$relevance, matrix(pc$control.pts, ncol = 3, byrow = TRUE)),
            !anyNA(z$x_train), all(is.finite(z$y_train)))
  z
}
outer_smoter <- lapply(1:5, function(f) {
  get_smoter_split(outer[[f]], sprintf("outer%02d.rds", f),
                   paste("outer fold", f), seed + f - 1L)
})
inner_smoter <- NULL
if (tune_spls_enabled) {
  inner_smoter <- lapply(1:5, function(f) {
    lapply(1:3, function(g) {
      get_smoter_split(inner[[f]][[g]], sprintf("outer%02d_inner%02d.rds", f, g),
                       sprintf("outer %d, inner %d", f, g), seed + 4000L + 100L*f + g)
    })
  })
}


## ----smogn-region-proportions----------------------------------------------------------------------------------------------------------------
region_pct <- function(y) {
  r <- IRon::phi(y, pc) >= thr_rel

  100 * c(
    "Relevant – lower tail" = mean(r & y < centre),
    "Non-relevant" = mean(!r),
    "Relevant – upper tail" = mean(r & y > centre)
  )
}

before <- sapply(outer, function(s) region_pct(s$y_train))
after <- sapply(outer_smogn, function(s) region_pct(s$y_train))
after_smoter <- sapply(outer_smoter, function(s) region_pct(s$y_train))

region_summary <- tibble(
  Region = rownames(before),
  Baseline_pct = round(rowMeans(before), 2),
  SMOGN_pct = round(rowMeans(after), 2),
  SMOTER_pct = round(rowMeans(after_smoter), 2)
)


## ----resampling-proportions-plot, echo=FALSE, fig.width=9, fig.height=3.1--------------------------------------------------------------------
region_summary |> pivot_longer(-Region, names_to = "Strategy", values_to = "Percent") |>
  mutate(Strategy = factor(sub("_pct$", "", Strategy), levels = strategies),
         Region = factor(Region, levels = rownames(before))) |>
  ggplot(aes(Strategy, Percent, fill = Region)) +
  geom_col(width = .65, position = position_stack(reverse = TRUE)) +
  scale_fill_manual(values = c("#233b4d", "grey65", "#47847e")) +
  labs(x = NULL, y = "Training profiles (%)", fill = NULL) +
  theme(legend.position = "top")


## ----smogn-training, class.source="fold-hide", include=FALSE---------------------------------------------------------------------------------
smogn <- fit_strategy(outer_smogn, inner_smogn, "SMOGN")
if (tune_spls_enabled) smogn$tuning
smoter <- fit_strategy(outer_smoter, inner_smoter, "SMOTER")
if (tune_spls_enabled) smoter$tuning
strategy_fits <- list(Baseline = baseline, SMOGN = smogn, SMOTER = smoter)
predictions <- bind_rows(baseline$predictions, smogn$predictions, smoter$predictions) |>
  mutate(Model = factor(Model, levels = models),
         relevance = IRon::phi(y, pc),
         group = if_else(relevance >= thr_rel, "Relevant", "Non-relevant"))
coverage <- predictions |> count(Model, Strategy, ID)
stopifnot(all(coverage$n == 1), nrow(coverage) == length(y_reference)*length(models)*length(strategies))
paired <- predictions |> group_by(Model, Fold, ID) |>
  summarise(n = n(), y_values = n_distinct(y), phi_values = n_distinct(relevance), .groups = "drop")
stopifnot(all(paired$n == length(strategies)), all(paired$y_values == 1), all(paired$phi_values == 1))
fold_scores <- bind_rows(baseline_scores, score_folds(smogn$predictions),
                         score_folds(smoter$predictions))
stopifnot(all((fold_scores |> count(Model, Strategy))$n == 5))
mean_scores <- metric_summary(fold_scores)
sd_scores <- fold_scores |> group_by(Model, Strategy) |>
  summarise(across(all_of(metric_names), sd), .groups = "drop") |>
  mutate(Model = factor(Model, levels = models)) |> arrange(Model, Strategy)


## ----comparison-table------------------------------------------------------------------------------------------------------------------------
mean_scores |>
  mutate(Strategy = factor(Strategy, levels = strategies)) |>
  mutate(across(where(is.numeric), ~ round(.x, 3))) |>
  arrange(Model)


## ----variability-table-----------------------------------------------------------------------------------------------------------------------
sd_scores |>
  filter(Strategy != "Baseline") |>
  mutate(Strategy = factor(Strategy, levels = strategies)) |>
  mutate(across(where(is.numeric), ~ round(.x, 3))) |>
  arrange(Model)
fold_scores |> filter(Strategy != "Baseline") |> group_by(Model, Strategy) |>
  summarise(across(c(`MAE-R`, `MAE-NR`), mean), .groups = "drop") |>
  mutate(Model = factor(Model, levels = models)) |> arrange(Model)


## ----observed-predicted, fig.height=7, fig.width=11------------------------------------------------------------------------------------------
comparison_limits <- range(c(predictions$y, predictions$prediction), finite = TRUE)
plot_observed_predicted(filter(predictions, Strategy == "Baseline"),
                        limits = comparison_limits) + labs(title = "Baseline")
plot_observed_predicted(filter(predictions, Strategy == "SMOGN"),
                        limits = comparison_limits) + labs(title = "SMOGN")
plot_observed_predicted(filter(predictions, Strategy == "SMOTER"),
                        limits = comparison_limits) + labs(title = "SMOTER")


## ----comparison-f1-plot, fig.width=13, fig.height=4.5----------------------------------------------------------------------------------------
plot_f1(mean_scores)


## ----comparison-area-metrics, fig.width=13, fig.height=4.5-----------------------------------------------------------------------------------
plot_metrics(mean_scores)


## ----focused-observed-predicted, echo=FALSE, fig.width=11, fig.height=6----------------------------------------------------------------------
focused <- predictions |> filter(Model %in% c("sPLS", "XGBoost"))
plot_observed_predicted(focused) + facet_grid(Model ~ Strategy)


## ----regional-performance, fig.width=15, fig.height=5----------------------------------------------------------------------------------------
plot_regional_mse(mean_scores)


## ----local-participant, include=FALSE--------------------------------------------------------------------------------------------------------
local_test <- outer[[1]]$x_test
local_y <- outer[[1]]$y_test
local_ids <- participant_id[outer[[1]]$test_id]
local_relevant <- which(IRon::phi(local_y, pc) >= thr_rel)
local_xgb <- baseline$predictions |> filter(Fold == 1, Model == "XGBoost")
stopifnot(length(local_relevant) > 0, identical(local_xgb$ID, local_ids))
row_id <- local_relevant[which.max(abs(local_y[local_relevant] - local_xgb$prediction[local_relevant]))]
local_x <- local_test[row_id, , drop = FALSE]
local_observed <- local_y[row_id]


## ----local-participant-summary, echo=FALSE---------------------------------------------------------------------------------------------------
local_summary <- predictions |> filter(Fold == 1, ID == local_ids[row_id]) |>
  dplyr::select(Model, Strategy, Observed = y, Predicted = prediction) |>
  mutate(across(c(Observed, Predicted), ~ round(.x, 3))) |>
  arrange(Model, Strategy)


## ----local-prediction-plot, echo=FALSE, fig.width=10, fig.height=4---------------------------------------------------------------------------
local_summary |> mutate(Strategy = factor(Strategy, levels = strategies)) |>
  ggplot(aes(Predicted, Model, colour = Strategy)) +
  geom_vline(xintercept = local_observed, linetype = 2, colour = "#233b4d") +
  geom_point(position = position_dodge(width = .55), size = 2.8) +
  scale_colour_manual(values = strategy_colours) +
  labs(x = "Predicted BMI z-score (dashed: observed)", y = NULL, colour = NULL) +
  theme(legend.position = "top")


## ----coefficient-plot-helpers, include=FALSE-------------------------------------------------------------------------------------------------
x_coef <- outer[[1]]$x_train
y_coef <- outer[[1]]$y_train
m5_rule_count <- function(lines) {
  count_line <- grep("^\\s*Number of Rules\\s*:", lines, value = TRUE)
  if (length(count_line) != 1L) return(NA_integer_)
  as.integer(trimws(sub(".*:", "", count_line)))
}
fit_m5 <- baseline$models$M5Rules$fit
m5_lines <- capture.output(print(fit_m5))
m5_n_rules <- m5_rule_count(m5_lines)

# A single unconditional rule is an affine prediction map. Recover its numerical
# slopes from predictions, avoiding rounding in the printed Weka coefficients.
# Use observed numerical ranges and hold every other predictor fixed.
m5_standardised_slopes <- function(fit, x, y) {
  vars <- names(x)[vapply(x, is.numeric, logical(1))]
  sx <- vapply(x[vars], sd, numeric(1))
  vars <- names(sx)[is.finite(sx) & sx > 0]
  sy <- sd(y)
  if (!length(vars) || !is.finite(sy) || sy <= 0) stop("No valid numerical scales.")
  lo <- vapply(x[vars], min, numeric(1))
  hi <- vapply(x[vars], max, numeric(1))
  slopes_at <- function(anchor) {
    left <- right <- x[rep(anchor, length(vars)), , drop = FALSE]
    for (j in seq_along(vars)) {
      left[j, vars[j]] <- lo[j]
      right[j, vars[j]] <- hi[j]
    }
    delta <- as.numeric(predict(fit, newdata = right)) -
      as.numeric(predict(fit, newdata = left))
    delta / unname(hi - lo) * unname(sx[vars]) / sy
  }
  a <- slopes_at(1L)
  b <- slopes_at(nrow(x))
  if (length(a) != length(vars) || !all(is.finite(a)) ||
      !isTRUE(all.equal(a, b, tolerance = 1e-6))) {
    stop("The numerical slopes are not constant across reference profiles.")
  }
  tibble(Exposure = vars, Slope = a)
}
m5_coef_result <- if (isTRUE(m5_n_rules == 1L)) {
  tryCatch(list(slopes = m5_standardised_slopes(fit_m5, x_coef, y_coef), problem = NULL),
           error = function(e) list(slopes = NULL, problem = conditionMessage(e)))
} else {
  list(slopes = NULL, problem = "A single-rule coefficient plot is not applicable.")
}

plot_standardised_slopes <- function(d, title, limits) {
  d |> filter(is.finite(Slope)) |>
    slice_max(abs(Slope), n = 12, with_ties = FALSE) |>
    ggplot(aes(reorder(Exposure, Slope), Slope, fill = Slope > 0)) +
    geom_col() + coord_flip() +
    scale_y_continuous(limits = limits) +
    scale_fill_manual(values = c("TRUE" = "#47847e", "FALSE" = "#233b4d"), guide = "none") +
    labs(x = NULL, y = "Standardised slope", title = title)
}


## ----lm-coefficients, fig.height=4-----------------------------------------------------------------------------------------------------------
# Standardise numerical coefficients to compare predictors measured on different scales.
fit_lm <- baseline$models$LM$fit
beta <- coef(fit_lm)
num_names <- names(outer[[1]]$x_train)[vapply(outer[[1]]$x_train, is.numeric, logical(1))]
num_names <- intersect(num_names, names(beta))
scale_x <- vapply(outer[[1]]$x_train[num_names], sd, numeric(1))
lm_slopes <- tibble(Exposure = num_names,
                    Slope = unname(beta[num_names] * scale_x / sd(outer[[1]]$y_train))) |>
  filter(is.finite(Slope))
# Use the same axis limits in both coefficient plots.
coef_limit <- max(abs(c(lm_slopes$Slope, m5_coef_result$slopes$Slope)), 0.01, na.rm = TRUE)
coef_limits <- c(-coef_limit, coef_limit)
plot_standardised_slopes(lm_slopes, "Linear regression (fold 1)", coef_limits)


## ----lm-local, fig.width=10, fig.height=4.8--------------------------------------------------------------------------------------------------
lm_local <- tryCatch({
  tt <- stats::delete.response(stats::terms(fit_lm))
  mm_train <- stats::model.matrix(fit_lm)
  mm_new <- stats::model.matrix(tt, data = local_x,
                               contrasts.arg = fit_lm$contrasts, xlev = fit_lm$xlevels)
  b <- coef(fit_lm)
  active <- names(b)[is.finite(b)]
  mu <- colMeans(mm_train[, active, drop = FALSE])
  contribution <- b[active] * (mm_new[1, active] - mu)
  reference <- sum(b[active] * mu)
  predicted <- predict_model(baseline$models$LM, local_x)
  stopifnot(isTRUE(all.equal(unname(reference + sum(contribution)), predicted, tolerance = 1e-6)))
  terms <- tibble(Term = names(contribution), Contribution = unname(contribution)) |>
    filter(Term != "(Intercept)") |>
    arrange(desc(abs(Contribution)))
  shown <- head(terms, 10)
  if (nrow(terms) > 10) shown <- bind_rows(shown, tibble(Term = "Other terms", Contribution = sum(terms$Contribution[-seq_len(10)])))
  list(data = shown, reference = reference, predicted = predicted)
}, error = function(e) {cat("Linear decomposition unavailable:", conditionMessage(e), "\n"); NULL})
if (!is.null(lm_local)) {
  ggplot(lm_local$data, aes(reorder(Term, Contribution), Contribution, fill = Contribution > 0)) +
    geom_col() + coord_flip() +
    scale_fill_manual(values = c("TRUE" = "#47847e", "FALSE" = "#233b4d"), guide = "none") +
    labs(x = NULL, y = "Contribution (BMI z-score)", title = "Linear regression: local contributions",
         subtitle = sprintf("Reference %.2f + contributions = prediction %.2f | observed %.2f",
                            lm_local$reference, lm_local$predicted, local_observed)) +
    theme(plot.title = element_text(size = 13), plot.subtitle = element_text(size = 10))
}


## ----cart-examples, fig.height=5-------------------------------------------------------------------------------------------------------------
o <- outer[[1]]
cart_data <- data.frame(o$x_train, hs_zbmi_who = o$y_train)
cart_progress <- new_progress("CART examples", 2L)
small_tree <- checkpoint(file.path("examples", "cart_small.rds"), "small tree", cart_progress,
  rpart::rpart(hs_zbmi_who ~ ., data = cart_data, method = "anova",
               control = rpart::rpart.control(maxdepth = 3, xval = 0)))
deep_tree <- checkpoint(file.path("examples", "cart_deep.rds"), "deep tree", cart_progress,
  rpart::rpart(hs_zbmi_who ~ ., data = cart_data, method = "anova",
               control = rpart::rpart.control(maxdepth = 8, cp = .001, minsplit = 10, xval = 0)))
rpart.plot::rpart.plot(small_tree, main = "Small decision tree")
# The dense tree illustrates structural complexity, not individual split labels.
withCallingHandlers(
  rpart.plot::rpart.plot(deep_tree, main = "Large decision tree", tweak = .75,
                         varlen = 8, faclen = 4, roundint = FALSE),
  warning = function(w) {
    if (grepl("labs do not fit", conditionMessage(w), fixed = TRUE)) {
      progress_note("Large illustrative tree: labels may overlap.")
      invokeRestart("muffleWarning")
    }
  })


## ----cart-baseline-tree, fig.height=5--------------------------------------------------------------------------------------------------------
rpart.plot::rpart.plot(baseline$models$CART$fit, main = "Baseline decision tree",
                      tweak = .8, roundint = FALSE)


## ----cart-local, echo=FALSE------------------------------------------------------------------------------------------------------------------
cart_local <- tryCatch({
  tree <- baseline$models$CART$fit
  # Reuse rpart's own new-data routing, including its factor/surrogate handling.
  tt <- stats::delete.response(stats::terms(tree))
  mf <- stats::model.frame(tt, local_x, na.action = stats::na.pass,
                           xlev = attr(tree, "xlevels"))
  route <- getFromNamespace("pred.rpart", "rpart")
  matrix_for_tree <- getFromNamespace("rpart.matrix", "rpart")
  where <- route(tree, matrix_for_tree(mf))
  node <- as.integer(rownames(tree$frame)[where])
  stopifnot(length(node) == 1L, tree$frame$var[where] == "<leaf>",
            isTRUE(all.equal(unname(tree$frame$yval[where]),
                             predict_model(baseline$models$CART, local_x), tolerance = 1e-8)))
  path <- rpart::path.rpart(tree, nodes = node, print.it = FALSE)[[1]]
  tibble(Step = seq_along(path), Condition = path)
}, error = function(e) {cat("Decision path unavailable:", conditionMessage(e), "\n"); NULL})
if (!is.null(cart_local)) {
  print(cart_local, n = Inf)
  cat(sprintf("Predicted BMI z-score: %.3f | Observed: %.3f\n",
              predict_model(baseline$models$CART, local_x), local_observed))
}


## ----m5rules-count, echo=FALSE, results="asis"-----------------------------------------------------------------------------------------------
if (isTRUE(m5_n_rules == 1L)) {
  cat("In this fold, the fitted baseline M5Rules model contains a single rule covering the entire training set. We can therefore compare its standardised numerical coefficients with those of linear regression.\n")
} else if (is.finite(m5_n_rules)) {
  cat("The fitted baseline M5Rules model contains", m5_n_rules, "rules. Its equations are shown below.\n")
}


## ----m5rules-coefficients, fig.height=4------------------------------------------------------------------------------------------------------
# A one-rule model has constant numerical slopes; use the fitted predictions
# to recover them without relying on rounded printed coefficients.
if (!is.null(m5_coef_result$slopes)) {
  plot_standardised_slopes(m5_coef_result$slopes, "M5Rules (fold 1)", coef_limits)
} else {
  cat(m5_coef_result$problem, "\n")
}


## ----m5rules---------------------------------------------------------------------------------------------------------------------------------
print(fit_m5)


## ----m5rules-local, echo=FALSE, results="asis"-----------------------------------------------------------------------------------------------
if (isTRUE(m5_n_rules == 1L)) {
  cat(sprintf("The same unconditional rule (Rule 1) applies to our participant. Its linear equation predicts a BMI z-score of %.3f (observed: %.3f).\n",
              predict_model(baseline$models$M5Rules, local_x), local_observed))
} else {
  cat("The first matching rule supplies the individual prediction. The full rule list above shows the conditions; the matching rule is not automatically extracted here.\n")
}


## ----spls-loadings, fig.width=11, fig.height=7-----------------------------------------------------------------------------------------------
fit_spls <- baseline$models$sPLS$fit
load_x <- fit_spls$loadings$X
loading_data <- map_dfr(seq_len(ncol(load_x)), function(j) {
  tibble(Feature = rownames(load_x), Loading = load_x[, j],
         Component = paste("Component", j)) |> filter(abs(Loading) > 0)
})
# Separate ordering within components; retain every selected loading.
loading_data <- loading_data |> arrange(Component, Loading) |>
  mutate(Plot_feature = factor(paste(Feature, Component, sep = "@@"),
                              levels = unique(paste(Feature, Component, sep = "@@"))))
ggplot(loading_data, aes(Loading, Plot_feature, fill = Loading > 0)) +
  geom_col() + facet_wrap(~Component, scales = "free_y", ncol = 2) +
  scale_y_discrete(labels = function(x) sub("@@.*$", "", x)) +
  scale_fill_manual(values = c("TRUE" = "#47847e", "FALSE" = "#233b4d"), guide = "none") +
  labs(x = "Loading", y = NULL, title = "sPLS: exposure loadings (baseline, fold 1)") +
  theme(plot.title = element_text(size = 13), axis.text.y = element_text(size = 8),
        strip.text = element_text(size = 11))


## ----knn-examples, include=FALSE-------------------------------------------------------------------------------------------------------------
knn_examples <- map_dfr(strategies, function(strategy) {
  object <- strategy_fits[[strategy]]$models$kNN
  n <- knn_neighbours(object, local_x)
  ix <- as.integer(n$index[1, ])
  expected <- predictions |> filter(Model == "kNN", Strategy == strategy,
                                    Fold == 1, ID == local_ids[row_id]) |> pull(prediction)
  stopifnot(isTRUE(all.equal(n$prediction, expected, tolerance = 1e-8)))
  tibble(Strategy = factor(strategy, levels = strategies),
         Observed = local_observed, Prediction = n$prediction,
         Neighbour = seq_along(ix), Training_row = ix,
         Distance = as.numeric(n$distance[1, ]), Neighbour_BMI = object$fit$y[ix])
})


## ----knn-neighbour-plot, fig.width=13, fig.height=4.8----------------------------------------------------------------------------------------
knn_lines <- knn_examples |> distinct(Strategy, Observed, Prediction) |>
  tidyr::pivot_longer(c(Observed, Prediction), names_to = "Value", values_to = "BMI") |>
  mutate(Value = if_else(Value == "Observed", "Observed participant", "Predicted (mean)"))
ggplot(knn_examples, aes(Neighbour, Neighbour_BMI)) +
  geom_col(fill = "#47847e", width = .55) +
  geom_hline(data = knn_lines, aes(yintercept = BMI, colour = Value, linetype = Value), linewidth = .8) +
  geom_text(aes(label = sprintf("%.2f", Neighbour_BMI)),
            vjust = ifelse(knn_examples$Neighbour_BMI >= 0, -.45, 1.3), size = 3) +
  geom_text(aes(y = -Inf, label = sprintf("d = %.1f", Distance)), vjust = -0.65, size = 2.8) +
  facet_wrap(~Strategy, nrow = 1) +
  scale_x_continuous(breaks = seq_len(knn_k)) +
  scale_y_continuous(expand = expansion(mult = c(.18, .16))) +
  scale_colour_manual(values = c("Observed participant" = "#b65a59", "Predicted (mean)" = "#d28b35")) +
  scale_linetype_manual(values = c("Observed participant" = "dotted", "Predicted (mean)" = "dashed")) +
  labs(x = "Nearest neighbour (rank)", y = "BMI z-score", colour = NULL, linetype = NULL,
       title = "kNN: prediction from five neighbours", subtitle = "d = distance in the encoded exposure space") +
  theme(legend.position = "bottom", plot.title = element_text(size = 13), plot.subtitle = element_text(size = 10))


## ----knn-profile-heatmap, fig.width=10, fig.height=4.2---------------------------------------------------------------------------------------
knn_obj <- baseline$models$kNN
knn_fit <- knn_obj$fit
knn_ix <- knn_examples$Training_row[knn_examples$Strategy == "Baseline"]
query_z <- encode_x(local_x, knn_obj$encoding)[, knn_obj$used, drop = FALSE]
query_z <- sweep(sweep(query_z, 2, knn_fit$centre, "-"), 2, knn_fit$scale, "/")
neighbour_z <- knn_fit$x[knn_ix, , drop = FALSE]
diff2 <- colSums(sweep(neighbour_z, 2, query_z[1, ], "-")^2)
features <- head(names(sort(diff2, decreasing = TRUE)), 8)
profiles <- rbind(query_z, neighbour_z)[, features, drop = FALSE]
rownames(profiles) <- c("Participant", paste("Neighbour", seq_along(knn_ix)))
heat <- as.data.frame(as.table(profiles), stringsAsFactors = FALSE)
names(heat) <- c("Profile", "Feature", "Z")
heat$Profile <- factor(heat$Profile, levels = rev(rownames(profiles)))
heat$Feature <- factor(heat$Feature, levels = features)
ggplot(heat, aes(Feature, Profile, fill = Z)) + geom_tile(colour = "white") +
  scale_fill_gradient2(low = "#233b4d", mid = "white", high = "#47847e", midpoint = 0) +
  labs(x = NULL, y = NULL, fill = "Training z-score", title = "kNN: example exposure profiles (baseline)") +
  theme(axis.text.x = element_text(angle = 45, hjust = 1, size = 9),
        plot.title = element_text(size = 13), legend.position = "right")


## ----xgboost-complexity, echo=FALSE, fig.width=13, fig.height=10-----------------------------------------------------------------------------
tryCatch({
xgb_obj <- baseline$models$XGBoost
xgb_trees <- as_tibble(xgboost::xgb.model.dt.tree(model = xgb_obj$fit))
encoded_tree_names <- unlist(xgb_obj$encoding$keys, use.names = FALSE)
unknown_features <- grepl("^f[0-9]+$", xgb_trees$Feature) & !xgb_trees$Feature %in% encoded_tree_names
xgb_trees$Feature[unknown_features] <- encoded_tree_names[as.integer(sub("^f", "", xgb_trees$Feature[unknown_features])) + 1L]
xgb_tree_summary <- xgb_trees |> summarise(Trees = n_distinct(Tree), Nodes = n(),
                                          Decision_nodes = sum(Feature != "Leaf"), Leaves = sum(Feature == "Leaf"))
print(xgb_tree_summary)
# Use the actual node/child IDs, not an assumed complete binary tree.
layout_tree <- function(d) {
  d <- arrange(d, Node)
  d$x <- d$depth <- rep(NA_real_, nrow(d))
  walk <- function(id, x, depth) {
    i <- match(id, d$ID)
    if (is.na(i)) stop("Unknown XGBoost child node")
    d$x[i] <<- x; d$depth[i] <<- depth
    if (d$Feature[i] != "Leaf") {
      dx <- 2^(-depth-2)
      walk(d$Yes[i], x - dx, depth + 1)
      walk(d$No[i], x + dx, depth + 1)
    }
  }
  walk(d$ID[which.min(d$Node)], .5, 0)
  stopifnot(all(is.finite(d$x)), all(is.finite(d$depth)))
  d
}
first_trees <- head(sort(unique(xgb_trees$Tree)), 9)
node_plot <- map_dfr(first_trees, function(t) layout_tree(filter(xgb_trees, Tree == t)))
leaf_col <- if ("Gain" %in% names(node_plot)) "Gain" else "Quality"
# Compact identifiers keep the nine-panel figure legible; preserve the full feature names below.
node_plot$Feature_ID <- match(node_plot$Feature, encoded_tree_names)
stopifnot(all(!is.na(node_plot$Feature_ID[node_plot$Feature != "Leaf"])))
node_plot$Label <- ifelse(node_plot$Feature == "Leaf", sprintf("%+.2f", node_plot[[leaf_col]]),
                          paste0("X", node_plot$Feature_ID, " < ", signif(node_plot$Split, 3)))
node_plot$Panel <- factor(paste("Tree", node_plot$Tree + 1), levels = paste("Tree", first_trees + 1))
branches <- node_plot |> filter(Feature != "Leaf")
edge_plot <- bind_rows(mutate(branches, Child = Yes), mutate(branches, Child = No))
edge_plot$xend <- node_plot$x[match(edge_plot$Child, node_plot$ID)]
edge_plot$depthend <- node_plot$depth[match(edge_plot$Child, node_plot$ID)]
ggplot(node_plot, aes(x, -depth)) +
  geom_segment(data = edge_plot, aes(xend = xend, yend = -depthend), colour = "grey55", linewidth = .35) +
  geom_label(aes(label = Label, fill = Feature == "Leaf"), size = 2.0, label.padding = grid::unit(.09, "lines"),
             linewidth = .15, colour = "#233b4d", lineheight = .85) +
  scale_fill_manual(values = c("TRUE" = "#cfe4df", "FALSE" = "white"), guide = "none") +
  facet_wrap(~Panel, ncol = 3) +
  scale_x_continuous(limits = c(-.03, 1.03)) + scale_y_continuous(expand = expansion(add = .4)) +
  labs(title = "XGBoost: first nine trees (baseline, fold 1)",
       subtitle = "Left: condition met; right: otherwise. Green leaves: additive scores (rounded).") +
  theme_void() + theme(plot.title = element_text(size = 13), plot.subtitle = element_text(size = 10),
                       strip.text = element_text(size = 11, face = "bold"), panel.spacing = grid::unit(1.0, "lines"))
}, error = function(e) cat("Tree visualisation unavailable:", conditionMessage(e), "\n"))


## ----xgboost-tree-labels, echo=FALSE---------------------------------------------------------------------------------------------------------
if (exists("node_plot") && "Feature_ID" %in% names(node_plot)) {
  node_plot |> filter(Feature != "Leaf") |> distinct(Feature_ID, Feature) |>
    arrange(Feature_ID) |> mutate(Predictor = paste0("X", Feature_ID)) |>
    dplyr::select(Predictor, Feature)
}


## ----model-importance, fig.height=4----------------------------------------------------------------------------------------------------------
xgb_obj <- baseline$models$XGBoost
encoded_names <- unlist(xgb_obj$encoding$keys, use.names = FALSE)
encoded_exposure <- rep(names(xgb_obj$encoding$keys), lengths(xgb_obj$encoding$keys))
xgb_imp <- xgboost::xgb.importance(feature_names = encoded_names, model = xgb_obj$fit)
stopifnot(all(xgb_imp$Feature %in% encoded_names))
as_tibble(xgb_imp) |>
  mutate(Exposure = encoded_exposure[match(Feature, encoded_names)]) |>
  group_by(Exposure) |> summarise(Gain = sum(Gain), .groups = "drop") |>
  slice_max(Gain, n = 12, with_ties = FALSE) |>
  ggplot(aes(reorder(Exposure, Gain), Gain)) + geom_col(fill = "#47847e") +
  coord_flip() + labs(x = NULL, y = "Gain", title = "XGBoost (fold 1)")


## ----permutation-importance-calculation, include=FALSE---------------------------------------------------------------------------------------
pfi_repeats <- 3L
pfi_test <- outer[[1]]$x_test
pfi_y <- outer[[1]]$y_test
pfi_fits <- lapply(strategy_fits, function(z) z$models$XGBoost)
pfi_progress <- new_progress("Permutation importance", length(pfi_fits))
pfi <- map_dfr(names(pfi_fits), function(strategy) {
  fit <- pfi_fits[[strategy]]
  ref_pred <- predict_model(fit, pfi_test)
  stopifnot(length(ref_pred) == length(pfi_y), all(is.finite(ref_pred)))
  ref_mse <- mean((pfi_y - ref_pred)^2)
  a <- checkpoint(file.path("examples", paste0("pfi_xgb_fold1_r", pfi_repeats, "_", strategy, ".rds")),
                  paste(strategy, "XGBoost"), pfi_progress, {
    set.seed(seed + 5000L)
    results <- map_dfr(names(pfi_test), function(v) {
      changes <- vapply(seq_len(pfi_repeats), function(r) {
        permuted <- pfi_test
        permuted[[v]] <- permuted[[v]][sample.int(nrow(permuted))]
        pred <- predict_model(fit, permuted)
        stopifnot(length(pred) == length(pfi_y), all(is.finite(pred)))
        mean((pfi_y - pred)^2) - ref_mse
      }, numeric(1))
      tibble(Exposure = v, Delta_MSE = mean(changes), SD = sd(changes))
    })
    list(results = results, reference = ref_pred, y = pfi_y,
         ID = outer[[1]]$test_participant_id, repeats = pfi_repeats)
  })
  stopifnot(identical(a$ID, outer[[1]]$test_participant_id),
            identical(a$y, pfi_y), identical(a$repeats, pfi_repeats),
            isTRUE(all.equal(a$reference, ref_pred, tolerance = 1e-7)),
            identical(a$results$Exposure, names(pfi_test)))
  mutate(a$results, Strategy = strategy)
})


## ----permutation-importance-plot, fig.width=11, fig.height=5---------------------------------------------------------------------------------
pfi_top <- pfi |> group_by(Exposure) |>
  summarise(Importance = mean(Delta_MSE), .groups = "drop") |>
  slice_max(Importance, n = 12, with_ties = FALSE) |>
  arrange(Importance) |> pull(Exposure)

pfi |> filter(Exposure %in% pfi_top) |>
  mutate(Exposure = factor(Exposure, levels = pfi_top),
         Strategy = factor(Strategy, levels = strategies)) |>
  ggplot(aes(Exposure, Delta_MSE, colour = Strategy)) +
  geom_hline(yintercept = 0, colour = "grey45",
             linewidth = .5, linetype = "dashed") +
  geom_errorbar(aes(ymin = Delta_MSE - SD,
                    ymax = Delta_MSE + SD),
                position = position_dodge(width = .7),
                width = .12, linewidth = .6) +
  geom_point(position = position_dodge(width = .7),
             size = 3) +
  coord_flip() +
  scale_colour_manual(values = strategy_colours) +
  labs(x = NULL, y = "Increase in held-out MSE",
       colour = NULL,
       title = "XGBoost: permutation importance (fold 1)",
       caption = "Mean ± SD across three permutations; common set of 12 exposures.") +
  theme(legend.position = "top",
        plot.title = element_text(size = 13),
        panel.grid.minor = element_blank())


## ----shap-config, include=FALSE--------------------------------------------------------------------------------------------------------------
shap_test <- outer[[1]]$x_test
shap_y <- outer[[1]]$y_test
shap_group <- ifelse(IRon::phi(shap_y, pc) >= thr_rel, "Relevant", "Non-relevant")
table(shap_group)
explain_fits <- lapply(strategy_fits, function(z) z$models["XGBoost"])


## ----shap-calculation, include=FALSE---------------------------------------------------------------------------------------------------------
# Exact tree-based contributions for the encoded design, then sum by exposure.
# The final column returned by XGBoost is the model-specific bias/reference.
shap_progress <- new_progress("TreeSHAP", length(explain_fits))
shap_results <- setNames(lapply(names(explain_fits), function(s) {
  m <- "XGBoost"
  fit <- explain_fits[[s]][[m]]
  label <- paste(s, m, "fold 1")
  held_out <- predictions |> filter(Strategy == s, Model == m, Fold == 1)
  stopifnot(identical(held_out$ID, participant_id[outer[[1]]$test_id]),
            identical(held_out$y, shap_y))
  pred <- held_out$prediction
  a <- checkpoint(file.path("shap", paste0("treeshap_", s, "_", m, ".rds")),
                  label, shap_progress, {
    z <- encode_x(shap_test, fit$encoding)
    keys <- fit$encoding$keys
    stopifnot(identical(names(keys), names(shap_test)),
              identical(colnames(z), unlist(keys, use.names = FALSE)))
    dm <- xgboost::xgb.DMatrix(z, nthread = num_threads)
    time <- system.time(contrib <- predict(fit$fit, dm, predcontrib = TRUE,
                                          approxcontrib = FALSE))
    stopifnot(is.matrix(contrib),
              identical(dim(contrib), c(nrow(z), ncol(z) + 1L)),
              all(is.finite(contrib)))
    bias <- contrib[, ncol(contrib)]
    expected <- bias[1]
    stopifnot(max(abs(bias - expected)) < 1e-5)
    S_encoded <- contrib[, seq_len(ncol(z)), drop = FALSE]
    colnames(S_encoded) <- colnames(z)
    S <- vapply(keys, function(cols) rowSums(S_encoded[, cols, drop = FALSE]),
                numeric(nrow(z)))
    stopifnot(identical(dim(S), c(nrow(shap_test), ncol(shap_test))),
              identical(colnames(S), names(shap_test)), all(is.finite(S)))
    residual <- pred - expected - rowSums(S)
    stopifnot(max(abs(residual)) < 1e-5)
    list(S = S, baseline = expected, pred = pred, elapsed_seconds = time[["elapsed"]],
         max_additivity_error = max(abs(residual)),
         ID = held_out$ID, method = "TreeSHAP")
  })
  stopifnot(identical(a$ID, held_out$ID), identical(a$method, "TreeSHAP"),
            identical(a$pred, pred), identical(colnames(a$S), names(shap_test)),
            identical(dim(a$S), c(nrow(shap_test), ncol(shap_test))),
            all(is.finite(a$S)), is.finite(a$baseline),
            max(abs(a$pred - a$baseline - rowSums(a$S))) < 1e-5)
  a$sv <- shapviz::shapviz(a$S, X = shap_test, baseline = a$baseline)
  setNames(list(a), m)
}), names(explain_fits))
map_dfr(names(shap_results), function(s) {
  a <- shap_results[[s]]$XGBoost
  tibble(Strategy = s, Model = "XGBoost", seconds = a$elapsed_seconds,
         Reference = a$baseline, max_additivity_error = a$max_additivity_error)
})


## ----shap-global-bar, echo=FALSE, fig.height=4-----------------------------------------------------------------------------------------------
shapviz::sv_importance(shap_results[["Baseline"]]$XGBoost$sv,
                       kind = "bar", max_display = 12) + ggtitle("XGBoost: baseline")


## ----shap-grouped, fig.width=13, fig.height=6------------------------------------------------------------------------------------------------
shap_importance <- map_dfr(names(shap_results), function(s) {
  map_dfr(names(shap_results[[s]]), function(m) {
    S <- shap_results[[s]][[m]]$S
    map_dfr(c("Relevant", "Non-relevant"), function(g) {
      ix <- shap_group == g
      stopifnot(any(ix))
      tibble(Strategy = s, Model = m, Group = g, n = sum(ix),
             Exposure = colnames(S), Mean_abs_SHAP = colMeans(abs(S[ix, , drop = FALSE])))
    })
  })
})
# One shared set of features across all panels; equally weight group/model summaries.
common_features <- shap_importance |> group_by(Exposure) |>
  summarise(importance = mean(Mean_abs_SHAP), .groups = "drop") |>
  slice_max(importance, n = 10, with_ties = FALSE) |> pull(Exposure)
shap_importance |> filter(Exposure %in% common_features) |>
  mutate(Exposure = factor(Exposure, levels = rev(common_features)),
         Strategy = factor(Strategy, levels = strategies),
         Group = paste0(Group, " (n=", n, ")")) |>
  ggplot(aes(Exposure, Mean_abs_SHAP, fill = Group)) +
  geom_col(position = "dodge") + coord_flip() + facet_grid(Model ~ Strategy) +
  scale_fill_manual(values = c("grey65", "#47847e")) +
  labs(x = NULL, y = "Mean absolute SHAP", fill = NULL)


## ----shap-resampled-bars, echo=FALSE, fig.height=4-------------------------------------------------------------------------------------------
for (s in setdiff(strategies, "Baseline")) {
  print(shapviz::sv_importance(shap_results[[s]]$XGBoost$sv,
                                kind = "bar", max_display = 12) + ggtitle(paste("XGBoost", s)))
}


## ----shap-global, echo=FALSE, fig.height=4.5-------------------------------------------------------------------------------------------------
shap_limit <- range(unlist(lapply(shap_results, function(a) as.vector(a$XGBoost$S))), finite = TRUE)
for (s in strategies) {
  sv <- shap_results[[s]]$XGBoost$sv
  print(shapviz::sv_importance(sv, kind = "beeswarm", max_display = 12) +
          ggtitle(paste("XGBoost", s)) + coord_cartesian(xlim = shap_limit))
}


## ----shap-local, fig.height=5----------------------------------------------------------------------------------------------------------------
stopifnot(shap_group[row_id] == "Relevant", identical(shap_y, local_y))
for (s in strategies) {
  print(shapviz::sv_waterfall(shap_results[[s]]$XGBoost$sv, row_id = row_id,
                              max_display = 10) + ggtitle(paste("XGBoost", s)))
}


## ----research-three-objectives, echo=FALSE, out.width="95%", fig.align="center"--------------------------------------------------------------
# knitr::include_graphics("figures/research_three_objectives.svg")


## ----research-passive-active, echo=FALSE, out.width="95%", fig.align="center"----------------------------------------------------------------
# knitr::include_graphics("figures/research_passive_vs_active.svg")


## ----research-crisp-fuzzy, echo=FALSE, out.width="95%", fig.align="center"-------------------------------------------------------------------
# knitr::include_graphics("figures/research_crisp_vs_fuzzy.svg")


## ----research-published-model, echo=FALSE, out.width="95%", fig.align="center"---------------------------------------------------------------
# knitr::include_graphics("figures/LING_E_ImbR_Figure5.png")


## ----research-missing-modalities, echo=FALSE, out.width="95%", fig.align="center"------------------------------------------------------------
# knitr::include_graphics("figures/research_missing_modalities.svg")


## ----research-method-evolution, echo=FALSE, out.width="95%", fig.align="center"--------------------------------------------------------------
# knitr::include_graphics("figures/research_method_evolution.svg")


## ----session-info----------------------------------------------------------------------------------------------------------------------------
sessionInfo()

