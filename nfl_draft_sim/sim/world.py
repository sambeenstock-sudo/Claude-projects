"""One-stop loader that assembles all inputs and builds a DraftEngine."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from . import data_sources as ds
from .engine import DraftEngine, Settings
from .picks import build_picks
from .players import build_rosters
from .bios import load_bios
from .standings import Standings


@dataclass
class World:
    games: pd.DataFrame
    meta: pd.DataFrame
    board: pd.DataFrame
    rosters: pd.DataFrame
    pos_value: dict
    pick_trades: pd.DataFrame
    comp: pd.DataFrame
    status: dict
    qb_overrides: pd.DataFrame | None = None

    def standings(self) -> Standings:
        return Standings(self.games, self.meta)


def load_world(refresh: bool = True) -> World:
    games, s1 = ds.load_games(refresh)
    roster, s2 = ds.load_roster(refresh)
    depth, s3 = ds.load_depth(refresh)
    snaps, s4 = ds.load_snaps(refresh)
    qbs, s5 = ds.load_qb_stats(refresh)
    rosters = build_rosters(roster, depth, ds.load_expiring(), snaps, qbs, ds.load_rating_overrides())
    board = ds.load_big_board()
    bios, s6 = load_bios(board, refresh)
    board = board.join(bios, on="pid")
    return World(games=games, meta=ds.load_team_meta(), board=board, rosters=rosters,
                 pos_value=ds.load_positional_value(), pick_trades=ds.load_pick_trades(),
                 comp=ds.load_comp_picks(),
                 qb_overrides=ds.load_qb_overrides(),
                 status={"games": s1, "rosters": s2, "depth charts": s3, "snap counts": s4, "QB stats": s5,
                         "prospect bios (ESPN)": s6})


def new_engine(world: World, user_teams: list[str], settings: Settings, project_playoffs: bool = False,
               order: list[str] | None = None) -> DraftEngine:
    if order is None:
        order, _ = world.standings().draft_order(project_playoffs)
    picks = build_picks(order, world.pick_trades, world.comp)
    return DraftEngine(world.board, world.rosters.copy(), picks, world.meta, world.pos_value, user_teams, settings,
                       qb_overrides=world.qb_overrides)
