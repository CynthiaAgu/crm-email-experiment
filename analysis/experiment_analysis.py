"""Statistical analysis of the Hillstrom email experiment.

Reads the dbt-built DuckDB database and writes results to analysis/results.json.
Run after `dbt build`.
"""
import json
import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest, confint_proportions_2indep
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize

RNG = np.random.default_rng(2008)
con = duckdb.connect("crm_email_experiment.duckdb", read_only=True)
df = con.execute("select * from stg_hillstrom__customers").df()
arms = ["mens_email", "womens_email"]
ctrl = df[df.arm == "control"]
out = {}

# 1. Sample ratio mismatch: are the arms the expected equal split?
counts = df.arm.value_counts()
chi = stats.chisquare(counts.values)
out["srm"] = {"counts": counts.to_dict(), "p_value": chi.pvalue}

# 2. Covariate balance: standardised mean differences vs control
bal = {}
for col in ["months_since_last_purchase", "spend_last_12m"]:
    for a in arms:
        t = df[df.arm == a][col]
        smd = (t.mean() - ctrl[col].mean()) / np.sqrt((t.var() + ctrl[col].var()) / 2)
        bal[f"{col}|{a}"] = smd
out["balance_smd_max"] = max(abs(v) for v in bal.values())

# 3. Headline tests: visit and conversion (two-proportion z-test), revenue (Welch t-test + bootstrap CI)
def boot_ci(t, c, n=5000):
    diffs = np.empty(n)
    for i in range(n):
        diffs[i] = RNG.choice(t, len(t)).mean() - RNG.choice(c, len(c)).mean()
    return np.percentile(diffs, [2.5, 97.5])

rows = []
for a in arms:
    t = df[df.arm == a]
    for metric in ["visited", "converted"]:
        x = [t[metric].sum(), ctrl[metric].sum()]
        n = [len(t), len(ctrl)]
        z, p = proportions_ztest(x, n)
        lo, hi = confint_proportions_2indep(x[0], n[0], x[1], n[1], method="wald")
        rows.append({"arm": a, "metric": metric, "treated": t[metric].mean(), "control": ctrl[metric].mean(),
                     "abs_lift": t[metric].mean() - ctrl[metric].mean(),
                     "rel_lift": t[metric].mean() / ctrl[metric].mean() - 1, "ci_low": lo, "ci_high": hi, "p_value": p})
    tt = stats.ttest_ind(t.spend, ctrl.spend, equal_var=False)
    lo, hi = boot_ci(t.spend.values, ctrl.spend.values)
    rows.append({"arm": a, "metric": "revenue_per_customer", "treated": t.spend.mean(), "control": ctrl.spend.mean(),
                 "abs_lift": t.spend.mean() - ctrl.spend.mean(),
                 "rel_lift": t.spend.mean() / ctrl.spend.mean() - 1, "ci_low": lo, "ci_high": hi, "p_value": tt.pvalue})
res = pd.DataFrame(rows)
res["p_holm"] = multipletests(res.p_value, method="holm")[1]
out["headline"] = res.to_dict(orient="records")

# Men's vs women's email head to head on revenue
m, w = df[df.arm == "mens_email"].spend, df[df.arm == "womens_email"].spend
out["mens_vs_womens_revenue_p"] = stats.ttest_ind(m, w, equal_var=False).pvalue

# 4. Power: minimum detectable effect on conversion with ~21,300 per arm, and sample needed
power = NormalIndPower()
base = ctrl.converted.mean()
n_arm = len(ctrl)
# MDE: solve for effect size at 80% power, alpha 0.05
es = power.solve_power(nobs1=n_arm, alpha=0.05, power=0.8, ratio=1.0)
# convert Cohen's h back to a proportion
mde_p = np.sin(np.arcsin(np.sqrt(base)) + es / 2) ** 2
out["power"] = {"baseline_conversion": base, "n_per_arm": n_arm, "mde_conversion": mde_p,
                "mde_abs_pp": mde_p - base}
# sample needed to detect a 20% relative lift in conversion
h = proportion_effectsize(base * 1.2, base)
out["power"]["n_per_arm_for_20pct_lift"] = power.solve_power(effect_size=h, alpha=0.05, power=0.8, ratio=1.0)

# 5. Heterogeneous effects: does the women's email work for men's-only buyers? (interaction test)
seg = []
for a in arms:
    for cat in ["mens_only", "womens_only", "both"]:
        t = df[(df.arm == a) & (df.past_purchase_category == cat)]
        c = ctrl[ctrl.past_purchase_category == cat]
        tt = stats.ttest_ind(t.spend, c.spend, equal_var=False)
        x = [t.visited.sum(), c.visited.sum()]; n = [len(t), len(c)]
        z, pv = proportions_ztest(x, n)
        diff = t.spend.mean() - c.spend.mean()
        se = np.sqrt(t.spend.var() / len(t) + c.spend.var() / len(c))
        seg.append({"arm": a, "segment": cat, "n_treated": len(t), "visit_lift": t.visited.mean() - c.visited.mean(),
                    "visit_p": pv, "revenue_lift": diff, "revenue_ci_low": diff - 1.96 * se,
                    "revenue_ci_high": diff + 1.96 * se, "revenue_p": tt.pvalue})
out["by_past_purchase"] = seg

# 6. Targeting: does choosing an email per customer cell beat one email for everyone?
#    Cells = past purchase category x customer tenure. The policy is chosen on a random half
#    and evaluated on the other half; repeated over 200 random splits to show how stable it is.
df["cell"] = df.past_purchase_category + "|" + df.customer_tenure

def uplift(d, metric):
    g = d.groupby(["cell", "arm"])[metric].mean().unstack()
    return pd.DataFrame({a: g[a] - g["control"] for a in arms})

def evaluate(pol, d):
    share = d.cell.value_counts(normalize=True)
    up_r = uplift(d, "spend")
    return sum(share[c] * (up_r.loc[c, pol[c]] if pol[c] != "control" else 0.0) for c in share.index)

results = {"revenue_based": [], "visit_based": [], "mens_to_all": [], "womens_to_all": []}
for _ in range(200):
    idx = RNG.permutation(len(df)); half = len(df) // 2
    train, test = df.iloc[idx[:half]], df.iloc[idx[half:]]
    for key, metric in [("revenue_based", "spend"), ("visit_based", "visited")]:
        u = uplift(train, metric)
        pol = u.apply(lambda r: r.idxmax() if r.max() > 0 else "control", axis=1)
        results[key].append(evaluate(pol, test))
    cells = df.cell.unique()
    results["mens_to_all"].append(evaluate(pd.Series("mens_email", index=cells), test))
    results["womens_to_all"].append(evaluate(pd.Series("womens_email", index=cells), test))
summary = {k: {"mean": float(np.mean(v)), "p10": float(np.percentile(v, 10)), "p90": float(np.percentile(v, 90))}
           for k, v in results.items()}
beats = {k: float(np.mean(np.array(results[k]) > np.array(results["mens_to_all"]))) for k in ["revenue_based", "visit_based"]}
full_visit_policy = uplift(df, "visited").apply(lambda r: r.idxmax() if r.max() > 0 else "control", axis=1)
out["targeting"] = {"holdout_incremental_revenue_per_customer": summary,
                    "share_of_splits_beating_mens_to_all": beats,
                    "visit_policy_full_data": full_visit_policy.to_dict()}

with open("analysis/results.json", "w") as f:
    json.dump(out, f, indent=2, default=float)
print(json.dumps(out, indent=2, default=lambda v: round(float(v), 5)))
