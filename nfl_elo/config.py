"""All tunable model constants in one place.

Every value is in Elo points unless noted. 25 Elo points ~= 1 point of spread.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

ELO_PER_POINT = 25.0


@dataclass(frozen=True)
class ModelConfig:
    # --- core Elo -----------------------------------------------------------
    mean_elo: float = 1505.0
    k: float = 22.0                    # K for the in-season "form" rating
    use_mov: bool = True               # margin-of-victory multiplier (538 style)

    # --- preseason prior ----------------------------------------------------
    regress_to_mean: float = 0.45        # share of last season's final rating pulled to the mean
    record_weight: float = 0.15        # how much of the prior comes from last season's win %
    record_regress_games: float = 8.0  # pseudo-games of .500 added to last season's record

    # --- prior vs. this season ---------------------------------------------
    # weight on the preseason prior = prior_games / (prior_games + games_played)
    prior_games: float = 2.0

    # --- home field / travel -----------------------------------------------
    hfa: float = 48.0                  # starting value; with hfa_rolling the model re-estimates it as it goes
    # Home edges have shrunk (≈2.5 pts in the 2000s, ≈1.5 since 2020). With hfa_rolling the home-field value is
    # a running average of what home teams actually gained over recent games (margin beyond the rating gap),
    # using only games already played, so it tracks the era without peeking at the future.
    hfa_rolling: bool = True
    hfa_halflife_games: float = 400.0  # ~1.5 seasons of games
    hfa_cap_mov: float = 24.0          # cap each game's margin so blowouts don't swing it
    travel_per_1000mi: float = 0.0     # per 1000 mi; 0: no gain on 2008-19 once home field is rolling

    # --- rest ---------------------------------------------------------------
    bye_bonus: float = 25.0            # coming off a bye (>= 13 days rest)
    short_week_penalty: float = 10.0   # <= 5 days rest
    rest_per_day: float = 2.0          # per day of rest advantage (capped at 3 days)

    # --- situational spots (Elo), fit on 2008-19: log loss 0.6191 -> 0.6186 (2020-25: 0.6217 -> 0.6206) ----------
    letdown_upset: float = 25.0        # off an upset win as a 7+ point underdog (those teams covered 44-48% next week)
    div_revenge: float = 25.0          # division rematch after losing the first meeting this season

    # --- quarterbacks -------------------------------------------------------
    qb_scale: float = 16.0             # Elo per QB EPA/game above the team's usual QB (fit on 2008-19)
    qb_ewma_games: float = 20.0        # memory of QB value (games)
    qb_prior_games: float = 6.0        # shrinkage of a QB with few games toward replacement
    team_qb_ewma_games: float = 16.0   # memory of the team's "usual" QB value

    # --- play-by-play efficiency (Elo points per EPA/play of net advantage) ---
    # Fit on 2008-2019: passing efficiency adds a little beyond Elo (holdout log loss 0.6285 -> 0.6280);
    # rushing efficiency adds nothing, so its weight is 0.
    eff_pass_w: float = 75.0
    eff_rush_w: float = 0.0

    # --- injuries -----------------------------------------------------------
    key_snap_share: float = 0.60       # snap share needed to count as a key player
    status_out: float = 1.0
    status_doubtful: float = 0.75
    status_questionable: float = 0.25
    # Fit on historical official injury reports (2016-2021, checked on 2022-2025): injuries are
    # worth ~3x the original hand-set position weights; holdout log loss 0.6280 -> 0.6265.
    injury_scale: float = 3.0          # global multiplier on non-QB injury penalties
    # fitted multipliers on each position unit's raw penalty (see model/injury_history.py)
    injury_unit_mult: dict = field(default_factory=lambda: {
        "OL": 1.0, "SKILL": 1.0, "FRONT": 1.0, "SECONDARY": 1.0, "ST": 1.0})
    non_qb_injury_cap: float = 90.0    # max total non-QB injury penalty per team
    qb_injury_min_penalty: float = 40.0  # floor when the starting QB is out

    position_weights: dict = field(default_factory=lambda: {
        # offense
        "T": 6.0, "G": 3.5, "C": 3.5, "OL": 4.0,
        "WR": 5.0, "TE": 3.5, "RB": 3.0, "FB": 1.0,
        # defense
        "DE": 5.5, "EDGE": 5.5, "OLB": 4.0, "DT": 3.5, "NT": 3.0, "DL": 4.0,
        "LB": 3.0, "ILB": 3.0, "MLB": 3.0,
        "CB": 5.0, "S": 3.5, "FS": 3.5, "SS": 3.5, "DB": 3.5,
        # special teams
        "K": 2.0, "P": 1.0, "LS": 0.5,
    })
    unit_caps: dict = field(default_factory=lambda: {
        "OL": 16.0, "SKILL": 14.0, "FRONT": 16.0, "SECONDARY": 14.0, "ST": 3.0,
    })

    # --- win prob -> spread -------------------------------------------------
    spread_sd: float = 13.5            # SD of NFL margin around the spread

    def status_mult(self, status: str | None) -> float:
        s = (status or "").strip().lower()
        if s.startswith(("out", "ir", "injured reserve", "pup", "suspended", "nfi")):
            return self.status_out
        if s.startswith("doubt"):
            return self.status_doubtful
        if s.startswith("quest"):
            return self.status_questionable
        return 0.0

    def key(self) -> tuple:
        """Hashable representation (for caching)."""
        d = asdict(self)
        d["position_weights"] = tuple(sorted(d["position_weights"].items()))
        d["unit_caps"] = tuple(sorted(d["unit_caps"].items()))
        d["injury_unit_mult"] = tuple(sorted(d["injury_unit_mult"].items()))
        return tuple(sorted(d.items()))


UNIT_OF_POSITION = {
    "T": "OL", "G": "OL", "C": "OL", "OL": "OL",
    "WR": "SKILL", "TE": "SKILL", "RB": "SKILL", "FB": "SKILL",
    "DE": "FRONT", "EDGE": "FRONT", "OLB": "FRONT", "DT": "FRONT", "NT": "FRONT", "DL": "FRONT",
    "LB": "FRONT", "ILB": "FRONT", "MLB": "FRONT",
    "CB": "SECONDARY", "S": "SECONDARY", "FS": "SECONDARY", "SS": "SECONDARY", "DB": "SECONDARY",
    "K": "ST", "P": "ST", "LS": "ST",
}
