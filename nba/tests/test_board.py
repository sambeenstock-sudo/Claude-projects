"""Model vs Vegas verdicts for the Games page."""

import math
from types import SimpleNamespace

import pytest

from nbabet import board


def row(**kw):
    base = dict(
        game_key="2026-10-20_PHI_NYK", away="PHI", home="NYK", model_spread=-8.3, model_total=220.7,
        model_p_home=0.72, market_p_home=0.64, vegas_spread=-5.5, vegas_total=231.5, home_ml=-200.0, away_ml=165.0,
        p_home_cover=0.58, p_over=0.28,
    )  # fmt: skip
    return SimpleNamespace(**{**base, **kw})


def test_model_likes_the_home_favorite_more_than_vegas():
    v = board.verdict(row())
    sp = v["spread"]
    assert sp["side"] == "NYK" and sp["line"] == -5.5 and sp["gap"] == pytest.approx(2.8) and sp["kind"] == "lean"
    assert sp["cover"] == pytest.approx(0.58) and sp["bet"] == "NYK -5.5"
    assert v["agree"] and v["ref"] == "NYK"
    m, vg = v["rows"]
    assert m["spread"] == pytest.approx(-8.3) and vg["spread"] == -5.5 and vg["ml"] == -200.0
    assert v["diff"]["win"] == pytest.approx(0.08) and v["diff"]["spread"] == pytest.approx(2.8)


def test_model_likes_the_underdog_gets_the_points():
    v = board.verdict(row(model_spread=-1.0, p_home_cover=0.35, model_p_home=0.53))
    sp = v["spread"]
    assert sp["side"] == "PHI" and sp["line"] == 5.5 and sp["kind"] == "strong" and sp["bet"] == "PHI +5.5"
    assert sp["cover"] == pytest.approx(0.65)  # away side's chance is 1 - home cover


def test_small_gap_is_no_side_and_split_winner_is_flagged():
    v = board.verdict(row(model_spread=0.8, vegas_spread=1.0, model_p_home=0.47, market_p_home=0.53))
    assert v["spread"]["kind"] == "none" and v["agree"] is False and v["ref"] == "NYK"
    assert v["rows"][0]["pick"] == "PHI" and v["rows"][1]["pick"] == "NYK"
    assert v["items"][0][0] == "warn"


def test_totals_lean_under_when_model_is_well_below():
    t = board.verdict(row())["total"]
    assert t["side"] == "Under" and t["kind"] == "lean" and t["gap"] == pytest.approx(10.8)
    assert board.verdict(row(model_total=230.9))["total"]["kind"] == "none"


def test_no_vegas_line_yet():
    v = board.verdict(row(market_p_home=math.nan, vegas_spread=math.nan, vegas_total=math.nan, home_ml=math.nan,
                          away_ml=math.nan, p_home_cover=math.nan, p_over=math.nan))  # fmt: skip
    assert v["agree"] is None and v["spread"]["kind"] == "none" and v["ref"] == "NYK"
    assert "no Vegas line" in v["winner_text"] and v["spread"]["text"] == "No spread posted yet"


def test_line_formatting():
    assert board.fmt_line(-5.5) == "-5.5" and board.fmt_line(3) == "+3.0" and board.fmt_line(0) == "PK"
    assert board.fmt_odds(165) == "+165" and board.fmt_odds(math.nan) == "–"
