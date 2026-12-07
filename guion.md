# Theory of explainability, specialised in exposomics

Live session guide for Session 10 of the Multi-Omics Data Integration in Human Exposome
Studies Workshop Series (ISGlobal).

This file is the single source of truth for the talk. The slides are built from this
guion, not the other way around. Edit here first, then rebuild the deck.

## 1. Session framing

This section sets expectations for the two hours. The session ran a theory block and an
applied block back to back, then opened the floor for questions. The timings below are the
ones planned for the 2 December session.

- Title: eXplainable Artificial Intelligence (XAI) for making predictions in exposomics.
- Date: Wednesday 2 December 2026, 16:00-18:00 CET.
- Format: Google Meet, live.
- Timing: 45 minutes for Part 1, 45 minutes for Part 2, then 15 minutes of Q&A. The other
  15 minutes of the slot absorb the organisers' introduction and any overrun.
- Running order, after the content remodel agreed with Maria: a short machine-learning
  refresher first, then metrics, then explainability and the method toolbox, then the
  exposomics specialisation and the reliability checks, and finally the applied part.
  1. Regression and classification: imbalance and missing values. A review, slightly
     technical, because everything later is a consequence of it.
  2. Metrics: accuracy and its blind spot, then precision, recall and F1, plus the
     regression counterpart.
  3. Explainability: white box against black box, model-dependent against model-agnostic,
     global against local, and the three families of explanation (features, rules,
     prototypes).
  4. The toolbox: permutation importance, LIME, SHAP, PDP/ICE/ALE and counterfactuals.
     Attributions for deep models stay in this file as background for questions.
  5. Exposomics specialisation.
  6. Trustworthy explanations: fidelity, stability, sanity checks and a practical checklist.
  7. Hands-on pointer, then Part 2 (Maria's applied block) and the take-home messages.
- Block numbers are the ones on the section-break slides of the deck (01 to 07). In this
  file, block N is section N+1.
- Part 1, theory: Ivan Sevillano (DaSCI, University of Granada). Blocks 1 to 6 above.
- Part 2, applied: Maria Arteaga Jover (University of Granada / ISGlobal). Imbalanced
  regression, relevance-aware metrics, missing data and her rule-based methods, followed
  by the applied example.
- Goal: give attendees enough theory to read an explanation critically, and enough
  practice to run one on their own data.
- Tone: accessible and practical. This is a workshop, not a lecture to specialists.
- Slide rules: one idea per slide, a figure carries it, and the talking points live in the
  speaker notes, not on the slide. Each note starts with the minutes the slide gets.
- Data: every figure in Part 1 is built on simulated data, or on an explicit example game
  such as the SHAP coalition values, and the roadmap says so once. It is a deliberate choice,
  not a stand-in: with simulated data we know which exposures carry an effect and which are
  pure noise, so the deck can show a method recovering the truth, and a ranking reshuffling
  anyway. Real data could not support that claim. The real data arrives with the hands-on
  pointer and Maria's applied part.

### Time budget for Part 1

Part 1 has 45 minutes and the deck holds about 40, so the talk keeps 5 minutes of slack.
Every block opens with a section-break slide of about 15 seconds.

| Block | Slides | Minutes |
| --- | --- | --- |
| Opening: title and roadmap | 2 | 2 |
| 01 Machine-learning basics | break + 3 | 6 |
| 02 Metrics beyond accuracy | break + 5 | 8 |
| 03 Explainability | break + 4 | 5 |
| 04 The toolbox | break + 5 | 8 |
| 05 Exposomics specialisation | break + 4 | 7 |
| 06 Trustworthy explanations | break + 2 | 3 |
| Hands-on pointer and handover | 1 | 1 |
| Total | 32 | 40 |

Cut from the live deck to fit the time, and kept in this file as background for questions:
attributions for deep models, longitudinal exposures, measurement error, the evaluation
pitfalls, and model-specific against model-agnostic as a slide of its own (it moves to the
speaker notes of the map slide).

## 2. Regression and classification, imbalance and missing values

The session opens with a refresher on supervised learning, because every later section is a
consequence of it. This is a review, not a lecture: two tasks, one pipeline, and the two data
problems that shape both.

- Supervised learning: a model f maps inputs X to an outcome y, and training minimises a loss
  over the training set. Everything the model learns comes from that loss.
- Regression: y is continuous (HOMA-IR, BMI z-score, age at menarche). Losses: squared error
  (MSE, RMSE), absolute error (MAE), Huber, quantile.
- Classification: y is a label (case or control, exposure tertile). Loss: cross-entropy over a
  predicted probability, plus a threshold that turns that probability into a label.
- Same pipeline in both: split, fit, tune, evaluate on held-out data. Preprocessing and
  imputation belong inside the folds, never before the split.
- What changes is the yardstick: the loss, the output space, the metric, and what an error
  means. In classification the threshold is a modelling choice, and it must be reported.
- Why we start here: exposomics runs both tasks on the same cohort, and the two classic
  headaches below show up differently in each.

### Imbalance: rare is not the same as irrelevant

- Classification imbalance: classes are not equally frequent. Incident cases at 3-5% are
  ordinary in cohort studies.
  - The cost: a rule that predicts the majority class for everyone already scores high
    accuracy, and the minority class is precisely the one of clinical interest.
- Regression imbalance: the outcome distribution is skewed, so parts of its range are sparse.
  - The sparse region is often the relevant one: high HOMA-IR, extreme BMI, very low exposure.
  - Squared error is dominated by the bulk of the distribution, where most of the variance
    lives, so the fit is driven by the participants already well predicted.
- Both cases share one mechanism: the objective is an average over the sample, so the frequent
  region dominates it. The model is not broken, it optimises what we asked for.
- Consequence for reporting: the average error can look excellent while the region we care
  about is badly served. Maria's part picks this up as imbalanced regression.

### Missing values: what is absent, and why

- Two granularities.
  - Missing single values: a metabolite below the detection limit, a questionnaire item left
    blank.
  - Missing whole blocks: no accelerometry or no PGS for part of the cohort, so the domains
    cannot even be joined. This is the case that blocks integration rather than adding noise.
- Mechanisms, and the fix depends on them.
  - MCAR: missingness is independent of everything observed and unobserved. The benign case.
  - MAR: missingness depends on observed variables. Imputation that uses those variables can
    help.
  - MNAR: missingness depends on the unobserved value itself (a high value never measured).
    The hardest case, and the one where imputation misleads most.
- What breaks in practice.
  - Complete-case analysis drops participants, and the drop is rarely random: it can bias the
    sample towards whoever tends to have complete data.
  - Analysing each block separately loses the cross-domain relations that integration exists
    for.
  - Imputation is an assumption, not a neutral repair. It adds information the data did not
    contain, and it shrinks variance.
- Informative missingness is the trap. If missingness relates to the outcome, imputing can
  inject outcome information into the features. The model then learns the artefact, and the
  explanation faithfully explains the artefact.
- Practical rules: report the missingness pattern per feature and per block, keep a missing
  indicator when the mechanism is not MCAR, and test how conclusions change under a different
  strategy.

### Three simple levers

The problems above have counter-measures that are cheap and standard. Each lever changes what
the model optimises, so each one has to be reported.

- Lever 1, imputation.
  - Mean, median or mode: fast, assumes little, shrinks variance, and hides the structure of
    the missingness.
  - k-NN or iterative imputation (MICE): uses the other variables, better under MAR, slower
    and model-dependent.
  - For a whole missing block: separate analyses, or a model that handles missing inputs
    natively (missing-aware trees, masked losses) rather than fabricating a block.
  - Impute inside the cross-validation loop, never before the split, or the imputation leaks
    test information into training.
- Lever 2, rebalancing.
  - Classification: class weights (w_c proportional to 1/n_c), oversampling the minority class
    (SMOTE interpolates between minority neighbours), undersampling the majority class
    (simple, but discards data).
  - Regression: resampling the sparse region (SMOTER, SMOGN), or a relevance weight per
    participant.
  - Always evaluate on the original distribution. Metrics computed on resampled data do not
    describe the cohort.
- Lever 3, the loss function.
  - Classification: weighted cross-entropy, focal loss (down-weights the easy examples),
    asymmetric loss when one error type is worse than the other.
  - Regression: Huber for robustness to outliers, quantile loss to target a tail, relevance-
    weighted error when some regions matter more.
- Which lever when: imputation addresses data you do not have; rebalancing and loss weights
  address the region you care about. They combine, and they interact with the explanations:
  explaining a model trained on resampled data describes the resampled distribution.

## 3. Metrics: what accuracy hides

The metrics block exists to make imbalance visible. If a talk only reports accuracy, the
audience cannot see the problem the previous block described.

### Accuracy and its blind spot

- Accuracy is the share of correct labels: (TP + TN) / N, at the threshold you chose.
- With 5% prevalence, predicting "no case" for everyone scores 95%. That trivial rule is the
  baseline, so accuracy must always be reported next to the base rate.
- The block runs on one simulated toy cohort, so the cases are known by construction; the
  section-break notes recall this before the first metric.
- The deck's confusion matrix makes the trap concrete: on the same toy cohort, a real model at
  threshold 0.5 scores lower accuracy than the trivial rule, yet it finds most of the cases.
  Ranked by accuracy alone, the useless rule wins.
- Accuracy is threshold-dependent and prevalence-dependent: the same model scores differently
  in a cohort with another base rate.
- The confusion matrix is the source of everything: true positives, false positives, false
  negatives, true negatives. Every classification metric below is a ratio of those four cells.
- Balanced accuracy, the mean of sensitivity and specificity, removes part of the prevalence
  dependence, but it is still threshold-dependent and still treats both error types as equally
  costly.

### Precision, recall and F1

- Recall, or sensitivity: TP / (TP + FN). Of the true cases, how many did we catch? The metric
  to watch when a missed case is costly, as in screening.
- Precision, or positive predictive value: TP / (TP + FP). Of the participants we flagged, how
  many were real? The metric to watch when a false alarm is costly.
- F1 = 2PR / (P + R), the harmonic mean of the two: a single number that punishes an unbalanced
  pair. F-beta shifts the balance when one error type matters more.
- Specificity, TN / (TN + FP), covers the other side, where a false positive triggers an
  intervention.
- The threshold moves you along the curve: precision and recall trade off, so report the
  operating point and the curve, not one pair of numbers.
- Under strong imbalance, ROC and AUC look flattering, because true negatives dominate. The
  precision-recall curve is the honest view of the minority class.
- Report uncertainty. With 40 cases, the confidence interval around recall is wide, and a
  ranking of models by 0.01 of F1 is not a result.

### Metrics for regression, and the region that matters

- MAE: average absolute error, in the units of the outcome, robust to the tail.
- RMSE: squares the error, so it is dominated by the worst predictions. Useful as a warning,
  misleading as a summary.
- R-squared: variance explained relative to the mean predictor. It can be negative out of
  sample, and it says nothing about the region of interest.
- All three are averages. A good overall MAE can coexist with a large error in the top decile
  of HOMA-IR, which is exactly the region block 1 flagged.
- Relevance-aware evaluation, the bridge into Part 2: define which regions of the outcome
  matter, then report the error inside and outside those regions separately. Regression-
  adapted F1, and relevance-weighted errors such as SERA and ASERA, formalise the same idea.
- Practical rule: report a global metric and a region-specific one side by side, and write
  down how the relevant region was defined.

### Pooled against apart: Simpson's paradox

The last metrics slide shows two cohorts where exposure and HOMA-IR fall together inside each
cohort and rise together once pooled. The lesson for metrics: look at subgroups (centres,
cohorts, the tail), not only at the pooled number. The lesson for explanations, picked up in
block 05: a model trained on pooled data learns the pooled story and its explanation repeats it.

## 4. Explainability: why we explain, and how to place any method

A model that predicts well is not automatically a model we can act on. In health and
epidemiology, the prediction is usually the start of a conversation, not the end of one.
Stakeholders want to know why the model said what it said, and whether they should
believe it. This section sets that tension up before any method appears.

XAI is the set of methods that produce human-readable answers about a model's behaviour.
The answers are about the model, not about the world: that point is repeated later, because
it is the most common source of misreading. Three axes, plus one typology, let the audience
place any method they meet afterwards.

- Black-box models are common in exposomics and multi-omics. Gradient boosting, random
  forests and deep networks predict well on exposome plus multi-omics data.
- These models are hard to inspect. They are trained on thousands of correlated features
  and hundreds to thousands of participants.
- Regulators ask for more than a prediction. They ask which exposures and which omics
  signals drove a given decision, and how stable that answer is.
- Cohort scientists ask a different question. They ask whether the model found something
  real, or a proxy for age, batch, or recruitment centre.
- Clinicians and study participants ask for something human. They ask what a person could
  change, and what a risk score means for them.
- A prediction without an explanation is hard to audit, hard to communicate and hard to
  defend in a paper.
- This is the practical reason XAI exists in our field. It is a communication and
  auditing layer on top of a model.

### From metrics to explainability

The block opens with a bridge slide: a metric says how often the model is right and where it
fails, never what it learned, whether it leans on a proxy (age, batch, centre) or why it flagged
one participant. Each stakeholder question on the next slide is paired with the method that
answers it: local attribution (SHAP, LIME), global importance and effect (permutation, PDP),
and counterfactuals.

### White box versus black box

Transparency is the first thing to fix, because the whole toolbox depends on it. The words
interpretability and explainability are also used loosely in talks, so we pin them down here.

- White box (transparent, intrinsically interpretable): the model is understandable by
  design, and you can read the mechanism directly.
  - Examples in our space: linear regression, logistic regression with a few terms, a small
    decision tree, generalised additive models, rule lists, fuzzy rule-based systems.
- Black box: the model has no readable mechanism, so we generate answers about its behaviour
  after it is trained.
  - Examples: gradient boosting, random forests, deep networks.
  - Post-hoc methods for black boxes: permutation importance, LIME, SHAP, PDP and ICE,
    counterfactuals.
- It is a spectrum, not a binary. A logistic regression over three exposures is white; the
  same model over 200 correlated exposures and all their interactions is practically grey.
  Transparency is a property of the model and of the data it sees.
- The trade-off is capacity against readability. A linear model is readable but may fit
  exposome data poorly; a gradient boosting model may fit well and need post-hoc
  explanations. Prefer the readable model when the question allows it.
- Readable is not correct. A transparent model built on a confounded feature is still wrong.
  It is easier to audit and defend, which is not the same as being right.
- Related distinction: intrinsic against post-hoc is the timing of the explanation (produced
  by the training procedure, or generated on top of a trained model). White against black box
  is the transparency of the model itself. State which one a slide is talking about, because
  mixing them is the fastest way to confuse a workshop audience.

### Global versus local

This axis is about the scope of the answer.

- Global explanations describe the model's overall behaviour. They answer: what matters
  on average across the dataset?
- Local explanations describe one prediction. They answer: why did the model make this
  decision for this participant?
- The two can disagree, and that disagreement is often informative.
  - A feature can be globally important but irrelevant for one participant.
  - A feature can be locally decisive but minor on average.
- Reporting only global explanations hides participant-level behaviour. Reporting only
  local explanations hides the model's overall logic.

### Model-specific versus model-agnostic

This axis is about what the method needs from the model.

- Model-specific methods use internals of one model family.
  - Examples: coefficients in a linear model, split gains in a tree, gradients in a
    neural network.
  - Fast and exact for that family, but not portable.
- Model-agnostic methods treat the model as a black box and only use its inputs and
  outputs.
  - Examples: permutation importance, LIME, Kernel SHAP, PDP, ICE, counterfactuals.
  - Portable across any model, at the cost of extra computation and its own assumptions.
- For exposomics this portability matters. Teams compare gradient boosting, random
  forests and neural networks, and they want explanations that survive the comparison.

### Three ways to explain: features, rules and prototypes

The three axes above say where a method sits. This typology says what kind of answer it
produces, which is what an attendee actually has to read. The three families are
complementary, and they answer different questions.

- By features (attribution). Each variable receives a number, for one prediction or on
  average: permutation importance, SHAP values, LIME's local surrogate coefficients.
  - The intuition to give: how much did each variable move this prediction, or the model's
    average error?
  - Post-hoc, and it inherits a set of assumptions: the missing-feature model in SHAP, the
    kernel width in LIME, and the correlation structure of the exposures in both.
- By rules. The model itself is a set of readable conditions, so the explanation is not
  generated on top of it: decision trees, rule lists, and fuzzy rule-based systems such as
  the ones Maria builds.
  - The intuition to give: under which conditions does the model predict high risk, and
    which participants satisfy them?
  - Intrinsic, global by construction, printable and auditable. The cost is capacity, and
    rules do not scale on their own to thousands of correlated exposures.
  - This is where interpretability stops being a post-hoc layer: the rule set can be
    constrained during training to stay compact, as in multi-objective rule-based methods.
- By prototypes and examples. The explanation is a set of cases the prediction resembles:
  nearest neighbours, selected prototypes, case-based reasoning, counterfactuals.
  - The intuition to give: this participant looks like these two cases, or the prediction
    would change if this exposure fell below that value.
  - Natural for clinicians and participants, because it is how case discussion works.
  - The cost: a meaningful distance has to be defined, and in high dimension distances
    concentrate, so "nearest" becomes weak evidence.
- Which family: the question decides. Attribution answers "which variables", rules answer
  "under which conditions", prototypes answer "which cases does this resemble". A talk that
  shows only one of the three is showing one answer to three different questions.
- The mapping to the axes above: rules and prototypes are readable by construction
  (intrinsic), feature attributions are usually added on top of a trained model (post-hoc).

### A rough 2x2 map

This is the working map for the session. It is approximate on purpose, because some
methods span cells.

- Global and intrinsic: linear model coefficients, GAM shape functions, small trees,
  rule lists and rule-based regression.
- Global and post-hoc: permutation importance, PDP and ALE, global SHAP aggregation.
- Local and intrinsic: the path through a single decision tree for one participant, or the
  nearest cases behind a prototype-based prediction.
- Local and post-hoc: LIME, local SHAP, ICE curves for one participant, counterfactuals.
- Takeaway: pick a cell, then pick a method. The cell tells you what you can claim.

## 5. The toolbox

This is the method tour. For each method we give one core idea, one exposomics-flavoured
example, one formula and one caveat. Keep it to a few minutes per method. Each formula sits in
a strip under the figure with every symbol defined; read it aloud in words and never derive it.
The picture carries the intuition, the formula shows the rigour behind it. SHAP gets its
formula in the order form, the average gain over every order, because that is what its figure
draws, and a game-theory slide (three friends splitting a pub-quiz prize) comes before it.

### Permutation feature importance

The idea is simple and model-agnostic: break one feature and watch the metric drop.

- Idea: shuffle one column, keep the rest, measure the loss in predictive performance.
- Example: shuffle the column for a single phthalate metabolite, then watch the AUC for
  an obesity model drop. A large drop marks the feature as important.
- Caveat: with correlated exposures, shuffling creates unrealistic participants. The drop
  can be shared or hidden across correlated columns, so the ranking is fragile.
- Caveat: it measures importance to the model, not importance to health. A strong
  importance score is not a strong effect.

### LIME (local surrogates)

LIME explains one prediction by fitting a simple model in the neighbourhood of that
prediction.

- Idea: perturb the instance, weight nearby points by proximity, fit a sparse linear
  surrogate, and read its coefficients.
- Example: for one participant with a high predicted risk, LIME returns a short list of
  exposures that push the local prediction up or down.
- Caveat: the neighbourhood is defined by a kernel and a width you choose. Different
  settings give different explanations, and the sampling introduces randomness.
- Caveat: the surrogate is faithful to the model only in that small neighbourhood. It is
  not a global summary.

### SHAP (Shapley values)

SHAP borrows a fair-credit idea from cooperative game theory and turns it into an
additive attribution per prediction.

- Idea: treat features as players and the prediction as the payout. Shapley values split
  the payout fairly across players, over all coalitions.
- Local use: a SHAP value per feature per prediction, often shown as a waterfall or force
  plot.
- Global use: aggregate the absolute SHAP values across participants to get a global
  ranking, and use beeswarm plots to show direction and spread.
- Example: for a multi-omics model, SHAP can rank a metabolomic block against an exposure
  block for a given outcome, and then break the blocks down to single features.
- In the deck: the coalition values behind the SHAP figure are a hand-built example game,
  not a model fitted to data. The slide teaches the arithmetic of a fair share, not a finding.
- Caveat: the fair split assumes a model of feature independence, and real exposures are
  correlated. The choice of how to handle missing features (interventional versus
  conditional) changes the attributions.
- Caveat: exact Shapley values are expensive, so practical implementations use
  approximations. Note the approximation in the methods section of a paper.

### LIME or SHAP: what the measurements say

Both are local linear explanations, so the difference between them is measurable, not a
matter of taste.

- Measured on four image benchmarks with 64 features and 800 black-box evaluations, LIME
  with a moderate kernel width scores better than SHAP on local fidelity, and global SHAP
  spreads its attention over too many features (worse conciseness).
- LIME's own scores move with the feature count, and not in one direction: local concordance
  and fidelity improve as more features are used, while prescriptivity and robustness get
  worse. So "more variables" does not settle the choice on its own.
- SHAP wins robustness: it samples its neighbourhood more stably, while LIME's explanation
  changes with the kernel width.
- Local SHAP loses prescriptivity partly because with many features it gives most of the
  weight to the original instance and does not extrapolate to distant neighbours.
- Treat it as a bound, not a verdict: those numbers come from image classification with
  patch features, not from tabular exposome data. What transfers is the habit — compare the
  two on your own data and report where they agree and disagree. Sevillano-García, Luengo
  and Herrera (2023), in the references, is the measurement behind these lines.

### PDP, ICE and ALE

These methods show how the model output changes as one feature moves. They are global
(PDP, ALE) or semi-local (ICE).

- PDP (partial dependence): average the model output as one feature is swept over its
  range, marginalising over the others.
- ICE (individual conditional expectation): the same sweep, but one curve per participant,
  so you can see heterogeneity hidden by the average.
- ALE (accumulated local effects): a variant designed to stay local in the feature range
  and less affected by correlated features.
- Example: sweep a modelled air pollution exposure and plot predicted risk. ICE reveals
  whether the effect is the same for everyone or splits into subgroups.
- Caveat: PDP can show combinations that do not exist in the data when features are
  correlated, producing an imaginary profile. Prefer ALE when exposures are correlated.
- Caveat: a flat PDP does not prove no effect. It can also mean interactions cancel on
  average.

### Counterfactual explanations

A counterfactual asks what would have to change for the prediction to change.

- Idea: find the smallest change to the features that flips the prediction to another
  class, or moves it past a threshold.
- Example: the model predicts high risk for one participant. The counterfactual says that
  a shift in a specific exposure profile would move them below the threshold.
- Caveat: many counterfactuals can exist, and the algorithm picks one. The chosen one may
  be unrealistic or non-actionable.
- Caveat: in exposomics, the change may not be modifiable (age, genetics) or may not be a
  causal lever. A counterfactual is a description of the model, not a prescription.

### Gradient and attribution methods for deep models

Background for questions: not in the live deck.

For deep models on spectra, images or sequences, a family of gradient-based methods
attributes the prediction back to the input.

- Integrated Gradients: accumulate gradients along a path from a baseline input to the
  real input. It satisfies useful axioms such as completeness. See Sundararajan et al.
  (2017).
- LRP (layer-wise relevance propagation): propagate the prediction backwards through the
  network and distribute relevance to input units. See Bach et al. (2015).
- Example: for a model on metabolomic spectra, an attribution map highlights the spectral
  regions that drove a prediction, which can be matched to known peaks.
- Caveat: these methods need gradients or network internals, so they are not
  model-agnostic. Results are sensitive to the baseline you choose.
- Caveat: a highlight map is not a biological mechanism. Treat it as a pointer for
  follow-up, not a conclusion.

## 6. Exposomics specialisation

This is the core of the session and the part that distinguishes it from a generic XAI
talk. Every method above has default assumptions that exposomics breaks. This section
walks through those breaks one by one, because reading an explanation from an exposomics
model without them is how wrong stories get published.

### High dimensionality

Exposome studies routinely have far more features than participants.

- p much larger than n. Thousands of exposures and omics features against cohort-scale n.
- Consequence: explanations inherit the model's instability. An unstable model gives
  unstable attributions.
- A "top feature" list from one fit can reshuffle after a small data change.
- Practical rule: always report the explanation across resamples (seeds, folds, bootstrap)
  and show the spread, not a single ranking.
- Do not interpret the exact ordering of close-ranked features. It is often noise.

### Correlated exposures and mixtures

Exposures co-occur and co-vary. This is the single biggest source of misread
explanations.

- Attribution is ambiguous when features are collinear. The model can credit either
  partner of a correlated pair.
- SHAP with correlated features: the answer depends on the missing-feature model.
  - Interventional: breaks correlation, may assign credit to features that never occur
    together in that way.
  - Conditional: respects the observed correlation, but the attributions become harder to
    interpret and sum, and depend on the conditional estimate.
- Therefore a "top exposure" from SHAP is not "the" cause. It is one feature the model
  used, under a chosen assumption.
- Group correlated features before attributing, or attribute at the mixture level, and say
  which you did.
- Mixture methods already exist and target this problem directly:
  - WQS (weighted quantile sum regression) builds a single index with weights per
    chemical.
  - Quantile g-computation estimates a joint mixture effect and per-component weights.
  - BKMR (Bayesian kernel machine regression) models the mixture flexibly with
    interactions and non-linearity.
- What XAI adds to mixture methods: participant-level attributions and per-prediction
  views, and a model-agnostic read on a black-box predictor.
- What XAI does not add: causal identification. It does not turn correlated attributions
  into causal effects.
- Honest framing: XAI is complementary to mixture methods, not a replacement.

### Multi-omics blocks and hierarchy

Real exposomics models are multi-block. Exposome, metabolome, proteome, genome. This
structure changes what a useful explanation looks like.

- Attributing to single features across blocks ignores the block structure. A block with
  many weak correlated features can dominate a global ranking.
- Block-level explanations are often more interpretable: how much does each omics layer
  contribute to this prediction?
- Methods that respect blocks:
  - Multi-block component methods, such as RGCCA, give block weights and component
    structures that are readable at the block level. See Tenenhaus et al. (2017).
  - Grouped permutation importance and grouped SHAP aggregate features within a block.
- Compositional data trap: some omics features are proportions that sum to a constant
  (for example, relative abundances). Standard attributions treat them as free, which
  produces misleading results.
  - Apply an appropriate log-ratio transform before modelling, then explain in the
    transformed space, or explain at the compositional level.
- Hierarchy trap: an explanation can credit a downstream omics marker that is a
  consequence of the exposure, not a mediator on a pathway. Direction requires causal
  reasoning, not attribution.

### Prediction explanation is not causal effect estimation

This is the section that must not be skipped. It prevents the most damaging
misreading of the whole session.

- An explanation describes the model. The model was fit to observational data with all its
  biases.
- Confounding: a correlated exposure and outcome can both follow a third variable. The
  model and its explanation will follow the confounder.
- Reverse causation: the outcome can shape the exposures or the omics readout (for
  example, illness changing behaviour or metabolism).
- Selection effects: who entered the cohort shapes both the model and its explanations.
- Practical guidance: use explanations as hypothesis generators, not as evidence of
  etiology.
- If the goal is a causal claim, use a design and method built for it (target trial
  emulation, instrumental variables, g-methods, or the mixture methods above with their
  assumptions stated).
- If the question is which variables are causally linked to each other, the constraint-based
  answer is to start from a graph in which every variable is connected to every other one and
  delete an edge as soon as its two ends turn out to be conditionally independent given the
  rest. That is the PC algorithm (Spirtes, Glymour and Scheines, 2000), and Kalisch and
  Bühlmann (2007) show it stays consistent and computable with thousands of variables as long
  as the true graph is sparse.
- Two caveats before anyone runs it on an exposome: the output is a Markov equivalence class,
  so several graphs explain the same independencies and not every edge has a direction; and
  it assumes faithfulness and no hidden confounders, which observational exposure data rarely
  guarantee. It proposes structure to test, it does not identify effects.
- Say this out loud in the talk. It is the difference between a useful workshop and a
  dangerous one.

### Longitudinal exposures and windows of susceptibility

Background for questions: not in the live deck.

Many exposures act over time, and the timing matters.

- Life-course framing: the same exposure can matter more in some windows (pregnancy,
  childhood, occupational periods) than others.
- Time-varying attributions: explaining a model with exposure histories means the input
  is a trajectory, not a single number.
- Options:
  - Summarise each window as a separate feature, then attribute per window.
  - Use functional or sequence models and attribute to time regions, as with the
    gradient methods above.
- Caveat: attributions over time inherit collinearity across windows. Adjacent windows
  are often highly correlated, so the split of credit between windows is unstable.
- Caveat: a model with a few summary features may hide timing entirely. Check what the
  features actually encode before interpreting.

### Measurement error and missing data in exposures

Background for questions: not in the live deck. Block 1 already covers missing values.

Exposures are measured with error, and error is not always random.

- Measurement error in features propagates into attributions. The explanation faithfully
  explains a biased model.
- Missingness structure can be informative. If missingness depends on exposure or outcome,
  simple imputation injects signal that the model will then attribute.
- A clean explanation of a noisy input is still a statement about the model, not about
  biology.
- Practical rule: document the missing data mechanism, and test how explanations change
  under different imputation or missingness strategies.

### Small n

Cohorts are often modest once you condition on the outcomes of interest.

- Explanation instability across seeds and folds is the norm, not the exception.
- The deck's bootstrap figure makes this concrete: in the simulation only a handful of named
  exposures carry an effect and every numbered "exposure" is pure noise, yet noise shares
  ranks 2 to 5 with the real signals from one resample to the next.
- Report uncertainty: bootstrap the explanation, compare across folds, show ranges.
- Avoid over-reading small differences between features. State the resolution of your
  explanation, not just its ranking.
- Under small n, prefer intrinsic or low-capacity models when the question allows. A
  stable simple explanation can beat an unstable complex one.

## 7. Trustworthy explanations

Even a method applied correctly can produce a misleading answer. This section gives the
checks that separate a defensible explanation from a confident story.

- Fidelity: does the explanation reflect the model it claims to explain? Check it against
  held-out predictions, not against your intuition.
- Stability: does the explanation survive resampling, seeds and folds? If it does not,
  report the range and treat the ranking as soft.
- Sanity checks:
  - Randomise the labels and retrain. Explanations on the null model should show no
    stable structure. If they look meaningful, your pipeline is leaking.
  - Randomise one feature's values and confirm the explanation reacts.
  - Simulate a known ground truth and confirm the method recovers it.

### Evaluation pitfalls

Background for questions: not in the live deck.

- Do not evaluate an explanation by how plausible the story is to a domain expert. That
  measures persuasion, not correctness.
- Do not compare explanations across different feature scales without normalising.
- Do not treat a benchmark for explanation quality as a benchmark for scientific truth.
- Do not present one method's output as "the" explanation. Show at least two methods and
  where they agree and disagree.

### A practical checklist for epidemiologists

- State the model and its training data.
- State the explanation method and its assumptions.
- Report global and local explanations together.
- Report stability across resamples.
- Handle correlated features explicitly (group, or block, or state the missing-feature
  model).
- Keep model claims and causal claims in separate sentences.
- Prefer intrinsic, low-capacity models when the question allows.
- Publish the code and the explanations with the model, so others can check them.

## 8. Hands-on pointer

The organisers encourage a hands-on component, and the session shipped one: the full
material, code and results included, is in `hands_on/` (see `hands_on/README.md`). It runs on
a public dataset so attendees can reproduce the flow after the session.

- Dataset: ISGlobal Exposome Data Challenge 2021.
  - https://github.com/isglobal-exposomeHub/ExposomeDataChallenge2021
- Why this dataset: public, cohort scale, mixed exposure and omics blocks, with a clear
  prediction task to explain.
- Suggested flow:
  - Fit a baseline model (for example, gradient boosting) and record the performance
    honestly, including the baseline it must beat.
  - Compute global explanations first: permutation importance and global SHAP
    aggregation.
  - Compute local explanations for a few participants: local SHAP and, if useful, LIME.
  - Read the results with domain knowledge, and write down what is plausible and what is
    not.
  - Re-run the whole explanation under different seeds, and compare. Report the spread.
- The demo shows at least one case where the explanation is misleading, and explains
  why. That is the teaching moment.

## 9. Part 2 (applied part)

Maria owns this content: applied workflow, case studies and her own framing. The block was
structured as follows.

- Beyond explainability: predictive performance and the limits of the data. Why an
  explanation does not make a prediction correct.
- Imbalanced regression: sparse but clinically relevant regions of a continuous outcome, and
  the notion of a relevance function.
- Relevance-aware evaluation: regression-adapted F1, error inside and outside the relevant
  regions, and relevance-weighted errors (SERA, ASERA).
- Existing strategies for the problem, and the group's answer: rule-based regression with
  multi-objective evolutionary optimisation (LING-E-ImbR), which optimises accuracy, the
  attention paid to infrequent relevant regions, and model compactness at the same time.
- Missing data in multi-omics integration, with the accelerometry and PGS overlap as the real
  case, and a missing-aware extension of it.
- Applied example: the public ISGlobal Exposome Data Challenge 2021 data.

## 10. Take-home messages

Keep this to five bullets. If a sentence does not change how attendees read an
explanation, cut it. The first one closes the arc the session opened with (imbalance and
metrics); the others close the explanation blocks.

- Averages hide the rare cases. Report the metric in the region that matters, not only the
  overall one.
- An explanation describes the model, not the world. Prediction explanation is not causal
  effect estimation.
- Correlated exposures make attribution ambiguous. A "top exposure" is not "the" cause.
- Report global and local explanations together, with their spread across resamples.
- Sanity-check every explanation, and use a designed method when you need a causal claim.

## 11. References

- Ribeiro, M. T., Singh, S., & Guestrin, C. (2016). "Why Should I Trust You?": Explaining
  the Predictions of Any Classifier. KDD 2016. (LIME)
- Lundberg, S. M. & Lee, S.-I. (2017). A Unified Approach to Interpreting Model
  Predictions. NeurIPS 2017. (SHAP)
- Sevillano-García, I., Luengo, J., & Herrera, F. (2023). REVEL Framework to Measure Local
  Linear Explanations for Black-Box Models: Deep Learning Image Classification Case Study.
  International Journal of Intelligent Systems, 2023(1), 8068569. (LIME versus SHAP on local
  fidelity, conciseness, prescriptivity and robustness)
- Molnar, C. (2019/2022). Interpretable Machine Learning. (book)
- Apley, D. W. & Zhu, J. (2020). Visualizing the Effects of Predictor Variables in Black
  Box Supervised Learning Models. JRSS-B. (ALE)
- Wachter, S., Mittelstadt, B., & Russell, C. (2017). Counterfactual Explanations Without
  Opening the Black Box. Harvard Journal of Law & Technology, 31(2).
- Sundararajan, M., Taly, A., & Yan, Q. (2017). Axiomatic Attribution for Deep Networks.
  ICML 2017. (Integrated Gradients)
- Bach, S. et al. (2015). On Pixel-Wise Explanations for Non-Linear Classifier Decisions by
  Layer-Wise Relevance Propagation. PLOS ONE. (LRP)
- Vermeulen, R., Schymanski, E. L., Barabasi, A.-L., & Miller, G. W. (2020). The exposome
  and health: where chemistry meets biology. Science.
- Rappaport, S. M. (2012). Biomarkers intersect with the exposome. Biomarkers.
- Carrico, C., Gennings, C., Wheeler, D. C., & Factor-Litvak, P. (2014). Characterization
  of Weighted Quantile Sum Regression for Highly Correlated Data in a Risk Analysis
  Setting. Journal of Agricultural, Biological, and Environmental Statistics.
- Tenenhaus, M., Tenenhaus, A., & Groenen, P. J. F. (2017). Regularized Generalized
  Canonical Correlation Analysis: A Framework for Sequential Multiblock Component
  Methods. Psychometrika.
- Spirtes, P., Glymour, C., & Scheines, R. (2000). Causation, Prediction, and Search
  (2nd ed.). MIT Press. (PC algorithm: prune a complete graph with conditional
  independence tests)
- Kalisch, M., & Bühlmann, P. (2007). Estimating High-Dimensional Directed Acyclic Graphs
  with the PC-Algorithm. Journal of Machine Learning Research, 8, 613–636. (consistency and
  computation with thousands of variables)
