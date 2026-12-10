"""Builds docs/index.html from analysis/results.json. Run after analysis/experiment_analysis.py."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent.parent
r = json.loads((root / "analysis/results.json").read_text())
u = json.loads((root / "analysis/uplift_results.json").read_text())

data = {
    "headline": r["headline"],
    "segments": r["by_past_purchase"],
    "targeting": r["targeting"]["holdout_incremental_revenue_per_customer"],
    "beats": r["targeting"]["share_of_splits_beating_mens_to_all"],
    "power": r["power"],
    "srm_p": r["srm"]["p_value"],
    "smd": r["balance_smd_max"],
    "mvw_p": r["mens_vs_womens_revenue_p"],
    "uplift": {k: v for k, v in u.items() if k != "curve_first_split"},
}

template = (root / "scripts/report_template.html").read_text()
html = template.replace("/*__DATA__*/null", json.dumps(data))
(root / "docs").mkdir(exist_ok=True)
(root / "docs/index.html").write_text(html)
print("wrote docs/index.html")
