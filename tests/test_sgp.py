import numpy as np
import pandas as pd
import pytest

from nfl_elo.td import sgp


def _players():
    return pd.DataFrame({"player_id": ["rb1", "rb2", "wr1", "orb", "owr"],
                         "team": ["A", "A", "A", "B", "B"],
                         "lam": [0.7, 0.3, 0.4, 0.6, 0.4]})


@pytest.fixture(scope="module")
def sim():
    return sgp.simulate_game(_players(), {"A": 2.6, "B": 2.2}, {"A": 0.13, "B": 0.12}, n_sims=40000, seed=1)


def test_simulation_marginals_and_first_td(sim):
    c = sim["counts"]
    assert (c[:, 0] >= 2).mean() <= (c[:, 0] >= 1).mean()
    firsts = [(sim["first"] == j).mean() for j in range(5)] + [(sim["first"] == -1).mean(), (sim["first"] == -2).mean()]
    assert sum(firsts) == pytest.approx(1.0)
    assert (sim["first"] == 0).mean() > (sim["first"] == 1).mean()  # bigger share -> more often first


def test_teammates_negative_opponents_positive(sim):
    L = lambda pid, team, pos: sgp.Leg("anytime", 0.4, pid, team, pos, pid)
    same_rb = sgp.joint_probability([L("rb1", "A", "RB"), L("rb2", "A", "RB")], sim)
    opp = sgp.joint_probability([L("rb1", "A", "RB"), L("orb", "B", "RB")], sim)
    assert same_rb["joint"] < same_rb["independent"]
    assert opp["joint"] > same_rb["joint"]


def test_impossible_and_implied_legs(sim):
    a = sgp.Leg("first", 0.2, "rb1", "A", "RB")
    b = sgp.Leg("first", 0.1, "orb", "B", "RB")
    assert sgp.joint_probability([a, b], sim)["joint"] == 0
    assert sgp.joint_probability([sgp.Leg("over", .5), sgp.Leg("under", .5)])["joint"] == 0
    assert sgp.joint_probability([sgp.Leg("win", .6, team="A"), sgp.Leg("win", .4, team="B")])["joint"] == 0
    # anytime is implied by 2+ on the same player
    two = sgp.Leg("2plus", 0.15, "rb1", "A", "RB")
    anyt = sgp.Leg("anytime", 0.5, "rb1", "A", "RB")
    assert sgp.joint_probability([two, anyt], sim)["joint"] == pytest.approx(0.15)


def test_game_leg_lifts():
    p = sgp.Leg("anytime", 0.4, "wr1", "A", "WR")
    over = sgp.joint_probability([p, sgp.Leg("over", 0.5)])
    under = sgp.joint_probability([p, sgp.Leg("under", 0.5)])
    win = sgp.joint_probability([p, sgp.Leg("win", 0.5, team="A")])
    lose = sgp.joint_probability([p, sgp.Leg("win", 0.5, team="B")])
    assert over["joint"] > 0.2 > under["joint"]
    assert win["joint"] > lose["joint"]


def test_joint_never_exceeds_smallest_leg():
    legs = [sgp.Leg("anytime", 0.05, "x", "A", "QB"), sgp.Leg("over", 0.9)]
    assert sgp.joint_probability(legs)["joint"] <= 0.05
