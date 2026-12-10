"""Uplift model for the men's email: who is most persuaded by it?

A two-model (T-learner) approach: one model predicts the chance of a visit if emailed,
another if not emailed. The difference is each customer's predicted uplift.
Models are trained on half of customers and evaluated on the other half, using a
Qini curve and uplift by decile. Repeated over 20 random splits for stability.
Writes analysis/uplift_results.json. Run after `dbt build`.
"""
import json
import duckdb
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

SEED = 2008
con = duckdb.connect("crm_email_experiment.duckdb", read_only=True)
df = con.execute("select * from stg_hillstrom__customers where arm in ('mens_email', 'control')").df()
df["treated"] = (df.arm == "mens_email").astype(int)

X = pd.get_dummies(
    df[["months_since_last_purchase", "spend_last_12m", "past_purchase_category",
        "customer_tenure", "area_type", "purchase_channel"]],
    columns=["past_purchase_category", "customer_tenure", "area_type", "purchase_channel"],
    dtype=float,
)
X["spend_last_12m"] = np.log1p(X["spend_last_12m"])


def fit_predict(train_idx, test_idx):
    preds = {}
    for t in (1, 0):
        rows = train_idx[df.treated.values[train_idx] == t]
        m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200,
                                           min_samples_leaf=200, random_state=SEED)
        m.fit(X.values[rows], df.visited.values[rows])
        preds[t] = m.predict_proba(X.values[test_idx])[:, 1]
    return preds[1] - preds[0]


def qini(test, score):
    """Cumulative incremental visits when targeting customers in order of predicted uplift."""
    order = np.argsort(-score)
    t = test.treated.values[order]
    y = test.visited.values[order]
    nt, nc = np.cumsum(t), np.cumsum(1 - t)
    yt, yc = np.cumsum(y * t), np.cumsum(y * (1 - t))
    with np.errstate(divide="ignore", invalid="ignore"):
        q = yt - np.where(nc > 0, yc * nt / nc, 0)
    frac = np.arange(1, len(order) + 1) / len(order)
    return frac, q


rng = np.random.default_rng(SEED)
coefs, top30_share, decile_runs, curve, profiles = [], [], [], None, []
for run in range(20):
    idx = rng.permutation(len(df)); half = len(df) // 2
    train_idx, test_idx = idx[:half], idx[half:]
    test = df.iloc[test_idx].reset_index(drop=True)
    score = fit_predict(train_idx, test_idx)
    frac, q = qini(test, score)
    total = q[-1]
    random_line = frac * total
    # Qini coefficient: area between the model curve and random targeting, as a share of total uplift
    coefs.append(float(np.trapezoid(q - random_line, frac) / total))
    top30_share.append(float(q[int(0.3 * len(q)) - 1] / total))
    # uplift by predicted decile (decile 1 = highest predicted uplift)
    test["score"] = score
    test["decile"] = pd.qcut(-test.score, 10, labels=False) + 1
    g = test.groupby(["decile", "treated"]).agg(visit=("visited", "mean"), rev=("spend", "mean")).unstack()
    decile_runs.append(pd.DataFrame({
        "visit_uplift": g[("visit", 1)] - g[("visit", 0)],
        "revenue_uplift": g[("rev", 1)] - g[("rev", 0)],
    }))
    top = test[test.decile == 1]; rest = test[test.decile > 1]
    profiles.append({
        "both_share_top": float((top.past_purchase_category == "both").mean()),
        "both_share_rest": float((rest.past_purchase_category == "both").mean()),
        "new_share_top": float((top.customer_tenure == "new").mean()),
        "new_share_rest": float((rest.customer_tenure == "new").mean()),
        "median_spend_top": float(top.spend_last_12m.median()),
        "median_spend_rest": float(rest.spend_last_12m.median()),
        "median_recency_top": float(top.months_since_last_purchase.median()),
        "median_recency_rest": float(rest.months_since_last_purchase.median()),
    })
    if run == 0:
        pts = np.linspace(0, 1, 51)
        curve = {"frac": pts.tolist(),
                 "model": [float(np.interp(p, np.r_[0, frac], np.r_[0, q]) / total) for p in pts],
                 "random": pts.tolist()}

dec = pd.concat(decile_runs).groupby(level=0).mean()
out = {
    "qini_coefficient_mean": float(np.mean(coefs)),
    "qini_coefficient_p10": float(np.percentile(coefs, 10)),
    "qini_coefficient_p90": float(np.percentile(coefs, 90)),
    "share_of_incremental_visits_top30_mean": float(np.mean(top30_share)),
    "share_of_incremental_visits_top30_p10": float(np.percentile(top30_share, 10)),
    "share_of_incremental_visits_top30_p90": float(np.percentile(top30_share, 90)),
    "deciles": dec.reset_index().to_dict(orient="records"),
    "top_decile_visit_uplift_p10": float(np.percentile([d.loc[1, "visit_uplift"] for d in decile_runs], 10)),
    "top_decile_visit_uplift_p90": float(np.percentile([d.loc[1, "visit_uplift"] for d in decile_runs], 90)),
    "rest_visit_uplift_mean": float(np.mean([d.loc[2:, "visit_uplift"].mean() for d in decile_runs])),
    "top_decile_profile": pd.DataFrame(profiles).mean().to_dict(),
    "curve_first_split": curve,
}
with open("analysis/uplift_results.json", "w") as f:
    json.dump(out, f, indent=2)
print(json.dumps({k: v for k, v in out.items() if k != "curve_first_split"}, indent=2))
