# Model Evaluation Report – Offer Acceptance

## Conclusion

**The available data contain no reliable signal for predicting offer acceptance.** Cross-validated and hold-out scores are indistinguishable from chance, and the permutation test cannot separate the model from random labels. The model must not be used for any business decision.

Best model by cross-validated ROC-AUC on the training period: **Gradient boosting**. On the untouched hold-out set its ROC-AUC is **0.515**
(95% bootstrap CI 0.485–0.546; 0.5 = random guessing), and its accuracy is 0.509 versus 0.518 for always predicting the majority class.

## 1. Question and target

Can an offer's outcome be predicted from information available when the offer is made?
Target = `accepted` (1) vs `rejected` (0). Offers that are **countered (2,683), submitted (2,380) or withdrawn (975)**
have no final seller decision and are excluded rather than guessed. Modelled offers: 6,462 of 12,500
(accepted share train 48.9%, test 48.2%).

## 2. Features and leakage control

| Group | Features |
|---|---|
| Offer | log offer amount, log (offer ÷ property price), offer month, day of week |
| Property | log recorded price, property type, city, days since property creation |
| History (records dated **strictly before** the offer) | prior offers by the client, prior offers on the property, latest inspection result, latest appraised value ÷ offer, cumulative repair cost |

Never used: the offer `status` itself, IDs, e-mail/phone/names, data-quality flag columns, anything dated on or after the offer.
All imputation, scaling and one-hot encoding lives inside the sklearn `Pipeline`, so it is re-fitted inside each cross-validation fold.

## 3. Validation design

* **Chronological hold-out:** train = earliest 80% (5,170 offers, 2021-01-11 → 2025-03-29);
  test = latest 20% (1,292 offers, 2025-03-30 → 2026-06-24), evaluated once.
* **Model selection:** stratified 5-fold cross-validation inside the training set only.
* **Chance check:** label-permutation test (50 shuffles) on the selected model, plus a bootstrap CI for the hold-out AUC.
* Classes are almost balanced, so accuracy is meaningful but is always compared with the majority-class baseline; ROC-AUC, average precision, balanced accuracy and F1 are also shown.

## 4. Results

### Cross-validation (training period)

| model | roc_auc ± sd | average_precision | balanced_accuracy | f1 | accuracy |
|---|---|---|---|---|---|
| Baseline (class prior) | 0.500 ± 0.000 | 0.489 | 0.500 | 0.000 | 0.511 |
| Logistic regression | 0.492 ± 0.007 | 0.479 | 0.500 | 0.476 | 0.501 |
| Random forest | 0.494 ± 0.009 | 0.491 | 0.498 | 0.409 | 0.501 |
| Gradient boosting | 0.502 ± 0.008 | 0.498 | 0.497 | 0.453 | 0.499 |

### Hold-out test set

| model | test_roc_auc | auc 95% CI | test_average_precision | test_balanced_accuracy | test_f1 | test_accuracy |
|---|---|---|---|---|---|---|
| Baseline (class prior) | 0.500 | [0.500, 0.500] | 0.482 | 0.500 | 0.000 | 0.518 |
| Logistic regression | 0.500 | [0.470, 0.532] | 0.481 | 0.498 | 0.461 | 0.500 |
| Random forest | 0.515 | [0.486, 0.545] | 0.493 | 0.518 | 0.435 | 0.523 |
| Gradient boosting | 0.515 | [0.485, 0.546] | 0.496 | 0.506 | 0.442 | 0.509 |

### Permutation test (Gradient boosting)

Real-label CV ROC-AUC = **0.502**; with shuffled labels = 0.500 ± 0.011 (95th percentile 0.513); **p = 0.57**.
The real score is not distinguishable from what random labels produce.

![Model evaluation](figures/model/01_model_evaluation.png)
![Univariate screen](figures/model/03_univariate_screen.png)

### Univariate screen (training period)

| feature | statistic | value | p_value | significant_at_5pct_uncorrected | significant_after_bonferroni |
|---|---|---|---|---|---|
| log_offer_amount | ROC-AUC of the raw feature | 0.4966 | 0.669 | False | False |
| log_property_price | ROC-AUC of the raw feature | 0.5040 | 0.616 | False | False |
| log_offer_to_price_ratio | ROC-AUC of the raw feature | 0.4938 | 0.442 | False | False |
| days_since_property_created | ROC-AUC of the raw feature | 0.5056 | 0.485 | False | False |
| client_prior_offers | ROC-AUC of the raw feature | 0.4947 | 0.454 | False | False |
| property_prior_offers | ROC-AUC of the raw feature | 0.4985 | 0.832 | False | False |
| log_prior_repair_cost | ROC-AUC of the raw feature | 0.5027 | 0.679 | False | False |
| latest_appraisal_to_offer_ratio | ROC-AUC of the raw feature | 0.4981 | 0.864 | False | False |
| property_type | Cramér's V | 0.0152 | 0.991 | False | False |
| city | Cramér's V | 0.0718 | 0.183 | False | False |
| offer_month | Cramér's V | 0.0456 | 0.465 | False | False |
| offer_dow | Cramér's V | 0.0180 | 0.947 | False | False |
| latest_inspection_result | Cramér's V | 0.0173 | 0.669 | False | False |

0 of 13 features reach p < 0.05 uncorrected; 0 survive Bonferroni correction for 13 tests.

## 5. Limitations

* Weak or null results here describe **this dataset**: the fields available (price, type, city, dates, simple history) carry no usable information about the outcome. They say nothing about whether acceptance is predictable in real markets with richer data (buyer finance, days on market, competing offers, condition, price vs. comparable sales).
* Offers do not link to transactions and offer amounts are unrelated to property prices in this data, so the economic drivers of acceptance cannot appear in it.
* 6,038 offers were excluded because they lack a final decision; the model says nothing about them.
* The hold-out set holds 1,292 offers: AUC differences of about ±0.03 are within sampling noise.
* Saved model `models/offer_acceptance_experiment.joblib` is an **experiment artefact only** (metadata carries the warning). It is not a deployable scoring model.
