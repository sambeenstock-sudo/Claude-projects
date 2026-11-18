import pandas as pd

from leaguewinner.data.adp import parse_adp_text
from leaguewinner.data.ids import _insertions, initial_last, normalize_name

HEADER = '"Rank","Player","Team","Bye","POS","ESPN","Sleeper","CBS","NFL","RTSports","Fantrax","AVG"\n'


def test_parse_regular_and_malformed_rows():
    text = HEADER + "\n".join(
        [
            '"1","Le","","\'Veon Bell","","","RB1","","","","","1","1","1.5"',
            '"2","Todd Gurley","II","","RB2","1","","","","1","1","2.0"',
            '"11","dell Beckham Jr.","O","","WR3","10","","","","12","11","11.0"',
            '"112","Aaron Jones r.","MIN","10 S","RB41","146","","","","110","104","116.8"',
            '"245","Will","Tye","","TE29","","","","","","241","239.3"',
            '"59","Russell Wilson","NYG","11","QB5","","","","","68","40","59.8"',
            '"199","Green Bay Packers","DST","7","DST14","","","","","220","126","182.7"',
        ]
    )
    df = parse_adp_text(text, 2018)
    assert list(df["adp_name"]) == [
        "Le'Veon Bell", "Todd Gurley II", "dell Beckham Jr.", "Aaron Jones r.", "Will Tye",
        "Russell Wilson", "Green Bay Packers",
    ]
    assert list(df["stray"]) == ["", "", "O", "S", "", "", ""]
    assert list(df["pos"]) == ["RB", "RB", "WR", "RB", "TE", "QB", "DST"]
    assert list(df["pos_adp_rank"]) == [1, 2, 3, 41, 29, 5, 14]
    assert df.loc[0, "adp"] == 1.5
    assert df.loc[5, "adp_std"] == 14.0  # std of [68, 40]


def test_name_normalization():
    assert normalize_name("Amon-Ra St. Brown") == "amon ra st brown"
    assert normalize_name("Kenneth Walker III") == "kenneth walker"
    assert normalize_name("D.J. Moore") == normalize_name("DJ Moore")
    assert initial_last("mitch trubisky") == initial_last("mitchell trubisky")


def test_stray_letter_repair_candidates():
    assert "Odell Beckham Jr." in _insertions("dell Beckham Jr.", "O")
    assert "Greg Olsen" in _insertions("Greg lsen", "O")
    assert "O.J. Howard" in _insertions(".J. Howard", "O")
    assert "Aaron Jones Sr." in _insertions("Aaron Jones r.", "S")
