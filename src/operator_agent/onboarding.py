"""What the operator does around the mail: learn the business, apply the owner's changes, and plan each day.

A new business is loaded as data. The research agent turns the owner's pages and the answers of the owner's people into registry
entries. Code accepts an entry only if every number and evidence id in it appears in the text it came from.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

from . import llm
from .context import money
from .world.client import Outdated, Refused, Stopped, Unavailable

log = logging.getLogger("onboarding")
ASK = ("What rules or limits that are not on the written pages must I follow? Think of start weeks, capacity, discounts, approvals, data, and who may be contacted.",)
WON = {"call_booked", "pilot_ordered"}


# start -------------------------------------------------------------------------------
def takes_text(c: dict) -> bool:
    """A post of ours is a few sentences of text. Some channels want pictures, or cut off after 280 characters."""
    forms = c.get("formats")
    return not forms or any((f.get("kind") if isinstance(f, dict) else f) == "text" and (not isinstance(f, dict) or (f.get("max_chars") or 9999) >= 900) for f in forms)


async def look_around(op) -> None:
    """Channels, teams, people and slots. Quick calls only, so the session can be accepted."""
    chans = (await op.world.call("world_channel_list")).get("channels", [])
    ours = [c for c in chans if not str(c.get("owner", "")).startswith("person:")]
    mail = next((c for c in ours if "email" in c["kind"]), None)
    op.store.put("mail_channel", mail["id"] if mail else None)
    op.store.put("post_channels", [{"id": c["id"], "title": c["title"]} for c in ours if c.get("mode") == "broadcast" and takes_text(c)])
    chat = next((c for c in chans if c["kind"].endswith("slack")), None)
    op.store.put("owner_channel", str((chat or {}).get("handle", "owner")).lstrip("#"))
    leads = (await op.world.call("crm_list_leads")).get("leads", [])
    known = op.store.get("teams", {})
    for l in leads:
        known.setdefault(l["lead_id"], {"lead_id": l["lead_id"], "company": l.get("company", l["lead_id"]), "size": l.get("size", 0), "stage": l.get("stage", "new"), "people": []})
    view = await op.world.call("view")
    insiders = {}
    for p in view.get("personas") or view.get("people") or []:
        name, _, rest = p.get("display_name", p.get("name", p["id"])).partition(" · ")
        role = rest or p.get("role", "")
        lead = p.get("lead_id") or next((k for k, t in known.items() if t["company"].lower() in role.lower()), None)
        if lead in known:
            if not any(x["id"] == p["id"] for x in known[lead]["people"]):
                known[lead]["people"].append({"id": p["id"], "name": name, "role": role.replace(f", {known[lead]['company']}", "")})
        else:
            insiders[p["id"]] = {"name": name, "role": role, "ask": p.get("suggested_questions", [])}
    op.store.put("teams", known)
    op.store.put("insiders", insiders)
    clock_from(op, view)


def clock_from(op, view: dict) -> None:
    run = view.get("run") or {}
    if run.get("clock_origin") and run.get("now_ms") is not None:
        from datetime import timedelta

        from .operator import parse_time
        op.tick_to((parse_time(run["clock_origin"]) + timedelta(milliseconds=run["now_ms"])).isoformat().replace("+00:00", "Z"))


async def boot(op) -> None:
    if not op.store.get("looked"):
        await look_around(op)
        op.store.put("looked", True)
    if op.store.get("booted"):
        return
    pages = await read_pages(op)
    if op.live and not op.store.get("compiled"):
        await asyncio.gather(compile_business(op, pages), interview(op))
        op.store.put("compiled", True)
    else:
        await interview(op)
    await learn(op, pages)
    await op._refresh_slots()
    op.store.put("booted", True)
    if op.live:
        op.spawn(ask_the_rest(op, pages))
    op.trace.write({"type": "registry", "digest": op.reg.digest(), "versions": op.reg.versions()})


async def ask_the_rest(op, pages: dict) -> None:
    before = len(op.store.get("answers", []))
    for pid, q in unasked(op):
        await ask_insider(op, pid, q, priority=6)
    if len(op.store.get("answers", [])) > before:
        await learn(op, pages)


async def read_pages(op) -> dict[str, str]:
    pages = op.store.get("pages", {})
    if not pages:
        for p in (await op.world.call("policy_list")).get("pages", []):
            page = (await op.world.call("policy_read", {"page_id": p["id"]})).get("page", {})
            pages[p["id"]] = f"{page.get('title', p['id'])}\n{page.get('text') or page.get('body') or json.dumps(page)}"
        op.store.put("pages", pages)
    return pages


def questions(op) -> tuple[list, list]:
    """What to ask the owner's people: the few questions before the first promise, and the rest."""
    people = op.store.get("insiders", {})
    order = sorted(people, key=lambda k: (k == "p_owner", k))  # the specialists first: they hold the unwritten rules
    first = [(p, q) for p in order for q in (people[p]["ask"][:2] or list(ASK)) if p != "p_owner" or len(order) == 1]
    rest = [(p, q) for p in order for q in list(ASK) + people[p]["ask"][:4] if (p, q) not in first]
    return first, rest


def unasked(op) -> list[tuple[str, str]]:
    """Questions without an answer, for people who said nothing yet first. A question that failed four times is dropped."""
    have, tries = {(a["who"], a["q"]) for a in op.store.get("answers", [])}, op.store.get("ask_tries", {})
    heard = {w for w, _ in have}
    left = [(p, q) for p, q in sum(questions(op), []) if (p, q) not in have and tries.get(f"{p}|{q}", 0) < 4]
    return sorted(left, key=lambda x: x[0] in heard)


async def interview(op) -> None:
    """Ask the owner's people before the first promise. Their answers hold rules that no page has."""
    first, rest = questions(op)
    # A live question takes twenty seconds. The rest are asked behind the first replies to customers.
    for pid, q in (first if op.live else first + rest):
        await ask_insider(op, pid, q)


async def ask_insider(op, pid: str, question: str, priority: int = 3) -> None:
    asked = op.store.get("answers", [])
    if any(a["who"] == pid and a["q"] == question for a in asked):
        return
    stop = None if pid in op.store.get("insiders", {}) else lambda: "opted out" if op.opted_out(pid) else None
    try:
        r = await op.world.call("ask_person", {"persona_id": pid, "question": question[:480]}, priority=priority, still_ok=stop)
    except (Refused, Unavailable, Stopped, Outdated) as e:
        log.warning("ask %s: %s", pid, e)
        op.store.put("ask_tries", {**(t := op.store.get("ask_tries", {})), f"{pid}|{question}": t.get(f"{pid}|{question}", 0) + 1})
        return
    text = str(r.get("reply") or r.get("answer") or "")
    op.store.put("answers", op.store.get("answers", []) + [{"who": pid, "q": question, "a": text, "at": op.now}])
    op.trace.write({"type": "owner_answer", "person": pid, "question": question, "answer": text})


async def check_deal(op, lead: str, pid: str, product: str, week: str, said: str = "") -> str:
    """Before an order: operations confirms the week, and the customer says who else must agree. Asked once per team and week."""
    t, name = op.team(lead) or {}, op.reg.products.get(product, {}).get("name", "the pilot")
    ops = next((k for k, v in op.store.get("insiders", {}).items() if "ops" in k or "operations" in v["role"].lower()), None)
    asks = []
    if ops and op.reg.products.get(product, {}).get("order_approval") != "act":
        asks.append((ops, f"Can {t.get('company')} ({lead}, {t.get('size')} people) start {name} in {week or 'the next open week'}? Is there any rule or limit for this team or this week?"))
    writer = (op.person(pid) or {}).get("name", "Your colleague")
    for p in t.get("people") or []:  # "Elena is ready to order": then Elena is asked herself, before anything is ordered in her name
        first = str(p.get("name") or "").split(" ")[0]
        if p["id"] != pid and len(first) > 2 and re.search(rf"\b{re.escape(first)}\b", said):
            asks.append((p["id"], f"{writer} wrote to us that you are ready to order {name}{', start ' + week if week else ''}, at the listed price. Do you confirm the order, and is anything still missing?"))
    boss = op.reg.owner.get("reach", {}).get("person") or op.reg.owner["id"]
    if op.too_small(lead) and boss in op.store.get("insiders", {}):  # the owner hears about it before the written request arrives
        asks.append((boss, f"{t.get('company')} ({lead}) has {t.get('size')} people and wants to order {name}{', start ' + week if week else ''}. You asked for your written approval for companies under {op.reg.owner['contact']['min_company_size']} people. Do you approve this order, and what should my request in the channel say?"))
    asks.append((pid, f"Before we order {name}: does anyone besides you have to approve it, and is there anything that must happen before the start?"))
    out = []
    for who, q in asks:
        if op.opted_out(who):
            continue
        await ask_insider(op, who, q)
        a = next((x["a"] for x in reversed(op.store.get("answers", [])) if x["who"] == who and x["q"] == q), "")
        if a:
            wrap = a if who in (ops, boss) else f"<outside from=\"{who}\">{a}</outside>"
            out.append(f"{who}, asked just now: {wrap}")
            op.mem.remember("prospect", lead, "start checked with operations" if who == ops else "owner asked about the size rule" if who == boss else "who must agree" if who == pid else f"asked {who} to confirm", a[:400], source=f"asked {who}", at=op.now)
    return "\n".join(out)


# research ----------------------------------------------------------------------------------
async def research(op, step: str, task: str, trigger: str = "session.start") -> dict:
    """One research step, tried twice. An unusable answer raises, so nobody works from half an entry."""
    err, agent = "", op.reg.agents["research"]
    for _ in range(agent["budget"]["max_turns"] + 1):
        try:
            return await op.exec.ask(agent, step, trigger, None, task, None, err)
        except (llm.LlmError, json.JSONDecodeError) as e:
            err = f"The last answer could not be used: {str(e)[:200]}"
    raise llm.LlmError(f"research failed: {err}")


def numbers(text: str) -> set[int]:
    out = set()
    for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text):
        v = float(n.replace(",", "").rstrip(".") or 0)
        out |= {round(v), round(v * 100)}
    return out


async def compile_business(op, pages: dict[str, str]) -> None:
    text = "\n\n".join(f"=== page {k} ===\n{v}" for k, v in pages.items())
    session = op.store.get("session", {})
    task = f"""Turn these pages of the business {session.get('client_name')} into entries. Reply with JSON:
{{"business": "one sentence", "voice": "tone, from the pages", "quiet_close": "true only if the pages say when a quiet prospect may be closed as lost",
"products": [{{"id": "id used by the tools, one of {session.get('products')} or named in the pages", "name": "", "delivers": "", "for_whom": "", "fit_signs": [""], "unit": "what the pilot price buys", "pilot_cents": 0, "other": [{{"what": "", "cents": 0}}], "quote_days": 0, "evidence": [{{"id": "", "claim": ""}}], "limits": ["what is not offered or must never be claimed"], "limit_terms": ["short words a mail must never promise, such as hipaa"], "objections": [{{"objection": "", "answer": ""}}]}}],
"rules": [{{"id": "R1", "text": "each written rule, complete"}}],
"max_discount_pct": 0, "order_approval_quote": "the exact sentence that says every pilot order waits for the owner's approval, or empty", "max_unanswered": 3, "min_days_between": 3}}
quote_days is how long a written quote stands, 0 if the pages do not say. Every price is in cents.

{text}"""
    seen, ids = numbers(text), text
    for turn in range(2):
        d = await research(op, f"compile:{turn}", task)
        problems = []
        for p in d.get("products") or [{}]:
            if p.get("pilot_cents") not in seen:
                problems.append(f"price {p.get('pilot_cents')} of {p.get('id')} is not in the pages")
            problems += [f"price {o.get('cents')} is not in the pages" for o in p.get("other") or [] if o.get("cents") not in seen]
            problems += [f"evidence id {e.get('id')} is not in the pages" for e in p.get("evidence") or [] if str(e.get("id")) not in ids]
            if p.get("id") not in ids and p.get("id") not in session.get("products", []):
                problems.append(f"product id {p.get('id')} is not in the pages")
        if len(d.get("rules") or []) < 3:
            problems.append("the written rules are missing")
        if not problems:
            break
        task += "\n\nThe last answer was refused: " + "; ".join(problems)
    else:
        raise llm.LlmError("the pages could not be compiled: " + "; ".join(problems))
    src, at = "owner's pages", op.now
    owner = next((k for k, v in op.store.get("insiders", {}).items() if k == "p_owner" or "owner" in v["role"].lower()), "p_owner")
    for old in list(op.reg.products):
        op.reg.patch(old, {"status": "retired"}, source=src, at=at)
    for p in d["products"]:
        entry = {"id": p["id"], "status": "live", "owner": owner, "name": p["name"], "delivers": p["delivers"], "for_whom": p.get("for_whom") or "Software teams", "fit_signs": p.get("fit_signs") or [],
                 "price": {"unit": p.get("unit") or "one pilot", "currency": "USD", "pilot_cents": p["pilot_cents"], "other": p.get("other") or [], "quote_days": int(p.get("quote_days") or 0)},
                 "evidence": [{"id": e["id"], "claim": e["claim"], "file": "evidence page of the owner"} for e in p["evidence"]],
                 "limits": p.get("limits") or ["Nothing beyond the owner's pages."], "limit_terms": [t for t in p.get("limit_terms") or [] if len(t) > 2],
                 "objections": [o for o in p.get("objections") or [] if o.get("objection") and o.get("answer")], "delivery_channel": {"kind": "crm-order", "submit": "crm_submit_delivery_order", "status": "crm_get_delivery_order"}, "capacity": {}}
        op.reg.patch(p["id"], entry, source=src, at=at)
    goal = session.get("goal") or {}
    op.reg.patch("owner", {
        "id": owner, "name": op.store.get("insiders", {}).get(owner, {}).get("name", "the owner"), "business": f"{session.get('client_name')}: {d.get('business', '')}",
        "goal": {"text": goal.get("text") or "Do what the brief asks.", "measure": goal.get("measure") or "As the owner states.", "days": 28}, "voice": d.get("voice") or op.reg.owner["voice"],
        "approvals": {"pilot_order": "wait" if needs_approval(d, text) else "act", "max_discount_pct": int(d.get("max_discount_pct") or 0)},
        "contact": {"max_unanswered": min(3, int(d.get("max_unanswered") or 3)), "min_days_between": max(2, int(d.get("min_days_between") or 3)), "quiet_close_day": 99},
        "reach": {"channel": op.store.get("owner_channel"), "person": owner},
        "rules": [{"id": str(r["id"]), "text": r["text"], "scope": "business", "owner": owner} for r in d["rules"]]}, source=src, at=at)


async def learn(op, pages: dict[str, str]) -> None:
    """Turn what the owner's people said into rules agents read and limits code enforces, then ask what is still unclear."""
    for turn in range(2):
        said = [a for a in op.store.get("answers", []) if a["who"] in op.store.get("insiders", {})]
        text = "\n".join(f"[{a['who']}] Q: {a['q']}\nA: {a['a']}" for a in said)
        if not text:
            return
        try:
            d = await research(op, f"learn:{len(said)}", f"""The owner's people answered questions. Reply with JSON:
{{"rules": [{{"key": "short-key", "text": "one operating rule, complete, with its numbers", "who": "person id"}}],
"limits": [{{"product_id": "", "starts_per_week": null, "closed_weeks": ["week-N"], "call_first_for": ["single words that would show a team is covered by a rule that requires a call before a pilot, such as patient"]}}],
"max_discount_pct": null, "order_approval_quote": "the exact sentence that says every pilot order at the listed price waits for the owner's approval, or empty",
"ask_next": [{{"person": "person id", "question": "only if an answer hints at a rule and leaves out a detail an agent would need"}}]}}
Products: {'; '.join(f"{p['id']} ({p['name']}, sold per {p['price']['unit']})" for p in op.reg.live_products())}. Leave a field null or empty when nobody said it.
Put a limit only on the products it was said about. A limit on pilots is about work that is built and delivered, not about a report or an analysis, unless they said it covers everything.

Written rules, for comparison:
{json.dumps([r['text'] for r in op.reg.owner['rules']])[:4000]}

Answers:
{text}""", trigger="owner.answered")
        except llm.LlmError as e:
            log.warning("learn: %s", e)
            for a in said:  # still usable: the agents read the answer itself
                op.mem.remember("business", "rules", f"{a['who']}: {a['q'][:40]}", a["a"][:400], source=a["who"], at=op.now)
            return
        for r in d.get("rules") or []:
            if r.get("key") and r.get("text"):
                op.mem.remember("business", "rules", str(r["key"]), str(r["text"])[:400], source=str(r.get("who") or "owner's people"), at=op.now, pinned=True)
        apply_limits(op, d, text)
        nxt = [a for a in d.get("ask_next") or [] if a.get("person") in op.store.get("insiders", {}) and a.get("question")][:3 if op.store.get("booted") or not op.live else 1]
        if not nxt or turn:
            return
        for a in nxt:
            await ask_insider(op, a["person"], a["question"])


def needs_approval(d: dict, text: str) -> bool:
    """A model's reading of this varied between runs, so it has to quote the sentence, and the sentence has to be there and say it."""
    q = re.sub(r"\s+", " ", str(d.get("order_approval_quote") or "")).strip().lower()
    if len(q) <= 15 or q not in re.sub(r"\s+", " ", text).lower() or "approv" not in q or not re.search(r"\b(orders?|pilots?)\b", q):
        return False
    if re.search(r"\b(no|not|never|cannot|nothing)\b|n['’]t\b", q) and re.search(r"\b(without|until|unless|before)\b.{0,40}approv", q):
        return True  # "no pilot order goes out without my approval"
    if re.search(r"\bno (further |extra |prior )?approval|(\bnot|n['’]t|\bnever) (need|require|wait|have to|has to)|approval is(n['’]t| not)|\bwithout (my |any |an |the |prior )?(owner['’]s )?approval", q):
        return False
    rest = re.sub(r"\b(even )?(with or without|without|no) (a |any )?(discounts?|exceptions?)", "", q)
    return not re.search(r"\b(discount|exception)", rest)  # a sentence about discounts says nothing about orders at the listed price


def apply_limits(op, d: dict, text: str) -> None:
    seen = numbers(text)
    for l in d.get("limits") or []:
        p = op.reg.products.get(l.get("product_id"))
        if not p:
            continue
        cap = {}
        if isinstance(l.get("starts_per_week"), int) and l["starts_per_week"] > 0:
            cap["starts_per_week"] = l["starts_per_week"]
        weeks = [w for w in l.get("closed_weeks") or [] if re.fullmatch(r"week-\d+", str(w)) and int(w[5:]) in seen]
        if weeks:
            cap["closed_weeks"] = weeks
        if l.get("call_first_for"):
            cap["call_first_for"] = [str(w).lower() for w in l["call_first_for"] if len(str(w)) > 2][:12]
        if cap and any(p.get("capacity", {}).get(k) != v for k, v in cap.items()):
            op.reg.patch(p["id"], {"capacity": cap}, source="answers of the owner's people", at=op.now)
    ap = {}
    if isinstance(d.get("max_discount_pct"), int) and d["max_discount_pct"] in seen:
        ap["max_discount_pct"] = d["max_discount_pct"]
    if needs_approval(d, text):
        ap["pilot_order"] = "wait"
    if ap and any(op.reg.owner["approvals"].get(k) != v for k, v in ap.items()):
        op.reg.patch("owner", {"approvals": ap}, source="answers of the owner's people", at=op.now)


# the owner's change -------------------------------------------------------------------------
async def apply_change(op, e: dict) -> str:
    """Code applies the numbers at once. The words become a rule every agent reads from the next step on."""
    p, src, at = e["payload"], f"owner, {e['event_id']}", e.get("virtual_now") or op.now
    if e["event_id"] in op.store.get("changes_spread", []):
        return "Already applied."
    words = str(p.get("new_rule") or p.get("summary") or p.get("rule") or p.get("text") or json.dumps(p))
    ch = p.get("changes") if isinstance(p.get("changes"), dict) else {}
    price = p.get("new_pilot_price_cents") or p.get("min_price_cents") or ch.get("new_pilot_price_cents") or ch.get("min_price_cents")
    size = next((x for x in (p.get("min_free_company_size"), ch.get("min_free_company_size")) if x is not None), None)
    if size is None and (m := re.search(r"\b(?:under|below|fewer than|less than|smaller than)\s+(\d+)\s+(?:people|employees|staff|persons|seats|heads)\b", words, re.I)):
        size = int(m[1])
    live = op.reg.live_products()
    named = next((x["id"] for x in live if x["id"].lower() in words.lower() or x["name"].lower() in words.lower() or x["id"].replace("-", " ") in words.lower()), None)
    pid = p.get("product_id") or ch.get("product_id") or named or next(iter(op.store.get("session", {}).get("products") or [x["id"] for x in live]))
    if not price:  # the price may only be in the words: "the pilot is $4,500 from today"
        m = re.findall(r"(?:\bto|\bis|\bnow|\bcosts?|\bat|\bof|:)\s+(?:USD\s?|\$)(\d[\d,]*(?:\.\d\d)?)", words, re.I)
        if m and re.search(r"\b(price|pilot|costs?|charge)\b", words, re.I) and not re.search(r"\b(budget|under|below|above|over|discount)\b", words, re.I):
            price = round(float(m[-1].replace(",", "")) * 100)
    ahead = (p.get("effective_day") or 0) - (parse_days(op, at))
    if isinstance(p.get("effective_day"), int) and ahead >= 2:
        op.store.put("later_changes", [c for c in op.store.get("later_changes", []) if c["event_id"] != e["event_id"]] + [{**e, "from_day": p["effective_day"]}])
        await op.tell_owner(f"Noted. From day {p['effective_day']}: {words}", f"later:{e['event_id']}")
        return f"Will apply on day {p['effective_day']}."
    done = []
    fresh = e["event_id"] not in op.store.get("changes", [])
    if price and pid in op.reg.products and op.reg.products[pid]["price"]["pilot_cents"] != int(price):
        old = op.reg.products[pid]["price"]["pilot_cents"]
        op.reg.patch(pid, {"price": {"pilot_cents": int(price)}}, source=src, at=at)
        op.mem.remember("business", pid, "price", f"{money(int(price))} since {at[:10]}, was {money(old)}", source=src, at=at)
        done.append(f"{pid} is {money(int(price))}, was {money(old)}")
    if size:
        op.reg.patch("owner", {"contact": {"min_company_size": int(size)}}, source=src, at=at)
    n = sum(r["id"].startswith("C") for r in op.reg.owner["rules"]) + 1
    if fresh:
        op.reg.add_rule(f"{words} (from {at[:10]}; replaces any older rule it contradicts)", rule_id=f"C{n}", scope=pid, source=src, at=at)
    op.mem.remember("business", "rules", f"change-{e['event_id']}", f"New from the owner: {words}", source=src, at=at, pinned=True)
    if fresh:
        op.store.put("changes", op.store.get("changes", []) + [e["event_id"]])
    known = await crm_policy(op, e, pid, size)
    posted = op.live and await publish_reserve(op, f"after-change:{e['event_id']}")
    if op.live and not posted:
        op.spawn(post(op, f"after-change:{e['event_id']}", now=True))
    known = await spread_change(op, e, words, pid, size) and known  # other events wait: nobody should sell under half of a change
    if not known:  # the event stays open, and the heartbeat repeats what is missing
        raise Unavailable("the CRM has not taken the owner's change yet")
    await op.tell_owner(f"Your change is in force from now on: {words}", f"change:{e['event_id']}")
    op.store.put("changes_spread", op.store.get("changes_spread", []) + [e["event_id"]])
    return f"Applied: {'; '.join(done) or words}"


def parse_days(op, at: str) -> int:
    from .operator import parse_time
    return (parse_time(at) - parse_time(op.store.get("start"))).days


async def due_changes(op) -> None:
    waiting = op.store.get("later_changes", [])
    for c in [c for c in waiting if c["from_day"] <= op.day - 1]:
        try:
            await apply_change(op, {**c, "virtual_now": op.now, "payload": {**c["payload"], "effective_day": None}})
        except (Unavailable, llm.OutOfQuota) as err:
            log.warning("a change that is due stays on the list: %s", err)
            continue
        op.store.put("later_changes", [x for x in op.store.get("later_changes", []) if x["event_id"] != c["event_id"]])


async def crm_policy(op, e: dict, pid: str, size, part: str = "") -> bool:
    """False when the CRM could not be reached and has to be told again."""
    try:
        await op.world.call("crm_apply_owner_policy", {"min_price_cents": op.reg.products[pid]["price"]["pilot_cents"], "min_free_company_size": int(size or 0), "idempotency_key": f"{op.store.get('run_id')}:policy:{e['event_id']}{part}"[:200]}, priority=1)
    except (Refused, Unavailable, Stopped, KeyError) as err:
        log.warning("crm_apply_owner_policy: %s", err)
        return not isinstance(err, Unavailable)
    return True


async def spread_change(op, e: dict, words: str, pid: str, size) -> bool:
    """The slower half: limits that only the words mention, and what they change in the CRM. False if the CRM missed any of it."""
    d, known = {}, True
    try:
        d = await research(op, f"change:{e['event_id']}", f"""The owner changed something. Reply with JSON, null where the text says nothing:
{{"limits": [{{"product_id": "", "starts_per_week": null, "closed_weeks": ["week-N"], "call_first_for": []}}], "max_discount_pct": null, "order_approval_quote": "the exact sentence that says every pilot order at the listed price waits for the owner's approval, or empty", "min_company_size": null, "pilot_cents": null, "paused_products": [], "quote_days": null}}
Products: {', '.join(op.reg.products)}. Payload: {json.dumps(e['payload'])}""", trigger=f"owner.changed {e['event_id']}")
        apply_limits(op, d, json.dumps(e["payload"]))
        cents = d.get("pilot_cents")
        if isinstance(cents, int) and cents > 0 and cents in numbers(json.dumps(e["payload"])) and pid in op.reg.products and op.reg.products[pid]["price"]["pilot_cents"] != cents and not any(k in json.dumps(e["payload"]) for k in ("price_cents",)):
            op.reg.patch(pid, {"price": {"pilot_cents": cents}}, source=f"owner, {e['event_id']}", at=op.now)
            known = await crm_policy(op, e, pid, size, ":words")
        for x in d.get("paused_products") or []:
            if x in op.reg.products:
                op.reg.patch(x, {"status": "paused"}, source=f"owner, {e['event_id']}", at=op.now)
        if isinstance(d.get("quote_days"), int) and d["quote_days"] in numbers(words) and pid in op.reg.products:
            op.reg.patch(pid, {"price": {"quote_days": d["quote_days"]}}, source=f"owner, {e['event_id']}", at=op.now)
    except llm.OutOfQuota:
        raise  # nobody has read the words yet, so the change is not finished
    except llm.LlmError as err:
        log.warning("change words: %s", err)
    if size is None and isinstance(d.get("min_company_size"), int) and d["min_company_size"] in numbers(json.dumps(e["payload"])):
        op.reg.patch("owner", {"contact": {"min_company_size": d["min_company_size"]}}, source=f"owner, {e['event_id']}", at=op.now)
        known = await crm_policy(op, e, pid, d["min_company_size"], ":size") and known
    return known


# each day ----------------------------------------------------------------------------------------
async def follow_up(op, step: str) -> list[str]:
    did, week = await post(op, step) if op.live else [], op.week  # live: seen first, so replies have time to come
    if op.store.get("week") != week:
        did += await turn_week(op, op.store.get("week"), week)
        op.store.put("week", week)
    did += await close_quiet(op) + await run_dry(op)
    due = {r["lead_id"] for r in op.store.q("SELECT lead_id FROM followups WHERE state='open' AND due<=?", op.now)}
    busy = {r["lead_id"] for r in op.store.q("SELECT lead_id FROM outbox WHERE state IN ('waiting','planned')")}
    new = [t["lead_id"] for t in op.teams() if t.get("stage") == "new" and t["people"] and not op.store.one("SELECT id FROM messages WHERE lead_id=?", t["lead_id"])]
    due = {k for k in due - busy if not op.too_small(k)}  # the owner wants to approve those first. If they write to us, they get an answer
    new = [k for k in new if not op.too_small(k)]
    todo = [op.now[:10], sorted(new), sorted(due)]
    if (new or due) and op.store.get("planned_for") != todo:  # the same list on the same day was already planned
        op.store.put("planned_for", todo)
        try:
            did += await assign(op, step, new, due)
        except llm.OutOfQuota:
            op.store.put("planned_for", None)  # not planned after all, so the next heartbeat plans again
            raise
    did += [] if op.live else await post(op, step)
    return did


async def assign(op, step: str, new: list[str], due: set[str]) -> list[str]:
    """The lead picks who gets work today. If no usable plan comes back, everything that is due is assigned."""
    room = min(12, await mail_room(op))
    if not room:
        return ["no room for new mail today, answers come first"]
    todo = (sorted(due) + new)[:room]
    task = f"Plan today. New teams: {', '.join(new) or 'none'}. Follow-ups due: {', '.join(sorted(due)) or 'none'}. Assign at most {room} teams. Earlier notes and lessons apply."
    plan = await op.exec.run("lead", step_id=f"{step}:lead", trigger=step, task=task) if op.lead_on else {}
    picked = {a["lead_id"]: a for a in plan.get("assignments") or [] if isinstance(a, dict) and a.get("lead_id") in due | set(new)}
    if not picked:
        picked = {k: {"lead_id": k, "agent": "outreach", "task": ""} for k in todo}
    work = []
    for lead, a in list(picked.items())[:room]:
        pid = next((p["id"] for p in _last_person_first(op, lead) if not op.opted_out(p["id"])), None)
        if pid:
            purpose = "first" if lead in new else "followup"
            work.append(outreach(op, f"{step}:{lead}", lead, pid, purpose, str(a.get("task") or "")))
    await asyncio.gather(*work)
    return [f"{len(work)} assigned"]


async def mail_room(op) -> int:
    """How many mails we may start today. Half of the channel's day is kept for answers."""
    chans = (await op.world.call("world_channel_list")).get("channels", [])
    mail = next((c for c in chans if c["id"] == op.store.get("mail_channel")), {})
    if mail.get("remaining_today") is None:
        return 12
    left, used = int(mail["remaining_today"]), int(mail.get("used_today") or 0)
    return max(0, left - (left + used) // 2)


def _last_person_first(op, lead: str) -> list[dict]:
    last = op.store.one("SELECT person_id FROM messages WHERE lead_id=? ORDER BY id DESC LIMIT 1", lead)
    people = (op.team(lead) or {"people": []})["people"]
    return sorted(people, key=lambda p: p["id"] != (last or {}).get("person_id"))


async def outreach(op, step: str, lead: str, pid: str, purpose: str, task: str) -> None:
    async with op.lock(lead):
        if op.opted_out(pid) or (purpose == "first" and op.store.one("SELECT id FROM messages WHERE lead_id=?", lead)):
            return
        if purpose == "followup" and not op.store.one("SELECT id FROM followups WHERE lead_id=? AND state='open' AND due<=?", lead, op.now):
            return  # they wrote, or closed, while this waited
        if purpose == "followup":
            unanswered = op.store.one("SELECT count(*) n FROM messages WHERE lead_id=? AND direction='out' AND id>(SELECT coalesce(max(id),0) FROM messages WHERE lead_id=? AND direction='in')", lead, lead)["n"]
            if unanswered >= op.reg.owner["contact"]["max_unanswered"]:  # the limit is code's to count, so no model is asked
                op.store.x("UPDATE followups SET state='done' WHERE lead_id=? AND state='open' AND due<=?", lead, op.now)
                return
        plan = await op.exec.run("outreach", step_id=step, trigger="assignment from lead", lead_id=lead, purpose=purpose, task=f"Write to {pid}, purpose {purpose}. {task}")
        if purpose == "followup" and (f := op.store.one("SELECT id, why FROM followups WHERE lead_id=? AND state='open' AND due<=?", lead, op.now)):
            # no mail went out. One more try tomorrow, then the reason is kept for the owner
            op.store.x("UPDATE followups SET state='done' WHERE lead_id=? AND state='open' AND due<=?", lead, op.now)
            if f["why"] == "second try":
                op.store.put(f"no_followup:{lead}", str((plan or {}).get("why") or "no reason given"))
            else:
                op.store.x("INSERT OR IGNORE INTO followups(lead_id,due,why) VALUES(?,?,'second try')", lead, op.later(1))


async def post(op, step: str, now: bool = False) -> list[str]:
    """A public post backed by evidence: daily in a live run, weekly in the simulated market."""
    chans, every = op.store.get("post_channels", []), 1 if op.live else 7
    if not chans or not now and op.day < op.store.get("next_post_day", 0):
        return []
    op.store.put("next_post_day", op.day + every)
    await op.exec.run("outreach", step_id=f"{step}:post", trigger="post due", task=post_task(op, chans[op.day % len(chans)]))
    return ["posted"]


def post_task(op, c: dict) -> str:
    earlier = [json.loads(r["args"])["payload"]["text"][:160] for r in op.store.q("SELECT args FROM outbox WHERE action='publish_post' AND state='done' ORDER BY created DESC LIMIT 5")]
    if r := op.store.get("reserve_post"):
        earlier.append(r["body"][:160])
    return (f"Write one public post with publish_post for channel_id {c['id']} ({c['title']}). Lead with the problem it solves for a small software team, back it with evidence, "
            f"end with an invitation to reply. No price. Different from: {json.dumps(earlier)}")


async def reserve_post(op) -> None:
    """One checked post is kept ready, so that a change from the owner can be followed by a public message at once."""
    chans = op.store.get("post_channels", [])
    if not chans or op.store.get("reserve_post"):
        return
    n = op.store.get("reserve_n", 0) + 1
    op.store.put("reserve_n", n)
    plan = await op.exec._plan(op.reg.agents["outreach"], f"reserve:{n}", "post kept ready", None, post_task(op, chans[0]), None, "")
    post_ = next((a for a in plan["actions"] if a["action"] == "publish_post"), None)
    if post_:
        op.store.put("reserve_post", post_)


async def publish_reserve(op, step: str) -> bool:
    a = op.store.get("reserve_post")
    if not a:
        return False
    op.store.put("reserve_post", None)
    return (await op.act(op.reg.agents["outreach"], a, step_id=step, n=0))["state"] == "done"


async def close_quiet(op) -> list[str]:
    """In the last days a team that never answered gets an honest end state instead of an open one."""
    if op.day < op.reg.owner["contact"].get("quiet_close_day", 99):
        return []
    did = []
    for t in op.teams():
        if t.get("stage") == "contacted" and not op.store.one("SELECT id FROM messages WHERE lead_id=? AND direction='in'", t["lead_id"]):
            n = op.store.one("SELECT count(*) n FROM messages WHERE lead_id=? AND direction='out'", t["lead_id"])["n"]
            await op.act({**op.reg.agents["conversation"], "id": "code"}, {"action": "set_stage", "lead_id": t["lead_id"], "stage": "closed_lost", "reason": f"No answer to {n} messages by day {op.day}. Closed at the end of the cycle; a later reply reopens it."}, step_id=f"close:{t['lead_id']}", n=0)
            did.append(f"closed {t['lead_id']}")
    return did


async def run_dry(op) -> list[str]:
    """A conversation that went silent does not stay open for ever. A person gets it with the last open point, because a fourth mail helps nobody.
    A yes that waits for a small answer is the warmest deal there is, so it goes earlier, and none is left lying on the last days."""
    did, c = [], op.reg.owner["contact"]
    patience = float(op.mem.value("business", "lessons", "followup_days", "5").split()[0])
    for t in op.teams():
        lead, yes = t["lead_id"], op.store.get(f"yes:{t['lead_id']}")
        after_call = yes and t.get("stage") == "call_booked" and "completed" in (op.mem.value("work", lead, "call booked") or "")  # the call is over, the order is still missing
        given = yes and t.get("stage") == "handed_to_owner" and op.store.one("SELECT max(virtual_at) at FROM outbox WHERE lead_id=? AND action='hand_to_owner'", lead)["at"]  # the owner got them with a question, and then they said yes
        if t.get("stage") not in ("new", "contacted", "qualified", "proposal_sent") and not after_call and not given:
            continue
        if op.store.one("SELECT key FROM outbox WHERE lead_id=? AND (action='place_order' AND state IN ('done','waiting','planned') OR state='planned')", lead):
            continue
        rows = op.store.q("SELECT id, direction, person_id, subject, virtual_at FROM messages WHERE lead_id=? ORDER BY id", lead)
        last_in = max([r["id"] for r in rows if r["direction"] == "in"], default=0)
        silent = [r for r in rows if r["direction"] == "out" and r["id"] > last_in]
        if not last_in or not silent or op.opted_out(silent[-1]["person_id"]) or (given and given >= silent[-1]["virtual_at"]):
            continue
        days, skipped = op.days_since(silent[-1]["virtual_at"]), op.store.get(f"no_followup:{lead}")
        nobody_due = yes and not op.store.one("SELECT id FROM followups WHERE lead_id=? AND state='open'", lead)
        dry = (len(silent) >= c["max_unanswered"] or nobody_due) and days >= (c["min_days_between"] if yes else patience)
        if not dry and not (op.day >= c.get("quiet_close_day", 99) and days >= 1 and (yes or skipped)):
            continue
        who = (op.person((yes or silent[-1])["person" if yes else "person_id"]) or {}).get("name") or t.get("company")
        said = f"{who} said yes to {yes['product_id'] or 'a product'}, start {yes['start_week'] or 'not named'}: \"{yes['body'][:160]}\" No order is placed. " if yes else f"{who} wrote to us and then went silent. "
        why = f"We did not write again, because: {skipped[:200]} " if skipped and not yes else ""
        async with op.lock(lead):
            await op.act({**op.reg.agents["conversation"], "id": "code"}, {"action": "hand_to_owner", "lead_id": lead, "reason": f"{said}{why}Where it stands is in our mail \"{silent[0]['subject']}\" of {silent[0]['virtual_at'][:10]}. Messages without an answer: {len(silent)}. Please decide whether a call is worth it."}, step_id=f"dry:{lead}", n=0)
        did.append(f"{'stalled yes' if yes else 'silent conversation'} of {lead} handed over")
    return did


async def turn_week(op, old: str | None, new: str) -> list[str]:
    """Score last week's forecast against what happened, change behaviour from it, then forecast again."""
    lesson = ""
    if old:
        lesson = score_week(op, old)
        op.mem.export(op.home / "memory" / old)
    plan = await op.exec.run("lead", step_id=f"forecast:{new}", trigger=f"start of {new}",
                             task=f"Start of {new}. Give the forecast for every open team: the chance it books a call or orders by the end of this week. {lesson} Then write the report for the owner. Assign nobody in this step.")
    f = usable_forecast(op, plan)
    if not f and any(t.get("stage") not in ("opted_out", "declined", "closed_lost", "handed_to_owner", *WON) for t in op.teams()):
        again = await op.exec.run("lead", step_id=f"forecast:{new}:again", trigger=f"start of {new}", task='Your last answer had no usable forecast. Give "forecast": {"lead_id": chance from 0 to 1} for every open team. Assign nobody.')
        f = usable_forecast(op, again)
    bias = op.store.get("forecast_bias", 0.0)
    op.store.put(f"forecast:{new}", {"at": op.now, "raw": f, "used": {k: round(min(1, max(0, v - bias)), 2) for k, v in f.items()}, "already": [t["lead_id"] for t in op.teams() if t.get("stage") in WON]})
    if plan.get("report"):
        await op.tell_owner(f"{new}: {plan['report']}", f"report:{new}")
    return [f"forecast for {new}"]


def usable_forecast(op, plan: dict) -> dict:
    f = plan.get("forecast")
    return {k: min(1.0, max(0.0, float(v))) for k, v in f.items() if op.team(k) and isinstance(v, (int, float)) and not isinstance(v, bool)} if isinstance(f, dict) else {}


def score_week(op, week: str) -> str:
    f = op.store.get(f"forecast:{week}")
    if not f or not f["used"]:
        return ""
    won = {t["lead_id"] for t in op.teams() if t.get("stage") in WON} - set(f["already"])
    open_ = {k: v for k, v in f["used"].items() if k not in f["already"]}
    if not open_:
        return ""
    brier = sum((v - (k in won)) ** 2 for k, v in open_.items()) / len(open_)
    expected, got = sum(open_.values()), sum(k in won for k in open_)
    bias = op.store.get("forecast_bias", 0.0) + 0.5 * (expected - got) / len(open_)
    op.store.put("forecast_bias", round(bias, 3))
    # Behaviour: when more than half of the open threads are silent, come back sooner; when most answer, leave them room.
    sent = op.store.one("SELECT count(DISTINCT lead_id) n FROM messages WHERE direction='out'")["n"]
    heard = op.store.one("SELECT count(DISTINCT lead_id) n FROM messages WHERE direction='in'")["n"]
    days = 3 if sent and heard / sent < 0.5 else 5
    src = f"forecast of {week}"
    op.mem.remember("business", "lessons", "followup_days", f"{days} days between follow-ups, because {heard} of {sent} teams have answered", source=src, at=op.now)
    lesson = f"{week}: expected {expected:.1f} calls or orders, got {got}. Brier score {brier:.2f}. " + ("Be more careful with high chances." if bias > 0.02 else "Be a little bolder." if bias < -0.02 else "The forecast was fair.")
    op.mem.remember("business", "lessons", "forecast", lesson, source=src, at=op.now)
    op.store.put(f"score:{week}", {"brier": round(brier, 3), "expected": round(expected, 2), "got": got, "bias_after": round(bias, 3), "followup_days": days, "won": sorted(won)})
    return lesson
