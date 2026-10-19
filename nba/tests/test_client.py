import json

import pytest

from nbabet.sgo.client import Budget, BudgetExceeded, SGOClient, SGOError, objects_logged, remaining_objects


class Resp:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self._body, self.headers, self.text = status, body or {}, headers or {}, json.dumps(body)

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append((url, dict(params or {}), headers))
        return self.responses.pop(0)


def client(settings, responses):
    return SGOClient(settings, session=FakeSession(responses))


def test_auth_header_retry_and_object_count(tmp_settings, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    c = client(
        tmp_settings, [Resp(429, {}, {"Retry-After": "1"}), Resp(503), Resp(200, {"success": True, "data": [{}, {}]})]
    )
    b = Budget(10)
    body = c.get("/events", {"leagueID": "NBA", "limit": 2}, budget=b)
    assert len(body["data"]) == 2 and b.used == 2 and b.requests == 1
    assert c.session.calls[0][2] == {"x-api-key": "test-key"} and len(c.session.calls) == 3


def test_client_errors_fail_fast(tmp_settings):
    c = client(tmp_settings, [Resp(401, {"success": False, "error": "bad key"})])
    with pytest.raises(SGOError, match="bad key"):
        c.get("/events", {})


def test_cache_and_budget(tmp_settings):
    c = client(tmp_settings, [Resp(200, {"success": True, "data": [{"eventID": "a"}]})])
    p = {"leagueID": "NBA", "finalized": "true", "limit": 1}
    c.get("/events", p)
    again = c.get("/events", p, use_cache=True)  # served from disk, no second request
    assert again["data"][0]["eventID"] == "a" and len(c.session.calls) == 1
    with pytest.raises(BudgetExceeded):
        c.get("/events", {"limit": 50}, budget=Budget(10))


def test_pagination_follows_cursor(tmp_settings):
    c = client(
        tmp_settings,
        [
            Resp(200, {"success": True, "data": [{"i": 1}], "nextCursor": "c1"}),
            Resp(200, {"success": True, "data": [{"i": 2}], "nextCursor": "c2"}),
            Resp(200, {"success": True, "data": []}),
        ],
    )
    items = list(c.paginate("/events", {"leagueID": "NBA", "limit": 1}))
    assert [x["i"] for x in items] == [1, 2]
    assert [call[1].get("cursor") for call in c.session.calls] == [None, "c1", "c2"]
    assert "nextCursor" not in c.session.calls[1][1]


def test_missing_key(tmp_settings, monkeypatch):
    monkeypatch.delenv("SPORTSGAMEODDS_API_KEY")
    from nbabet.config import settings

    with pytest.raises(SGOError, match="SPORTSGAMEODDS_API_KEY"):
        SGOClient(settings(), session=FakeSession([])).get("/events", {})


def test_usage_helpers(tmp_settings):
    assert remaining_objects({"rateLimits": {"per-month": {"max-entities": 2500, "current-entities": 166}}}) == 2334
    assert objects_logged(tmp_settings) == 0


def test_paging_respects_budget(tmp_settings):
    c = client(
        tmp_settings,
        [Resp(200, {"success": True, "data": [{"i": 1}, {"i": 2}, {"i": 3}], "nextCursor": "c1"})],
    )
    items = list(c.paginate("/events", {"leagueID": "NBA", "limit": 50}, budget=Budget(4)))
    assert len(items) == 3  # stops before a page that could exceed 4 objects
    assert c.session.calls[0][1]["limit"] == 4  # page size capped at the budget
