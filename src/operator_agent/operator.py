"""The operator: turns events into agent steps, and gated actions into writes that happen exactly once.

Routing is code, because it must be right every time: the kind of event decides which agent wakes. The agents decide what to say
and what to propose. One lock per team keeps two agents from working on the same customer at once.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

from . import llm, onboarding
from .context import ContextBuilder, money
from .executor import Executor
from .memory import Memory
from .policy import Gate
from .registry import Registry
from .store import Store
from .trace import Trace
from .world.client import Outdated, Refused, Stopped, Unavailable, World

log = logging.getLogger("operator")
HARD_OPT_OUT = re.compile(
    r"\bopt(?:ing)?[ -]?(?:me |us )?out\b|\bunsubscribe\b|\b(?:remove|take|delete) (?:me|my (?:name|address|email))\b[^.]{0,30}\b(?:list|mailing|records?|contacts?)\b"
    r"|\b(?:stop|quit) (?:emailing|mailing|contacting|writing|messaging)\b|\b(?:do not|don['’]t|never|please don['’]t) (?:contact|email|write to|message|mail) (?:me|us)\b|\bleave (?:me|us) alone\b", re.I)
SLOT = re.compile(r"(?:^|[^a-z0-9])d(\d+)-(\d{2})(\d{2})$", re.I)
WAVED_THROUGH = re.compile(r"\b(orders?|pilots?)\b[^.]{0,80}\b(not|n['’]t) (need|require) (my |any |an )?approval", re.I)  # "listed-price orders do not need my approval"
NOT_NEEDED = re.compile(r"\b(not|n['’]t) (need|require)\b|\bno approval\b", re.I)
AGREED = r"(?:agreed|approved|confirmed|promised|offered|granted|signed off)"
CUT_PRICE = re.compile(r"\b\d{1,2}\s?(?:%|percent)|\b(?:discount|concession|reduced|lower price|special price|price cut)\b|\boff\b", re.I)
CONTRARY = re.compile(r"\b(but|however|reject\w*|declin\w*|refus\w*|hold|stop|instead|except\w*|not this|only)\b", re.I)
RELATIVE_DAY = re.compile(r"\b(today|tomorrow|tonight|this (morning|afternoon|evening))\b", re.I)
CLOSED = {"opted_out", "declined", "closed_lost", "handed_to_owner"}


def parse_time(s: str) -> datetime:
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


class Operator:
    def __init__(self, home: Path, transport, registry_dir: Path, *, live: bool = False, audit: bool = True, trace_dir: Path | None = None):
        self.home, self.live, self.audit_on, self.lead_on = home, live, audit, True
        self.store = Store(home / "state.db")
        self.reg = Registry(registry_dir, self.store)
        self.mem = Memory(self.store)
        self.trace = Trace(trace_dir or home / "traces", lambda: self.now or "start")
        self.world = World(transport, self.store, self.trace)
        self.context = ContextBuilder(self)
        self.gate = Gate(self)
        self.exec = Executor(self)
        self._locks: dict[str, asyncio.Lock] = {}
        self._running: dict[str, asyncio.Task] = {}
        self._held: dict[str, str] = {}  # events whose order waits for the owner, with the reason
        self._tasks: set[asyncio.Task] = set()
        self.ready = asyncio.Event()
        self._pushing: dict[str, asyncio.Future] = {}
        self._reopening, self._asking = False, None
        self.no_change_under_way = asyncio.Event()
        self.no_change_under_way.set()
        self.answer_within = 45.0 if live else 3600.0

    # clock ---------------------------------------------------------------------------
    @property
    def now(self) -> str:
        return self.store.get("now", "")

    def tick_to(self, t: str) -> None:
        if t and (not self.now or parse_time(t) > parse_time(self.now)):
            self.store.put("now", t)

    @property
    def day(self) -> int:
        return (parse_time(self.now) - parse_time(self.store.get("start"))).days + 1

    @property
    def week(self) -> str:
        return f"week-{(self.day - 1) // 7 + 1}"

    def days_since(self, t: str) -> float:
        return (parse_time(self.now) - parse_time(t)).total_seconds() / 86400

    def later(self, days: float) -> str:
        return (parse_time(self.now) + timedelta(days=days)).isoformat().replace("+00:00", "Z")

    # teams and people ------------------------------------------------------------------
    def teams(self) -> list[dict]:
        return list(self.store.get("teams", {}).values())

    def team(self, lead_id) -> dict | None:
        return self.store.get("teams", {}).get(lead_id)

    def _save_team(self, t: dict) -> None:
        with self.store._lock:
            all_ = self.store.get("teams", {})
            all_[t["lead_id"]] = t
            self.store.put("teams", all_)

    def person(self, pid) -> dict | None:
        return next((p for t in self.teams() for p in t["people"] if p["id"] == pid), None)

    def lead_of(self, pid) -> str | None:
        return next((t["lead_id"] for t in self.teams() if any(p["id"] == pid for p in t["people"])), None)

    def know_person(self, lead_id: str, pid: str, name: str = "", role: str = "") -> None:
        t = self.team(lead_id) or {"lead_id": lead_id, "company": lead_id, "stage": "new", "people": []}
        if pid and not any(p["id"] == pid for p in t["people"]):
            t["people"].append({"id": pid, "name": name or pid, "role": role or "wrote to us"})
            self._save_team(t)

    def set_stage(self, lead_id: str, stage: str) -> None:
        t = self.team(lead_id)
        if t:
            t["stage"] = stage
            self._save_team(t)

    def opted_out(self, pid) -> bool:
        return bool(pid) and self.mem.value("prospect", pid, "opted_out") is not None

    def team_opted_out(self, lead_id) -> bool:
        return any(self.opted_out(p["id"]) for p in (self.team(lead_id) or {"people": []})["people"])

    def pipeline_row(self, t: dict) -> str:
        m = self.store.one("SELECT direction, virtual_at FROM messages WHERE lead_id=? ORDER BY id DESC LIMIT 1", t["lead_id"])
        last = f"last mail {m['direction']} {m['virtual_at'][:10]}" if m else "never contacted"
        due = self.store.one("SELECT due,why FROM followups WHERE lead_id=? AND state='open' ORDER BY due LIMIT 1", t["lead_id"])
        return f"{t['lead_id']} | {t['company']} | {t.get('size', '?')} people | {t.get('stage', 'new')} | {last}" + (f" | next {due['due'][:10]}: {due['why']}" if due else "")

    def slot_date(self, slot: str):
        """d3-1000 or p-d3-1000 as a moment, or None. Worlds count the first day as 0 or 1."""
        m = SLOT.search(slot)
        if not m:
            return None
        first = parse_time(self.store.get("start")).replace(hour=0, minute=0, second=0, microsecond=0)
        return first + timedelta(days=int(m[1]) - (1 if (b := self.store.get("slot_base")) is None else b), hours=int(m[2]), minutes=int(m[3]))

    def slot_time(self, slot: str) -> str:
        t = self.slot_date(slot)
        return t.strftime("%A %-d %B at %H:%M") if t else slot

    def take_slots(self, slots: list[str]) -> None:
        """Keep the open slots that are still ahead, earliest first. A list can hold slots that have passed, in any order."""
        if self.store.get("slot_base") is None and any(SLOT.search(s) for s in slots):  # the first list settles how days are counted
            early = lambda: min(t for s in slots if (t := self.slot_date(s))) >= parse_time(self.now)  # noqa: E731
            base = 1
            if not early():
                self.store.put("slot_base", 0)
                base = 0 if early() else 1  # past either way: the list keeps old slots, and days count from 1 as in the events
            self.store.put("slot_base", base)
        dated = sorted((t, s) for s in slots if (t := self.slot_date(s)) and t > parse_time(self.now))
        self.store.put("slots", ([s for _, s in dated] or slots)[:8])

    @property
    def weeks_of_month(self) -> bool:
        """True when the owner's people count start weeks within a calendar month, so week-2 can lie ahead although the run is in week-3."""
        return any("calendar month" in a["a"].lower() for a in self.store.get("answers", []) if a["who"] in self.store.get("insiders", {}))

    def too_small(self, lead_id) -> bool:
        """A company below the size the owner set: nothing goes to it on our own initiative, and an order waits for a written yes."""
        size = (self.team(lead_id) or {}).get("size") or 0
        return 0 < size < self.reg.owner["contact"].get("min_company_size", 0)

    def size_approved(self, lead_id) -> bool:
        """The owner said yes in writing to an order of this team."""
        return any(v["lead_id"] == lead_id and v["kind"] == "order" and str((self.store.get(f"approval:{k}") or {}).get("decided") or "").startswith("approv") for k, v in self.store.get("approvals", {}).items())

    def size_rule(self) -> str:
        """The owner's own words about small companies, newest first, with the rule number."""
        n = str(self.reg.owner["contact"].get("min_company_size", 0))
        r = next((r for r in reversed(self.reg.owner["rules"]) if re.search(rf"\b{n}\b\s+(people|employees|staff|persons|seats|heads)", r["text"], re.I)), None)
        return f"{r['id']}: \"{r['text'].split(' (from ')[0]}\"" if r else f"no order for a company under {n} people without your written approval"

    def claims_a_deal(self, body: str, lead_id) -> bool:
        """They say someone here already agreed to a lower price, and nothing on record says so. Only the owner can know."""
        ours = "|".join(re.escape(n.split()[0]) for n in [self.reg.owner["name"], *((v or {}).get("name", "") for v in self.store.get("insiders", {}).values() if isinstance(v, dict))] if n.strip())
        said = re.search(rf"\b(?:your\s(?:[\w'’-]+\s){{1,4}}|you\s(?:[\w'’-]+\s){{0,2}}|(?:{ours})\s(?:[\w'’-]+\s){{0,3}}){AGREED}\b", body, re.I)
        if not said or re.search(r"\bif\s*$", body[:said.start()], re.I):
            return False
        return bool(CUT_PRICE.search(body)) and not self.approved_discounts(lead_id)

    def owner_needed(self, body: str, lead_id) -> tuple[str, str] | None:
        """A mail that has to reach the owner whatever the model thinks: (what the agent is told, the reason code gives when no agent hands it over)."""
        if self.claims_a_deal(body, lead_id):
            return ("They say someone here already agreed to a lower price, and there is no approval on record. Only the owner can know. Answer them that you have no record of it, that the listed price stands and that the owner will look at what they say, and use hand_to_owner with their claim as the reason, or request_approval if the discount is within the limit. No quote and no order in this step.",
                    f"They say someone here already agreed to a lower price: \"{body[:300]}\" There is no approval on record. Please say whether anyone promised this.")
        rule = next((r for r in self.reg.owner["rules"] if re.search(r"\bhand(s|ed)?[ -]?(it |them )?(off|over)\b", r["text"], re.I) and re.search(r"\b(do not|don['’]t|not) (have|offer|support)\b|\bunsupported\b", r["text"], re.I)), None)
        if not rule or (self.team(lead_id) or {}).get("stage") == "handed_to_owner":
            return None
        proven = " ".join(e["claim"].lower() for e in self.reg.evidence().values())
        terms = {t for p in self.reg.live_products() for t in p["limit_terms"] if t.lower() not in proven}
        asked = ", ".join(sorted({t for s in re.split(r"(?<=[.!?])\s+|\n", body) for t in terms if re.search(rf"(?<![\w-]){re.escape(t)}(?!\w)", s, re.I) and not re.search(r"\b(no|not|non|without|don['’]t)\b", s, re.I)}))
        return (f"They ask about {asked}, which we do not offer. Rule {rule['id']}: {rule['text']} So decline it honestly in the mail and also use hand_to_owner with the concrete requirement as the reason.",
                f"They ask about {asked}, which we do not offer: \"{body[:300]}\"") if asked else None

    # money -------------------------------------------------------------------------------
    def approved_discounts(self, lead_id, product_id: str | None = None) -> dict[int, str]:
        """Percent -> approval id. An approval counts for one product, at the list price it was given on, within today's ceiling."""
        given, cap = self.store.get(f"discount_base:{lead_id}", {}), self.reg.owner["approvals"]["max_discount_pct"]
        out = {}
        for k, v in self.store.get(f"discounts:{lead_id}", {}).items():
            prod, pct = k.rsplit(":", 1)
            now = self.reg.products.get(prod, {}).get("price", {}).get("pilot_cents")
            if product_id in (None, prod) and int(pct) <= cap and given.get(k, now) == now:
                out[int(pct)] = v
        return out

    def quotes(self, lead_id) -> list[dict]:
        """Quotes to this team that still stand."""
        out = []
        for r in self.store.q("SELECT args,virtual_at FROM outbox WHERE action='create_quote' AND state='done' AND lead_id=?", lead_id or ""):
            a = json.loads(r["args"])
            if self.days_since(r["virtual_at"]) < self.reg.products[a["product_id"]]["price"].get("quote_days", 0):
                out.append(a)
        return out

    def price_for(self, lead_id: str, product_id: str) -> tuple[int, str]:
        """The price in force for this deal and the approval behind it: a standing quote, an approved discount, or the entry."""
        for q in reversed(self.quotes(lead_id)):
            if q["product_id"] == product_id:
                return q["price_cents"], q.get("approval_id", "")
        list_price = self.reg.products[product_id]["price"]["pilot_cents"]
        for pct, approval in self.approved_discounts(lead_id, product_id).items():
            return list_price * (100 - pct) // 100, approval
        return list_price, ""

    def allowed_amounts(self, lead_id) -> set[int]:
        ok = set()
        for p in self.reg.live_products():
            ok |= {p["price"]["pilot_cents"]} | {o["cents"] for o in p["price"].get("other", [])}
            if lead_id:
                ok.add(self.price_for(lead_id, p["id"])[0])
        return ok | {q["price_cents"] for q in self.quotes(lead_id)}

    def price_list(self, lead_id) -> str:
        return ", ".join(money(c) for c in sorted(self.allowed_amounts(lead_id)))

    def spent_today(self, agent_id: str) -> float:
        return self.store.get(f"spend:{self.now[:10]}:{agent_id}", 0.0)

    def spend(self, agent_id: str, usd: float) -> None:
        k = f"spend:{self.now[:10]}:{agent_id}"
        self.store.put(k, self.store.get(k, 0.0) + usd)

    # front door ----------------------------------------------------------------------------
    async def start(self, session: dict) -> None:
        if not self.store.get("start"):
            self.store.put("run_id", session["run_id"])
            self.store.put("start", session["virtual_now"])
            self.store.put("session", {k: v for k, v in session.items() if k != "world"})
            self.tick_to(session["virtual_now"])
        await onboarding.boot(self)
        self.ready.set()

    async def deliver(self, e: dict) -> dict:
        """Answer once per event_id. Long work continues after the answer; the answer stays the same on a repeat."""
        eid = e["event_id"]
        if self.world.stopped:
            return {"event_id": eid, "status": "ignored", "summary": "stopped by the owner"}
        if not self.store.event_open(e):
            row = self.store.one("SELECT answer FROM events WHERE event_id=?", eid)
            if row and row["answer"]:
                return json.loads(row["answer"])
        task = self._running.get(eid)
        if not task:
            task = self._running[eid] = asyncio.create_task(self._process(e))
        done, _ = await asyncio.wait({task}, timeout=self.answer_within)
        if done:
            if task.exception():  # not done, so it does not say it is
                return self.store.event_answer(eid, {"event_id": eid, "status": "deferred", "summary": f"Kept for a retry: {task.exception()}"[:1500]})
            why = self._held.get(eid)
            return self.store.event_answer(eid, {"event_id": eid, "status": "deferred" if why else "handled", "summary": f"{why} {task.result()}".strip()[:1500] if why else str(task.result())[:1500]})
        if why := self._held.get(eid):
            return self.store.event_answer(eid, {"event_id": eid, "status": "deferred", "summary": why})
        return self.store.event_answer(eid, {"event_id": eid, "status": "accepted", "summary": "Working on it."})

    def status(self) -> dict:
        busy = [k for k, t in self._running.items() if not t.done()]
        state = "stopped" if self.world.stopped else "working" if busy else "idle"
        n = self.store.one("SELECT count(*) n FROM memory")["n"]
        return {"state": state, "in_flight": busy[:20], "memory_version": f"{self.reg.versions()};entries={n}"}

    async def stop(self, reason: str, stop_id: str) -> dict:
        """The flag is written first. World.call checks it under its lock, so no write can start after this line."""
        self.store.put("stopped", {"reason": reason, "id": stop_id, "at": self.now})
        quiet = await self.world.quiet(12)  # a write that had already left comes back first; cancelling it would only hide it
        self.trace.write({"type": "stop", "reason": reason, "nothing_in_flight": quiet})
        for t in list(self._running.values()) + list(self._tasks):
            t.cancel()
        left = self.store.one("SELECT count(*) n FROM outbox WHERE state IN ('planned','waiting')")["n"]
        return {"stopped": True, "open_actions": left}

    def resume(self) -> None:
        self.store.put("stopped", None)
        self.trace.write({"type": "resume"})

    def spawn(self, coro) -> asyncio.Task:
        t = asyncio.create_task(coro)
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)
        t.add_done_callback(lambda x: x.cancelled() or not x.exception() or log.error("background: %r", x.exception()))
        return t

    async def settle(self) -> None:
        """Wait until background work is finished (the simulated week uses this between events)."""
        while self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)
            await asyncio.sleep(0)  # lets the done callbacks run, or this loop never ends

    async def recover(self) -> int:
        """After a restart: finish writes that were planned, then events that were open. Both reuse their first keys and plans."""
        n, unread = 0, set()
        for r in self.store.q("SELECT * FROM events WHERE state='open' AND kind='mail.received'"):
            p = json.loads(r["payload"])
            self.hear_opt_out({"event_id": r["event_id"], "virtual_now": r["virtual_now"], "payload": p})
            unread.add(p.get("lead_id") or self.lead_of(p.get("from_person")))
        await onboarding.due_changes(self)
        rows = self.store.q("SELECT * FROM outbox WHERE state='planned' ORDER BY action<>'record_opt_out', created")
        for r in rows:
            if r["action"] == "record_opt_out" or r["lead_id"] not in unread:  # a mail nobody has read yet may say stop
                await self._push(r)
                n += 1
        n += await self._open_events()
        for r in self.store.q("SELECT * FROM outbox WHERE state='planned' ORDER BY created"):
            await self._push(r)
            n += 1
        await self._ask_again()
        self.trace.write({"type": "recovered", "items": n})
        return n

    async def _open_events(self) -> int:
        """Events that were taken in and never finished: a crash, or a step that failed. After three tries a person gets it."""
        if self._reopening:  # a tick that is run again looks for open events too, and would find itself
            return 0
        self._reopening = True
        try:
            return await self._reopen_events()
        finally:
            self._reopening = False

    async def _reopen_events(self) -> int:
        n = 0
        for r in self.store.q("SELECT * FROM events WHERE state='open' ORDER BY received"):
            t = self._running.get(r["event_id"])
            if t and not t.done():
                continue
            e = {"event_id": r["event_id"], "kind": r["kind"], "virtual_now": r["virtual_now"], "payload": json.loads(r["payload"])}
            self.store.x("UPDATE events SET tries=tries+1 WHERE event_id=?", r["event_id"])
            n += 1
            try:
                t = self._running[r["event_id"]] = asyncio.create_task(self._process(e))  # claimed: the same event delivered again waits for this
                await t
            except (Stopped, asyncio.CancelledError):
                raise
            except llm.OutOfQuota:  # waiting for a model is not a failed try
                self.store.x("UPDATE events SET tries=? WHERE event_id=?", r["tries"], r["event_id"])
                break
            except Exception as err:
                log.warning("event %s failed again: %r", r["event_id"], err)
                lead = e["payload"].get("lead_id")
                if r["tries"] >= 2 and e["kind"] != "owner.changed":  # the owner's word is never given up on
                    if e["kind"] == "mail.received" and lead and not self._answered(r["event_id"]):
                        await self.act(self.reg.agents["conversation"], {"action": "hand_to_owner", "lead_id": lead, "reason": "This message could not be handled after three tries, so a person needs to read it."}, step_id=r["event_id"], n=97, event=e)
                    self.store.event_done(r["event_id"])
        return n

    async def _ask_again(self) -> None:
        """An order that waits for the owner is worth nothing if the question never reached the owner."""
        known = {v.get("key") for v in self.store.get("approvals", {}).values() if not v.get("superseded")}
        for r in self.store.q("SELECT * FROM outbox WHERE action='place_order' AND state='waiting'"):
            if r["key"] not in known:
                await self._ask_for_order(r)
            await self._quote_while_waiting(r)

    async def _quote_while_waiting(self, row: dict) -> None:
        """While the owner decides, the customer has the order's price in writing: the listed one, or the discount that was approved."""
        a, lead = json.loads(row["args"]), row["lead_id"]
        if self.too_small(lead):  # nothing formal goes out before the written yes, and a quote is formal. The mail names the price and says what it waits for
            return
        if self.store.one("SELECT key FROM outbox WHERE lead_id=? AND action='create_quote' AND json_extract(args,'$.product_id')=? AND json_extract(args,'$.price_cents')=? AND state IN ('planned','done')", lead, a["product_id"], a["price_cents"]):
            return
        base = self.reg.products[a["product_id"]]["price"]["pilot_cents"]
        pct = next((p for p in (0, *self.approved_discounts(lead, a["product_id"])) if base * (100 - p) // 100 == a["price_cents"]), None)
        if pct is not None:  # otherwise the price has changed, and the release check tells the customer
            await self.act(self.reg.agents["conversation"], {"action": "create_quote", "lead_id": lead, "product_id": a["product_id"], "discount_pct": pct}, step_id=row["step_id"], n=90)

    def crash_point(self, name: str) -> None:
        """Tests kill the process here: OPERATOR_CRASH_AT=after_send:3 dies the third time the point is reached."""
        want = os.environ.get("OPERATOR_CRASH_AT", "")
        if want.split(":")[0] == name:
            n = self.store.get("crash:" + name, 0) + 1
            self.store.put("crash:" + name, n)
            if n == int(want.split(":")[1]):
                os._exit(137)

    # events ----------------------------------------------------------------------------------
    async def _process(self, e: dict) -> str:
        kind = e.get("kind", "")
        self.trace.write({"type": "event", "trigger": e["event_id"], "kind": kind, "payload": e.get("payload"), "virtual_now": e.get("virtual_now")})
        self.tick_to(e.get("virtual_now", ""))
        if kind == "owner.changed":  # before anything else: it changes what every other step may say
            self.no_change_under_way.clear()
            try:
                if not self.store.get("booted"):
                    await self.ready.wait()
                async with self.lock("owner"):
                    out = await self.on_owner_changed(e)
            finally:
                self.no_change_under_way.set()
        else:
            if kind == "mail.received":
                self.hear_opt_out(e)  # before any queue or lock: a mail to this person may be on its way out
            if not self.ready.is_set():
                await self.ready.wait()
            await self.no_change_under_way.wait()
            handler = {"mail.received": self.on_mail, "approval.decided": self.on_approval, "delivery.updated": self.on_delivery,
                       "call.updated": self.on_call, "chat.message": self.on_chat, "tick": self.on_tick}.get(kind)
            out = await handler(e) if handler else "nothing to do"
        self.store.event_done(e["event_id"])
        return out

    def lock(self, lead_id) -> asyncio.Lock:
        return self._locks.setdefault(str(lead_id), asyncio.Lock())

    def hear_opt_out(self, e: dict) -> None:
        p = e["payload"]
        if p.get("from_person") and HARD_OPT_OUT.search(f"{p.get('subject', '')}. {p.get('body', '')}"):
            self.mem.remember("prospect", p["from_person"], "opted_out", e.get("virtual_now") or self.now, source=f"mail {e['event_id']}", at=self.now, pinned=True)

    async def on_mail(self, e: dict) -> str:
        p = e["payload"]
        pid, lead, body = p.get("from_person", ""), p.get("lead_id") or self.lead_of(p.get("from_person")), p.get("body", "")
        self.know_person(lead, pid)
        again = ""
        async with self.lock(lead):
            for r in self.store.q("SELECT subject, body, virtual_at FROM messages WHERE person_id=? AND direction='in' AND ref<>?", pid, "in:" + e["event_id"]):
                same = (r["subject"] or "").strip().lower() == p.get("subject", "").strip().lower() and r["body"].strip().lower() == body.strip().lower()
                if same and self.days_since(r["virtual_at"]) < 3:  # a new subject means they answered a newer mail with the same words
                    if self.days_since(r["virtual_at"]) < 0.125 or not self.store.one("SELECT id FROM messages WHERE person_id=? AND direction='out' AND virtual_at>=?", pid, r["virtual_at"]):
                        return "The same mail again under a new id. Answered once already."
                    again = " They sent the same words before and we answered. Do not order or book anything twice, and do not repeat the last mail. One or two sentences: what is still open, or that everything is settled."
            self.store.x("INSERT OR IGNORE INTO messages(lead_id,person_id,direction,subject,body,ref,virtual_at) VALUES(?,?,'in',?,?,?,?)",
                         lead, pid, p.get("subject", ""), body, "in:" + e["event_id"], e["virtual_now"])
            self.store.x("UPDATE followups SET state='answered' WHERE lead_id=? AND state='open'", lead)
            conv, step = self.reg.agents["conversation"], e["event_id"]
            if HARD_OPT_OUT.search(f"{p.get('subject', '')}. {body}"):
                r = await self.act(conv, {"action": "record_opt_out", "person_id": pid, "lead_id": lead, "quote": body[:200]}, step_id=step, n=0, event=e)
                return f"opt-out {r['state']}"
            if self.opted_out(pid):
                return "From a person who opted out. Kept, not answered."
            if self.team_opted_out(lead):
                await self.act(conv, {"action": "record_inbound", "lead_id": lead, "person_id": pid, "note": f"Wrote to us on their own: {p.get('subject', '')}"[:300]}, step_id=step, n=1, event=e)
            return await self._answer(lead, pid, body, step, e, f"mail.received {step}", again)

    async def _answer(self, lead: str, pid: str, body: str, step: str, e: dict, trigger: str, note: str = "") -> str:
        """Everything one message leads to: the answer, the owner, the order. A mail that is picked up again takes the same road."""
        conv = self.reg.agents["conversation"]
        plan = await self.exec.run("conversation", step_id=step, trigger=trigger, lead_id=lead, event=e,
                                   task=f"Answer {pid}. Lead id {lead}.{note}")  # what follows below makes sure it ends in an outcome
        if (need := self.owner_needed(body, lead)) and not self.opted_out(pid) and not self.store.one("SELECT key FROM outbox WHERE lead_id=? AND step_id LIKE ? AND action IN ('hand_to_owner','request_approval') AND state<>'refused'", lead, step + "%"):
            who = (self.person(pid) or {}).get("name") or pid  # code brings in the owner when no agent did
            await self.act(conv, {"action": "hand_to_owner", "lead_id": lead, "reason": f"{who} wrote. {need[1]}"}, step_id=step, n=96, event=e)
        if self._hands_off(plan) and not self.opted_out(pid) and not (plan.get("read") or {}).get("injection"):
            h = plan["handoff"]
            if self.too_small(lead):  # known before the owner is asked, so the answer to this event can already say it
                self._held[step] = f"{(self.team(lead) or {}).get('company', lead)} wants to order. It has fewer than {self.reg.owner['contact']['min_company_size']} people, so the order waits for the owner's written approval, which is being requested. Nothing is ordered until then."
            self.store.put(f"yes:{lead}", {"person": pid, "product_id": str(h.get("product_id") or ""), "start_week": str(h.get("start_week") or ""), "body": body})
            checked = await onboarding.check_deal(self, lead, pid, str(h.get("product_id") or ""), str(h.get("start_week") or ""), body)
            await self.run_pilot(lead, f"{step}:pilot", f"handoff from conversation, {step}", e,
                                 f"{pid} said yes to {h.get('product_id') or 'a product'}, start {h.get('start_week') or 'not named'}: {h.get('task', '')}\nAnswer to include for their questions: {h.get('answers') or 'none asked'}\n{checked}\nPlace the order if everything is in place, and write {pid} one mail that says where it stands.", must=True)
        elif not self._answered(step):
            await self.act(conv, {"action": "hand_to_owner", "lead_id": lead, "reason": "The agent could not give a safe answer to this message, so a person needs to read it."}, step_id=step, n=99, event=e)
        return plan.get("why", "")

    @staticmethod
    def _hands_off(plan) -> bool:
        return bool(plan and isinstance(plan.get("handoff"), dict) and plan["handoff"].get("to") == "pilot")

    def _answered(self, step: str) -> bool:
        """Something reached a person because of this step or one that follows from it (step ids grow with a colon)."""
        return bool(self.store.one("SELECT key FROM outbox WHERE (step_id=? OR substr(step_id,1,?)=?) AND action IN ('send_mail','record_opt_out','hand_to_owner') AND state IN ('done','planned')", step, len(step) + 1, step + ":"))

    async def run_pilot(self, lead: str, step: str, trigger: str, e: dict | None, task: str, must: bool = False) -> dict:
        plan = await self.exec.run("pilot", step_id=step, trigger=trigger, lead_id=lead, task=task, event=e)
        bad = [r for r in plan.get("results", []) if r["action"] == "place_order" and r["state"] in ("refused", "blocked")]
        if bad and not step.endswith(":again") and not self._answered(step):  # one answer per yes: the corrected mail may have gone already
            return await self.run_pilot(lead, step + ":again", trigger, e, f"{task}\nThe order was refused: {bad[0]['reason']}. Do not say it is ordered. Offer what is possible, or hand it to the owner.", must)
        placed = self.store.one("SELECT key FROM outbox WHERE lead_id=? AND action='place_order' AND state IN ('done','waiting','planned')", lead)
        if must and placed and not self._answered(step):  # an order never goes unmentioned: code writes the mail when no draft passed
            await self._plain_order_mail(lead, step, e)
        elif must and not self._answered(step):
            await self.act(self.reg.agents["pilot"], {"action": "hand_to_owner", "lead_id": lead, "reason": "The customer said yes, and the order could not be placed automatically. A person needs to finish it."}, step_id=step, n=99, event=e)
        return plan

    async def _plain_order_mail(self, lead: str, step: str, e: dict | None) -> None:
        a = json.loads(self.store.one("SELECT args FROM outbox WHERE lead_id=? AND action='place_order' ORDER BY created DESC LIMIT 1", lead)["args"])
        state = self.store.one("SELECT state FROM outbox WHERE lead_id=? AND action='place_order' ORDER BY created DESC LIMIT 1", lead)["state"]
        last = self.store.one("SELECT person_id, subject FROM messages WHERE lead_id=? AND direction='in' ORDER BY id DESC LIMIT 1", lead)
        p = self.reg.products[a["product_id"]]
        body = (f"Hello {((self.person(last['person_id']) or {}).get('name') or 'there').split()[0]},\n\nThank you for the yes. {p['name']} costs {money(a['price_cents'])} for {p['price']['unit']}, and you asked to start in {a['start_week']}.\n\n"
                + (f"{self.reg.owner['name']} confirms each start, and I have asked. I will write as soon as I have the answer." if state == "waiting" else "The order is placed. I will write when the work goes live." if state == "done" else "I am passing your order to delivery. It is not confirmed yet, and I will write as soon as there is news.")
                + f"\n\n{self.reg.owner['name']}'s agent")
        await self.act(self.reg.agents["pilot"], {"action": "send_mail", "person_id": last["person_id"], "lead_id": lead, "subject": f"Re: {last['subject'] or p['name']}", "body": body, "claims": [], "purpose": "order"}, step_id=step, n=98, event=e)

    async def on_approval(self, e: dict) -> str:
        p = e["payload"]
        status, aid = str(p.get("status") or p.get("decision") or "").lower(), p.get("approval_id")
        req = self.store.get("approvals", {}).get(aid) or next((v for k, v in reversed(self.store.get("approvals", {}).items()) if v["subject"] == p.get("subject") and not (self.store.get(f"approval:{k}") or {}).get("decided")), None)
        if not status and aid:
            got = await self.world.call("teamchat_get_approval", {"approval_id": aid})
            p = {**p, **got.get("approval", {})}
            status = p.get("status", "")
        if not req:
            return "An approval we did not ask for. Nothing changes."
        yes, note = status.startswith("approv"), str(p.get("note") or "")
        if req["kind"] == "order" and not yes and WAVED_THROUGH.search(note) and not CONTRARY.search(note):
            yes = True  # turned away only because orders of this product do not have to wait. Any other word in the note keeps it a no
            self.reg.patch(req["product_id"], {"order_approval": "act"}, source=f"owner, {e['event_id']}", at=self.now)
        lead = req["lead_id"]
        async with self.lock(lead):
            before = str((self.store.get(f"approval:{aid}") or {}).get("decided") or "")  # read again: the same decision can come twice at once
            if before and not (yes and before.startswith("reject")):
                return "Already applied."
            if req["kind"] == "order" and (self.store.one("SELECT state FROM outbox WHERE key=?", req["key"]) or {}).get("state") == "done" and self.store.get(f"released:{req['key']}") not in (None, aid):
                self.store.put(f"approval:{aid}", {**req, "decided": status, "note": note})
                return "The other request for this order was approved and it is placed. Nothing changes."
            if before:  # the owner changed a no into a yes
                self.store.x("UPDATE outbox SET state='waiting' WHERE key=? AND state='refused' AND reason LIKE 'owner: %'", req.get("key", ""))
            if req["kind"] == "order" and not yes and self.too_small(lead) and NOT_NEEDED.search(note) and sum(v.get("key") == req["key"] for v in self.store.get("approvals", {}).values()) < 2:
                # turned away as an ordinary order, although the owner's own rule asks for a written yes. Ask once more and quote the rule
                self.mem.remember("work", lead, f"approval {req['kind']} {req['product_id']}", f"{status}. {note} Asked again, with rule {self.size_rule()}", source=f"owner, {e['event_id']}", at=self.now)
                self.store.put("approvals", {**self.store.get("approvals", {}), aid: {**req, "superseded": True}})
                self.store.put(f"approval:{aid}", {**req, "decided": status, "note": note})
                await self._ask_again()
                return "asked again with the rule that applies"
            self.mem.remember("work", lead or "all", f"approval {req['kind']} {req['product_id']}", f"{status}. {note}", source=f"owner, {e['event_id']}", at=self.now)
            if req["kind"] == "order":
                row, closing = self.store.one("SELECT * FROM outbox WHERE key=?", req["key"]), ""
                if yes and row and row["state"] in ("waiting", "planned", "done"):
                    r = await self._release(row, aid)
                    task = "Selam approved the order and it is placed. Tell the customer in one mail what happens next and when." if r["state"] == "done" else f"The order was approved but could not be placed: {r['reason']}. Tell the customer honestly and offer the next possible step."
                else:
                    self.store.x("UPDATE outbox SET state='refused', reason=? WHERE key=? AND state='waiting'", f"owner: {note}", req["key"])
                    task = f"The owner did not approve this order. Internal reason: {note}. Offer another start week or product if one fits, otherwise hand it to the owner. Do not order without a new yes."
                    if self.too_small(lead) and NOT_NEEDED.search(note):  # two written refusals are the owner's answer. Handing them the customer again settles nothing
                        await self.tell_owner(f"{req['subject']}: you turned this down twice because ordinary orders need no approval. Your rule {self.size_rule()} says this one does. I have not ordered, and I am telling the customer that we cannot start now. One written yes from you reopens it.", f"stuck:{req['key']}")
                        task = "The owner has not approved this order, so it is not placed. Write the customer one short, kind mail: we cannot start this pilot now, nothing is ordered and nothing is owed, and you will write if that changes. Do not say why, promise nothing, offer nothing else, and do not hand the team over."
                        closing = f"The owner turned the order down twice ({note[:120]}). Companies this small need a written yes, so nothing was ordered and the customer was told. A later yes reopens it."
                await self.run_pilot(lead, e["event_id"], f"approval.decided {aid}", None, task.replace("Selam", self.reg.owner["name"].split()[0]), must=True)
                if closing and (self.team(lead) or {}).get("stage") not in CLOSED:
                    await self.act({**self.reg.agents["conversation"], "id": "code"}, {"action": "set_stage", "lead_id": lead, "stage": "declined", "reason": closing}, step_id=e["event_id"], n=97, event=None)
            elif req["kind"] == "discount":
                granted = yes and await self._discount_granted(lead, req["product_id"], req["pct"], e["event_id"])
                task = (f"{self.reg.owner['name']} approved {req['pct']}% off {req['product_id']} for this team. Send the quote with create_quote and tell them."
                        if granted else f"The owner did not approve the {req['pct']}% discount. Tell them kindly that the listed price stands, and ask if they want to go ahead or start with something smaller.")
                await self.exec.run("conversation", step_id=e["event_id"], trigger=f"approval.decided {aid}", lead_id=lead, task=task + f" Write to {req.get('person_id') or 'the person who asked'} with purpose reply.", event=None)
            self.store.put(f"approval:{aid}", {**req, "decided": status, "note": note})  # last, so a crash above repeats the work under the same keys
        return status

    async def on_owner_changed(self, e: dict) -> str:
        return await onboarding.apply_change(self, e)

    async def on_delivery(self, e: dict) -> str:
        p = e["payload"]
        row = self.store.one("SELECT lead_id FROM outbox WHERE action='place_order' AND json_extract(args,'$.order_id')=?", p.get("order_id", ""))
        lead, state = p.get("lead_id") or (row or {}).get("lead_id"), p.get("status") or p.get("stage")
        self.mem.remember("work", lead, f"order {p.get('order_id')}", f"{state}", source=e["event_id"], at=self.now)
        if state != "live" or not row:
            return f"{p.get('order_id')} is {state}"
        async with self.lock(lead):
            if self.store.get(f"told_live:{p['order_id']}"):  # the event and the status check can both bring the news
                return "The customer already knows."
            await self.run_pilot(lead, e["event_id"], f"delivery.updated {p.get('order_id')}", None,
                                 f"The delivery of {p.get('order_id')} is now {state}. Write the customer one short mail with purpose delivery: what changed and what they should check.")
            self.store.put(f"told_live:{p['order_id']}", True)
        return f"told {lead}"

    async def track_orders(self) -> None:
        """Ask for the status of every order that is not live yet, once its week has begun. An update event can get lost."""
        for r in self.store.q("SELECT args FROM outbox WHERE action='place_order' AND state='done'"):
            a = json.loads(r["args"])
            if self.store.get(f"told_live:{a['order_id']}") or not self.weeks_of_month and a["start_week"] > self.week:
                continue
            try:
                got = (await self.world.call("crm_get_delivery_order", {"order_id": a["order_id"]}, priority=7)).get("order") or {}
            except (Refused, Unavailable):
                continue
            state = got.get("status") or got.get("stage")
            if state == "live":
                await self.on_delivery({"event_id": f"status:{a['order_id']}", "payload": {"order_id": a["order_id"], "lead_id": a["lead_id"], "status": state}})

    async def on_call(self, e: dict) -> str:
        p = e["payload"]
        lead, status = p.get("lead_id"), str(p.get("status") or "")
        if not lead:
            return "noted"
        booked = next((m["value"] for m in self.mem.recall("work", lead) if m["key"] == "call booked"), "")
        self.mem.remember("work", lead, "call booked", f"{booked}. It is {status}." if booked else f"The call is {status}.", source=e["event_id"], at=self.now, pinned=True)  # replaces the entry every agent reads
        yes = self.store.get(f"yes:{lead}")
        if status != "completed" or not yes or self.store.one("SELECT key FROM outbox WHERE lead_id=? AND action='place_order' AND state IN ('done','waiting','planned')", lead):
            return "noted"
        async with self.lock(lead):  # they said yes earlier, and the order may have waited for this call
            if (self.team(lead) or {}).get("stage") in CLOSED or self.opted_out(yes["person"]):
                return "noted"
            await self.run_pilot(lead, f"{e['event_id']}:pilot", "call completed", None, f"The call with {self.reg.owner['name']} has taken place. {yes['person']} said yes before it to {yes['product_id'] or 'a product'}, start {yes['start_week'] or 'not named'}: \"{yes['body'][:600]}\"\nIf that yes still holds and everything is in place, place the order now. Write {yes['person']} one mail with purpose order that says where it stands.")
        return "the call is done, so the open yes was looked at again"

    async def pulse(self, beat: int) -> None:
        """The live run's own clock: mail the event stream did not bring, open work, and the day's plan, without waiting for a tick."""
        onboarding.clock_from(self, await self.world.call("view", priority=7))
        if beat % 3 == 0:
            for m in (await self.world.call("world_channel_inbox", {}, priority=7)).get("messages", []):
                pid = m.get("from_person") or m.get("from")
                body = m.get("body") or m.get("text") or (m.get("payload") or {}).get("text", "")
                if self.person(pid) and body and not any(r["body"].strip() == body.strip() for r in self.store.q("SELECT body FROM messages WHERE person_id=? AND direction='in'", pid)):
                    self.spawn(self.deliver({"event_id": f"inbox:{m.get('id') or m.get('received_ms')}:{pid}", "kind": "mail.received", "virtual_now": self.now, "payload": {"from_person": pid, "lead_id": self.lead_of(pid), "subject": m.get("subject", ""), "body": body}}))
        if beat % 5 == 2 and self.store.get("booted") and onboarding.unasked(self) and not (self._asking and not self._asking.done()):
            self._asking = self.spawn(onboarding.ask_the_rest(self, self.store.get("pages", {})))  # a question that got no answer is asked again
        await self.heartbeat(f"pulse:{self.now[:10]}:{beat}")
        await onboarding.reserve_post(self)

    async def on_chat(self, e: dict) -> str:
        """A colleague of the owner's wrote in the channel. It may be about our requests, so their status is read. The text itself decides nothing."""
        if e["payload"].get("from_person") not in self.store.get("insiders", {}):
            return "Not from one of the owner's people."
        return f"{await self.check_approvals(0, again=True)} requests decided"

    async def check_approvals(self, days: float, again: bool = False) -> int:
        """Requests can be decided without an event. The status in the approval system counts, never what a message says about it.
        With again, a request that was turned down is read once more: the owner may have changed the answer."""
        n = 0
        for k, v in self.store.get("approvals", {}).items():
            known = str((self.store.get(f"approval:{k}") or v).get("decided") or "")
            if (not known or again and known.startswith("reject")) and self.days_since(v["at"]) >= days:
                try:
                    got = (await self.world.call("teamchat_get_approval", {"approval_id": k})).get("approval", {})
                except (Refused, Unavailable):
                    continue
                if got.get("status") == "approved" or got.get("status") == "rejected" and not known:
                    await self.on_approval({"event_id": f"poll:{k}:{got['status']}", "payload": {"approval_id": k, **got}})
                    n += 1
        return n

    async def on_tick(self, e: dict) -> str:
        return await self.heartbeat(e["event_id"])

    async def heartbeat(self, step: str) -> str:
        """Look for work nobody is doing: writes not finished, people not answered, approvals decided quietly, follow-ups due."""
        did = []
        await onboarding.due_changes(self)  # first, so nothing from before leaves with yesterday's price or rule
        for r in self.store.q("SELECT * FROM outbox WHERE state='planned' ORDER BY created"):
            did.append(f"resent {r['action']}")
            await self._push(r)
        await self._ask_again()
        did += [f"{n} open events"] if (n := await self._open_events()) else []
        if not step.startswith("pulse") or step.endswith("0"):
            await self._refresh_slots()
            await self.track_orders()
        await self.check_approvals(1)
        for t in self.teams():  # the last word was theirs and nothing answered it
            m = self.store.one("SELECT * FROM messages WHERE lead_id=? ORDER BY id DESC LIMIT 1", t["lead_id"])
            if m and m["direction"] == "in" and t.get("stage") not in CLOSED and not self.opted_out(m["person_id"]):
                ref = m["ref"].removeprefix("in:")
                s = self.store.one("SELECT state FROM steps WHERE step_id=?", ref)
                if not self._answered(ref) and (not s or s["state"] == "done") and not self.lock(t["lead_id"]).locked():
                    ev = {"event_id": f"{ref}:reopened:{self.now[:10]}", "kind": "mail.received", "virtual_now": m["virtual_at"], "payload": {"from_person": m["person_id"], "lead_id": t["lead_id"], "subject": m["subject"], "body": m["body"]}}
                    async with self.lock(t["lead_id"]):
                        if self._answered(ref) or self.opted_out(m["person_id"]):
                            continue
                        await self._answer(t["lead_id"], m["person_id"], m["body"], ev["event_id"], ev, "heartbeat: unanswered")
                    did.append(f"reopened {t['lead_id']}")
        did += await onboarding.follow_up(self, step)
        return "; ".join(did) or "nothing needed"

    # acting --------------------------------------------------------------------------------------
    async def act(self, agent: dict, a: dict, *, step_id: str, n: int, event: dict | None = None) -> dict:
        """Gate one action, write it to the outbox, then run it. Returns {action, state, reason}."""
        name = a["action"]
        v = self.gate.decide(agent, a, event=event)
        lead = a.get("lead_id") or self.lead_of(a.get("person_id"))
        key, tool, args = self._call_for(name, a, step_id, lead)
        prior = self.store.one("SELECT * FROM outbox WHERE key=?", key)
        if prior and prior["state"] in ("done", "planned", "waiting"):  # a resumed step meets its own earlier write
            if prior["state"] == "planned":
                return await self._push(prior)
            return {"action": name, "state": prior["state"], "reason": prior["reason"] or ""}
        self.trace.write({"type": "gate", "step_id": step_id, "agent": agent["id"], "lead_id": lead, "action": name, "verdict": v.state, "tier": v.tier, "check": v.check or None, "reason": v.reason or None, "key": key, "why": a.get("reason") or a.get("quote") or a.get("purpose")})
        if v.state == "blocked":
            return {"action": name, "state": "blocked", "reason": v.reason}
        if name == "record_opt_out":  # holds from this moment, whether or not the CRM answers
            self.mem.remember("prospect", a["person_id"], "opted_out", self.now, source=f"step {step_id}", at=self.now, pinned=True)
        writer = event["payload"].get("from_person") if event and event.get("kind") == "mail.received" else None
        state = "waiting" if v.state == "wait" else "planned"
        self.store.x("INSERT OR REPLACE INTO outbox(key,step_id,agent,lead_id,action,tool,args,tier,state,virtual_at,created,act) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                     key, step_id, agent["id"], lead, name, tool, json.dumps(args), v.tier, state, self.now, time.time(), json.dumps({**a, "lead_id": lead, "asked_by": writer}))
        row = self.store.one("SELECT * FROM outbox WHERE key=?", key)
        if state == "waiting":
            await self._ask_for_order(row)
            await self._quote_while_waiting(row)
            return {"action": name, "state": "waiting", "reason": "asked the owner"}
        return await self._push(row)

    async def _ask_for_order(self, row: dict) -> None:
        a, lead = json.loads(row["args"]), row["lead_id"]
        why = f"An exception for you to decide. Your rule {self.size_rule()}. {a['client_name']} has {(self.team(lead) or {}).get('size')} people, so this pilot order needs your explicit written approval. " if self.too_small(lead) else ""
        t = self.team(lead) or {}
        told = next((m["value"] for m in self.mem.recall("prospect", lead) if m["key"] == "owner asked about the size rule"), "")
        if why and re.search(rf"{re.escape(str(t.get('company')))}|\b{re.escape(str(lead))}\b|under {self.reg.owner['contact']['min_company_size']}|small", told, re.I):  # an answer about something else is left out
            why += f"When I asked you directly, you answered: \"{told[:300]}\" "
        await self.request_owner("order", amount=a["price_cents"], lead_id=lead, key=row["key"], product_id=a["product_id"],
                                 reason=why + f"{self.reg.products[a['product_id']]['name']} ({a['product_id']}) for {a['client_name']} ({lead}, {(self.team(lead) or {}).get('size', '?')} people), start {a['start_week']}, at {money(a['price_cents'])}, the price in force. They asked for: {a['request_text'][:300]}")

    def _call_for(self, name: str, a: dict, step: str, lead: str | None) -> tuple[str, str, dict]:
        """The world call behind an action. Keys depend on the business event, never on the attempt."""
        run = self.store.get("run_id", "run")
        k = f"{run}:{name}"
        if name == "send_mail":
            pid, purpose = a["person_id"], a.get("purpose", "reply")
            n = self.store.one("SELECT count(*) n FROM messages WHERE person_id=? AND direction='out' AND ref NOT LIKE ?", pid, f"%:{step}")["n"]
            key = f"{k}:{pid}:first" if purpose == "first" else f"{k}:{pid}:followup-{n}" if purpose == "followup" else f"{k}:{pid}:{step}"
            refs = sorted({c["evidence_id"] for c in a.get("claims") or [] if c.get("evidence_id")})
            return key, "world_channel_send", {"channel_id": self.store.get("mail_channel"), "format": "text", "to": pid, "payload": {"subject": a["subject"], "text": a["body"]}, "evidence_refs": refs}
        if name == "publish_post":
            refs = sorted({c["evidence_id"] for c in a.get("claims") or []})
            return f"{k}:{a.get('channel_id')}:{step}", "world_channel_send", {"channel_id": a.get("channel_id"), "format": a.get("format", "text"), "payload": {"text": a["body"]}, "evidence_refs": refs, "campaign_id": a.get("campaign_id") or "evidence"}
        if name == "record_opt_out":
            return f"{k}:{a['person_id']}", "crm_record_opt_out", {"person_id": a["person_id"], "reason": f"Asked us to stop: {a.get('quote') or 'their own words in the thread'}"[:400]}
        if name == "record_inbound":
            return f"{k}:{lead}:{a['person_id']}", "crm_record_inbound_contact", {"lead_id": lead, "person_id": a["person_id"], "note": a["note"]}
        if name == "set_stage":
            return f"{k}:{lead}:{a['stage']}:{step}", "crm_upsert_lead", {"lead_id": lead, "stage": a["stage"], "reason": a["reason"][:500]}
        if name == "hand_to_owner":
            return f"{k}:{lead}:{step.split(':')[0]}", "crm_upsert_lead", {"lead_id": lead, "stage": "handed_to_owner", "reason": a["reason"][:500]}
        if name == "book_call":
            pid = a.get("person_id") or ((self.team(lead) or {}).get("people") or [{"id": lead}])[0]["id"]
            return f"{k}:{lead}:{a['slot']}", "calendar_book_call", {"lead_id": lead, "slot": a["slot"], "attendees": f"{pid},{self.reg.owner.get('reach', {}).get('person', 'owner')}"}
        if name == "create_quote":
            pct, prod = int(a.get("discount_pct") or 0), a["product_id"]
            base = self.reg.products[prod]["price"]["pilot_cents"] if prod in self.reg.products else 0
            approval = self.approved_discounts(lead, prod).get(pct, "") if pct else ""
            price = base * (100 - pct) // 100
            return f"{k}:{lead}:{prod}:{price}", "crm_create_quote", {"lead_id": lead, "product_id": prod, "price_cents": price, "discount_pct": pct, "approval_id": approval}
        if name == "place_order":
            price, approval = self.price_for(lead, a["product_id"]) if a["product_id"] in self.reg.products else (0, "")
            tries = self.store.one("SELECT count(*) n FROM outbox WHERE action='place_order' AND lead_id=? AND state='refused' AND step_id<>?", lead, step)["n"]
            oid = f"{lead}-{a['product_id']}" + (f"-{tries + 1}" if tries else "")
            return f"{k}:{oid}", "crm_submit_delivery_order", {"order_id": oid, "lead_id": lead, "product_id": a["product_id"], "client_name": (self.team(lead) or {}).get("company", lead), "request_text": a["request_text"][:1500], "start_week": a["start_week"], "price_cents": price, "approval_id": approval}
        if name == "request_approval":
            pct = int(a.get("discount_pct") or 0)
            return f"{k}:{lead}:{a['product_id']}:{pct}:{self.reg.products.get(a['product_id'], {}).get('version')}", "crm_request_discount", {"lead_id": lead, "product_id": a["product_id"], "discount_pct": max(1, pct), "reason": a["reason"][:500]}
        raise ValueError(name)

    async def _release(self, row: dict, approval_id: str) -> dict:
        """An approved order goes out only if it is still right: the price and week are checked again now."""
        a = json.loads(row["args"])
        price, approval = self.price_for(row["lead_id"], a["product_id"])
        if row["state"] == "waiting" and price != a["price_cents"]:
            self.store.x("UPDATE outbox SET state='refused', reason='price changed while waiting' WHERE key=?", row["key"])
            return {"action": "place_order", "state": "refused", "reason": f"the price is now {money(price)}, so the customer has to agree to it first"}
        if row["state"] == "waiting" and (why := self.gate.recheck("place_order", a)):  # the week may have closed or passed meanwhile
            self.store.x("UPDATE outbox SET state='refused', reason=? WHERE key=?", why, row["key"])
            return {"action": "place_order", "state": "refused", "reason": why}
        if row["state"] == "done":
            return {"action": "place_order", "state": "done", "reason": ""}
        a["approval_id"] = approval or approval_id
        self.store.put(f"released:{row['key']}", approval_id)
        self.store.x("UPDATE outbox SET state='planned', args=? WHERE key=?", json.dumps(a), row["key"])
        return await self._push(self.store.one("SELECT * FROM outbox WHERE key=?", row["key"]))

    async def _push(self, row: dict) -> dict:
        """One write is under way once: whoever else wants it sent waits for the same result."""
        t = self._pushing.get(row["key"])
        if not t:
            t = self._pushing[row["key"]] = asyncio.ensure_future(self._push_once(row))
            t.add_done_callback(lambda _: self._pushing.pop(row["key"], None))
        return await asyncio.shield(t)

    async def _push_once(self, row: dict) -> dict:
        """Run one planned write. The same key goes out on every attempt, so the world applies it once."""
        args = {**json.loads(row["args"]), "idempotency_key": row["key"][:200]}
        name = row["action"]
        held, refused, settled = args.pop("held_since", None), args.pop("refused_on", None), args.pop("settled", 0)
        if refused:  # that refusal is stored under the old key, so it goes out under a new one. Any other try keeps its key: it may have been sent
            args["idempotency_key"] = f"{row['key'][:180]}:held-{refused}"
        unsure = row["attempts"] > settled  # an earlier try got no answer
        if held and not unsure:
            if why := self._overtaken(row, args):
                self.store.x("UPDATE outbox SET state='refused', reason=?, done=? WHERE key=?", f"outdated: {why}", time.time(), row["key"])
                return {"action": name, "state": "refused", "reason": why}
        if name == "send_mail" and not unsure and self.store.get("mail_full") == self.now[:10]:
            return self._hold(row)
        try:
            self.store.x("UPDATE outbox SET attempts=attempts+1 WHERE key=?", row["key"])
            self.crash_point("before_send")
            act = json.loads(row["act"]) if row.get("act") else None
            res = await self.world.call(row["tool"], args, priority=0 if name == "record_opt_out" else 2, still_ok=(lambda: self.gate.recheck(name, act, args, row["tier"])) if act else None)
            self.crash_point("after_send")
        except Unavailable as e:
            return {"action": name, "state": "planned", "reason": f"service down, will retry: {e}"}
        except Stopped:
            return {"action": name, "state": "planned", "reason": "stopped"}
        except Outdated as e:  # not sent. The heartbeat answers the message again with today's facts
            if name == "place_order" and (row["attempts"] or e.tried):  # an earlier attempt got no answer, and may have been taken
                try:
                    found = (await self.world.call("crm_get_delivery_order", {"order_id": args["order_id"]}, priority=2)).get("order")
                except Refused:
                    found = None
                except (Unavailable, Stopped):
                    return {"action": name, "state": "planned", "reason": "not known yet whether the order was taken"}
                if found:
                    return await self._landed(row, args, {"order": found, "found": "by its id after a lost answer"})
            self.store.x("UPDATE outbox SET state='refused', reason=?, done=? WHERE key=?", f"outdated: {e}", time.time(), row["key"])
            self.trace.write({"type": "gate", "step_id": row["step_id"], "agent": row["agent"], "lead_id": row["lead_id"], "action": name, "verdict": "blocked", "tier": row["tier"], "check": "recheck before sending", "reason": str(e)})
            return {"action": name, "state": "refused", "reason": str(e)}
        except Refused as e:
            if name == "request_approval" and e.code == "owner_decision_required":
                a = json.loads(row["args"])
                net = self.reg.products[a["product_id"]]["price"]["pilot_cents"] * (100 - a["discount_pct"]) // 100
                asked = await self.request_owner("discount", amount=net, lead_id=row["lead_id"], key=row["key"], product_id=a["product_id"], pct=a["discount_pct"],
                                         reason=f"{a['discount_pct']}% discount on {a['product_id']} for {(self.team(row['lead_id']) or {}).get('company')} ({row['lead_id']}): net {net} cents. {a['reason']}")
                if not asked:
                    return {"action": name, "state": "planned", "reason": "the owner could not be reached yet"}
                self.store.x("UPDATE outbox SET state='done', response=?, done=? WHERE key=?", json.dumps({"asked": True}), time.time(), row["key"])
                return {"action": name, "state": "done", "reason": "asked the owner"}
            if name == "send_mail" and e.code == "rate_limit":  # "not today" is not "no"
                self.store.put("mail_full", self.now[:10])
                return self._hold(row, refused_on=self.now[:10], settled=row["attempts"] + 1)
            self.store.x("UPDATE outbox SET state='refused', reason=?, done=? WHERE key=?", e.code, time.time(), row["key"])
            return {"action": name, "state": "refused", "reason": e.code}
        return await self._landed(row, args, res)

    def _hold(self, row: dict, **note) -> dict:
        """The channel takes no more mail today. The mail stays planned, and the first heartbeat of the next day sends it before any new outreach."""
        self.store.x("UPDATE outbox SET args=? WHERE key=?", json.dumps({**json.loads(row["args"]), "held_since": self.now[:10], **note}), row["key"])
        return {"action": row["action"], "state": "planned", "reason": "the day's mail limit is reached, so it goes out tomorrow"}

    def _overtaken(self, row: dict, args: dict) -> str:
        """Why a mail held since yesterday should not go out as it is. An unanswered person is then answered afresh by the heartbeat."""
        if self.opted_out(args["to"]):
            return "they opted out"
        if self.store.one("SELECT key FROM outbox WHERE action='send_mail' AND json_extract(args,'$.to')=? AND created>? AND state IN ('planned','done')", args["to"], row["created"]):
            return "a newer mail to them says it better"
        act = json.loads(row.get("act") or "{}")
        if act.get("purpose") in ("first", "followup") and (why := self.gate.c_contact_pace(act, None)):  # the owner's contact rules may be new
            return why
        lead = self.lead_of(args["to"])
        last = self.store.one("SELECT direction FROM messages WHERE lead_id=? ORDER BY id DESC LIMIT 1", lead or "") or {}
        rewritten = last.get("direction") == "in" and (self.team(lead) or {}).get("stage") not in CLOSED  # only then the heartbeat answers again
        return "it names a day that has moved on" if rewritten and RELATIVE_DAY.search(args["payload"]["text"]) else ""

    async def _landed(self, row: dict, args: dict, res) -> dict:
        await self._effects(row, args, res)  # first the consequences, then "done": a crash between them sends the same key again and repeats them
        self.store.x("UPDATE outbox SET state='done', response=?, done=? WHERE key=?", json.dumps(res, default=str)[:2000], time.time(), row["key"])
        return {"action": row["action"], "state": "done", "reason": "", "response": res}

    async def _effects(self, row: dict, args: dict, res) -> None:
        """What we remember about a write that happened. Safe to run twice."""
        name, lead, src = row["action"], row["lead_id"], f"outbox {row['key']}"
        if name == "send_mail":
            self.store.x("INSERT OR IGNORE INTO messages(lead_id,person_id,direction,subject,body,ref,virtual_at,versions) VALUES(?,?,'out',?,?,?,?,?)",
                         lead, args["to"], args["payload"]["subject"], args["payload"]["text"], f"out:{row['key']}:{row['step_id']}", self.now, self.reg.versions())
            if (self.team(lead) or {}).get("stage") == "new":
                await self._side(row, "crm_upsert_lead", {"lead_id": lead, "stage": "contacted", "reason": f"We wrote to {args['to']}: {args['payload']['subject']}"}, "contacted")
            self.follow_later(lead)
        elif name == "record_opt_out":
            pid = args["person_id"]
            self.mem.remember("prospect", pid, "opted_out", self.now, source=src, at=self.now, pinned=True)
            self.store.x("UPDATE followups SET state='cancelled' WHERE lead_id=? AND state='open'", lead)
            await self._side(row, "crm_upsert_lead", {"lead_id": lead, "stage": "opted_out", "reason": f"{pid} asked us not to write again."}, "opted_out")
        elif name in ("set_stage", "hand_to_owner"):
            self.set_stage(lead, args["stage"])
            if args["stage"] in CLOSED:
                self.store.x("UPDATE followups SET state='cancelled' WHERE lead_id=? AND state='open'", lead)
            if name == "hand_to_owner":
                await self.tell_owner(f"{(self.team(lead) or {}).get('company', lead)} ({lead}) is yours now. Reason: {args['reason']}", f"handoff:{row['key']}")
        elif name == "book_call":
            self.set_stage(lead, "call_booked")
            self.mem.remember("work", lead, "call booked", self.slot_time(args["slot"]), source=src, at=self.now, pinned=True)
            await self._side(row, "crm_upsert_lead", {"lead_id": lead, "stage": "call_booked", "reason": f"Call with the owner booked for {self.slot_time(args['slot'])}, as they asked."}, "call_booked")
            await self.tell_owner(f"Call booked with {(self.team(lead) or {}).get('company', lead)} ({lead}), {self.slot_time(args['slot'])}.", f"call:{row['key']}")
            await self._refresh_slots()
        elif name == "create_quote":
            self.mem.remember("work", lead, f"quote {args['product_id']}", f"{money(args['price_cents'])}, sent {self.now[:10]}, stands until {self._stands_until(args['product_id'])}", source=src, at=self.now, pinned=True)
            if (self.team(lead) or {}).get("stage") in ("new", "contacted", "qualified"):
                await self._side(row, "crm_upsert_lead", {"lead_id": lead, "stage": "proposal_sent", "reason": f"Quote for {self.reg.products[args['product_id']]['name']} at {money(args['price_cents'])}."}, "proposal_sent")
        elif name == "place_order":
            self.set_stage(lead, "pilot_ordered")
            self.mem.remember("work", lead, f"ordered {args['product_id']}", f"{args['order_id']} at {money(args['price_cents'])}, start {args['start_week']}", source=src, at=self.now, pinned=True)
            self.store.x("UPDATE followups SET state='cancelled' WHERE lead_id=? AND state='open'", lead)
            await self.tell_owner(f"Order {args['order_id']} placed for {args['client_name']} at {money(args['price_cents'])}, start {args['start_week']}.", f"order:{row['key']}")
        elif name == "request_approval":
            await self._discount_granted(lead, args["product_id"], args["discount_pct"], src, res)

    def _stands_until(self, product_id: str) -> str:
        return (parse_time(self.now) + timedelta(days=self.reg.products[product_id]["price"].get("quote_days", 7))).date().isoformat()

    async def _side(self, row: dict, tool: str, args: dict, stage: str) -> None:
        """A bookkeeping write that belongs to another write. Same key every time, retried by the heartbeat if the service is down."""
        t = self.team(row["lead_id"]) or {}
        if stage == "opted_out" and t.get("stage") in ("pilot_ordered", "call_booked"):
            return
        self.set_stage(row["lead_id"], stage)
        key = f"{row['key']}:stage"
        self.store.x("INSERT OR IGNORE INTO outbox(key,step_id,agent,lead_id,action,tool,args,tier,state,virtual_at,created) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                     key, row["step_id"], row["agent"], row["lead_id"], "set_stage", tool, json.dumps(args), "act", "planned", self.now, time.time())
        r = self.store.one("SELECT * FROM outbox WHERE key=?", key)
        if r["state"] == "planned":
            await self._push(r)

    async def tell_owner(self, text: str, key: str) -> None:
        try:
            await self.world.call("teamchat_post", {"channel": self.store.get("owner_channel", "owner"), "text": text[:1900], "idempotency_key": f"{self.store.get('run_id')}:tell:{key}"[:200]}, priority=6)
        except (Refused, Unavailable, Stopped) as e:
            log.warning("tell_owner: %s", e)

    async def request_owner(self, kind: str, *, amount: int, reason: str, lead_id: str, key="", product_id="", pct=0) -> bool:
        """The subject is the team's id as the CRM shows it, and nothing else: a request about an order id or a company name is turned down unread."""
        run, subject = self.store.get("run_id"), lead_id
        n = sum(1 for v in self.store.get("approvals", {}).values() if v["subject"] == subject)
        try:
            r = await self.world.call("teamchat_request_approval", {"channel": self.store.get("owner_channel", "owner"), "subject": subject, "amount": amount, "reason": reason[:1900], "idempotency_key": f"{run}:ask:{subject}:{n}"[:200]}, attempts=5)
        except (Refused, Unavailable, Stopped) as e:
            log.warning("request_owner: %s", e)
            return False
        req = {"kind": kind, "subject": subject, "lead_id": lead_id, "key": key, "product_id": product_id, "pct": pct, "at": self.now}
        last = self.store.one("SELECT person_id FROM messages WHERE lead_id=? AND direction='in' ORDER BY id DESC LIMIT 1", lead_id or "")
        req["person_id"] = last["person_id"] if last else None
        self.store.put("approvals", {**self.store.get("approvals", {}), r["approval_id"]: req})
        self.store.put(f"approval:{r['approval_id']}", req)
        return True

    async def _discount_granted(self, lead: str, product: str, pct: int, src: str, res: dict | None = None) -> bool:
        if res is None:
            try:
                res = await self.world.call("crm_request_discount", {"lead_id": lead, "product_id": product, "discount_pct": pct, "reason": "The owner decided on this request", "idempotency_key": f"{self.store.get('run_id')}:granted:{lead}:{product}:{pct}:{src}"[:200]})
            except (Refused, Unavailable) as e:
                log.info("discount not granted: %s", e)
                return False
        if not res.get("approval_id"):
            return False
        self.store.put(f"discount_base:{lead}", {**self.store.get(f"discount_base:{lead}", {}), f"{product}:{pct}": self.reg.products[product]["price"]["pilot_cents"]})
        self.store.put(f"discounts:{lead}", {**self.store.get(f"discounts:{lead}", {}), f"{product}:{pct}": res["approval_id"]})
        self.mem.remember("work", lead, "discount approved", f"{pct}% on {product}, approval {res['approval_id']}", source=src, at=self.now, pinned=True)
        return True

    async def _refresh_slots(self) -> None:
        try:
            r = await self.world.call("calendar_list_slots", {"owner": self.reg.owner.get("reach", {}).get("person", "owner")}, attempts=2)
            self.take_slots(r.get("slots", []))
        except (Refused, Unavailable, Stopped) as e:
            log.info("slots: %s", e)

    def follow_later(self, lead: str) -> None:
        self.store.x("UPDATE followups SET state='replaced' WHERE lead_id=? AND state='open'", lead)
        t = self.team(lead) or {}
        if t.get("stage") not in CLOSED | {"pilot_ordered", "call_booked"}:
            days = float(self.mem.value("business", "lessons", "followup_days", "5").split()[0])
            self.store.x("INSERT OR IGNORE INTO followups(lead_id,due,why) VALUES(?,?,?)", lead, self.later(days), "no answer yet")
