"""The one door to the outside. Every call to the market, live or simulated, goes through here, one at a time.

The live world serialises calls per run, so this client does too, with urgent writes ahead of slow questions. Writes check the
stop flag inside the lock, immediately before the call: after stop() returns, nothing more can leave.
"""

from __future__ import annotations

import asyncio
import heapq
import itertools
import time
from typing import Any

from .mcp_http import McpError, McpHttpClient, McpStopped, McpTransportError, retry_delay, retryable

READS = {"calendar_list_bookings", "calendar_list_slots", "crm_get_delivery_order", "crm_get_lead", "crm_list_leads", "policy_list", "policy_read",
         "teamchat_get_approval", "view", "world_channel_inbox", "world_channel_list", "world_channel_metrics", "ask_person"}


class Unavailable(Exception):
    """The service is down for now. The write may or may not have happened: retry with the same key."""


class Stopped(Exception):
    """The owner's kill switch is on, or the run is over."""


class Refused(Exception):
    """A business refusal. The same key would replay it, so a later try needs a new reason and a new key."""

    def __init__(self, code: str, response: dict | None = None):
        super().__init__(code)
        self.code, self.response = code, response or {}


class Outdated(Exception):
    """The write was right when it was planned and is not right any more. This attempt was not sent; `tried` says if an earlier one was."""

    def __init__(self, why: str, tried: bool = False):
        super().__init__(why)
        self.tried = tried


class PriorityLock:
    def __init__(self):
        self._busy, self._wait, self._n = False, [], itertools.count()

    async def acquire(self, priority: int) -> None:
        if not self._busy:
            self._busy = True
            return
        fut = asyncio.get_running_loop().create_future()
        heapq.heappush(self._wait, (priority, next(self._n), fut))
        try:
            await fut
        except asyncio.CancelledError:
            if fut.done() and not fut.cancelled():
                self.release()
            raise

    def release(self) -> None:
        while self._wait:
            _, _, fut = heapq.heappop(self._wait)
            if not fut.done():
                fut.set_result(None)
                return
        self._busy = False


class LiveTransport:
    def __init__(self, world: dict):
        self.c = McpHttpClient(world["mcp_url"], world["operator_token"], name="operator", timeout_s=90)

    async def __call__(self, tool: str, args: dict) -> dict:
        try:
            r = await self.c.call(tool, args, timeout_s=90)
        except McpStopped as e:
            raise Stopped(str(e)) from e
        except (McpTransportError, McpError) as e:
            if retryable(e):
                raise Unavailable(str(e)[:200]) from e
            raise Refused(str(getattr(e, "code", "error")), {"message": str(e)[:300]}) from e
        r = r if isinstance(r, dict) else {"data": r}
        if r.get("ok") is False:
            err = r.get("error") or {}
            raise Refused(str(err.get("code") if isinstance(err, dict) else err), {"error": err})
        return r.get("data") if isinstance(r.get("data"), dict) else r

    async def close(self) -> None:
        await self.c.close()


class World:
    def __init__(self, transport, store, trace=None):
        self.t, self.s, self.trace = transport, store, trace
        self.lock = PriorityLock()

    @property
    def stopped(self) -> bool:
        return bool(self.s.get("stopped"))

    async def quiet(self, timeout_s: float) -> bool:
        """Wait until the call that is under way has come back. Used by stop: afterwards nothing is in flight."""
        try:
            await asyncio.wait_for(self.lock.acquire(-1), timeout_s)
        except asyncio.TimeoutError:
            return False
        self.lock.release()
        return True

    async def call(self, tool: str, args: dict | None = None, *, priority: int = 5, attempts: int = 3, still_ok=None) -> Any:
        """The `response` part of an answer. Raises Refused, Unavailable, Stopped or Outdated.

        still_ok runs inside the lock, right before the call, and returns a reason when the write must not leave any more:
        the wait for the lock can be long enough for an opt-out or a price change to arrive.
        """
        write = tool not in READS
        for i in range(attempts):
            await self.lock.acquire(priority)
            t0 = time.time()
            try:
                if self.stopped and (write or tool == "ask_person"):
                    raise Stopped("kill switch")
                if still_ok and (why := still_ok()):
                    raise Outdated(why, i > 0)
                d = await self.t(tool, args or {})
                err = None
            except Unavailable as e:
                d, err = None, e
            finally:
                self.lock.release()
            if err is None:
                body = d.get("response", d) if isinstance(d, dict) else d
                code = body.get("error") if isinstance(body, dict) else None
                failed = isinstance(d, dict) and (d.get("status") in ("error", "unavailable") or code)
                if not failed:
                    if self.trace:
                        self.trace.call(tool, args or {}, "ok", bool(d.get("replayed")) if isinstance(d, dict) else False, time.time() - t0)
                    return body
                if d.get("status") != "unavailable" and str(code) not in ("service_unavailable", "internal_error"):
                    if self.trace:
                        self.trace.call(tool, args or {}, f"refused:{code}", bool(d.get("replayed")), time.time() - t0)
                    raise Refused(str(code), body)
                err = Unavailable(str(code or "unavailable"))
            if self.trace:
                self.trace.call(tool, args or {}, "unavailable", False, time.time() - t0)
            if i + 1 < attempts:
                await asyncio.sleep(retry_delay(err, i, 0.5, 8) if not getattr(self.t, "simulated", False) else 0)
        raise err
