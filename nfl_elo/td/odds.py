"""Sportsbook anytime-TD odds: fetch (The Odds API), manual entry, de-vig, consensus.

Sources
-------
* The Odds API (https://the-odds-api.com): market ``player_anytime_td`` across US books.
  Uses the key in DEFAULT_API_KEY (or ODDS_API_KEY). Each game costs 1 credit per fetch (free tier: 500 credits/month),
  so odds are only fetched when you press the button, and are stored on disk.
* Manual entry: type the prices you see in your sportsbook app (also how D/ST odds get in).

De-vig
------
* Book offers both Yes and No for a player → normalize the two sides (exact).
* Yes-only (the norm for anytime TD) → divide the implied probability by (1 + margin), where the
  margin is that book's median two-way overround in the same pull, or a configurable default.
* Consensus fair probability = median across books. Best price = highest payout across books.
"""
from __future__ import annotations

import json
import os
import statistics
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from ..data.espn import TEAM_NAMES
from ..model.injuries import norm_name
from ..odds import american_to_prob
from ..snapshots import ET, kickoff_times

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
ODDS_STORE = DATA_DIR / "td_odds.json"
MANUAL_PATH = DATA_DIR / "td_manual_odds.json"
API = os.environ.get("ODDS_API_BASE", "https://api.the-odds-api.com/v4/sports/americanfootball_nfl")  # override for tests
MARKET = "player_anytime_td"
# our market name -> The Odds API market key
API_MARKETS = {"anytime": "player_anytime_td", "first": "player_1st_td", "2plus": "player_tds_over"}
KEY_TO_MARKET = {v: k for k, v in API_MARKETS.items()}
MARKET_LABELS = {"anytime": "Anytime TD", "first": "First TD", "2plus": "2+ TDs"}


# ---------------------------------------------------------------------------- API key
# The owner's The Odds API key (private repo). Set ODDS_API_KEY to use a different one.
DEFAULT_API_KEY = "3d2a8adc9e59117aa6b1ca5a98136ef1"


def get_api_key() -> str:
    return (os.environ.get("ODDS_API_KEY") or DEFAULT_API_KEY).strip()


# ---------------------------------------------------------------------------- parsing
def _dst_name(player: str | None) -> str | None:
    """Books list defenses as 'Chicago Bears D/ST' or 'Chicago Bears Defense'; the app uses 'CHI D/ST'."""
    if not player:
        return player
    for suffix in (" D/ST", " DST", " Defense", " Defense/Special Teams"):
        if player.endswith(suffix):
            abbr = TEAM_NAMES.get(player[: -len(suffix)].strip())
            if abbr:
                return f"{abbr} D/ST"
    return player


def parse_event_props(event: dict) -> list[dict]:
    """The Odds API event-odds payload -> rows (book, player, side, price)."""
    rows = []
    for bk in event.get("bookmakers", []):
        for mk in bk.get("markets", []):
            market = KEY_TO_MARKET.get(mk.get("key"))
            if market is None:
                continue
            for o in mk.get("outcomes", []):
                name, desc = o.get("name"), o.get("description")
                if market == "2plus" and o.get("point") is not None and abs(float(o["point"]) - 1.5) > 1e-9:
                    continue  # only the 2+ (over 1.5) line
                if name in ("Yes", "No", "Over", "Under"):
                    player, side = desc, "No" if name in ("No", "Under") else "Yes"
                else:  # some books put the player in `name` (and first-TD lists are just names)
                    player, side = name, "No" if (desc or "").lower() in ("no", "under") else "Yes"
                price = o.get("price")
                player = _dst_name(player)
                if player and price is not None:
                    rows.append({"book": bk.get("title") or bk.get("key"), "player": player,
                                 "side": side, "price": float(price), "market": market})
    return rows


# ---------------------------------------------------------------------------- fetch
def _abbr(full_name: str) -> str | None:
    return TEAM_NAMES.get(full_name)


class OddsAPIError(RuntimeError):
    """The Odds API refused the request (bad key, credits used up, ...)."""


HINTS = {401: "The key was rejected or this month's credits are used up. Check your key and usage at "
              "the-odds-api.com.",
         429: "Too many requests or out of credits. Wait a minute, or check your usage at the-odds-api.com.",
         422: "The request was rejected (unknown market or event)."}


USAGE = DATA_DIR / "odds_api_usage.json"


# ---------------------------------------------------------------------------- HTTP (with a curl fallback)
class _CurlResponse:
    """The bits of requests.Response the odds code uses, for responses fetched with curl."""

    def __init__(self, status_code: int, headers: dict, text: str):
        self.status_code, self.headers, self.text = status_code, headers, text

    def json(self):
        return json.loads(self.text)


_USE_CURL = False  # set after Python's own TLS fails once, so later calls skip the doomed attempt


def _curl_get(url: str, params: dict | None, timeout: float) -> _CurlResponse:
    import shutil
    import subprocess

    curl = shutil.which("curl")
    if not curl:
        raise RuntimeError("curl isn't installed")
    full = requests.Request("GET", url, params=params).prepare().url
    out = subprocess.run([curl, "-sS", "--max-time", str(int(timeout)), "-D", "-", full],
                         capture_output=True, timeout=timeout + 10)
    if out.returncode != 0:
        raise RuntimeError(f"curl failed: {out.stderr.decode(errors='replace').strip()}")
    raw = out.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")
    status, headers = 0, {}
    while raw.startswith("HTTP/"):  # skip proxy/100-continue blocks; keep the last header block
        head, _, raw = raw.partition("\n\n")
        lines = head.split("\n")
        status = int(lines[0].split()[1])
        headers = {k.strip().lower(): v.strip() for k, _, v in (ln.partition(":") for ln in lines[1:]) if k}
    return _CurlResponse(status, headers, raw)


def http_get(url: str, params: dict | None = None, timeout: float = 20):
    """requests.get, falling back to the system's curl when Python's TLS can't connect.

    Some Python installs (notably the one bundled with macOS) ship an old SSL library that
    api.the-odds-api.com rejects with a handshake failure, while curl on the same machine works.
    """
    global _USE_CURL
    if not _USE_CURL:
        try:
            return requests.get(url, params=params, timeout=timeout)
        except requests.exceptions.SSLError as e:
            try:
                r = _curl_get(url, params, timeout)
            except Exception as ce:
                raise requests.exceptions.SSLError(f"{e} (curl fallback also failed: {ce})") from e
            _USE_CURL = True
            return r
    return _curl_get(url, params, timeout)


def tls_info() -> str:
    import ssl
    import sys
    return f"Python {sys.version.split()[0]}, {ssl.OPENSSL_VERSION}" + (" (using curl)" if _USE_CURL else "")


def note_usage(headers) -> None:
    """Remember the latest credits-remaining figure The Odds API reported (shown on the odds page)."""
    rem = headers.get("x-requests-remaining")
    if rem is None:
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    USAGE.write_text(json.dumps({"remaining": rem, "used": headers.get("x-requests-used"),
                                 "at": datetime.now(ET).isoformat(timespec="minutes")}))


def explain_error(e: Exception) -> str:
    """Readable message + likely cause for a failed request (the raw text alone is rarely enough)."""
    msg = f"{type(e).__name__}: {e}"
    if isinstance(e, OddsAPIError):
        return str(e)
    text = str(e).upper()
    if "UNTRUSTED_ROOT" in text or "CURL: (60)" in text or "CERTIFICATE VERIFY FAILED" in text:
        hint = ("Something between this computer and api.the-odds-api.com is intercepting the connection and "
                "presenting its own certificate: usually antivirus HTTPS/web scanning, or a gambling-site filter on "
                "the router, internet account (e.g. Xfinity/Comcast Advanced Security) or parental controls. Allow "
                "api.the-odds-api.com there (or turn off HTTPS scanning), or try another network such as a phone "
                "hotspot to confirm.")
    elif isinstance(e, requests.exceptions.SSLError) and "HANDSHAKE" in text:
        hint = ("Your Python's SSL library is too old for api.the-odds-api.com (common with the Python that comes "
                "with macOS). The app retries with curl automatically; if that also failed, install a current Python "
                "from python.org and reinstall the requirements.")
    elif isinstance(e, requests.exceptions.SSLError):
        hint = ("Something on this computer or network is intercepting secure connections (often antivirus 'web "
                "shield'/HTTPS scanning, a work network or a VPN). Try another network or turn that scanning off.")
    elif isinstance(e, requests.exceptions.Timeout):
        hint = "The Odds API didn't answer in time. Try again in a minute."
    elif isinstance(e, requests.exceptions.ConnectionError):
        hint = ("This computer couldn't reach api.the-odds-api.com. A firewall, VPN, ad blocker or DNS filter "
                "(gambling-category blocking is common) may be blocking it; the website itself can still load.")
    else:
        hint = "This looks like a bug in the app. Please send this message along."
    return f"{msg} — {hint}"


def check_connection(api_key: str | None = None) -> dict:
    """Free call (the sports list doesn't count against the quota): is the key valid and the API reachable?"""
    api_key = api_key or get_api_key()
    base = API.rsplit("/", 1)[0]  # .../v4/sports
    try:
        r = http_get(f"{base}/", params={"apiKey": api_key}, timeout=20)
    except Exception as e:
        return {"ok": False, "message": f"{explain_error(e)} [{tls_info()}]"}
    if r.status_code != 200:
        return {"ok": False, "message": api_error(r)}
    note_usage(r.headers)
    nfl = any(sp.get("key") == "americanfootball_nfl" for sp in r.json())
    return {"ok": True, "message": f"Connected. Key accepted; credits left {r.headers.get('x-requests-remaining')}, "
                                   f"used this month {r.headers.get('x-requests-used')}"
                                   + ("." if nfl else "; NFL isn't in season on the API right now.")
                                   + f" [{tls_info()}]",
            "remaining": r.headers.get("x-requests-remaining"), "used": r.headers.get("x-requests-used")}


def last_usage() -> dict:
    try:
        return json.loads(USAGE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def api_error(resp) -> str:
    try:
        msg = resp.json().get("message")
    except Exception:
        msg = None
    return f"HTTP {resp.status_code}: {msg or resp.text[:200]}" + (f" {HINTS[resp.status_code]}"
                                                                    if resp.status_code in HINTS else "")


def list_events(api_key: str) -> tuple[dict, str | None]:
    """Upcoming NFL events keyed by (home abbr, away abbr). This call costs no credits."""
    r = http_get(f"{API}/events", params={"apiKey": api_key}, timeout=15)
    if r.status_code != 200:
        raise OddsAPIError(api_error(r))
    return ({(_abbr(e.get("home_team")), _abbr(e.get("away_team"))): e for e in r.json()},
            r.headers.get("x-requests-remaining"))


def fetch_props(api_key: str, games: pd.DataFrame, market_keys: list[str], parse, now: datetime | None = None):
    """Fetch the given prop markets for each game that hasn't kicked off.

    Returns ([(game_id, rows), ...], info). Games already started are skipped so their stored (pre-game) prices are never overwritten.
    """
    now = now or datetime.now(ET)
    started = dict(zip(games["game_id"], (kickoff_times(games) <= now).fillna(True)))
    events, remaining = list_events(api_key)
    out, info = [], {"fetched": 0, "with_props": 0, "skipped_started": 0, "not_listed": 0, "errors": [],
                     "credits_used": 0}
    for g in games.itertuples():
        if started.get(g.game_id, True):
            info["skipped_started"] += 1
            continue
        ev = events.get((g.home_team, g.away_team))
        if not ev:
            info["not_listed"] += 1
            continue
        resp = http_get(f"{API}/events/{ev['id']}/odds", timeout=20, params={
            "apiKey": api_key, "regions": "us", "markets": ",".join(market_keys), "oddsFormat": "american"})
        if resp.status_code != 200:
            err = api_error(resp)
            if resp.status_code in (401, 429):  # every other game would fail the same way
                raise OddsAPIError(err)
            info["errors"].append(f"{g.away_team} @ {g.home_team}: {err}")
            continue
        remaining = resp.headers.get("x-requests-remaining", remaining)
        note_usage(resp.headers)
        try:  # what this call actually cost (The Odds API bills unique markets returned × regions)
            info["credits_used"] += int(float(resp.headers.get("x-requests-last", 0)))
        except (TypeError, ValueError):
            pass
        rows = parse(resp.json())
        info["fetched"] += 1
        info["with_props"] += bool(rows)
        out.append((g.game_id, rows))
    info["credits_remaining"] = remaining
    info["fetched_at"] = now.isoformat(timespec="minutes")
    return out, info


def fetch_report(res: dict, what: str = "props") -> tuple[str, str]:
    """(level, message) summarizing a fetch for the UI."""
    parts = [f"Fetched {res['fetched']} game(s); {res['with_props']} had {what} posted."]
    if res["skipped_started"]:
        parts.append(f"{res['skipped_started']} already kicked off (prices are only pulled before kickoff).")
    if res["not_listed"]:
        parts.append(f"{res['not_listed']} not listed by The Odds API yet.")
    if res["errors"]:
        parts.append("Errors: " + "; ".join(res["errors"][:3]))
    if res["fetched"] and not res["with_props"]:
        parts.append(f"Books usually post {what} a few days before kickoff (often by Wednesday or Thursday).")
    used = res.get("credits_used")
    parts.append((f"Used {used} credit(s); " if used is not None else "") + f"credits left: {res['credits_remaining']}.")
    level = "success" if res["with_props"] else "warning"
    return level, " ".join(parts)


def fetch_week(api_key: str, games: pd.DataFrame, now: datetime | None = None,
               markets: tuple = ("anytime",)) -> dict:
    """Fetch TD props for this week's games that haven't kicked off. Returns an info dict."""
    got, info = fetch_props(api_key, games, [API_MARKETS[m] for m in markets], parse_event_props, now)
    store = load_store()
    for gid, new_rows in got:
        fetched_markets = {r["market"] for r in new_rows} | set(markets)
        kept = [r for r in store.get(gid, {}).get("rows", [])
                if r.get("market", "anytime") not in fetched_markets]  # keep other markets' earlier prices
        store[gid] = {"fetched_at": info["fetched_at"], "rows": kept + new_rows}
    save_store(store)
    return info


def load_store() -> dict:
    try:
        return json.loads(ODDS_STORE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_store(store: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ODDS_STORE.write_text(json.dumps(store))


# ---------------------------------------------------------------------------- manual
def load_manual() -> list[dict]:
    try:
        return json.loads(MANUAL_PATH.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_manual(rows: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MANUAL_PATH.write_text(json.dumps(rows, indent=1, default=str))


# ---------------------------------------------------------------------------- de-vig
def devig_rows(rows: pd.DataFrame, default_margin: float) -> pd.DataFrame:
    """Per (game, book, player) fair probability. Input columns: game_id, book, player, side, price."""
    if rows.empty:
        return pd.DataFrame(columns=["game_id", "book", "player", "yes", "no", "fair", "method"])
    w = rows.pivot_table(index=["game_id", "book", "player"], columns="side", values="price", aggfunc="first")
    w = w.reindex(columns=["Yes", "No"]).rename(columns={"Yes": "yes", "No": "no"}).reset_index()
    w["p_yes"] = w["yes"].map(american_to_prob)
    w["p_no"] = w["no"].map(lambda x: american_to_prob(x) if pd.notna(x) else None)
    two = w["p_yes"].notna() & w["p_no"].notna()
    w["overround"] = np.where(two, w["p_yes"].astype(float) + w["p_no"].astype(float) - 1, np.nan)
    book_margin = w[two].groupby("book")["overround"].median()
    book_n = w[two].groupby("book").size()

    fair, method = [], []
    for r in w.itertuples():
        if pd.isna(r.p_yes):
            fair.append(np.nan)
            method.append(None)
        elif pd.notna(r.overround):
            fair.append(r.p_yes / (r.p_yes + r.p_no))
            method.append("two-way")
        else:
            m = book_margin.get(r.book) if book_n.get(r.book, 0) >= 5 else None
            m = default_margin if m is None or pd.isna(m) else m
            fair.append(r.p_yes / (1 + m))
            method.append(f"yes-only, {m:.0%} margin")
    w["fair"], w["method"] = fair, method
    return w


def devig_first_td(rows: pd.DataFrame, default_margin: float) -> pd.DataFrame:
    """First-TD lists are one multi-way market: normalize each book's list to sum to 1.

    Books list most players plus "No Touchdown Scorer"; if a list is short (< 12 outcomes) we
    can't see the whole market, so fall back to a (larger) assumed margin.
    """
    out = []
    y = rows[rows["side"] == "Yes"]
    for (gid, book), d in y.groupby(["game_id", "book"]):
        d = d.copy()
        d["p"] = d["price"].map(american_to_prob)
        tot = d["p"].sum()
        if len(d) >= 12 and tot > 1:
            d["fair"], d["method"] = d["p"] / tot, f"normalized list ({tot - 1:.0%} margin)"
        else:
            m = max(default_margin, 0.25)
            d["fair"], d["method"] = d["p"] / (1 + m), f"partial list, {m:.0%} margin"
        out.append(d.rename(columns={"price": "yes"}).assign(no=np.nan))
    if not out:
        return pd.DataFrame(columns=["game_id", "book", "player", "yes", "no", "fair", "method"])
    return pd.concat(out, ignore_index=True)[["game_id", "book", "player", "yes", "no", "fair", "method"]]


def consensus(devigged: pd.DataFrame) -> pd.DataFrame:
    """One row per (game, player): median fair prob, best price and its book."""
    if devigged.empty:
        return pd.DataFrame(columns=["game_id", "player", "book_fair", "best_odds", "best_book", "n_books", "method"])
    out = []
    for (gid, player), d in devigged.dropna(subset=["yes"]).groupby(["game_id", "player"]):
        best = d.loc[d["yes"].idxmax()]
        out.append({"game_id": gid, "player": player,
                    "book_fair": statistics.median(d["fair"].dropna()) if d["fair"].notna().any() else np.nan,
                    "best_odds": best["yes"], "best_book": best["book"], "n_books": len(d),
                    "method": d["method"].mode().iat[0] if d["method"].notna().any() else None})
    return pd.DataFrame(out)


def odds_for_week(games: pd.DataFrame, season: int, week: int, default_margin: float,
                  market: str = "anytime") -> pd.DataFrame:
    """Stored API odds + manual odds for one market, de-vigged and consolidated."""
    store = load_store()
    rows = []
    for gid in games["game_id"]:
        for r in store.get(gid, {}).get("rows", []):
            if r.get("market", "anytime") == market:
                rows.append({"game_id": gid, **r})
    for m in load_manual():
        if int(m.get("season", 0)) != season or int(m.get("week", 0)) != week:
            continue
        if (m.get("market") or "anytime") != market:
            continue
        gid = m.get("game_id")
        if not gid:
            continue
        if pd.notna(m.get("yes_odds")):
            rows.append({"game_id": gid, "book": m.get("book") or "Manual", "player": m["player"],
                         "side": "Yes", "price": float(m["yes_odds"])})
        if m.get("no_odds") not in (None, "") and pd.notna(m.get("no_odds")):
            rows.append({"game_id": gid, "book": m.get("book") or "Manual", "player": m["player"],
                         "side": "No", "price": float(m["no_odds"])})
    df = pd.DataFrame(rows, columns=["game_id", "book", "player", "side", "price"])
    if market == "first":
        return consensus(devig_first_td(df, default_margin))
    return consensus(devig_rows(df, default_margin))


def _surname(key: str) -> str:
    parts = key.split()
    return parts[-1] if parts else ""


def link_names(book: pd.DataFrame, model_keys: pd.DataFrame) -> pd.Series:
    """Model ``name_key`` for each book row (both frames have game_id + name_key).

    Exact normalized name first. Otherwise the surname, when exactly one unmatched book name and exactly one
    model player in that game share it: books often use nicknames ("Tank Dell", "Cam Ward", "Hollywood Brown").
    """
    have = set(zip(model_keys["game_id"], model_keys["name_key"]))
    out = book["name_key"].copy()
    miss = [i for i, g, k in zip(book.index, book["game_id"], book["name_key"]) if (g, k) not in have]
    if not miss:
        return out
    m = model_keys.drop_duplicates(["game_id", "name_key"]).assign(sur=lambda d: d["name_key"].map(_surname))
    m = m[~m.duplicated(["game_id", "sur"], keep=False)].set_index(["game_id", "sur"])["name_key"]
    b = book.loc[miss].assign(sur=lambda d: d["name_key"].map(_surname))
    b = b[~b.duplicated(["game_id", "sur"], keep=False)]
    taken = set(zip(book["game_id"], book["name_key"]))
    for i, g, sur in zip(b.index, b["game_id"], b["sur"]):
        k = m.get((g, sur))
        if k is not None and (g, k) not in taken:  # don't steal a name the book already quotes exactly
            out.at[i] = k
    return out


def match_players(cons: pd.DataFrame, players: pd.DataFrame) -> pd.DataFrame:
    """Attach consensus odds to model rows by (game, normalized name). D/ST rows use 'TEAM D/ST'."""
    if cons.empty:
        return players.assign(book_fair=np.nan, best_odds=np.nan, best_book=None, n_books=0, method=None)
    p = players.copy()
    p["name_key"] = p["player"].map(norm_name)
    c = cons.copy()
    c["name_key"] = c["player"].map(norm_name)
    c["name_key"] = link_names(c, p)
    c = c.drop_duplicates(["game_id", "name_key"])
    return p.merge(c.drop(columns=["player"]), on=["game_id", "name_key"], how="left")


if __name__ == "__main__":  # python -m nfl_elo.td.odds  -> connection check (free, uses no credits)
    import traceback

    from ..data import sgo
    try:
        u = sgo.usage()
        print(f"SportsGameOdds: connected ({u['tier']} plan), {u['remaining']} of {u['cap']} monthly games left.")
    except Exception as e:
        print("SportsGameOdds:", explain_error(e))
    res = check_connection()
    print("The Odds API:", res["message"])
    if not res["ok"]:
        try:
            requests.get(f"{API.rsplit('/', 1)[0]}/", params={"apiKey": get_api_key()}, timeout=20)
        except Exception:
            traceback.print_exc()
