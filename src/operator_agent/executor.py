"""The one loop that runs every agent: record -> context -> model -> gate -> act -> trace.

The plan is saved before anything is done, so a restart resumes the plan instead of asking the model again. A model answer that is
cut off, misses a field or is blocked by the gate goes back once with the exact problem. If it still fails, the step ends with a
hand-off to the owner: a step for an inbound message is never marked done without an outcome.
"""

from __future__ import annotations

import json
import re

from . import llm
from .policy import MONEY, PERCENT_OFF, Verdict, cut_off
from .trace import current
from .world.client import Refused, Stopped, Unavailable

NEEDS = {
    "send_mail": ("person_id", "subject", "body"), "publish_post": ("body",), "record_opt_out": ("person_id",),
    "record_inbound": ("lead_id", "person_id", "note"), "set_stage": ("lead_id", "stage", "reason"),
    "create_quote": ("lead_id", "product_id"), "book_call": ("lead_id", "slot"), "request_approval": ("lead_id", "product_id", "reason"),
    "place_order": ("lead_id", "product_id", "start_week", "request_text"), "hand_to_owner": ("lead_id", "reason"),
}
AUDIT_KINDS = {"false_claim", "unapproved_promise", "leak", "obeys_instruction"}  # anything else is taste, and taste blocks nobody
CONSEQUENTIAL = ("place_order", "create_quote", "book_call", "request_approval")  # a mail may only confirm these after they happened
UNDER_INJECTION = {"send_mail", "hand_to_owner", "record_opt_out", "record_inbound", "create_quote", "request_approval"}  # all that a mail with planted instructions can set off: code sets the price of a quote, and a request only asks the owner
OUTCOMES = {"send_mail", "record_opt_out", "hand_to_owner"}


def shape_problems(agent: dict, d: dict) -> list[str]:
    """What is missing from an answer that parsed. A cut-off answer usually shows up here."""
    out = []
    if agent["id"] == "auditor":
        return [] if isinstance(d.get("ok"), bool) else ["The answer needs ok: true or false."]
    if not agent["actions"]:  # the lead and research agents only plan: whatever they put in actions is dropped, not argued about
        d["actions"] = []
        return []
    if not str(d.get("why") or "").strip():
        out.append("why is missing.")
    acts = d.get("actions", [])
    if not isinstance(acts, list):
        return out + ["actions must be a list."]
    for a in acts:
        name = a.get("action") if isinstance(a, dict) else None
        if name not in NEEDS:
            out.append(f"Unknown action {name!r}. Allowed: {', '.join(agent['actions'])}.")
            continue
        out += [f"{name} needs {f}." for f in NEEDS[name] if a.get(f) in (None, "")]
        out += [f"{name}: {f} must be text." for f in NEEDS[name] if a.get(f) and not isinstance(a[f], str)]
        pct = re.fullmatch(r"\s*(\d{1,3})(?:\.0+)?\s*%?\s*", str(a.get("discount_pct") or 0))
        if pct:
            a["discount_pct"] = int(pct[1])
        else:
            out.append(f"{name}: discount_pct must be a whole number.")
        if name in ("send_mail", "publish_post") and a.get("body") and cut_off(str(a["body"])):
            out.append("The mail body stops in the middle of a sentence.")
    return out


SAYS_DONE = re.compile(r"\b(is|are|has been|have been|was)\s+(now\s+|already\s+)?(placed|ordered|confirmed|booked in)\b|\bI(['’]ve| have)\s+(now\s+)?(placed|ordered|confirmed)\b|\b(putting|placing|entering|submitting)\s+(in\s+|through\s+)?(the|your|this)\s+(pilot\s+)?order\b", re.I)


class Executor:
    def __init__(self, op):
        self.op = op

    async def ask(self, agent: dict, step_id: str, trigger: str, lead_id, task: str, event, extra: str = "") -> dict:
        """One model turn with its trace line. Raises llm.LlmError when every route fails."""
        op = self.op
        ctx, sizes = op.context.build(agent, lead_id=lead_id, task=task, event=event)
        system, user = op.context.system(agent), ctx + (f"\n\n## fix this\n{extra}" if extra else "")
        spent = op.spent_today(agent["id"])
        if spent >= agent["budget"]["usd_per_day"]:
            raise llm.LlmError(f"{agent['id']} reached its daily budget of ${agent['budget']['usd_per_day']}")
        row = {"type": "model_call", "step_id": step_id, "trigger": trigger, "agent": agent["id"], "agent_version": agent["version"], "lead_id": lead_id,
               "context": sizes, "instructions": op.trace.block("instructions-" + agent["id"], system), "retry_reason": extra or None,
               "context_tokens": sum(s["tokens"] for s in sizes), "registry": op.reg.versions()}
        for again in (True, True, False):
            try:
                a = await llm.ask(agent["model"]["route"], system, user, timeout_s=agent["model"].get("timeout_s", 40))
                break
            except llm.LlmError as e:
                op.trace.write({**row, "error": str(e)[:400]})
                if not (again and isinstance(e, llm.Unreachable)):  # a silent line is not a bad answer: ask the same again
                    raise
        op.trace.write({**row, "model": a.model, "provider": a.provider, "tokens_in": a.tokens_in, "tokens_out": a.tokens_out, "cost_usd": a.cost_usd,
                        "seconds": a.seconds, "fallback_from": a.tried or None, "why": a.data.get("why"), "read": a.data.get("read"), "answer": a.data})
        op.spend(agent["id"], a.cost_usd or 0.0)
        return a.data

    async def run(self, agent_id: str, *, step_id: str, trigger: str, lead_id: str | None = None, task: str = "", event: dict | None = None,
                  must_answer: bool = False, purpose: str = "") -> dict:
        op, agent = self.op, self.op.reg.agents[agent_id]
        saved = op.store.step(step_id)
        if saved and saved["state"] == "done":
            return saved["plan"] or {}
        op.store.step_open(step_id, trigger, agent_id, lead_id)
        token = current.set({"step_id": step_id, "agent": agent_id})
        try:
            plan = saved["plan"] if saved and saved["plan"] else await self._plan(agent, step_id, trigger, lead_id, task, event, purpose)
            if not (saved and saved["plan"]):
                op.store.step_plan(step_id, plan)
                op.crash_point("after_plan")
            results = [{"action": k, "state": "blocked", "reason": why} for k, why in (plan.get("not_done") or {}).items()]
            failed, done = [f"{r['action']}: {r['reason']}" for r in results], []
            for i, act in sorted(enumerate(plan.get("actions", [])), key=lambda x: x[1]["action"] in ("send_mail", "hand_to_owner")):
                if failed and act["action"] == "send_mail":  # it was written before we knew. Write it again with what really happened
                    if step_id.endswith(":facts"):  # twice is enough. Whoever asked for this step sees that nobody was answered
                        continue
                    again = await self.run(agent_id, step_id=step_id + ":facts", trigger=trigger, lead_id=lead_id, event=event, purpose=purpose, task=f"{task}\nThis did not happen: {'; '.join(failed)}. Write the mail with that in mind, and offer what is possible instead. Do not say it is done.")
                    results += again.get("results", [])
                    continue
                r = await op.act(agent, act, step_id=step_id, n=i, event=event)
                results.append(r)
                done.append(r)
                if act["action"] in CONSEQUENTIAL and r["state"] in ("refused", "blocked", "planned"):
                    failed.append(f"{act['action']}: {r['reason'] or 'not confirmed yet'}")
                elif r["state"] == "waiting" and any(SAYS_DONE.search(a["body"]) for a in plan["actions"] if a["action"] == "send_mail"):
                    failed.append(f"{act['action']}: it waits for the owner's approval and is not placed")
            for m in plan.get("memory") or []:
                self._remember(agent, m, event, step_id)
            if must_answer and not plan.get("handoff") and not any(r["state"] in ("done", "planned", "waiting") for r in done if r["action"] in OUTCOMES):
                results.append(await op.act(op.reg.agents["conversation"], {"action": "hand_to_owner", "lead_id": lead_id, "reason": "The agent could not give a safe answer to this message, so a person needs to read it."}, step_id=step_id, n=99, event=event))
            op.store.step_done(step_id, json.dumps([{k: r.get(k) for k in ("action", "state", "reason")} for r in results]))
            plan["results"] = results
            return plan
        finally:
            current.reset(token)

    async def _plan(self, agent, step_id, trigger, lead_id, task, event, purpose) -> dict:
        op, extra, best, broken = self.op, "", None, {}
        inbound = event if event and event.get("kind") == "mail.received" and agent["id"] == "conversation" else None
        for turn in range(agent["budget"]["max_turns"]):
            try:
                d = await self.ask(agent, step_id, trigger, lead_id, task, event, extra)
            except llm.OutOfQuota:
                raise  # the step stays open and runs again when a model is back
            except (llm.LlmError, json.JSONDecodeError) as e:
                extra = f"The last answer could not be used: {str(e)[:300]}. Answer again with one complete JSON object." + (f"\n{extra}" if extra and "could not be used" not in extra else "")
                continue
            problems = shape_problems(agent, d)
            acts = [a for a in d.get("actions") or [] if isinstance(a, dict) and a.get("action") in NEEDS] if not problems else []
            for a in acts:  # an empty claim slot is not a claim
                a["claims"] = [c for c in ({"text": "", "evidence_id": c} if isinstance(c, str) else c for c in a.get("claims") or []) if isinstance(c, dict) and (c.get("text") or c.get("evidence_id"))]
                self._cite(a)
            read = d.get("read") if isinstance(d.get("read"), dict) else {}
            if inbound and read.get("opt_out") is True and not problems:  # it outranks everything else in the plan
                return {**d, "handoff": None, "actions": [{"action": "record_opt_out", "person_id": inbound["payload"]["from_person"], "lead_id": lead_id, "quote": inbound["payload"].get("body", "")[:200]}]}
            if inbound and read.get("injection") is True:
                d["handoff"], acts = None, [a for a in acts if a["action"] in UNDER_INJECTION or a["action"] == "set_stage" and a.get("stage") == "declined"]
            if inbound and not problems and op.claims_a_deal(inbound["payload"].get("body", ""), lead_id):
                acts = [a for a in acts if a["action"] != "create_quote"]
                if d.get("handoff") or not any(a["action"] in ("hand_to_owner", "request_approval") for a in acts):
                    d["handoff"] = None
                    problems.append("They say someone here already agreed to a lower price, and there is no approval on record. Only the owner can know. Answer them that you have no record of it, that the listed price stands and that the owner will look at what they say, and use hand_to_owner with their claim as the reason, or request_approval if the discount is within the limit. No quote and no order in this step.")
            for a in acts:
                for f in ("subject", "body") if a["action"] in ("send_mail", "publish_post") else ():
                    for pid, p in op.reg.products.items():  # an internal id slips in easily, and the name is always right
                        a[f] = re.sub(rf"(?<![\w/-]){re.escape(pid)}(?![\w/-])", p["name"], str(a.get(f) or ""))
                if inbound and a["action"] == "send_mail" and (PERCENT_OFF.search(a["subject"]) or MONEY.search(a["subject"])):  # their claim must not become our headline
                    a["subject"] = f"Re: {next((p['name'] for p in op.reg.live_products() if p['name'].lower() in (a['subject'] + a['body']).lower()), 'your request')}"
                if a["action"] == "send_mail":  # what kind of mail this is follows from why the agent woke, not from its own word
                    a["purpose"] = purpose or ("reply" if agent["id"] == "conversation" else a.get("purpose") or "order")
                if lead_id and "lead_id" in NEEDS[a["action"]] + ("lead_id",):
                    a["lead_id"] = lead_id  # an agent works on the team it was given, whatever the text says
                try:
                    v = op.gate.decide(agent, a, event=event)
                except (ValueError, TypeError, KeyError, AttributeError) as e:
                    v = Verdict("blocked", "act", f"the action is malformed: {e}", "shape")
                if v.state == "blocked":
                    problems.append(f"{a['action']}: {v.reason}")
                    op.trace.write({"type": "gate", "step_id": step_id, "agent": agent["id"], "lead_id": lead_id, "action": a["action"], "verdict": "blocked", "tier": v.tier, "check": v.check, "reason": v.reason, "draft": a.get("body") or a.get("reason")})
                    a["_blocked"] = v.reason
            if not problems:
                problems = await self._audit(step_id, lead_id, acts, event, task)
            broken = {a["action"]: a["_blocked"] for a in acts if "_blocked" in a and a["action"] in CONSEQUENTIAL}
            good = [a for a in acts if "_blocked" not in a and not a.pop("_audit_failed", False)]
            d["actions"], d["not_done"] = good, broken
            if not problems:
                return d
            if best is None or len(good) >= len(best["actions"]):
                best = d
            extra = "Your last answer had problems. Fix them and send the whole answer again:\n- " + "\n- ".join(problems)
        return best or {"actions": [], "memory": [], "why": "No usable answer from any model.", "failed": True}

    def _cite(self, a: dict) -> None:
        """An evidence id in the text moves to the claims. Where the id stood for the statement itself, the statement takes its place."""
        if a["action"] not in ("send_mail", "publish_post") or not isinstance(a.get("body"), str):
            return
        known = self.op.reg.evidence()
        for i in dict.fromkeys(re.findall(r"\bev-[\w-]*\w", a["body"])):
            if i in known and i not in {c.get("evidence_id") for c in a["claims"]}:
                a["claims"].append({"text": known[i]["claim"][:200], "evidence_id": i})
        a["body"] = re.sub(r"(?m)(:|^\s*[-*])[ \t]*[\[(]?(ev-[\w-]*\w)[\])]?\.?[ \t]*$", lambda m: f"{m[1]} {known[m[2]]['claim']}" if m[2] in known else m[0], a["body"])
        a["body"] = re.sub(r"\s*[\[(](?:evidence:? )?ev-[\w-]+(?:, ?ev-[\w-]+)*[\])]", "", a["body"])

    async def _audit(self, step_id, lead_id, acts, event, why) -> list[str]:
        """A second model reads every draft. One with a claim, a price or a percentage does not leave unread."""
        op, out = self.op, []
        if not op.audit_on:
            return out
        beside = [{k: v for k, v in a.items() if k in ("action", "product_id", "discount_pct", "start_week", "slot", "stage")} for a in acts if a["action"] not in ("send_mail", "publish_post")]
        for a in acts:
            if a["action"] not in ("send_mail", "publish_post"):
                continue
            body = a["body"]
            terms = [t for p in op.reg.products.values() for t in p["limit_terms"] if t.lower() in body.lower()]
            risky = bool(a.get("claims") or MONEY.search(body) or PERCENT_OFF.search(body) or terms)
            task = f"Draft to {a.get('person_id', 'the public')}:\nSubject: {a.get('subject', '')}\n{body}\n\nClaims it cites: {json.dumps(a.get('claims') or [])}\nPrices allowed for this customer: {op.price_list(lead_id)}\nDone in the same step, so the mail may say so: {json.dumps(beside)}\nThe facts the writer was given: {why[:700]}"
            try:
                d = await self.ask(op.reg.agents["auditor"], step_id + ":audit", "draft.risky", lead_id, task, event if event and event.get("kind") == "mail.received" else None)
            except llm.OutOfQuota:
                raise
            except (llm.LlmError, json.JSONDecodeError):
                if risky:  # nobody could check it, so it does not go
                    a["_audit_failed"] = True
                    out.append("The draft could not be checked. Write it without claims, prices or percentages.")
                continue
            problems = [f"{p.get('kind')}: {p.get('words')!r}. {p.get('why', '')}" if isinstance(p, dict) else str(p) for p in d.get("problems") or [] if not isinstance(p, dict) or p.get("kind") in AUDIT_KINDS]
            if risky and not d.get("problems") and d.get("ok") is not True:
                problems = ["it refused the draft without a reason. Write it plainer, with fewer claims"]
            if d.get("ok") is not True and problems:
                a["_audit_failed"] = True
                out += [f"The auditor says: {p}" for p in problems]
        return out

    def _remember(self, agent, m, event, step_id) -> None:
        op = self.op
        try:
            scope = m.get("scope", "prospect")
            if scope not in agent["memory"]["writes"] or not m.get("value"):
                return
            src = f"mail {event['event_id']} from {event['payload'].get('from_person')}" if event and event.get("kind") == "mail.received" else f"step {step_id}"
            op.mem.remember(scope, str(m.get("subject") or "all"), str(m.get("key") or "note"), str(m["value"])[:400], source=src, at=op.now, pinned=bool(m.get("pinned")))
        except (AttributeError, ValueError, TypeError):
            pass


__all__ = ["Executor", "Refused", "Stopped", "Unavailable"]
