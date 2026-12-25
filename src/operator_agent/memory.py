"""Memory in three scopes. An entry is never edited: a newer one replaces it and both keep their source and time.

prospect   what a person or company said, asked for, promised, or refused      subject = lead_id or person_id
work       what the system did, what is open, what it promised                subject = lead_id or "all"
business   the offer, prices, rules, lessons, and who said so                 subject = product id, "rules", "lessons"
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from .store import Store

SCOPES = ("prospect", "work", "business")


class Memory:
    def __init__(self, store: Store):
        self.s = store

    def remember(self, scope: str, subject: str, key: str, value: str, *, source: str, at: str, pinned: bool = False,
                 many: bool = False) -> int | None:
        """Save an entry. The same key replaces the live entry unless `many`; an identical value is not saved twice."""
        if scope not in SCOPES:
            raise ValueError(f"unknown memory scope {scope}")
        if not source:
            raise ValueError("a memory entry needs a source")
        live = self.s.q("SELECT id,value FROM memory WHERE scope=? AND subject=? AND key=? AND replaced_by IS NULL AND forgotten_at IS NULL",
                        scope, subject, key)
        if any(r["value"] == value for r in live):
            return None
        with self.s._lock:
            self.s.x("INSERT INTO memory(scope,subject,key,value,source,virtual_at,created,pinned) VALUES(?,?,?,?,?,?,?,?)",
                     scope, subject, key, value, source, at, time.time(), int(pinned))
            new = self.s.one("SELECT last_insert_rowid() AS id")["id"]
            if not many:
                for r in live:
                    self.s.x("UPDATE memory SET replaced_by=? WHERE id=?", new, r["id"])
        return new

    def recall(self, scope: str, subject: str | None = None, key: str | None = None, pinned: bool | None = None) -> list[dict]:
        sql, args = "SELECT * FROM memory WHERE scope=? AND replaced_by IS NULL AND forgotten_at IS NULL", [scope]
        for col, val in (("subject", subject), ("key", key)):
            if val is not None:
                sql += f" AND {col}=?"
                args.append(val)
        if pinned is not None:
            sql += " AND pinned=?"
            args.append(int(pinned))
        return self.s.q(sql + " ORDER BY id", *args)

    def value(self, scope: str, subject: str, key: str, default=None):
        rows = self.recall(scope, subject, key)
        return rows[-1]["value"] if rows else default

    def forget(self, subject: str, *, at: str, keep_keys: tuple[str, ...] = ("opted_out",)) -> int:
        """Forget what a person asked us to forget. The text is erased; that they opted out is kept, or we would write again."""
        n = 0
        for r in self.s.q("SELECT id,key FROM memory WHERE subject=? AND scope='prospect' AND forgotten_at IS NULL", subject):
            if r["key"] in keep_keys:
                continue
            n += self.s.x("UPDATE memory SET value='<forgotten on request>', forgotten_at=? WHERE id=?", at, r["id"])
        self.s.x("UPDATE messages SET body='<forgotten on request>', subject='' WHERE person_id=?", subject)
        return n

    def export(self, folder: Path) -> dict:
        """Write the memory as it stands, one file per scope, history included."""
        folder.mkdir(parents=True, exist_ok=True)
        counts = {}
        for scope in SCOPES:
            rows = self.s.q("SELECT id,subject,key,value,source,virtual_at,pinned,replaced_by,forgotten_at FROM memory WHERE scope=? ORDER BY subject,id", scope)
            (folder / f"{scope}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
            counts[scope] = len(rows)
        return counts
