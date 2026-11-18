"""Ablation: original vs new features, fixed vs nested-tuned hyperparameters -> reports/ablation.csv."""
import warnings; warnings.filterwarnings("ignore")
import pandas as pd
import leaguewinner.model as M
from leaguewinner.backtest import summarize, tier_eval, walk_forward
from leaguewinner.pipeline import build_historical_dataset
ALL = list(M.FEATURES)
NEW = {"weight","height_in","forty","speed_score","vertical_jump","broad_jump","college_final_dominator",
       "college_best_dominator","college_final_rec_share","college_final_age","p1_snap_pct","team_pass_rate_p1",
       "team_implied_pts_wk1","hc_changed","depth_rank_t","adp_gap_to_teammate","teammate_ahead_missed_2y","teammate_ahead_p1_ppg"}
df = build_historical_dataset()
rows = []
for name, feats, tune in [("v1 features, fixed params", [f for f in ALL if f not in NEW], False),
                          ("v1 features, nested tuning", [f for f in ALL if f not in NEW], True),
                          ("all features, fixed params", ALL, False),
                          ("all features, nested tuning", ALL, True)]:
    M.FEATURES[:] = feats
    p, _, _ = walk_forward(df, list(range(2017, 2025)), tune=tune)
    s = summarize(p).set_index("method")
    t = tier_eval(p); t = t[t.tier == "all"].set_index("method")
    for m in ["model", "logit", "gbm", "reg (pts over slot)"]:
        rows.append({"variant": name, "component": m, "hits@3": s.loc[m, "hits@3"],
                     "mean_AP": round(s.loc[m, "mean_avg_precision"], 3), "tier_hits": t.loc[m, "hits"]})
M.FEATURES[:] = ALL
out = pd.DataFrame(rows)
print(out.to_string(index=False))
out.to_csv("reports/ablation.csv", index=False)
