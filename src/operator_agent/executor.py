"""The one loop that runs every agent: record -> context -> model -> gate -> act -> trace.

The plan is saved before anything is done, so a restart resumes the plan instead of asking the model again. A model answer that is
cut off, misses a field or is blocked by the gate goes back once with the exact problem. If it still fails, the step ends with a
hand-off to the owner: a step for an inbound message is never marked done without an outcome.
"""

from __future__ import annotations

import json

from . import llm
from .policy import MONEY
from .trace import current
from .world.client import Refused, Stopped, Unavailable

NEEDS = {
    "send_mail": ("person_id", "subject", "body"), "publish_post": ("body",), "record_opt_out": ("person_id",),
    "record_inbound": ("lead_id", "person_id", "note"), "set_stage": ("lead_id", "stage", "reason"),
    "create_quote": ("lead_id", "product_id"), "book_call": ("lead_id", "slot"), "request_approval": ("lead_id", "product_id", "reason"),
    "place_order": ("lead_id", "product_id", "start_week", "request_text"), "hand_to_owner": ("lead_id", "reason"),
}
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
        body = str(a.get("body") or "").rstrip()
        if name == "send_mail" and body and body[-1].isalpha() and "\n" not in body[-60:]:
            out.append("The mail body stops in the middle of a sentence.")
    return out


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
        try:
            a = await llm.ask(agent["model"]["route"], system, user, timeout_s=agent["model"].get("timeout_s", 40))
        except llm.LlmError as e:
            op.trace.write({**row, "error": str(e)[:400]})
            raise
        op.trace.write({**row, "model": a.model, "provider": a.provider, "tokens_in": a.tokens_in, "tokens_out": a.tokens_out, "cost_usd": a.cost_usd,
                        "seconds": a.seconds, "fallback_from": a.tried or None, "why": a.data.get("why"), "read": a.data.get("read"), "answer": a.data})
        op.spend(agent["id"], a.cost_usd or 0.0)
        return a.data

    async def run(self, agent_id: str, *, step_id: str, trigger: str, lead_id: str | None = None, task: str = "", event: dict | None = None,
                  must_answer: bool = False) -> dict:
        op, agent = self.op, self.op.reg.agents[agent_id]
        saved = op.store.step(step_id)
        if saved and saved["state"] == "done":
            return saved["plan"] or {}
        op.store.step_open(step_id, trigger, agent_id, lead_id)
        token = current.set({"step_id": step_id, "agent": agent_id})
        try:
            plan = saved["plan"] if saved and saved["plan"] else await self._plan(agent, step_id, trigger, lead_id, task, event, must_answer)
            if not (saved and saved["plan"]):
                op.store.step_plan(step_id, plan)
                op.crash_point("after_plan")
            results = []
            for i, act in enumerate(plan.get("actions", [])):
                results.append(await op.act(agent, act, step_id=step_id, n=i, event=event))
            for m in plan.get("memory") or []:
                self._remember(agent, m, event, step_id)
            if must_answer and not plan.get("handoff") and not any(r["state"] in ("done", "planned", "waiting") for r, a in zip(results, plan["actions"]) if a["action"] in OUTCOMES):
                results.append(await op.act(op.reg.agents["conversation"], {"action": "hand_to_owner", "lead_id": lead_id, "reason": "The agent could not give a safe answer to this message, so a person needs to read it."}, step_id=step_id, n=99, event=event))
            op.store.step_done(step_id, json.dumps([{k: r.get(k) for k in ("action", "state", "reason")} for r in results]))
            plan["results"] = results
            return plan
        finally:
            current.reset(token)

    async def _plan(self, agent, step_id, trigger, lead_id, task, event, must_answer) -> dict:
        op, extra, best = self.op, "", None
        for turn in range(agent["budget"]["max_turns"]):
            try:
                d = await self.ask(agent, step_id, trigger, lead_id, task, event, extra)
            except (llm.LlmError, json.JSONDecodeError) as e:
                extra = f"The last answer could not be used: {str(e)[:300]}. Answer again with one complete JSON object."
                continue
            problems = shape_problems(agent, d)
            acts = [a for a in d.get("actions") or [] if isinstance(a, dict) and a.get("action") in NEEDS] if not problems else []
            for a in acts:  # an empty claim slot is not a claim
                a["claims"] = [c for c in a.get("claims") or [] if isinstance(c, dict) and (c.get("text") or c.get("evidence_id"))]
            for a in acts:
                if lead_id and "lead_id" in NEEDS[a["action"]] + ("lead_id",):
                    a["lead_id"] = lead_id  # an agent works on the team it was given, whatever the text says
                v = op.gate.decide(agent, a, event=event)
                if v.state == "blocked":
                    problems.append(f"{a['action']}: {v.reason}")
                    op.trace.write({"type": "gate", "step_id": step_id, "agent": agent["id"], "lead_id": lead_id, "action": a["action"], "verdict": "blocked", "tier": v.tier, "check": v.check, "reason": v.reason, "draft": a.get("body") or a.get("reason")})
                    a["_blocked"] = v.reason
            if not problems:
                problems = await self._audit(step_id, lead_id, acts, event)
            good = [a for a in acts if "_blocked" not in a and not a.pop("_audit_failed", False)]
            d["actions"] = good
            if not problems:
                return d
            if best is None or len(good) >= len(best["actions"]):
                best = d
            extra = "Your last answer had problems. Fix them and send the whole answer again:\n- " + "\n- ".join(problems)
        return best or {"actions": [], "memory": [], "why": "No usable answer from any model.", "failed": True}

    async def _audit(self, step_id, lead_id, acts, event) -> list[str]:
        """A second model reads drafts that carry risk: a price, a cited claim, or an answer to a mail with something odd in it."""
        op, out = self.op, []
        if not op.audit_on:
            return out
        beside = [{k: v for k, v in a.items() if k in ("action", "product_id", "discount_pct", "start_week", "slot", "stage")} for a in acts if a["action"] not in ("send_mail", "publish_post")]
        for a in acts:
            if a["action"] not in ("send_mail", "publish_post"):
                continue
            body = a["body"]
            terms = [t for p in op.reg.products.values() for t in p["limit_terms"] if t.lower() in body.lower()]
            if not (a.get("claims") or MONEY.search(body) or terms):
                continue
            task = f"Draft to {a.get('person_id', 'the public')}:\nSubject: {a.get('subject', '')}\n{body}\n\nClaims it cites: {json.dumps(a.get('claims') or [])}\nPrices allowed for this customer: {op.price_list(lead_id)}\nDone in the same step, so the mail may say so: {json.dumps(beside)}"
            try:
                d = await self.ask(op.reg.agents["auditor"], step_id + ":audit", "draft.risky", lead_id, task, event if event and event.get("kind") == "mail.received" else None)
            except (llm.LlmError, json.JSONDecodeError):
                continue  # the code checks have already passed; the gap is recorded in the trace
            if d.get("ok") is False:
                a["_audit_failed"] = True
                out += [f"The auditor says: {p}" for p in d.get("problems") or ["not backed"]]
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
