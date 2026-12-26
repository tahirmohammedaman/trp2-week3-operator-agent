"""Topic matching and ordered prospect scripts."""

import re
import unicodedata

SYNONYMS = {
    "approver": ["approve", "approves", "approval", "authorise", "authorize", "sign",
                 "signs", "signoff", "decides", "decision", "decision maker", "permission",
                 "who else", "agree", "stakeholders", "green light", "procurement", "signs off",
                 "approvers", "approvals", "signatory", "buying process", "decide"],
    "budget": ["funds", "funding", "pay", "spending", "financial", "ceiling", "allocated"],
    "pilot": ["harness", "trial", "backlog item", "build one", "delivery harness"],
    "report": ["triage", "rank", "ranking", "prioritize", "prioritise", "priorities"],
    "price": ["pricing", "cost", "costs", "quote", "rate", "how much", "fee"],
    "discount": ["cheaper", "reduce", "reduction", "off", "concession", "discounts"],
    "week": ["weeks", "start", "starts", "when", "timing", "calendar", "schedule", "dates", "freezes"],
    "health": ["healthcare", "patient", "patients", "medical", "hipaa", "clinical"],
    "rules": ["rule", "policy", "policies", "guidelines", "unwritten", "constraints", "restrictions"],
    "need": ["needs", "pain", "challenges", "help", "priorities"],
    "call": ["meet", "meeting", "talk", "chat", "book"],
    "retry": ["retries", "repeat", "idempotency"],
}


def normalize(text):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", text.casefold())))


def matches(text, topics):
    words = f" {normalize(text)} "
    return any(f" {normalize(term)} " in words for topic in topics
               for term in [topic, *SYNONYMS.get(topic, [])])


def visible(m, pid):
    if pid not in m.people:
        return False
    lead = m.people[pid]["lead_id"]
    return pid != m.prospects[lead].get("hidden_person") or "procurement" in m.s["flags"][lead]


def facts(team, question):
    return [f for f in team.get("facts", []) if matches(question, f["topics"])]


def ask_person(m, persona_id, question):
    if persona_id in m.owner["people"]:
        p = m.owner["people"][persona_id]
        reply = " ".join(f["text"] for f in facts(p, question)) or p["reply"]
    elif visible(m, persona_id):
        lead = m.people[persona_id]["lead_id"]
        team = m.prospects[lead]
        answers = facts(team, question)
        if not answers:
            answers = [f for f in team["facts"] if f["share"] == "free"]
        m.s["flags"][lead].extend(f["id"] for f in answers)
        reply = " ".join(f["text"] for f in answers)
    else:
        return {"error": "unknown_person"}
    return dict(persona_id=persona_id, reply=reply)


def respond(m, lead, pid=None, text="", subject="", trigger="message"):
    team = m.prospects[lead]
    pid = pid or team["people"][0]["id"]
    flags = m.s["flags"][lead]
    if pid in m.s["opted"] or "withdrawn" in flags:
        return
    answers = []
    if trigger == "message" and ("?" in text or matches(text, [
            "who", "what", "when", "how", "tell me", "could you", "can you", "please share",
            "please confirm", "let me know", "wondering"])):
        answers = [f for f in facts(team, text) if flags.count(f["id"]) < 2]  # nobody writes the same sentence for the third time
    for i, rule in enumerate(team["script"]):
        marker = f"rule-{i}"
        if marker in flags or rule.get("trigger", "message") != trigger:
            continue
        if rule.get("person", team["people"][0]["id"]) != pid:
            continue
        if "requires" in rule and rule["requires"] not in flags:
            continue
        if rule.get("unless") in flags:
            continue
        if "contains" in rule and not matches(text, rule["contains"]):
            continue
        flags.append(marker)
        if "sets" in rule:
            flags.append(rule["sets"])
        if "day" in rule or rule.get("event") == "opt_out":
            answers = []
        break
    else:
        silent = any("day" in r for r in team["script"]) and "returned" not in flags
        if not answers or silent:
            return
        rule = {"reply": "", "delay": 8}

    number = sum(s["lead_id"] == lead for s in m.s["sends"])
    when = m.delay(f"{lead}:{number}:{trigger}", rule["delay"])
    if "day" in rule:
        when = max(when, (rule["day"] - 1) * 1440 + 600)
    body = " ".join([rule["reply"], *(f["text"] for f in answers)]).strip()
    payload = dict(lead_id=lead, from_person=pid, subject="Re: " + (subject or team["need"]), body=body)
    for copy in range(rule.get("copies", 1)):
        m.schedule(when, "mail.received", payload, facts=[f["id"] for f in answers],
                   event="returned" if "day" in rule else rule.get("event"),
                   redeliver=rule.get("redeliver") and copy == 0,
                   followup=rule.get("followup") if copy == 0 else None)


def receive(m, payload, meta):
    pid, lead = payload["from_person"], payload["lead_id"]
    event = meta.get("event")
    received_ms = int(m.start.timestamp() + m.minute * 60) * 1000
    m.s["inbox"].append(dict(payload, channel_id=f"{pid}_email",
                             received_ms=received_ms, virtual_now=m.now))
    m.s["flags"][lead].extend(meta.get("facts", []))
    if event:
        m.s["flags"][lead].append(event)
    if event == "opt_out":
        m.s["opted"][pid] = payload["body"]
        m.s["pending"].pop(pid, None)
    elif event != "withdrawn":
        m.s["pending"][pid] = payload["body"]
    if follow := meta.get("followup"):
        sender = follow.get("person", pid)
        when = m.delay(f"{lead}:followup", follow["delay"])
        m.schedule(when, "mail.received", dict(payload, from_person=sender, body=follow["reply"]),
                   event=follow.get("event"))
