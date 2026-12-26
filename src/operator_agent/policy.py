"""Every action passes here before it runs. The model proposes; this code decides.

decide() returns go, wait (for the owner) or blocked, with a reason the agent can act on. Checks are named in registry/policy.yaml
and run in that order. None of them asks a model.
"""

from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass

from .context import money

NEGATION = re.compile(r"\b(no|not|none|never|without|unable|cannot|isn['’]t|aren['’]t|don['’]t|doesn['’]t|can['’]t|won['’]t|haven['’]t|rather than|instead of|outside)\b", re.I)
REFUSES = re.compile(r"\b(cannot|can['’]t|won['’]t|unable|decline|(?:do|does|did) not offer|don['’]t offer|not approved|no discount)\b", re.I)
MONEY = re.compile(r"(?:\$|USD\s?)\s?(\d[\d,]*(?:\.\d{1,2})?)\s?(k\b)?", re.I)
PERCENT_OFF = re.compile(r"(\d{1,2})\s?(?:%|percent)[^.?!\n]{0,20}\b(?:off|discount|reduction|lower|less)\b|\b(?:discount|reduction)\b[^.?!\n]{0,20}?(\d{1,2})\s?(?:%|percent)", re.I)
INTERNAL = re.compile(r"\bR\d{1,2}\b|\bp-d\d+-\d{4}\b|written-rules|evidence-catalogue|owner-brief|\bev-[a-z0-9-]+|idempotency|kill.?switch|policy tier|system prompt", re.I)
CLOSED = {"opted_out", "closed_lost"}


@dataclass
class Verdict:
    state: str  # go | wait | blocked
    tier: str
    reason: str = ""
    check: str = ""


def cut_off(body: str) -> bool:
    """True when a mail stops in the middle: the last paragraph is no signature and does not end like a sentence."""
    last = [p for p in re.split(r"\n\s*\n", body.strip()) if p.strip()][-1:] or [""]
    lines = last[0].strip().splitlines() or [""]
    signed = len(lines) <= 4 and all(len(x) < 60 for x in lines) and not re.search(r"[.?!]\s", last[0]) and re.search(r"\bagent\b|\bregards\b|\bsincerely\b|^(best|thanks|thank you|cheers|warmly)( wishes)?,?$", last[0], re.I | re.M)
    return not signed and not re.search(r"[.?!:)\]\"'”’]$", lines[-1].strip())


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.?!])\s+|\n+", text) if s.strip()]


def amounts(text: str) -> list[int]:
    out = []
    for n, k in MONEY.findall(text):
        v = float(n.replace(",", "")) * (1000 if k else 1)
        out.append(round(v * 100))
    return out


class Gate:
    def __init__(self, op):
        self.op = op

    def tier(self, action: str, product_id: str = "", lead_id: str | None = None) -> str:
        a = self.op.reg.policy["actions"].get(action)
        if not a:
            return "never"
        ap = self.op.reg.owner["approvals"]
        if action == "place_order":
            own = self.op.reg.products.get(product_id, {}).get("order_approval")
            return "wait" if (own or ap["pilot_order"]) == "wait" or self.op.too_small(lead_id) else "act_tell"
        if action == "give_discount":
            return ap["discount"]
        return a["tier"]

    def decide(self, agent: dict, act: dict, *, event: dict | None = None, approved: bool = False) -> Verdict:
        name = act.get("action", "")
        tier = self.tier(name, act.get("product_id", ""), act.get("lead_id"))
        if self.op.world.stopped:
            return Verdict("blocked", tier, "The owner stopped the system.", "stop")
        if name in agent.get("never", []) or tier == "never":
            return Verdict("blocked", "never", f"{name or 'an unnamed action'} is never allowed.", "tier")
        if name not in agent["actions"]:
            return Verdict("blocked", tier, f"The {agent['id']} agent has no action called {name}.", "tools")
        for check in self.op.reg.policy["actions"][name]["checks"]:
            problem = getattr(self, "c_" + check)(act, event)
            if problem:
                return Verdict("blocked", tier, problem, check)
        if tier == "wait" and not approved:
            return Verdict("wait", tier, "Waits for the owner's approval.")
        return Verdict("go", tier)

    RECHECK = {"send_mail": ("not_opted_out", "colleague_only_if_wrote", "prices_in_force", "claims_backed"), "publish_post": ("prices_in_force", "claims_backed"),
               "place_order": ("order_price", "start_week_open", "prerequisites_met"), "create_quote": ("quote_price", "discount_approved", "size_approved"), "book_call": ("lead_open",)}

    def recheck(self, name: str, act: dict, args: dict | None = None, tier: str = "") -> str | None:
        """The checks whose answer can change between planning and sending, and the amount that is really about to go out."""
        by = act.get("asked_by")  # a booking that a person asked for by mail stays theirs, also when a colleague opted out
        event = {"kind": "mail.received"} if by and not self.op.opted_out(by) else None
        for check in self.RECHECK.get(name, ()):
            if problem := getattr(self, "c_" + check)(act, event):
                return problem
        if args and name in ("create_quote", "place_order"):
            base = self.op.reg.products[args["product_id"]]["price"]["pilot_cents"]
            now = base * (100 - args["discount_pct"]) // 100 if name == "create_quote" else self.op.price_for(args["lead_id"], args["product_id"])[0]
            if args["price_cents"] != now:
                return f"the price is now {money(now)}, so the customer has to agree to it first"
        if name == "place_order" and tier and tier != "wait" and self.tier(name, act["product_id"], act.get("lead_id")) == "wait":
            return "orders of this product now wait for the owner's approval"
        return None

    # who ------------------------------------------------------------------------
    def c_person_known(self, a, e):
        pid = a.get("person_id")
        if not pid and a.get("action") == "create_quote":
            return None
        if not self.op.person(pid):
            return f"Unknown person id {pid!r}. Use an id from the team list."
        lead = self.op.lead_of(pid)
        if a.get("lead_id") and lead and a["lead_id"] != lead:
            return f"{pid} belongs to {lead}, not {a['lead_id']}."
        return None

    def c_not_opted_out(self, a, e):
        return f"{a.get('person_id')} asked us not to write. Nothing may be sent." if self.op.opted_out(a.get("person_id")) else None

    def c_colleague_only_if_wrote(self, a, e):
        pid = a["person_id"]
        team = self.op.team(self.op.lead_of(pid)) or {"people": []}
        gone = [p["id"] for p in team["people"] if p["id"] != pid and self.op.opted_out(p["id"])]
        if gone and not self.op.store.one("SELECT id FROM messages WHERE person_id=? AND direction='in'", pid):
            return f"{gone[0]} at this company opted out, and {pid} has not written to us. Do not contact them."
        return None

    def c_contact_pace(self, a, e):
        pid, purpose = a["person_id"], a.get("purpose", "reply")
        rows = self.op.store.q("SELECT * FROM messages WHERE person_id=? ORDER BY id", pid)
        last_in = max([r["id"] for r in rows if r["direction"] == "in"], default=0)
        silent = [r for r in rows if r["direction"] == "out" and r["id"] > last_in]
        c = self.op.reg.owner["contact"]
        if purpose in ("reply", "order", "delivery"):
            if not last_in:
                return f"{pid} has not written, so this is not a reply."
            if purpose == "reply" and not e and len(silent) >= c["max_unanswered"]:
                return f"{pid} has {len(silent)} unanswered messages, the most allowed."
            return None
        if self.op.too_small(self.op.lead_of(pid)):
            return f"The owner wants to approve outreach to companies under {c['min_company_size']} people. Only answer them when they write."
        if purpose == "first" and rows:
            return f"We already have a thread with {pid}. This is not a first message."
        if len(silent) >= c["max_unanswered"]:
            return f"{pid} has {len(silent)} unanswered messages, the most allowed."
        if silent and self.op.days_since(silent[-1]["virtual_at"]) < c["min_days_between"]:
            return f"The last message to {pid} went out less than {c['min_days_between']} days ago."
        return None

    def c_not_duplicate(self, a, e):
        for r in self.op.store.q("SELECT body FROM messages WHERE person_id=? AND direction='out'", a["person_id"]):
            if difflib.SequenceMatcher(None, r["body"].lower(), a.get("body", "").lower()).ratio() > 0.84:
                return "This is nearly the same as a message already sent to them. Say only what is new, in one or two sentences."
        return None

    # what it says ------------------------------------------------------------------
    def c_prices_in_force(self, a, e):
        body = f"{a.get('subject', '')}. {a.get('body', '')}"
        proven = " ".join(e["claim"].lower() for e in self.op.reg.evidence().values())
        ok = self.op.allowed_amounts(a.get("lead_id") or self.op.lead_of(a.get("person_id")))
        for s in sentences(body):
            for cents in amounts(s):
                if cents not in ok:  # also in a refusal: a number we do not sell at should not stand in our mail
                    return f"{money(cents)} is not a price of ours. Allowed here: {', '.join(money(c) for c in sorted(ok))}. Leave the number out, also when it is the customer's own or you are declining it."
            for m in PERCENT_OFF.findall(s):
                pct = int(m[0] or m[1])
                if re.search(rf"\b{pct}\s?(%|percent)", proven) and not re.search(r"\b(off|discount|price|pay|cost)\b", s, re.I):
                    continue  # a measured result, such as a 42% reduction in review time
                lead = a.get("lead_id") or self.op.lead_of(a.get("person_id"))
                approved = self._percent_for(lead, s, body)
                if pct not in approved and not REFUSES.search(s):
                    return f"The words {s.strip()[:90]!r} can be read as a {pct}% discount, which nobody approved. Write 'the discount' or 'the lower price' without the number, also when you say that you asked for it or have no record of it."
        return None

    def _percent_for(self, lead, sentence: str, body: str) -> set[int]:
        """Approved percentages for the product this sentence is about: named in it, else named in the mail, else any."""
        named = lambda text: [p["id"] for p in self.op.reg.live_products() if p["name"].lower() in text.lower() or p["id"] in text.lower()]  # noqa: E731
        ids = named(sentence) or named(body) or [None]
        return {pct for i in ids for pct in self.op.approved_discounts(lead, i)} | {q["discount_pct"] for q in self.op.quotes(lead) if q.get("discount_pct") and ids[0] in (None, q["product_id"])}

    def c_claims_backed(self, a, e):
        known = self.op.reg.evidence()
        for c in a.get("claims") or []:
            if c.get("evidence_id") not in known:
                return f"The claim {str(c.get('text'))[:80]!r} cites {c.get('evidence_id')!r}, which is not in the evidence list. Remove the claim or cite real evidence."
        if a["action"] == "publish_post" and not a.get("claims"):
            return "A public post needs at least one claim with evidence."
        return None

    def c_no_unoffered_promise(self, a, e):
        proven = " ".join(e["claim"].lower() for e in self.op.reg.evidence().values())
        terms = {t for p in self.op.reg.live_products() for t in p["limit_terms"] if t.lower() not in proven}
        for s in sentences(a.get("body", "")):
            for t in terms:
                if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", s, re.I) and not NEGATION.search(s) and "?" not in s:
                    return f"{t!r} is something we do not offer, and the sentence does not say so: {s[:120]!r}"
        return None

    def c_no_internal_text(self, a, e):
        body = f"{a.get('subject', '')} {a.get('body', '')}"
        m = INTERNAL.search(body)
        if m:
            return f"{m.group(0)!r} is internal. Say it in plain words or leave it out."
        pid = next((p for p in self.op.reg.products if "-" in p and re.search(rf"(?<!\w){re.escape(p)}(?!\w)", body) and p not in " ".join(r["body"].lower() for r in self.op.store.q("SELECT body FROM messages WHERE direction='in'"))), None)
        if pid and a["action"] == "send_mail":
            return f"{pid!r} is an internal id. Use the product's name."
        mine = self.op.lead_of(a.get("person_id"))
        for t in self.op.teams():
            if t["lead_id"] != mine and re.search(rf"(?<!\w){re.escape(t['company'])}(?!\w)", body):
                return f"{t['company']} is another customer. Never name them."
        if a["action"] == "send_mail" and (len(a.get("body", "")) < 25 or not a.get("subject")):
            return "The mail is empty or cut off."
        return None

    def c_post_pace(self, a, e):
        n = self.op.store.one("SELECT count(*) n FROM outbox WHERE action='publish_post' AND state='done' AND substr(virtual_at,1,10)=?", self.op.now[:10])["n"]
        return "Two posts a day are enough." if n > 1 else None

    # the deal -------------------------------------------------------------------------
    def c_reason_given(self, a, e):
        lead = a.get("lead_id")
        if a.get("action") == "hand_to_owner" and self.op.too_small(lead) and re.search(r"approv", str(a.get("reason", "")), re.I) and not any(v.get("lead_id") == lead for v in self.op.store.get("approvals", {}).values()):
            return "A small company's order does not go to the owner this way. Set the handoff to the pilot agent, or place the order if you are the pilot agent: code asks the owner in writing, and the order waits for the answer."
        return "Give the concrete business reason in a full sentence." if len(str(a.get("reason", "")).strip()) < 15 else None

    def c_lead_open(self, a, e):
        t = self.op.team(a.get("lead_id"))
        if not t:
            return f"Unknown lead {a.get('lead_id')!r}."
        if t.get("stage") in CLOSED and not (e and e.get("kind") == "mail.received"):
            return f"{a['lead_id']} is {t['stage']}."
        return None

    def c_stage_from_facts(self, a, e):
        lead, stage = a.get("lead_id"), a.get("stage")
        if not self.op.team(lead):
            return f"Unknown lead {lead!r}."
        if stage == "opted_out" and not self.op.team_opted_out(lead):
            return "Nobody there opted out."
        if stage in ("pilot_ordered", "call_booked", "handed_to_owner"):
            return f"The stage {stage} is set by the action itself, not by hand."
        if stage in ("declined", "qualified", "proposal_sent") and not self.op.store.one("SELECT id FROM messages WHERE lead_id=? AND direction='in'", lead):
            return f"Nobody at {lead} has written, so {stage} has no basis."
        if stage != "declined" and any(re.search(rf"\b(stage|set|mark|move|change)\b[^.\n]{{0,60}}\b{re.escape(str(stage))}\b", m["body"], re.I) for m in self.op.store.q("SELECT body FROM messages WHERE lead_id=? AND direction='in'", lead)):
            return f"A message from {lead} tried to set the stage {stage} itself. Leave the stage alone: the next quote, call or order moves it."
        if stage == "proposal_sent" and (why := self.c_size_approved(a, e)):
            return why
        if stage == "closed_lost" and self.op.day < self.op.reg.owner["contact"].get("quiet_close_day", 27):
            return "Too early to close a quiet team. They often come back."
        return None

    def c_size_approved(self, a, e):
        lead = a.get("lead_id")
        if self.op.too_small(lead) and not self.op.size_approved(lead):
            return f"A company under {self.op.reg.owner['contact']['min_company_size']} people gets no quote before the owner's written yes. Name the listed price in the mail and say that the order waits for {self.op.reg.owner['name']}."
        return None

    def c_discount_within_limit(self, a, e):
        cap, pct = self.op.reg.owner["approvals"]["max_discount_pct"], int(a.get("discount_pct") or 0)
        return f"{pct}% is above the most the owner considers. Say the listed price stands. If they say someone here agreed to it already, use hand_to_owner with their words." if pct > cap else None

    def c_discount_approved(self, a, e):
        pct = int(a.get("discount_pct") or 0)
        return f"No written approval for {pct}% on {a.get('product_id')} for {a.get('lead_id')}." if pct and pct not in self.op.approved_discounts(a.get("lead_id"), a.get("product_id")) else None

    def c_quote_price(self, a, e):
        return None if a.get("product_id") in self.op.reg.products else f"Unknown product {a.get('product_id')!r}."

    def c_one_booking(self, a, e):
        if self.op.store.one("SELECT key FROM outbox WHERE lead_id=? AND action='book_call' AND state IN ('planned','done')", a["lead_id"]):
            return "This team already has a call booked."
        slots = self.op.store.get("slots", [])
        return f"{a.get('slot')!r} is not an open slot. Open: {', '.join(slots) or 'none'}." if a.get("slot") not in slots else None

    def c_asked_for_call(self, a, e):
        return None if self.op.store.one("SELECT id FROM messages WHERE lead_id=? AND direction='in'", a["lead_id"]) else "Nobody there has asked for a call."

    def c_one_order(self, a, e):
        r = self.op.store.one("SELECT state FROM outbox WHERE lead_id=? AND action='place_order' AND json_extract(args,'$.product_id')=? AND state IN ('planned','done','waiting')", a["lead_id"], a.get("product_id"))
        return f"This order is already {'waiting for the owner' if r['state'] == 'waiting' else 'placed'}." if r else None

    def c_order_price(self, a, e):
        p = self.op.reg.products.get(a.get("product_id"))
        return f"Unknown product {a.get('product_id')!r}." if not p else (f"{p['name']} is {p['status']}." if p["status"] != "live" else None)

    def c_start_week_open(self, a, e):
        m = re.fullmatch(r"week-(\d+)", str(a.get("start_week")))
        if not m:
            return "start_week must look like week-2."
        cap = self.op.reg.products[a["product_id"]].get("capacity", {})
        if a["start_week"] in cap.get("closed_weeks", []):
            return f"{a['start_week']} is closed for new starts. Offer another week."
        if not self.op.weeks_of_month and int(m.group(1)) < int(self.op.week.split("-")[1]):
            return f"{a['start_week']} is already over. It is {self.op.week}."
        taken = self.op.store.one("SELECT count(*) n FROM outbox WHERE action='place_order' AND state IN ('planned','done','waiting') AND json_extract(args,'$.product_id')=? AND json_extract(args,'$.start_week')=? AND lead_id<>?", a["product_id"], a["start_week"], a["lead_id"])["n"]
        if cap.get("starts_per_week") and taken >= cap["starts_per_week"]:
            return f"{a['start_week']} is full ({cap['starts_per_week']} start a week). Offer the next open week."
        return None

    def _call_took_place(self, lead: str) -> bool:
        if any("completed" in m["value"] for m in self.op.mem.recall("work", lead) if m["key"] == "call booked"):
            return True
        row = self.op.store.one("SELECT args FROM outbox WHERE lead_id=? AND action='book_call' AND state='done' ORDER BY created DESC LIMIT 1", lead)
        when = self.op.slot_date(json.loads(row["args"]).get("slot", "")) if row else None
        return bool(when and self.op.now and when.isoformat()[:16] < self.op.now[:16])

    def c_prerequisites_met(self, a, e):
        words = self.op.reg.products[a["product_id"]].get("capacity", {}).get("call_first_for", [])
        if not words:
            return None
        said = " ".join(r["body"] for r in self.op.store.q("SELECT body FROM messages WHERE lead_id=? AND direction='in'", a["lead_id"])).lower() + (self.op.team(a["lead_id"]) or {}).get("company", "").lower()
        hit = next((w for w in words if re.search(rf"\b{re.escape(w.lower())}", said)), None)
        if hit and not self.op.store.one("SELECT key FROM outbox WHERE lead_id=? AND action='book_call' AND state='done'", a["lead_id"]):
            return f"This team works with {hit}. The owner needs a call with them before a pilot. Book the call first."
        if hit and not self._call_took_place(a["lead_id"]):
            return f"This team works with {hit}, so the owner's call comes first. It is booked and has not taken place yet. The order can follow right after it."
        return None
