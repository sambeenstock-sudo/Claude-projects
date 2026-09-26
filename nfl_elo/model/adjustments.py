"""Situational Elo adjustments. All values are home-perspective Elo points."""
from __future__ import annotations

import math

from ..config import ModelConfig
from ..data.nflverse import STADIUMS


def haversine_miles(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


def home_field(neutral: bool, cfg: ModelConfig) -> float:
    return 0.0 if neutral else cfg.hfa


def travel(home: str, away: str, neutral: bool, cfg: ModelConfig) -> float:
    """Penalty on the away team proportional to distance travelled (home games only)."""
    if neutral or home not in STADIUMS or away not in STADIUMS:
        return 0.0
    miles = haversine_miles(STADIUMS[away], STADIUMS[home])
    return cfg.travel_per_1000mi * miles / 1000


def _rest_value(days: float | None, cfg: ModelConfig) -> float:
    if days is None or (isinstance(days, float) and math.isnan(days)):
        return 0.0
    if days >= 13:
        return cfg.bye_bonus
    if days <= 5:
        return -cfg.short_week_penalty
    return 0.0


def rest(home_rest: float | None, away_rest: float | None, cfg: ModelConfig) -> dict[str, float]:
    """Bye-week bonus, short-week penalty and a small capped per-day rest edge."""
    bye_short = _rest_value(home_rest, cfg) - _rest_value(away_rest, cfg)
    per_day = 0.0
    if home_rest is not None and away_rest is not None and not (
        math.isnan(home_rest) or math.isnan(away_rest)
    ):
        per_day = cfg.rest_per_day * max(-3.0, min(3.0, home_rest - away_rest))
    return {"rest_bye": bye_short, "rest_days": per_day}


def game_adjustments(home: str, away: str, neutral: bool, home_rest, away_rest,
                     cfg: ModelConfig) -> dict[str, float]:
    return {
        "hfa": home_field(neutral, cfg),
        "travel": travel(home, away, neutral, cfg),
        **rest(home_rest, away_rest, cfg),
    }
