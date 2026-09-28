"""Anytime-TD model.

Expected TDs for a player in a game (Poisson rate, λ):

    λ_team_off  = exp(b · [1, log implied points, log team TD form, log opponent TDs allowed])
    λ_rush/pass = λ_team_off × rush fraction (team tendency, opponent tendency, game script)
    λ_player    = λ_rush × Σ w_k · rushing opportunity share_k
                + λ_pass × Σ v_k · receiving opportunity share_k
                + return/other TD rate
    λ_player   ×= opponent-vs-position factor ^ γ
    P(anytime TD) = 1 − exp(−λ_player)

Opportunity shares are exponentially-weighted over the player's previous games and shrunk toward
the position average when he has few games. All weights are fit by maximum likelihood on past
seasons (non-negative, identity-link Poisson), so each has a direct interpretation.
Defense/special-teams TDs use a separate log-link Poisson on giveaway/takeaway tendencies.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar

from . import data as tdd

RUSH_FEATS = ["carries_i5_sh", "carries_i10_sh", "carries_rz_sh", "carries_sh", "rush_td_sh"]
REC_FEATS = ["targets_ez_sh", "targets_rz_sh", "targets_sh", "rec_td_sh"]
SHARE_FEATS = RUSH_FEATS + REC_FEATS
POS_GROUP = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE"}

FEATURE_LABELS = {
    "carries_i5_sh": "Goal-line carries (inside the 5)",
    "carries_i10_sh": "Inside-10 carries",
    "carries_rz_sh": "Red-zone carries (inside the 20)",
    "carries_sh": "Overall carry share",
    "rush_td_sh": "Share of team rushing TDs (history)",
    "targets_ez_sh": "End-zone targets",
    "targets_rz_sh": "Red-zone targets",
    "targets_sh": "Overall target share",
    "rec_td_sh": "Share of team receiving TDs (history)",
    "other_td": "Return / fumble-recovery TDs",
}


@dataclass
class TDConfig:
    player_halflife: float = 3.0     # games
    player_prior_games: float = 1.0  # shrinkage toward position mean
    team_halflife: float = 8.0
    team_prior_games: float = 4.0
    candidate_window: int = 4        # player must have touched the ball in one of the team's last N games
    questionable_play_prob: float = 0.85
    doubtful_play_prob: float = 0.25
    one_way_margin: float = 0.12     # assumed book margin on "Yes"-only anytime-TD prices


@dataclass
class TDFit:
    cfg: TDConfig
    league: dict = field(default_factory=dict)
    pos_prior: dict = field(default_factory=dict)
    team_coef: np.ndarray | None = None
    team_coef_noline: np.ndarray | None = None
    frac_coef: np.ndarray | None = None
    w_rush: np.ndarray | None = None
    w_rec: np.ndarray | None = None
    w_other: float = 1.0
    w_pos: np.ndarray | None = None
    gamma: float = 0.0
    calib: tuple = (0.0, 1.0)
    p2_scale: float = 1.0           # multi-TD games are a bit more common than Poisson says
    dst_coef: np.ndarray | None = None
    train_seasons: tuple = ()


# ----------------------------------------------------------------------------- helpers
def _game_order(schedule: pd.DataFrame) -> pd.DataFrame:
    s = schedule.sort_values(["gameday", "gametime", "game_id"]).reset_index(drop=True)
    s["order"] = np.arange(len(s))
    return s


def _team_games(schedule: pd.DataFrame) -> pd.DataFrame:
    """Two rows per scheduled game with Vegas implied points and margin."""
    s = _game_order(schedule)
    total = s["total_line"].fillna(44.0)
    margin = s["spread_line"].fillna(0.0)  # + = home favored
    home = pd.DataFrame({"game_id": s["game_id"], "season": s["season"], "week": s["week"], "order": s["order"],
                         "gameday": s["gameday"], "gametime": s["gametime"],
                         "team": s["home_team"], "opp": s["away_team"], "home": 1,
                         "implied_pts": (total + margin) / 2, "implied_margin": margin,
                         "has_line": s["total_line"].notna(), "completed": s["completed"]})
    away = home.copy()
    away["team"], away["opp"], away["home"] = s["away_team"], s["home_team"], 0
    away["implied_pts"], away["implied_margin"] = (total - margin) / 2, -margin
    return pd.concat([home, away], ignore_index=True)


def _ewm_state(df: pd.DataFrame, by: str, cols: list[str], halflife: float) -> pd.DataFrame:
    """EWMA of ``cols`` *including* each row (state after that game) + games counted."""
    cols = list(dict.fromkeys(cols))  # callers may repeat a column (several stats share one volume)
    df = df.sort_values([by, "order"])
    g = df.groupby(by, sort=False)
    out = df[[by, "order"]].copy()
    # one grouped (cythonized) EWM instead of a Python call per player: same numbers, ~20× faster
    e = g[cols].ewm(halflife=halflife, ignore_na=True).mean().reset_index(level=0, drop=True)
    out[cols] = e.reindex(out.index)[cols].values  # rows with a missing key stay NaN, as with transform
    out["n_games"] = g.cumcount() + 1
    return out


def _asof(target: pd.DataFrame, state: pd.DataFrame, by: str, suffix: str = "") -> pd.DataFrame:
    """Attach the latest state strictly before each target row's game."""
    t = target.sort_values("order")
    s = state.sort_values("order").rename(columns={"order": "state_order"})
    if suffix:
        s = s.rename(columns={c: f"{c}{suffix}" for c in s.columns if c not in (by, "state_order")})
    t = t.copy()
    t["_o"] = t["order"] - 0.5
    s["_o"] = s["state_order"].astype(float)
    m = pd.merge_asof(t.sort_values("_o"), s.sort_values("_o"), on="_o", by=by, direction="backward")
    return m.drop(columns=["_o"])


def _shrink(x, n, prior, k):
    x = np.where(np.isnan(x), prior, x)
    n = np.nan_to_num(n)
    return (n * x + k * prior) / (n + k)


# ----------------------------------------------------------------------------- team layer
def team_features(schedule, team_tbl, use_pos, cfg: TDConfig, league: dict | None = None):
    """Pre-game team context for every scheduled team-game (past and future)."""
    tg = _team_games(schedule)
    res = team_tbl.merge(tg[["game_id", "team", "order"]], on=["game_id", "team"], how="inner")
    res["takeaways"] = res.merge(
        team_tbl[["game_id", "team", "giveaways"]].rename(columns={"team": "opp", "giveaways": "tk"}),
        on=["game_id", "opp"], how="left")["tk"].values
    res["rush_frac"] = np.where(res["off_td"] > 0, res["rush_td"] / res["off_td"].replace(0, np.nan), np.nan)
    if league is None:
        league = {
            "off_td": float(res["off_td"].mean()), "rush_frac": float(res["rush_td"].sum() / res["off_td"].sum()),
            "giveaways": float(res["giveaways"].mean()), "dst_td": float(res["dst_td"].mean()),
            "implied_pts": float(tg.loc[tg["has_line"], "implied_pts"].mean()),
        }
    off = _ewm_state(res, "team", ["off_td", "rush_frac", "giveaways", "takeaways", "dst_td"], cfg.team_halflife)
    # Same stats from the defense's point of view (what it allows).
    d = res.rename(columns={"team": "_t", "opp": "team"})
    d = d.assign(allowed_td=d["off_td"], allowed_rush_frac=d["rush_frac"])
    dfn = _ewm_state(d, "team", ["allowed_td", "allowed_rush_frac"], cfg.team_halflife)

    # Positional TDs allowed by each defense.
    posd = use_pos.merge(team_tbl[["game_id", "team", "opp"]], on=["game_id", "team"], how="left")
    posd = posd.pivot_table(index=["game_id", "opp"], columns="pos_group", values="tds", aggfunc="sum", fill_value=0)
    posd = posd.reindex(columns=["QB", "RB", "WR", "TE"], fill_value=0).add_prefix("allow_").reset_index()
    posd = res[["game_id", "opp", "order"]].merge(posd, on=["game_id", "opp"], how="left").fillna(0)
    posd = posd.rename(columns={"opp": "team"})
    for g in ("QB", "RB", "WR", "TE"):
        league.setdefault(f"allow_{g}", float(posd[f"allow_{g}"].mean()))
    pst = _ewm_state(posd, "team", [f"allow_{g}" for g in ("QB", "RB", "WR", "TE")], cfg.team_halflife)

    k = cfg.team_prior_games
    x = _asof(tg, off, "team")
    x["team_off"] = _shrink(x["off_td"], x["n_games"], league["off_td"], k)
    x["team_rush_frac"] = _shrink(x["rush_frac"], x["n_games"], league["rush_frac"], k)
    x["team_giveaways"] = _shrink(x["giveaways"], x["n_games"], league["giveaways"], k)
    x["team_takeaways"] = _shrink(x["takeaways"], x["n_games"], league["giveaways"], k)
    x["team_dst"] = _shrink(x["dst_td"], x["n_games"], league["dst_td"], k)
    x = x.drop(columns=["off_td", "rush_frac", "giveaways", "takeaways", "dst_td", "n_games", "state_order"])

    o = tg[["game_id", "team", "opp", "order"]].rename(columns={"team": "_team", "opp": "team"})
    o = _asof(o, dfn, "team")
    o["opp_allowed"] = _shrink(o["allowed_td"], o["n_games"], league["off_td"], k)
    o["opp_allowed_rush_frac"] = _shrink(o["allowed_rush_frac"], o["n_games"], league["rush_frac"], k)
    o = _asof(o.drop(columns=["n_games", "state_order"]), pst, "team")
    for g in ("QB", "RB", "WR", "TE"):
        o[f"opp_pos_{g}"] = _shrink(o[f"allow_{g}"], o["n_games"], league[f"allow_{g}"], k) / league[f"allow_{g}"]
    o = o.rename(columns={"team": "opp", "_team": "team"})[
        ["game_id", "team", "opp_allowed", "opp_allowed_rush_frac"] + [f"opp_pos_{g}" for g in ("QB", "RB", "WR", "TE")]]
    x = x.merge(o, on=["game_id", "team"], how="left")

    # opponent giveaways (for defense TDs)
    og = x[["game_id", "team", "team_giveaways"]].rename(columns={"team": "opp", "team_giveaways": "opp_giveaways"})
    x = x.merge(og, on=["game_id", "opp"], how="left")
    x["opp_giveaways"] = x["opp_giveaways"].fillna(league["giveaways"])
    return x, league


def _team_design(x, league):
    return np.column_stack([
        np.ones(len(x)),
        np.log(np.clip(x["implied_pts"], 3, None) / league["implied_pts"]),
        np.log(x["team_off"] / league["off_td"]),
        np.log(x["opp_allowed"] / league["off_td"]),
    ])


def _frac_design(x, league):
    return np.column_stack([
        np.ones(len(x)),
        x["team_rush_frac"] - league["rush_frac"],
        x["implied_margin"] / 7.0,
    ])


def _dst_design(x, league):
    return np.column_stack([
        np.ones(len(x)),
        np.log(x["opp_giveaways"] / league["giveaways"]),
        np.log(x["team_takeaways"] / league["giveaways"]),
        np.log(x["team_dst"] / league["dst_td"]),
        x["implied_margin"] / 7.0,
    ])


def _poisson_log_fit(X, y):
    def nll(b):
        eta = X @ b
        return float(np.sum(np.exp(eta) - y * eta))

    def grad(b):
        return X.T @ (np.exp(X @ b) - y)

    b0 = np.zeros(X.shape[1])
    b0[0] = np.log(max(y.mean(), 1e-3))
    return minimize(nll, b0, jac=grad, method="L-BFGS-B").x


def team_rates(x, fit: TDFit) -> pd.DataFrame:
    x = x.copy()
    X = _team_design(x, fit.league)
    Xn = X.copy()
    Xn[:, 1] = 0.0
    x["lam_off"] = np.where(x["has_line"].astype(bool), np.exp(X @ fit.team_coef), np.exp(Xn @ fit.team_coef_noline))
    x["rush_frac_hat"] = np.clip(_frac_design(x, fit.league) @ fit.frac_coef, 0.1, 0.8)
    x["lam_rush"] = x["lam_off"] * x["rush_frac_hat"]
    x["lam_pass"] = x["lam_off"] * (1 - x["rush_frac_hat"])
    x["lam_dst"] = np.exp(_dst_design(x, fit.league) @ fit.dst_coef)
    x["p_dst"] = 1 - np.exp(-x["lam_dst"])
    return x


# ----------------------------------------------------------------------------- player layer
def player_positions() -> pd.DataFrame:
    pl = tdd.load_players()
    pl = pl[pl["position"].isin(tdd.POSITIONS)].drop_duplicates("gsis_id")
    return pl.rename(columns={"gsis_id": "player_id", "display_name": "player"})[
        ["player_id", "player", "position", "headshot"]]


def player_frame(schedule, use, team_tbl, cfg: TDConfig):
    """Candidate player-games with pre-game features (past + future games)."""
    pos = player_positions()
    tg = _team_games(schedule)
    u = tdd.add_shares(use, team_tbl).merge(pos, on="player_id", how="inner")
    u["pos_group"] = u["position"].map(POS_GROUP)
    u = u.merge(tg[["game_id", "team", "order"]], on=["game_id", "team"], how="inner")

    state = _ewm_state(u.assign(other_td_rate=u["other_td"], tds_rate=u["tds"]), "player_id",
                       SHARE_FEATS + ["other_td_rate", "tds_rate"], cfg.player_halflife)

    # Candidates: touched the ball for this team in one of its previous N games.
    tg = tg.sort_values(["team", "order"])
    tg["tidx"] = tg.groupby("team").cumcount()
    ui = u[["team", "order", "player_id"]].merge(tg[["team", "order", "tidx"]], on=["team", "order"])
    cand = pd.concat([ui.assign(tidx=ui["tidx"] + k) for k in range(1, cfg.candidate_window + 1)])
    cand = cand[["team", "tidx", "player_id"]].drop_duplicates()
    cand = cand.merge(tg[["team", "tidx", "game_id", "order", "season", "week", "opp", "completed"]],
                      on=["team", "tidx"]).drop(columns="tidx")
    # A player who has since switched teams is only a candidate for his latest team.
    last_team = u.sort_values("order").groupby("player_id").tail(1)[["player_id", "team", "order"]]
    cand = cand.merge(last_team.rename(columns={"team": "latest_team", "order": "latest_order"}), on="player_id")
    cand = cand[(cand["team"] == cand["latest_team"]) | (cand["order"] <= cand["latest_order"])]

    x = attach_player_state(cand.drop(columns=["latest_team", "latest_order"]), state, pos)
    outcome = u[["game_id", "player_id", "tds", "rush_td", "rec_td", "other_td"]]
    x = x.merge(outcome, on=["game_id", "player_id"], how="left")
    for c in ("tds", "rush_td", "rec_td", "other_td"):
        x[c] = x[c].fillna(0)
    return x, state


def attach_player_state(cand, state, pos):
    """cand: rows with player_id, team, game_id, order, season, week, opp, completed."""
    x = _asof(cand, state, "player_id").merge(pos, on="player_id", how="left")
    x["pos_group"] = x["position"].map(POS_GROUP)
    return x.drop(columns=["state_order"])


def _shrunk_shares(x, fit: TDFit):
    x = x.copy()
    for f in SHARE_FEATS + ["other_td_rate"]:
        prior = x["pos_group"].map(lambda g, f=f: fit.pos_prior.get(g, {}).get(f, 0.0))
        x[f] = _shrink(x[f].astype(float).values, x["n_games"].values, prior.values, fit.cfg.player_prior_games)
    return x


GROUPS = ("QB", "RB", "WR", "TE")


def _player_design(x):
    R = x[RUSH_FEATS].values * x["lam_rush"].values[:, None]
    P = x[REC_FEATS].values * x["lam_pass"].values[:, None]
    O = x[["other_td_rate"]].values
    # Position baseline: TD equity a role carries beyond its measured shares (e.g. QB sneaks).
    B = np.column_stack([(x["pos_group"] == g).values * x["lam_off"].values for g in GROUPS])
    return np.hstack([R, P, O, B])


def _identity_poisson_fit(X, y):
    def nll(w):
        lam = X @ w + 1e-6
        return float(np.sum(lam - y * np.log(lam)))

    def grad(w):
        lam = X @ w + 1e-6
        return X.T @ (1 - y / lam)

    w0 = np.full(X.shape[1], 0.3)
    return minimize(nll, w0, jac=grad, method="L-BFGS-B", bounds=[(0, None)] * X.shape[1]).x


def matchup_factor(x) -> np.ndarray:
    col = "opp_pos_" + x["pos_group"].astype(str)
    vals = np.ones(len(x))
    for g in ("QB", "RB", "WR", "TE"):
        m = (col == f"opp_pos_{g}").values
        vals[m] = x.loc[m, f"opp_pos_{g}"].fillna(1.0).values
    return vals


PARTS = ("lam_rush_part", "lam_rec_part", "lam_other_part", "lam_pos_part")


def player_rates(x, fit: TDFit) -> pd.DataFrame:
    """Adds λ components, matchup factor and probability. Expects team rates already merged."""
    x = _shrunk_shares(x, fit)
    nr, npass = len(RUSH_FEATS), len(REC_FEATS)
    x["lam_rush_part"] = (x[RUSH_FEATS].values * fit.w_rush).sum(axis=1) * x["lam_rush"]
    x["lam_rec_part"] = (x[REC_FEATS].values * fit.w_rec).sum(axis=1) * x["lam_pass"]
    x["lam_other_part"] = x["other_td_rate"] * fit.w_other
    x["lam_pos_part"] = sum((x["pos_group"] == g).values * wg for g, wg in zip(GROUPS, fit.w_pos)) * x["lam_off"]
    x["matchup"] = matchup_factor(x) ** fit.gamma
    for part in PARTS:
        x[part] = x[part] * x["matchup"]
    x["lam"] = x[list(PARTS)].sum(axis=1)
    x["p_raw"] = 1 - np.exp(-x["lam"])
    x["p_td"] = calibrate(x["p_raw"].values, fit)
    assert nr + npass == len(SHARE_FEATS)
    return x


# ----------------------------------------------------------------------------- fitting
def build_frames(schedule, cfg: TDConfig, league=None):
    use, team_tbl = tdd.load_all()
    pos = player_positions()
    use_pos = use.merge(pos[["player_id", "position"]], on="player_id", how="inner")
    use_pos["pos_group"] = use_pos["position"].map(POS_GROUP)
    tx, league = team_features(schedule, team_tbl, use_pos, cfg, league)
    tx = tx.merge(team_tbl[["game_id", "team", "off_td", "rush_td", "pass_td", "dst_td"]],
                  on=["game_id", "team"], how="left")
    px, state = player_frame(schedule, use, team_tbl, cfg)
    return {"tx": tx, "px": px, "league": league, "team_tbl": team_tbl, "state": state}


def fit_model(schedule, train_seasons, cfg: TDConfig | None = None, frames=None) -> tuple[TDFit, tuple]:
    cfg = cfg or TDConfig()
    frames = frames or build_frames(schedule, cfg)
    tx, px, league = frames["tx"], frames["px"], frames["league"]
    fit = TDFit(cfg=cfg, league=league, train_seasons=tuple(train_seasons))

    tr = tx[tx["season"].isin(train_seasons) & tx["off_td"].notna()]
    fit.team_coef = _poisson_log_fit(_team_design(tr, league), tr["off_td"].values)
    # Fallback for games without a Vegas line: team form + opponent defense only.
    Xn = _team_design(tr, league)
    Xn[:, 1] = 0.0
    fit.team_coef_noline = _poisson_log_fit(Xn, tr["off_td"].values)
    fr = tr[tr["off_td"] > 0]
    Xf = _frac_design(fr, league)
    wts = fr["off_td"].values
    yf = (fr["rush_td"] / fr["off_td"]).values
    fit.frac_coef = np.linalg.lstsq(Xf * np.sqrt(wts)[:, None], yf * np.sqrt(wts), rcond=None)[0]
    fit.dst_coef = _poisson_log_fit(_dst_design(tr, league), tr["dst_td"].values)

    pxx = _with_team_rates(px, team_rates(tx, fit))
    ptr = pxx[pxx["season"].isin(train_seasons)]
    ptr = ptr.merge(_played(), on=["game_id", "player_id"], how="inner")  # known inactives excluded
    fit.pos_prior = {g: {f: float(d[f].mean()) for f in SHARE_FEATS + ["other_td_rate"]}
                     for g, d in ptr.groupby("pos_group")}
    ptr = _shrunk_shares(ptr, fit)
    X = _player_design(ptr)
    y = ptr["tds"].values
    w = _identity_poisson_fit(X, y)
    nr, nc = len(RUSH_FEATS), len(REC_FEATS)
    fit.w_rush, fit.w_rec = w[:nr], w[nr:nr + nc]
    fit.w_other, fit.w_pos = float(w[nr + nc]), w[nr + nc + 1:]

    lam0 = X @ w + 1e-6
    mf = matchup_factor(ptr)

    def nll(gm):
        lam = lam0 * mf ** gm
        return float(np.sum(lam - y * np.log(lam)))

    fit.gamma = float(minimize_scalar(nll, bounds=(0, 1.5), method="bounded").x)

    # Calibration: p = sigmoid(a + b·logit(1 − e^−λ)), fit on the training games.
    z = _logit(1 - np.exp(-lam0 * mf ** fit.gamma))
    yb = (y > 0).astype(float)

    def cal_nll(ab):
        q = np.clip(1 / (1 + np.exp(-(ab[0] + ab[1] * z))), 1e-9, 1 - 1e-9)
        return float(-np.sum(yb * np.log(q) + (1 - yb) * np.log(1 - q)))

    fit.calib = tuple(minimize(cal_nll, [0.0, 1.0], method="Nelder-Mead").x)
    p_cal = calibrate(1 - np.exp(-lam0 * mf ** fit.gamma), fit)
    pred2 = two_plus(p_cal, 1.0).sum()
    fit.p2_scale = float((y >= 2).sum() / pred2) if pred2 > 0 else 1.0
    return fit, frames


def lam_from_p(p):
    """Expected TDs implied by a (calibrated) probability of at least one."""
    return -np.log(1 - np.clip(p, 1e-9, 0.999))


def two_plus(p_one, scale: float = 1.0):
    """P(2+ TDs) given P(1+), Poisson with a fitted overdispersion scale."""
    lam = lam_from_p(p_one)
    return np.clip(scale * (1 - np.exp(-lam) * (1 + lam)), 0, np.asarray(p_one))


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def calibrate(p_raw, fit: TDFit):
    a, b = fit.calib
    return 1 / (1 + np.exp(-(a + b * _logit(p_raw))))


def _played() -> pd.DataFrame:
    return tdd.load_played()[["game_id", "player_id"]].drop_duplicates()


TEAM_RATE_COLS = ["lam_off", "lam_rush", "lam_pass", "rush_frac_hat", "implied_pts", "implied_margin",
                  "has_line", "team_off", "opp_allowed", "line_source"] + [f"opp_pos_{g}" for g in ("QB", "RB", "WR", "TE")]


def _with_team_rates(px, trx):
    cols = [c for c in TEAM_RATE_COLS if c in trx]
    return px.merge(trx[["game_id", "team"] + cols], on=["game_id", "team"], how="left")


def score_frame(fit: TDFit, frames) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Player and team predictions for every candidate player-game in ``frames``."""
    tx, px = frames["tx"], frames["px"]
    trx = team_rates(tx, fit)
    p = player_rates(_with_team_rates(px, trx), fit)
    return p, trx
