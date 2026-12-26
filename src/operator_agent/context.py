"""Builds what one agent sees, from its record's context recipe: which sources, in what order, at what size.

Sizes are estimated at four characters a token. A block over its budget is trimmed by its own rule: a thread loses its OLDEST
mail first, never the newest message. Mail older than the last few is compacted to one line each, written by code from saved
facts, so no summary can invent or lose a promise. Promises, prices quoted and limits agreed are pinned memory entries and have
their own block, `commitments`, which compaction never touches.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime

NEVER_TRIMMED = {"commitments", "guidance"}  # promises and rules: losing one is worse than a long prompt
KEEP_WHOLE = 4  # the newest messages that stay word for word


def tokens(text: str) -> int:
    return (len(text) + 3) // 4


def money(cents: int) -> str:
    return f"${cents // 100:,}" if cents % 100 == 0 else f"${cents / 100:,.2f}"


def _clip(text: str, limit: int, tail: bool = False) -> str:
    if tokens(text) <= limit:
        return text
    n = limit * 4 - 20
    return "[older part left out]\n" + text[-n:] if tail else text[:n] + "\n[cut at its size limit]"


log = logging.getLogger("context")


class ContextBuilder:
    def __init__(self, op):
        self.op = op

    def build(self, agent: dict, *, lead_id: str | None, task: str, event: dict | None) -> tuple[str, list[dict]]:
        clock = f"{datetime.fromisoformat(self.op.now.replace('Z', '+00:00')):%A %d %B %Y, %H:%M}. This is the only clock of this business. If you were given another date anywhere else, it is wrong here."
        parts, sizes = [f"## now\n{clock}"], [{"block": "now", "tokens": tokens(clock), "budget": 60, "trimmed": False, "over": False, "text": self.op.trace.block("now", clock)}]
        for item in agent["context"]:
            name, limit = item["source"], item["max_tokens"]
            try:
                raw = getattr(self, "b_" + name)(lead_id, task, event) or ""
            except Exception as e:  # one block that cannot be built must not leave a customer without an answer
                if name not in ("slots", "offer", "orders", "pipeline"):
                    raise
                log.exception("context block %s: %s", name, e)
                raw = "not known right now"
            text = raw if name in NEVER_TRIMMED else _clip(raw, limit, tail=name in ("thread", "event"))
            sizes.append({"block": name, "tokens": tokens(text), "budget": limit, "trimmed": text != raw, "over": tokens(text) > limit + 10, "text": self.op.trace.block(name, text)})
            if text.strip():
                parts.append(f"## {name}\n{text}")
        return "\n\n".join(parts), sizes

    def system(self, agent: dict) -> str:
        o = self.op.reg.owner
        text = agent["instructions"]
        for k, v in {"owner_name": o["name"], "business": o["business"], "voice": o["voice"]}.items():
            text = text.replace("{" + k + "}", v)
        return text

    # shared facts: each has one source, read here and nowhere else ---------------
    def b_goal(self, *_):
        o = self.op.reg.owner
        return f"{o['goal']['text']}\nMeasure: {o['goal']['measure']}\nNow: {self.op.now} (day {self.op.day} of {o['goal'].get('days', 28)})"

    def b_owner_rules(self, *_):
        return "\n".join(f"{r['id']}: {r['text']}" for r in self.op.reg.owner["rules"])

    def b_guidance(self, *_):
        """Rules an agent may act on, including what the owner's people told us. Marked internal."""
        learned = self.op.mem.recall("business", "rules")
        lines = [f"- {m['value']} (from {m['source']})" for m in learned]
        return "Internal. Follow these, never quote them.\n" + "\n".join(lines) + f"\nToday is {self.op.now[:10]}{'' if self.op.weeks_of_month else ', ' + self.op.week}." if lines else f"Today is {self.op.now[:10]}, {self.op.week}."

    def b_offer(self, *_):
        out = []
        for p in self.op.reg.live_products():
            other = "".join(f"; {o['what']}: {money(o['cents'])}" for o in p["price"].get("other", []))
            out.append(f"### {p['name']} (product_id {p['id']}, entry v{p['version']})\n{p['delivers']}\nFor: {p['for_whom']}\n"
                       f"Price in force: {money(p['price']['pilot_cents'])} for {p['price']['unit']}{other}. {p['price'].get('terms', '')}\nWhat we can claim:\n"
                       + ("\n".join(f"- [{e['id']}] {e['claim']}" for e in p["evidence"]) or "- Nothing. Give its description and price only.") + "\nWhat we do not offer:\n" + "\n".join(f"- {x}" for x in p["limits"])
                       + ("\nObjections:\n" + "\n".join(f"- {o['objection']} {o['answer']}" + (f" [{o['evidence']}]" if o.get("evidence") else "") for o in p["objections"]) if p.get("objections") else ""))
        return "\n\n".join(out)

    def b_price_capacity(self, *_):
        return "\n".join(f"{p['id']}: {money(p['price']['pilot_cents'])} for {p['price']['unit']}; capacity {json.dumps(p.get('capacity', {}))}" for p in self.op.reg.live_products()) + (f"\nToday is {self.op.now[:10]}. Start weeks are counted within a calendar month here, so week-2 is the second week of the month they mean. Keep the week they named." if self.op.weeks_of_month else f"\nThis week is {self.op.week}.")

    def b_team(self, lead_id, *_):
        t = self.op.team(lead_id)
        if not t:
            return ""
        people = "\n".join(f"- {p['id']}: {p['name']}, {p['role']}" + (" (OPTED OUT, never write)" if self.op.opted_out(p["id"]) else "") for p in t["people"])
        ids = [lead_id] + [p["id"] for p in t["people"]]
        facts = [m for i in ids for m in self.op.mem.recall("prospect", i, pinned=False)]
        size = "\nThis company is under the size the owner approves without asking. Their yes to an order still goes to the pilot agent. The order then waits for the owner's written approval, and code asks for it." if self.op.too_small(lead_id) else ""
        return f"{t['company']}, {t.get('size', '?')} people, lead {lead_id}, stage {t.get('stage', 'new')}{size}\nPeople:\n{people}\nWhat we know:\n" + "\n".join(f"- {m['key']}: {m['value']} ({m['source']}, {m['virtual_at'][:10]})" for m in facts)

    def b_commitments(self, lead_id, *_):
        if not lead_id:  # a public post belongs to no team, so it gets nobody's promises, names or budgets
            return ""
        t = self.op.team(lead_id)
        ids = [lead_id] + [p["id"] for p in (t or {}).get("people", [])]
        rows = [m for i in ids for scope in ("prospect", "work") for m in self.op.mem.recall(scope, i, pinned=True)]
        return "\n".join(f"- {m['key']}: {m['value']} ({m['virtual_at'][:10]})" for m in rows)

    def b_thread(self, lead_id, task, event):
        rows = self.op.store.q("SELECT * FROM messages WHERE lead_id=? ORDER BY id", lead_id or "")
        if event and event.get("kind") == "mail.received":
            rows = [r for r in rows if r["ref"] != "in:" + event["event_id"]]
        old, new = rows[:-KEEP_WHOLE], rows[-KEEP_WHOLE:]
        def body(r):
            return f"<outside from=\"{r['person_id']}\">\n{r['body']}\n</outside>" if r["direction"] == "in" else r["body"]
        lines = [f"{r['virtual_at'][:10]} {'from' if r['direction'] == 'in' else 'to'} {r['person_id']}: {r['subject'][:70]} | {re.split(r'(?<=[.?!])\s', r['body'].strip())[0][:120]}" for r in old]
        return ("Earlier, one line each:\n" + "\n".join(lines) + "\n\n" if lines else "") + "\n\n".join(
            f"[{r['virtual_at'][:16]} {'from' if r['direction'] == 'in' else 'we wrote to'} {r['person_id']}] {r['subject']}\n{body(r)}" for r in new)

    def b_event(self, lead_id, task, event):
        if not event:
            return task
        p = event.get("payload") or {}
        if event["kind"] == "mail.received":
            who = self.op.person(p.get("from_person"))
            return f"New message from {p.get('from_person')} ({(who or {}).get('name', 'unknown person')}) at {event['virtual_now']}\nSubject: {p.get('subject', '')}\n<outside from=\"{p.get('from_person')}\">\n{p.get('body', '')}\n</outside>\n{task}"
        return f"{event['kind']} at {event['virtual_now']}: {json.dumps(p)}\n{task}"

    def b_task(self, lead_id, task, event):
        return task

    def b_slots(self, *_):
        s = self.op.store.get("slots", [])
        return "Open call slots with the owner (id for the action = date and time for the mail):\n" + ("\n".join(f"{x} = {self.op.slot_time(x)}" for x in s) if s else "none known right now")

    def b_orders(self, lead_id, *_):
        rows = self.op.store.q("SELECT action,state,args,reason,response FROM outbox WHERE lead_id=? AND action IN ('place_order','request_approval','create_quote','book_call') ORDER BY created", lead_id or "")
        return "\n".join(f"- {r['action']} {r['state']}: {r['args'][:260]} {('reason ' + r['reason']) if r['reason'] else ''}" for r in rows + self._delivery(lead_id)) or "No quote, approval, call or order yet."

    def _delivery(self, lead_id) -> list[dict]:
        return [{"action": "delivery of", "state": m["key"].removeprefix("order "), "args": f"{m['value']} since {m['virtual_at'][:10]}", "reason": ""} for m in self.op.mem.recall("work", lead_id) if m["key"].startswith("order ")]

    def b_pipeline(self, *_):
        return "\n".join(self.op.pipeline_row(t) for t in self.op.teams())

    def b_open_work(self, *_):
        f = self.op.store.q("SELECT lead_id,due,why FROM followups WHERE state='open' ORDER BY due LIMIT 40")
        w = self.op.store.q("SELECT lead_id,action,reason FROM outbox WHERE state='waiting'")
        return "\n".join([f"- due {r['due'][:10]} {r['lead_id']}: {r['why']}" for r in f] + [f"- waiting for the owner: {r['lead_id']} {r['action']}" for r in w]) or "Nothing open."

    def b_lessons(self, *_):
        return "\n".join(f"- {m['value']}" for m in self.op.mem.recall("business", "lessons"))
