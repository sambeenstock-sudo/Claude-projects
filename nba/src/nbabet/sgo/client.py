"""SportsGameOdds HTTP client: auth, pagination, throttling, retries, raw-response cache and object counting.

Billing (verified against /account/usage and the FAQ): every *object* returned counts (one NBA event with hundreds
of markets is 1 object); requests themselves are free per month but the free plan allows only 10 per minute.
/account/usage costs nothing. Every request made by a command is logged to data/usage_log.jsonl with the objects
it used, and ``Budget`` stops a command before it can exceed the object cap it was given.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests

from ..config import API_BASE, Settings

log = logging.getLogger(__name__)
COUNTED = ("/events", "/teams", "/players")  # endpoints whose returned items are billed objects


class SGOError(RuntimeError):
    pass


class BudgetExceeded(SGOError):
    pass


@dataclass
class Budget:
    """Caps the objects a single command may use (None = no cap)."""

    max_objects: int | None = None
    used: int = 0
    requests: int = 0

    def check(self, upcoming: int) -> None:
        if self.max_objects is not None and self.used + upcoming > self.max_objects:
            raise BudgetExceeded(
                f"stopping: this command is capped at {self.max_objects} objects ({self.used} used so far)"
            )


@dataclass
class SGOClient:
    settings: Settings
    session: requests.Session = field(default_factory=requests.Session)
    max_retries: int = 4
    _last_request: float = 0.0

    # --------------------------------------------------------------------------------------------- core
    def _headers(self) -> dict:
        if not self.settings.api_key:
            raise SGOError("SPORTSGAMEODDS_API_KEY is not set (put it in nba/.env, see .env.example)")
        return {"x-api-key": self.settings.api_key}

    def _throttle(self) -> None:
        wait = self.settings.min_interval - (time.monotonic() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()

    def request(self, path: str, params: dict | None = None) -> dict:
        """GET with retries: 429 waits for Retry-After (or backs off), 5xx/network errors back off exponentially,
        other 4xx fail immediately."""
        url = f"{API_BASE}{path}"
        delay = 2.0
        for attempt in range(self.max_retries + 1):
            self._throttle()
            try:
                r = self.session.get(url, params=params, headers=self._headers(), timeout=60)
            except requests.RequestException as e:
                if attempt == self.max_retries:
                    raise SGOError(f"{path}: {e}") from e
                time.sleep(delay)
                delay *= 2
                continue
            if r.status_code == 200:
                body = r.json()
                if body.get("success") is False:
                    raise SGOError(f"{path}: {body.get('error')}")
                return body
            if r.status_code == 429 or r.status_code >= 500:
                if attempt == self.max_retries:
                    raise SGOError(f"{path}: HTTP {r.status_code} after {attempt + 1} tries")
                wait = float(r.headers.get("Retry-After") or delay)
                log.warning("%s: HTTP %s, retrying in %.0fs", path, r.status_code, wait)
                time.sleep(wait)
                delay *= 2
                continue
            try:
                msg = r.json().get("error")
            except ValueError:
                msg = r.text[:200]
            raise SGOError(f"{path}: HTTP {r.status_code}: {msg}")
        raise SGOError(f"{path}: gave up")

    # --------------------------------------------------------------------------------------------- cache
    def _cache_path(self, path: str, params: dict) -> Path:
        key = hashlib.sha1(json.dumps([path, sorted(params.items())], default=str).encode()).hexdigest()[:16]
        return self.settings.raw_dir / path.strip("/").replace("/", "_") / f"{key}.json"

    def get(
        self,
        path: str,
        params: dict | None = None,
        *,
        use_cache: bool = False,
        budget: Budget | None = None,
        expected_objects: int | None = None,
    ) -> dict:
        """One page. Raw responses are always written to the cache; with ``use_cache`` a cached copy is returned
        without calling the API (for queries whose answer can't change, like finalized games)."""
        params = {k: v for k, v in (params or {}).items() if v is not None}
        cp = self._cache_path(path, params)
        if use_cache and cp.exists():
            return json.loads(cp.read_text())["response"]
        if budget is not None and path in COUNTED:
            budget.check(expected_objects if expected_objects is not None else int(params.get("limit", 10)))
        body = self.request(path, params)
        objects = len(body.get("data") or []) if path in COUNTED else 0
        if budget is not None:
            budget.used += objects
            budget.requests += 1
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(
            json.dumps(
                {
                    "fetched_at": datetime.now(UTC).isoformat(),
                    "path": path,
                    "params": params,
                    "objects": objects,
                    "response": body,
                }
            )
        )
        return body

    def paginate(
        self, path: str, params: dict, *, use_cache: bool = False, budget: Budget | None = None, max_pages: int = 200
    ) -> Iterator[dict]:
        """Yield items across pages (cursor/nextCursor). Query params must not change between pages, so the page size
        is fixed up front at no more than the budget; when the next page could exceed the budget, paging stops (with a
        warning) and everything fetched so far is kept."""
        if budget is not None and budget.max_objects is not None:
            params = {**params, "limit": max(1, min(int(params.get("limit", 10)), budget.max_objects - budget.used))}
        cursor = None
        for _ in range(max_pages):
            try:
                body = self.get(path, {**params, "cursor": cursor}, use_cache=use_cache, budget=budget)
            except BudgetExceeded as e:
                log.warning("%s (more results may exist)", e)
                return
            data = body.get("data") or []
            yield from data
            cursor = body.get("nextCursor")
            if not cursor or not data:
                return

    def usage(self) -> dict:
        """Current rate-limit / object counters (free: not billed)."""
        return self.request("/account/usage")["data"]


def remaining_objects(usage: dict) -> int | None:
    m = (usage.get("rateLimits") or {}).get("per-month") or {}
    cap, cur = m.get("max-entities"), m.get("current-entities")
    if isinstance(cap, (int, float)) and isinstance(cur, (int, float)):
        return int(cap - cur)
    return None


def log_usage(settings: Settings, command: str, budget: Budget, dry_run: bool, extra: dict | None = None) -> dict:
    row = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "command": command,
        "requests": budget.requests,
        "objects": budget.used,
        "dry_run": dry_run,
        **(extra or {}),
    }
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with open(settings.usage_log, "a") as f:
        f.write(json.dumps(row) + "\n")
    return row


def objects_logged(settings: Settings, since: datetime | None = None) -> int:
    """Objects this project has used according to its own log (since ``since``)."""
    if not settings.usage_log.exists():
        return 0
    total = 0
    for line in settings.usage_log.read_text().splitlines():
        r = json.loads(line)
        if since is None or datetime.fromisoformat(r["ts"]) >= since:
            total += int(r.get("objects") or 0)
    return total


def as_jsonable(x: Any) -> Any:
    return json.loads(json.dumps(x, default=str))
