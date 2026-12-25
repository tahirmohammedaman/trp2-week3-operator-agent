"""The operator@1.0.0 contract: five tools in front of one Operator per run.

describe, status and stop answer at once. start_session and deliver repeat their first answer for the same id. A deliver that
takes long is answered "accepted" and finished in the background.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path

from .. import __version__, onboarding
from ..config import ROOT, VAR
from ..operator import Operator
from ..world.client import LiveTransport

log = logging.getLogger("door")
NAME = "tahir-operator-agent"


class Door:
    def __init__(self, home: Path = VAR / "runs", registry: Path = ROOT / "registry"):
        self.home, self.registry = home, registry
        self.ops: dict[str, Operator] = {}
        self.current: str | None = None
        self.answers: dict[tuple, dict] = {}
        self._bg: set[asyncio.Task] = set()

    async def handle(self, item: dict) -> tuple[str, dict]:
        kind, tool, a = item.get("kind"), item.get("tool"), item.get("args") or {}
        if kind == "health" or tool == "describe":
            return "output", {"contract": "operator", "contract_version": "1", "name": NAME, "version": __version__}
        run = item.get("run_id") or a.get("run_id")
        if kind == "webhook":
            return await self.webhook(item, run)
        if tool == "start_session":
            return "output", await self.start(a, item.get("run_id"))
        op = self.ops.get(item.get("run_id") or "") if item.get("run_id") else None
        if tool == "status":
            op = op or self.ops.get(self.current or "")
            return "output", op.status() if op else {"state": "idle", "in_flight": []}
        if tool == "stop":
            key = ("stop", a.get("stop_id"))
            if key not in self.answers:
                self.answers[key] = await op.stop(a.get("reason", ""), a.get("stop_id", "")) if op else {"stopped": True, "open_actions": 0}
            return "output", self.answers[key]
        if tool == "deliver":
            if op is None:  # the contract check has no run behind it
                return "output", self.answers.setdefault(("deliver", a["event_id"]), {"event_id": a["event_id"], "status": "ignored", "summary": "No open session."})
            return "output", await op.deliver(a)
        return "error", {"code": "unknown_tool", "message": str(tool)}

    async def start(self, a: dict, run: str | None) -> dict:
        run_id = a["run_id"]
        if ("start", run_id) in self.answers:
            return self.answers[("start", run_id)]
        ok = {"accepted": True, "message": "Session open."}
        self.answers[("start", run_id)] = ok
        if not run or not str(a.get("world", {}).get("mcp_url", "")).startswith("https://"):
            return ok
        home = self.home / run_id
        home.mkdir(parents=True, exist_ok=True)
        (home / "session.json").write_text(json.dumps(a))
        (home / "session.json").chmod(0o600)
        self._open(run_id, a)
        return ok

    def _open(self, run_id: str, a: dict) -> Operator:
        op = Operator(self.home / run_id, LiveTransport(a["world"]), self.registry, live=True)
        self.ops[run_id], self.current = op, run_id
        t = asyncio.create_task(self._live(op, a))
        self._bg.add(t)
        t.add_done_callback(lambda x: x.cancelled() or not x.exception() or log.error("live loop ended: %r", x.exception()))
        return op

    def reopen(self) -> int:
        """After a restart, pick up runs whose access has not expired."""
        from ..operator import parse_time
        n = 0
        for f in self.home.glob("*/session.json"):
            a = json.loads(f.read_text())
            if parse_time(a["world"]["expires_at"]).timestamp() > time.time() and not (f.parent / "ended").exists():
                self.answers[("start", a["run_id"])] = {"accepted": True, "message": "Session open."}
                self._open(a["run_id"], a)
                n += 1
        return n

    async def _live(self, op: Operator, a: dict) -> None:
        i = 0
        while not op.ready.is_set() and not op.world.stopped:  # nothing is sold before the business is known. Opt-outs are heard anyway
            try:
                await op.start(a)
            except Exception as e:
                i += 1
                log.exception("start failed (%d): %s", i, e)
                await asyncio.sleep(min(2 * i, 15))
        await op.recover()
        beat = 0
        while not op.world.stopped:
            try:
                await op.pulse(beat)
            except Exception as e:
                log.warning("pulse: %r", e)
                if "Stopped" in type(e).__name__:
                    break
            beat += 1
            await asyncio.sleep(12)

    async def webhook(self, item: dict, run: str | None) -> tuple[str, dict]:
        op = self.ops.get(run or "")
        body = item.get("body") or {}
        if op:
            e = {"event_id": item.get("webhook_id") or item["message_id"], "kind": item.get("type") or body.get("type", ""), "virtual_now": op.now, "payload": body.get("data") or {}}
            t = asyncio.create_task(op.deliver(e))  # answer at once: the sender waits ten seconds
            self._bg.add(t)
            t.add_done_callback(self._bg.discard)
        return "output", {"received": True}


__all__ = ["Door", "onboarding"]
