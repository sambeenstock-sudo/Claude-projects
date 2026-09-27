"""Kickoff weather forecasts from Open-Meteo (free, no API key).

Only used for outdoor / open-roof games at the home team's stadium within the 16-day forecast
window. Neutral-site games (international) are skipped. Any failure returns no forecast and
the model simply applies no weather adjustment.
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd
import requests

from ..data.cache import cached_json
from ..data.nflverse import STADIUMS
from ..snapshots import ET, kickoff_times

URL = "https://api.open-meteo.com/v1/forecast"
OUTDOOR = {"outdoors", "open", "retractable", ""}


def parse_forecast(data: dict, kickoff: pd.Timestamp) -> dict | None:
    """Pick the forecast hour nearest kickoff. Times are local ET (we request that timezone)."""
    h = data.get("hourly") or {}
    times = h.get("time") or []
    if not times:
        return None
    ts = pd.to_datetime(times)
    target = kickoff.tz_convert(ET).tz_localize(None)
    i = int(abs(ts - target).argmin())
    if abs(ts[i] - target) > pd.Timedelta(hours=2):
        return None

    def get(k):
        v = h.get(k)
        return v[i] if v and i < len(v) else None

    return {"wind": get("wind_speed_10m"), "gusts": get("wind_gusts_10m"), "temp": get("temperature_2m"),
            "precip_prob": get("precipitation_probability"), "source": "Open-Meteo forecast"}


def fetch(lat: float, lon: float, day: str) -> dict:
    r = requests.get(URL, timeout=10, params={
        "latitude": lat, "longitude": lon, "start_date": day, "end_date": day, "timezone": "America/New_York",
        "hourly": "temperature_2m,wind_speed_10m,wind_gusts_10m,precipitation_probability",
        "temperature_unit": "fahrenheit", "wind_speed_unit": "mph"})
    r.raise_for_status()
    return r.json()


def forecasts(games: pd.DataFrame, now: datetime | None = None) -> dict[str, dict]:
    """game_id -> forecast for upcoming outdoor games (empty dict on any failure)."""
    now = now or datetime.now(ET)
    out = {}
    kicks = kickoff_times(games)
    for g, k in zip(games.itertuples(), kicks):
        if pd.isna(k) or k <= now or (k - now).days > 15 or bool(g.neutral):
            continue
        roof = g.roof.lower() if isinstance(getattr(g, "roof", None), str) else ""
        if roof not in OUTDOOR or g.home_team not in STADIUMS:
            continue
        lat, lon = STADIUMS[g.home_team]
        day = k.strftime("%Y-%m-%d")
        try:
            data = cached_json(f"wx_{g.home_team}_{day}", 3.0, lambda: fetch(lat, lon, day))
            fc = parse_forecast(data, k)
        except Exception:
            fc = None
        if fc:
            out[g.game_id] = fc
    return out
