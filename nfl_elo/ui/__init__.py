"""Shared Streamlit helpers, split into data (loaders, week tables), design (look and feel) and sidebar (week picker,
settings, parlay slip). Everything is re-exported here, so pages keep using ``ui.<name>``."""
from .. import snapshots  # noqa: F401  (pages use ui.snapshots / ui.oddsapi)
from ..data import oddsapi  # noqa: F401
from .design import (  # noqa: F401
    odds_editor, split_week, BAD_COLOR, GLOBAL_CSS, GOOD_COLOR, MODEL_COLOR, MUTED_COLOR, NA, NEG_COLOR, ODDS_BOARD_CSS, POS_COLOR, STATUS_KIND, TEAM_COLORS, TEAM_PRIMARY, VEGAS_COLOR, WARN_COLOR, _ESPN_SLUG, _FMT, _ml, _odds, _shade, _spread, chip, compare_html, confidence, edge_chip, game_badges, game_header_html, inject_css, line_move_chip, logo_url, metric_cards, odds_board_html, page_header, pct, signed, status_chip, style_fig, styled, table, team_color, use_dash_for_blanks,
)
from .data import (  # noqa: F401
    INPUT_FILES, _build_model, best_prices, betting_week, data_version, fit_version, get_auto_injuries, get_efficiency, get_espn_lines, get_injuries, get_injury_history, get_keys, get_model, get_qb_games, get_schedule, get_snaps, injury_notes, inputs_stamp, line_moves, recent_values, refresh_data, spread_ml_board, week_table, week_weather,
)
from .sidebar import (  # noqa: F401
    TUNABLES, _slot, add_to_slip, data_status, init_sidebar, parlay_popover, season_week_picker, sidebar_config, slip, slip_prices, slip_sidebar, week_game_legs,
)
