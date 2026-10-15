import pandas as pd

from nbabet.players import load_overrides, map_players
from nbabet.sgo.parse import norm_name

NBA = pd.DataFrame(
    [
        (203999, "Nikola Jokić", True),
        (1641705, "Victor Wembanyama", True),
        (1628991, "Jaren Jackson Jr.", True),
        (1, "Marcus Morris", False),
        (2, "Marcus Morris Sr.", True),
        (101, "Chris Johnson", True),
        (102, "Chris Johnson", True),
        (300, "Kevin Porter Jr.", True),
    ],
    columns=["nba_player_id", "full_name", "is_active"],
).assign(norm_name=lambda d: d["full_name"].map(norm_name))


def sgo(*rows):
    return pd.DataFrame(rows, columns=["sgo_player_id", "name", "team_id"])


def test_exact_accents_and_suffixes():
    m = map_players(
        sgo(
            ("NIKOLA_JOKIC_1_NBA", "Nikola Jokic", "DEN"),
            ("JAREN_JACKSON_1_NBA", "Jaren Jackson", "MEM"),
            ("VICTOR_WEMBANYAMA_1_NBA", "Victor Wembanyama", "SAS"),
        ),
        NBA,
    )
    assert list(m["nba_player_id"]) == [203999, 1628991, 1641705] and set(m["map_method"]) == {"name"}


def test_same_name_resolved_by_team_then_active():
    s = sgo(("CHRIS_JOHNSON_1_NBA", "Chris Johnson", "T_HOU"), ("MARCUS_MORRIS_1_NBA", "Marcus Morris", "T_CLE"))
    m = map_players(s, NBA, nba_teams={102: {"HOU"}, 101: {"UTA"}}, sgo_team_abbr={"T_HOU": "HOU", "T_CLE": "CLE"})
    assert m.loc[0, "nba_player_id"] == 102 and m.loc[0, "map_method"] == "name+team"
    assert m.loc[1, "nba_player_id"] == 2  # the active Marcus Morris


def test_override_wins_and_unmatched_left_blank(tmp_path):
    p = tmp_path / "o.csv"
    p.write_text("# comment\nsgo_player_id,nba_player_id,note\nKEVIN_PORTER_1_NBA,999,manual\n")
    ov = load_overrides(p)
    m = map_players(sgo(("KEVIN_PORTER_1_NBA", "Kevin Porter", "MIL"), ("NOBODY_1_NBA", "No Body", "MIL")), NBA, ov)
    assert m.loc[0, "nba_player_id"] == 999 and m.loc[0, "map_method"] == "override"
    assert pd.isna(m.loc[1, "nba_player_id"]) and m.loc[1, "map_method"] == "unmatched"


def test_initial_plus_team_fallback():
    m = map_players(
        sgo(("KJ_PORTER_1_NBA", "K.J. Porter", "T")), NBA, nba_teams={300: {"MIL"}}, sgo_team_abbr={"T": "MIL"}
    )
    assert m.loc[0, "nba_player_id"] == 300 and m.loc[0, "map_method"] == "initial+team"
