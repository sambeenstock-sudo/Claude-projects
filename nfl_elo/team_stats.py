"""Season team stats from play-by-play and the schedule: efficiency, pace, 3rd down, red zone, ATS and O/U records."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .td import data as tdd


def season_table(sched: pd.DataFrame, season: int) -> pd.DataFrame:
    ts = tdd.teamstats_table(season)
    games = sched[(sched["season"] == season) & sched["completed"]]
    ts = ts[ts["game_id"].isin(games["game_id"])]
    if ts.empty:
        return pd.DataFrame()

    def agg(d: pd.DataFrame) -> pd.Series:
        third = d["third_conv"].sum() + d["third_fail"].sum()
        return pd.Series({
            "g": d["game_id"].nunique(), "plays": d["plays"].sum(), "epa": d["epa"].sum(), "success": d["success"].sum(),
            "yards": d["yards"].sum(), "third_pct": d["third_conv"].sum() / third if third else np.nan,
            "rz_trips": d["rz_trips"].sum(), "rz_tds": d["rz_tds"].sum(),
            "neutral_pass": d["neutral_pass"].sum() / max(d["neutral_plays"].sum(), 1),
            "sec_per_play": d["sec_sum"].sum() / max(d["sec_n"].sum(), 1),
        })

    off = ts.groupby("team").apply(agg, include_groups=False)
    de = ts.groupby("opp").apply(agg, include_groups=False)
    out = pd.DataFrame(index=off.index)
    out["Games"] = off["g"].astype(int)
    out["Off EPA/play"] = off["epa"] / off["plays"]
    out["Off success"] = off["success"] / off["plays"]
    out["Off yds/play"] = off["yards"] / off["plays"]
    out["Plays/game"] = off["plays"] / off["g"]
    out["Sec/play (neutral)"] = off["sec_per_play"]
    out["Pass rate (neutral)"] = off["neutral_pass"]
    out["3rd down %"] = off["third_pct"]
    out["Red zone TD %"] = off["rz_tds"] / off["rz_trips"].replace(0, np.nan)
    out["Def EPA/play"] = de["epa"] / de["plays"]
    out["Def success"] = de["success"] / de["plays"]
    out["Def 3rd down %"] = de["third_pct"]
    out["Def red zone TD %"] = de["rz_tds"] / de["rz_trips"].replace(0, np.nan)
    out["Net EPA/play"] = out["Off EPA/play"] - out["Def EPA/play"]

    pts = team_games(sched, season)
    rec = pts.groupby("team").agg(PF=("pf", "mean"), PA=("pa", "mean"), W=("win", "sum"), L=("loss", "sum"),
                                  T=("tie", "sum"), ats_w=("ats_w", "sum"), ats_l=("ats_l", "sum"),
                                  ats_p=("ats_p", "sum"), over=("over", "sum"), under=("under", "sum"))
    out = out.join(rec)
    out["Record"] = [f"{int(w)}-{int(l)}" + (f"-{int(t)}" if t else "") for w, l, t in zip(out["W"], out["L"], out["T"])]
    out["ATS"] = [f"{int(w)}-{int(l)}" + (f"-{int(p)}" if p else "") for w, l, p in
                  zip(out["ats_w"], out["ats_l"], out["ats_p"])]
    out["O/U"] = [f"{int(o)}-{int(u)}" for o, u in zip(out["over"], out["under"])]
    out = out.rename(columns={"PF": "Pts for/g", "PA": "Pts allowed/g"})
    return out.drop(columns=["W", "L", "T", "ats_w", "ats_l", "ats_p", "over", "under"]).reset_index().rename(
        columns={"index": "Team", "team": "Team"}).sort_values("Net EPA/play", ascending=False)


def team_games(sched: pd.DataFrame, season: int) -> pd.DataFrame:
    """One row per team-game: points for/against, win, ATS and O/U results (nflverse closing lines)."""
    g = sched[(sched["season"] == season) & sched["completed"]]
    rows = []
    for r in g.itertuples():
        for team, opp, pf, pa, home in ((r.home_team, r.away_team, r.home_score, r.away_score, True),
                                        (r.away_team, r.home_team, r.away_score, r.home_score, False)):
            # nflverse spread_line is positive when the home team is favored
            line = np.nan if pd.isna(r.spread_line) else (r.spread_line if home else -r.spread_line)
            cover = (pf - pa) - line if pd.notna(line) else np.nan
            total = pf + pa
            rows.append({"team": team, "opp": opp, "week": r.week, "gameday": r.gameday, "home": home, "pf": pf, "pa": pa,
                         "win": float(pf > pa), "loss": float(pf < pa), "tie": float(pf == pa),
                         "ats_w": float(cover > 0) if pd.notna(cover) else 0.0,
                         "ats_l": float(cover < 0) if pd.notna(cover) else 0.0,
                         "ats_p": float(cover == 0) if pd.notna(cover) else 0.0,
                         "over": float(total > r.total_line) if pd.notna(r.total_line) else 0.0,
                         "under": float(total < r.total_line) if pd.notna(r.total_line) else 0.0})
    return pd.DataFrame(rows)


def weekly_epa(season: int, team: str) -> pd.DataFrame:
    ts = tdd.teamstats_table(season)
    off = ts[ts["team"] == team][["week", "opp", "epa", "plays"]].assign(off=lambda d: d["epa"] / d["plays"])
    de = ts[ts["opp"] == team][["week", "epa", "plays"]].assign(de=lambda d: d["epa"] / d["plays"])
    return off[["week", "opp", "off"]].merge(de[["week", "de"]], on="week").sort_values("week")
