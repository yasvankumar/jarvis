"""Shared data refresh and availability states for the V4 interfaces (approved 28 Nov 2026).

Every piece of data a screen shows travels in one envelope:

    {"feed": "system", "state": "ready", "data": {...}, "fetched_at": 1795..., "age_s": 4,
     "source": "psutil", "reason": "", "next_s": 4, "stale": False}

States
    loading      first fetch in progress, nothing cached yet
    ready        fresh, valid data
    empty        the source answered and has nothing (zero results is a real answer)
    stale        showing the last valid data because a refresh failed or it is older than allowed; carries its age
    unavailable  the source isn't there (not connected, not installed, not on this PC). Never shown as zero
    denied       access refused (permission, password); not retried automatically, never re-prompted
    failed       the fetch errored and nothing valid is cached

Rules
    * Feeds are polled only while a visible view needs them (Feeds.watch); nothing polls in the background.
    * One fetch in flight per feed (requests coalesce); failures back off exponentially up to max_backoff.
    * A refresh never touches the page except through the feed's own envelope: the UI re-renders only the bound panel.
    * Intervals come from CFG["refresh"] and can be changed without code edits.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable

STATES = ("loading", "ready", "empty", "stale", "unavailable", "denied", "failed")


class Unavailable(Exception):
    """Adapter: the source isn't present / connected. Message is shown to the owner."""


class Denied(Exception):
    """Adapter: access refused. Message is shown; not retried until the owner asks."""


class Empty(Exception):
    """Adapter: the source answered with nothing. Optional message for the empty state."""


DEFAULT_INTERVALS = {          # seconds, while visible (proposed defaults in the approved spec)
    "telemetry": 4,            # CPU / RAM / GPU / storage
    "tasks": 2,                # background jobs, approvals (local, cheap)
    "services": 30,            # AI / voice / tools / integrations health checks
    "mail": 180,               # Outlook / Gmail unread
    "calendar": 180,           # Outlook calendar
    "notes": 120,              # tasks and priorities from notes
    "memory": 120,             # memory registry
    "max_backoff": 600,        # ceiling for error backoff
    "stale_after": 3,          # a value older than interval x this is shown as stale
}


class Feed:
    def __init__(self, name: str, fetch: Callable[[], Any], cls: str, source: str, is_empty: Callable[[Any], bool] | None = None):
        self.name, self.fetch, self.cls, self.source = name, fetch, cls, source
        self.is_empty = is_empty or (lambda d: d is None or d == [] or d == {})
        self.data: Any = None              # last VALID data
        self.fetched_at: float = 0.0       # when self.data was fetched
        self.state = "loading"
        self.reason = ""
        self.errors = 0                    # consecutive failures, for backoff
        self.next_at = 0.0                 # earliest next automatic fetch
        self.inflight = False
        self.lock = threading.Lock()


class Feeds:
    """Registry + visible-only scheduler. `push(envelope)` delivers updates (the UI bridge)."""

    def __init__(self, intervals: dict | None = None, push: Callable[[dict], None] | None = None, clock: Callable[[], float] = time.time):
        self.cfg = dict(DEFAULT_INTERVALS)
        self.cfg.update({k: v for k, v in (intervals or {}).items() if isinstance(v, (int, float)) and v > 0})
        self.push = push or (lambda env: None)
        self.clock = clock
        self.feeds: dict[str, Feed] = {}
        self.watching: dict[str, set] = {}        # view -> feed names it shows
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self.fetches = 0                          # for tests: total fetch calls

    # ---------- registration ----------
    def register(self, name, fetch, cls, source, is_empty=None):
        self.feeds[name] = Feed(name, fetch, cls, source, is_empty)
        return self.feeds[name]

    def interval(self, f: Feed) -> float:
        return float(self.cfg.get(f.cls, 60))

    # ---------- envelope ----------
    def envelope(self, name: str) -> dict:
        f = self.feeds[name]
        now = self.clock()
        age = int(now - f.fetched_at) if f.fetched_at else None
        state = f.state
        if state == "ready" and age is not None and age > self.interval(f) * self.cfg["stale_after"]:
            state = "stale"
        wait = None if f.next_at == float("inf") else max(0, int(f.next_at - now)) if f.next_at else 0   # None: waits for the owner
        return {"feed": name, "state": state, "data": f.data if state in ("ready", "stale", "empty") else None,
                "fetched_at": f.fetched_at or None, "age_s": age, "source": f.source, "reason": f.reason,
                "next_s": wait, "stale": state == "stale", "retry": state in ("failed", "stale", "denied", "unavailable")}

    # ---------- fetching ----------
    def refresh(self, name: str, manual: bool = False) -> dict:
        """Fetch one feed now (coalesced). Manual refresh also clears a 'denied' hold and the backoff."""
        f = self.feeds[name]
        with f.lock:
            if f.inflight:
                return self.envelope(name)
            if f.state == "denied" and not manual:
                return self.envelope(name)
            f.inflight = True
        if f.data is None and f.state not in ("denied", "unavailable"):
            f.state = "loading"
            self.push(self.envelope(name))
        t_fetch = time.time()
        try:
            self.fetches += 1
            data = f.fetch()
            f.data, f.fetched_at, f.errors, f.reason = data, self.clock(), 0, ""
            f.state = "empty" if f.is_empty(data) else "ready"
            f.next_at = self.clock() + self.interval(f)
        except Empty as ex:
            f.data, f.fetched_at, f.errors, f.reason, f.state = None, self.clock(), 0, str(ex), "empty"
            f.next_at = self.clock() + self.interval(f)
        except Unavailable as ex:
            f.state, f.reason, f.errors = "unavailable", str(ex) or "Not available", 0
            f.data = None
            f.next_at = self.clock() + max(self.interval(f), 60)
        except Denied as ex:
            f.state, f.reason = "denied", str(ex) or "Access denied"
            f.data = None
            f.next_at = float("inf")                    # never re-prompt; waits for a manual refresh
        except Exception as ex:                         # noqa: BLE001 — any adapter failure becomes a visible state
            f.errors += 1
            f.reason = (str(ex) or ex.__class__.__name__)[:200]
            f.state = "stale" if f.data is not None else "failed"
            back = min(self.cfg["max_backoff"], self.interval(f) * (2 ** min(f.errors, 8)))
            f.next_at = self.clock() + back
        finally:
            took = time.time() - t_fetch
            if took > 1.0:                                   # DEF-006: slow sources, names and seconds only
                logging.getLogger("jarvis").info("feed %s took %.1f s (%s)", name, took, f.state)
            f.inflight = False
        env = self.envelope(name)
        self.push(env)
        return env

    def prime(self, names, timeout: float = 6.0) -> list[dict]:
        """Before a view opens: refresh (in parallel) each feed that has never been fetched or is past its interval,
        wait up to `timeout`, then return every envelope. Slow sources stay 'loading' and land later by push."""
        due = [n for n in names if n in self.feeds and self.feeds[n].state != "denied" and
               (not self.feeds[n].fetched_at or self.clock() - self.feeds[n].fetched_at > self.interval(self.feeds[n]))]
        ths = [threading.Thread(target=self.refresh, args=(n,), daemon=True) for n in due]
        for t in ths:
            t.start()
        end = time.time() + timeout
        for t in ths:
            t.join(max(0.0, end - time.time()))
        return [self.envelope(n) for n in names if n in self.feeds]

    # ---------- visibility ----------
    def watch(self, view: str, names) -> list[dict]:
        """A view became visible: poll these feeds while it stays visible. Returns current envelopes at once
        (cached data shown immediately with its age; a fetch follows)."""
        names = [n for n in names if n in self.feeds]
        self.watching[view] = set(names)
        for n in names:                                 # due now unless fetched very recently
            f = self.feeds[n]
            if not f.fetched_at or self.clock() - f.fetched_at > self.interval(f):
                if f.next_at != float("inf"):
                    f.next_at = 0
        self._wake.set()
        return [self.envelope(n) for n in names]

    def unwatch(self, view: str | None = None):
        if view is None:
            self.watching.clear()
        else:
            self.watching.pop(view, None)

    def watched(self) -> set:
        s = set()
        for names in self.watching.values():
            s |= names
        return s

    def tick(self):
        """One scheduler pass: fetch every watched feed that is due. Returns names fetched."""
        now, done = self.clock(), []
        for n in sorted(self.watched()):
            f = self.feeds[n]
            if not f.inflight and now >= f.next_at:
                self.refresh(n)
                done.append(n)
        return done

    def start(self):
        if self._thread:
            return
        def loop():
            while not self._stop.is_set():
                if self.watched():
                    try:
                        self.tick()
                    except Exception:                    # noqa: BLE001 — the scheduler must never die
                        pass
                    self._wake.wait(1.0)
                else:
                    self._wake.wait(30.0)                # nothing visible: sleep, no polling
                self._wake.clear()
        self._thread = threading.Thread(target=loop, name="feeds", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set(); self._wake.set()
