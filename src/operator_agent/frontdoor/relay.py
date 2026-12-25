"""Relay transport: the agent connects out to Sim Hours and pulls the calls meant for it.

Each poller long-polls endpoint_inbox_next, hands the item to a background task and polls again at once,
so a slow event never blocks a stop. Carried over from the Week 2 harness and simplified.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Awaitable, Callable

from ..config import RELAY_KEY, RELAY_URL, VAR, redact
from ..world.mcp_http import Access, McpError, McpHttpClient, McpStopped, McpTransportError, retry_delay

log = logging.getLogger("relay")
Handler = Callable[[dict], Awaitable[tuple[str, dict]]]
FAST = {"describe", "status", "stop"}


class RelayTransport:
    def __init__(self, handler: Handler, pollers: int = 3):
        self.handler, self.pollers = handler, pollers
        # The relay key is the front door, so a 401 during a platform incident never latches: keep trying.
        self.client = McpHttpClient(RELAY_URL, RELAY_KEY, name="operator-relay", access=Access(RELAY_KEY, latch=False))
        self._stop = asyncio.Event()
        self._inflight: dict[str, asyncio.Task] = {}
        self._raw = VAR / "relay_raw.jsonl"

    async def run(self) -> None:
        tasks = [asyncio.create_task(self._poller(i)) for i in range(self.pollers)]
        await self._stop.wait()
        for t in tasks:
            t.cancel()
        await self.client.close()

    def stop(self) -> None:
        self._stop.set()

    async def _poller(self, idx: int) -> None:
        await asyncio.sleep(idx * 0.5)
        failures = 0
        while not self._stop.is_set():
            try:
                res = await self.client.call("endpoint_inbox_next", {"wait_s": 20}, timeout_s=30)
                failures = 0
            except (McpStopped, McpTransportError, McpError) as e:
                delay = 30.0 if isinstance(e, McpStopped) else retry_delay(e, failures)
                if isinstance(e, McpTransportError):  # the platform is down for a moment. A run goes on without us, so ask again soon
                    delay = min(delay, 5.0)
                failures += 1
                log.warning("poller %d: %s; retry in %.1fs", idx, " ".join(str(e).split())[:100], delay)
                await asyncio.sleep(delay)
                continue
            item = (res or {}).get("item") if isinstance(res, dict) else None
            mid = (item or {}).get("message_id")
            if not mid or (mid in self._inflight and not self._inflight[mid].done()):
                continue
            self._inflight[mid] = asyncio.create_task(self._handle(item))

    async def _handle(self, item: dict) -> None:
        mid, t0 = item["message_id"], time.time()
        if item.get("kind") != "health" and item.get("tool") not in FAST:
            asyncio.create_task(self._ack(mid))
        try:
            kind, body = await self.handler(item)
        except Exception as e:
            log.exception("handler failed for %s", mid)
            kind, body = "error", {"code": "internal_error", "message": str(e)[:400]}
        args: dict = {"message_id": mid}
        args["output" if kind == "output" else "error"] = body
        with self._raw.open("a") as f:
            f.write(json.dumps({"at": t0, "took_s": round(time.time() - t0, 2), "item": redact(item),
                                "answer": redact(body)}, default=str) + "\n")
        for attempt in range(4):
            try:
                r = await self.client.call("endpoint_reply", args, timeout_s=15)
                log.info("reply %s -> %s (%.1fs)", item.get("tool") or item.get("kind"), (r or {}).get("status"),
                         time.time() - t0)
                break
            except McpStopped:
                break
            except Exception as e:
                log.warning("reply %s failed (%d): %s", mid, attempt + 1, e)
                await asyncio.sleep(retry_delay(e, attempt))
        self._inflight.pop(mid, None)

    async def _ack(self, mid: str) -> None:
        try:
            await self.client.call("endpoint_inbox_ack", {"message_id": mid}, timeout_s=10)
        except Exception as e:  # harmless when the reply lands in time
            log.warning("ack %s failed: %s", mid, e)
