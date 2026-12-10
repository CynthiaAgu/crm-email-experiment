# CRM email experiment: incrementality and targeting

**Live report:** https://cynthiaagu.github.io/crm-email-experiment/

An analysis of a randomised email experiment with 64,000 retail customers. It measures how much each email really added (incremental impact against a no-email control), tests whether the results are statistically sound, and checks whether targeting emails by customer segment beats a single email for everyone.

## Key findings

- **The men's email won on every measure.** Against control it lifted site visits from 10.6% to 18.3% (+72%), purchases from 0.57% to 1.25% (2.2×) and revenue by $0.77 per customer: about **$770 incremental revenue per 1,000 emails** (95% CI $480 to $1,060).
- **The women's email also worked, but less:** +4.5 points on visits, +0.31 points on purchases, +$0.42 revenue per customer. The men's email beat it head to head on revenue (p = 0.03).
- **The men's email lifted every customer group;** the women's email only clearly lifted women's-only buyers. For men's-only buyers its revenue lift was not significant (p = 0.17).
- **Segment targeting did not beat sending the men's email to everyone** on held-out customers. A per-segment policy beat it in only 24 to 31% of 200 random splits, because sparse revenue makes segment estimates noisy.
- **An uplift model found the 10% who respond most.** On held-out customers, its top decile's visits rose about 11 points when emailed, against about 7 for everyone else, with more than double the revenue lift. Below that group uplift is flat, so it is useful for prioritising follow-ups, not for excluding anyone.
- **Test design:** with about 21,300 customers per arm, the test could only detect a purchase lift of about 39% or more. A 20% lift would need about 74,800 customers per arm.

All six headline lifts are significant after Holm correction (p < 0.001 for all but the women's email revenue, p = 0.001).

## Method

| Step | What it does |
|---|---|
| Randomisation checks | Chi-square sample ratio test on arm sizes (p = 0.90) and standardised mean differences on recency and past spend (all under 0.01) |
| Headline tests | Two-proportion z-tests for visits and purchases; Welch t-test and a 5,000-sample bootstrap interval for revenue, which is zero for 99% of customers |
| Multiple testing | Holm correction across the six arm-by-metric tests |
| Segment uplift | Lift by past purchase category with 95% confidence intervals |
| Targeting | A per-segment policy is chosen on a random half and scored on the other half, repeated over 200 splits |
| Uplift model | Two gradient-boosted models (with and without email) predict each customer's uplift; scored by decile and Qini curve on held-out customers over 20 splits |
| Power | Minimum detectable effect at 80% power, and the sample needed for a 20% relative lift |

## Project structure

```
seeds/raw_hillstrom.csv                     Source data (64,000 rows)
models/staging/stg_hillstrom__customers.sql Cleaned customer records with an ID and clear labels
models/marts/fct_arm_results.sql            Results and lift by arm
models/marts/fct_segment_uplift.sql         Uplift by customer segment and email
tests/                                      Custom data tests (see below)
analysis/experiment_analysis.py             Statistical tests, power and targeting
analysis/uplift_model.py                    Uplift model and held-out evaluation
analysis/results.json                       Output of the analysis
scripts/build_report.py                     Builds docs/index.html from the results
docs/index.html                             The published report
```

## Data tests (19, all passing)

Unique and non-null customer IDs; accepted values for arm, visit, purchase and purchase category; purchases only after a visit and spend only from buyers; **no sample ratio mismatch** between arms; and the arm mart **reconciles** to customer-level totals.

## How to run

```bash
pip install dbt-duckdb scipy statsmodels scikit-learn pandas
dbt build --profiles-dir .
python analysis/experiment_analysis.py
python analysis/uplift_model.py
python scripts/build_report.py
```

## Data

Kevin Hillstrom, MineThatData E-Mail Analytics and Data Mining Challenge (March 2008). A public dataset of 64,000 customers who last purchased within twelve months, randomly assigned to a men's merchandise email, a women's merchandise email or no email, with visits, purchases and spend recorded over the following two weeks. Amounts are in US dollars.

## Limits

The data is a 2008 US retailer's experiment, not a live business, so the methods carry over but the numbers do not. Only two weeks of outcomes are recorded, and email costs are not included, so results are incremental revenue rather than profit.

## Note on AI use

I used AI tools as a coding assistant for parts of the SQL, Python and report layout. I designed the analysis, chose the methods and checks, and reviewed and verified every figure against the data.
