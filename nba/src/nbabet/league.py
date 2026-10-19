"""NBA conferences and divisions (NBA abbreviations, as in game_key)."""

DIVISIONS = {
    "Atlantic": ["BOS", "BKN", "NYK", "PHI", "TOR"],
    "Central": ["CHI", "CLE", "DET", "IND", "MIL"],
    "Southeast": ["ATL", "CHA", "MIA", "ORL", "WAS"],
    "Northwest": ["DEN", "MIN", "OKC", "POR", "UTA"],
    "Pacific": ["GSW", "LAC", "LAL", "PHX", "SAC"],
    "Southwest": ["DAL", "HOU", "MEM", "NOP", "SAS"],
}
EAST_DIVISIONS = ("Atlantic", "Central", "Southeast")
TEAMS = [t for ts in DIVISIONS.values() for t in ts]
DIV_OF = {t: d for d, ts in DIVISIONS.items() for t in ts}
CONF_OF = {t: ("East" if d in EAST_DIVISIONS else "West") for t, d in DIV_OF.items()}
ELO_PER_POINT = 28.0  # TeamConfig.elo_hca 60 Elo ~ 2.1 points of home court
