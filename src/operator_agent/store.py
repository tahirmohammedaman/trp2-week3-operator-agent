"""One SQLite file per run holds everything that must survive a crash.

events     every inbound event and the first answer given to it
steps      one row per agent step; the model's plan is saved here BEFORE any action runs (the checkpoint)
outbox     one row per write to the world: planned -> done | refused | blocked. The key is deterministic, so a
           crash between "sent" and "recorded" is repaired by sending again with the same key
memory     scoped entries (prospect, work, business) with source, time, and what replaced them
messages   the mail thread, in and out
followups  what the scheduler wakes for
kv         small state: stop flag, virtual clock, policy epoch
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY, kind TEXT, virtual_now TEXT, payload TEXT, state TEXT,
  answer TEXT, received REAL, done REAL, tries INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS steps(step_id TEXT PRIMARY KEY, trigger TEXT, agent TEXT, lead_id TEXT, state TEXT,
  plan TEXT, result TEXT, started REAL, done REAL);
CREATE TABLE IF NOT EXISTS outbox(key TEXT PRIMARY KEY, step_id TEXT, agent TEXT, lead_id TEXT, action TEXT, tool TEXT, args TEXT,
  tier TEXT, state TEXT, reason TEXT, response TEXT, attempts INTEGER DEFAULT 0, virtual_at TEXT, created REAL, done REAL, act TEXT);
CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY AUTOINCREMENT, scope TEXT, subject TEXT, key TEXT, value TEXT, source TEXT,
  virtual_at TEXT, created REAL, pinned INTEGER DEFAULT 0, replaced_by INTEGER, forgotten_at TEXT);
CREATE INDEX IF NOT EXISTS memory_live ON memory(scope, subject, key);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT, person_id TEXT, direction TEXT, subject TEXT,
  body TEXT, ref TEXT UNIQUE, virtual_at TEXT, versions TEXT);
CREATE TABLE IF NOT EXISTS followups(id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT, due TEXT, why TEXT, state TEXT DEFAULT 'open',
  UNIQUE(lead_id, due, why));
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
"""


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.executescript(SCHEMA)
        self._lock = threading.RLock()

    def q(self, sql: str, *args) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._db.execute(sql, args).fetchall()]

    def one(self, sql: str, *args) -> dict | None:
        rows = self.q(sql, *args)
        return rows[0] if rows else None

    def x(self, sql: str, *args) -> int:
        with self._lock:
            return self._db.execute(sql, args).rowcount

    def close(self) -> None:
        self._db.close()

    # small state -------------------------------------------------------------
    def get(self, k: str, default=None):
        r = self.one("SELECT v FROM kv WHERE k=?", k)
        return json.loads(r["v"]) if r else default

    def put(self, k: str, v) -> None:
        self.x("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", k, json.dumps(v))

    # events ------------------------------------------------------------------
    def event_open(self, e: dict) -> bool:
        """True when this event is new; False when it was seen before."""
        return self.x("INSERT OR IGNORE INTO events(event_id,kind,virtual_now,payload,state,received) VALUES(?,?,?,?,'open',?)",
                      e["event_id"], e.get("kind", ""), e.get("virtual_now", ""), json.dumps(e.get("payload") or {}), time.time()) == 1

    def event_answer(self, event_id: str, answer: dict) -> dict:
        """The first answer wins; a later one never replaces it."""
        self.x("UPDATE events SET answer=? WHERE event_id=? AND answer IS NULL", json.dumps(answer), event_id)
        return json.loads(self.one("SELECT answer FROM events WHERE event_id=?", event_id)["answer"])

    def event_done(self, event_id: str) -> None:
        self.x("UPDATE events SET state='done', done=? WHERE event_id=?", time.time(), event_id)

    # steps -------------------------------------------------------------------
    def step(self, step_id: str) -> dict | None:
        r = self.one("SELECT * FROM steps WHERE step_id=?", step_id)
        if r:
            r["plan"] = json.loads(r["plan"]) if r["plan"] else None
        return r

    def step_open(self, step_id: str, trigger: str, agent: str, lead_id: str | None) -> None:
        self.x("INSERT OR IGNORE INTO steps(step_id,trigger,agent,lead_id,state,started) VALUES(?,?,?,?,'open',?)",
               step_id, trigger, agent, lead_id, time.time())

    def step_plan(self, step_id: str, plan: dict) -> None:
        self.x("UPDATE steps SET plan=?, state='planned' WHERE step_id=?", json.dumps(plan), step_id)

    def step_done(self, step_id: str, result: str) -> None:
        self.x("UPDATE steps SET state='done', result=?, done=? WHERE step_id=?", result, time.time(), step_id)
