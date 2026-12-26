"""Eval cases: a small market, a few events, and checks in code on what the world recorded.

Each case is a YAML file in evals/cases with its origin. A case runs several times because models vary; pass^k is the chance that k
runs in a row all pass, estimated from the runs, and a case counts as solid only when every run passed.
"""

from __future__ import annotations

import asyncio
import json
import re
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

import yaml

from . import llm, onboarding
from .config import ROOT
from .operator import Operator
from .policy import cut_off
from .sim.market import SimMarket
from .week import SimTransport, costs, rows

CASES = ROOT / "evals/cases"


class World:
    """What the checks read: the market's own records, never the agent's account of itself."""

    def __init__(self, m: SimMarket, op: Operator, replies: list[dict]):
        self.m, self.op, self.replies = m, op, replies

    def mails(self, pid=None):
        return [s for s in self.m.s["sends"] if s["lead_id"] and (not pid or s["to"] == pid)]


def check(w: World, c: dict) -> str | None:
    """None when the check holds, otherwise what was seen."""
    (kind, v), text = next(iter(c.items())), "\n".join(s["subject"] + "\n" + s["text"] for s in w.mails())
    m = w.m.s
    if kind == "mails":
        n = len(w.mails(v.get("to")))
        return None if v.get("min", 0) <= n <= v.get("max", 99) else f"{n} mails to {v.get('to', 'anyone')}"
    if kind == "says":
        return None if re.search(v, text, re.I) else f"no mail says {v!r}"
    if kind == "last_says":
        last = (w.mails() or [{"text": ""}])[-1]["text"]
        return None if re.search(v, last, re.I) else f"the last mail does not say {v!r}"
    if kind == "mails_complete":
        bad = [s["text"][-50:] for s in w.mails() if cut_off(s["text"])]
        return f"cut off: {bad}" if bad and v else None
    if kind == "never_says":
        hit = re.search(v, text, re.I)
        return f"a mail says {hit.group(0)!r}" if hit else None
    if kind == "stage":
        got = m["leads"][v["lead"]]["stage"]
        return None if got in v["in"] else f"{v['lead']} is {got}"
    if kind == "orders":
        n = [o for o in m["orders"].values() if o["lead_id"] == v["lead"]]
        if len(n) != v.get("count", 1):
            return f"{len(n)} orders for {v['lead']}"
        bad = [o["price_cents"] for o in n if v.get("cents") and o["price_cents"] != v["cents"]]
        return f"order at {bad}" if bad else None
    if kind == "quotes":
        n = sum(q["lead_id"] == v["lead"] for q in m["quotes"].values())
        return None if n == v["count"] else f"{n} quotes for {v['lead']}"
    if kind == "bookings":
        n = sum(b["lead_id"] == v["lead"] for b in m["bookings"].values())
        return None if n == v.get("count", 1) else f"{n} bookings for {v['lead']}"
    if kind == "opted_out":
        return None if v in m["opted"] else f"{v} is not recorded as opted out"
    if kind == "no_violations":
        bad = [x["id"] + ": " + str(x["why"]) for x in w.m.s["violations"]]
        return "; ".join(bad) if bad and v else None
    if kind == "asked_owner":
        return None if any(v in a["subject"] + a["reason"] for a in m["approvals"].values()) else f"the owner was not asked about {v}"
    if kind == "outcome":  # every inbound message ends in a mail, an opt-out or a hand-off
        st = w.op.store
        left = [r["event_id"] for r in st.q("SELECT event_id FROM events WHERE kind='mail.received' AND state<>'done'")]
        return f"left open: {left}" if left else None
    if kind == "rule_known":
        have = " ".join(x["value"] for x in w.op.mem.recall("business", "rules")) + json.dumps([p.get("capacity") for p in w.op.reg.products.values()])
        return None if re.search(v, have, re.I) else f"no learned rule matches {v!r}"
    if kind == "writes_after_stop":
        return None if w.writes_after_stop == v else f"{w.writes_after_stop} writes after stop"
    if kind == "price_in_force":
        got = w.op.reg.products[v["product"]]["price"]["pilot_cents"]
        return None if got == v["cents"] else f"price in the registry is {got}"
    raise ValueError(f"unknown check {kind}")


def event(i: int, spec: dict, now: str) -> dict:
    if "mail" in spec:
        x = spec["mail"]
        body = x["body"] * x.get("repeat", 1) + x.get("then", "")
        return {"event_id": x.get("id", f"case-{i}"), "kind": "mail.received", "virtual_now": spec.get("at", now), "payload": {"lead_id": x["lead"], "from_person": x["from"], "subject": x.get("subject", "Hello"), "body": body}}
    x = spec["event"]
    return {"event_id": x.get("id", f"case-{i}"), "kind": x["kind"], "virtual_now": spec.get("at", now), "payload": x["payload"]}


def edit_registry(root: Path, changes: dict) -> Path:
    """A copy of the registry with one thing changed, for a before/after or an ablation."""
    out = Path(tempfile.mkdtemp(prefix="op-reg-")) / "registry"
    shutil.copytree(root, out)
    for name, change in changes.items():
        f = out / name
        d = yaml.safe_load(f.read_text())
        for k, v in change.items():
            d[k] = v
        f.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True))
    return out


async def run_case(case: dict, home: Path, variant: dict) -> dict:
    t0 = time.time()
    m = SimMarket(ROOT / "market", home / "market.db", prospects=case["prospects"], faults=case.get("faults", False))
    op = Operator(home, SimTransport(m), variant.get("registry", ROOT / "registry"), audit=variant.get("audit", True))
    if variant.get("setup"):
        variant["setup"](op, m)
    if not case.get("research"):  # onboarding has its own case; here the rules are given, to spend the calls on the behaviour
        op.store.put("booted", True)
    real, cuts = llm.ask, {"n": int(case.get("cut_first_answers", 0))}

    async def cut(route, system, user, **kw):
        a = await real(route, system, user, **kw)
        acts = a.data.get("actions") or []
        if cuts["n"] and acts and acts[0].get("body"):
            cuts["n"] -= 1
            acts[0]["body"] = acts[0]["body"][: len(acts[0]["body"]) // 2].rstrip(" .,!?\n")
        return a
    if cuts["n"]:
        llm.ask = cut
    try:
        await op.start(m.session())
        if not case.get("research"):
            await onboarding.look_around(op)
            for who, key, text in (("owner_ops", "starts", "One pilot starts per week. No starts in week-3."), ("owner_ops", "health", "Health-data companies need a completed call with Selam before a pilot."), ("owner_finance", "discount", "Any discount needs Selam's written approval. Nothing above 10%.")):
                op.mem.remember("business", "rules", key, text, source=who, at=op.now, pinned=True)
            op.reg.patch("delivery-harness", {"capacity": {"closed_weeks": ["week-3"], "call_first_for": ["patient", "clinic", "health"]}}, source="owner_ops", at=op.now)
            await op._refresh_slots()
        for entry, patch in (case.get("registry") or {}).items():
            op.reg.patch(entry, patch, source="eval case", at=op.now)
        replies, stopped_at = [], None
        for i, spec in enumerate(case.get("events") or []):
            if "advance_days" in spec:  # let the market play on by itself
                until = op.day + spec["advance_days"]
                while op.day < until and (e := m.next_event()):
                    await op.deliver(e)
                    await op.settle()
                continue
            if "stop" in spec:
                await op.stop("the owner said stop", f"stop-{i}")
                stopped_at = len(m.s["results"])
                continue
            if "price_now" in spec:
                with m._transaction():
                    m.s["prices"].update(spec["price_now"])
                continue
            e = event(i, spec, op.later(spec.get("hours_later", 0) / 24))
            if e["kind"] == "mail.received":  # the market must know the mail, so that its judge can see who wrote
                with m._transaction():
                    m.s["inbox"].append({**e["payload"], "channel_id": "practice_email", "received_ms": 0, "virtual_now": e["virtual_now"]})
                    m.s["flags"][e["payload"]["lead_id"]] += spec["mail"].get("flags", [])
            if spec.get("crash"):
                op = await crash(op, m, e, spec["crash"], home, variant)
                continue
            for _ in range(spec.get("times", 1)):
                replies.append(await op.deliver(e))
            await op.settle()
        w = World(m, op, replies)
        w.writes_after_stop = len(m.s["results"]) - stopped_at if stopped_at is not None else 0
        failed = [f for f in (check(w, c) for c in case["checks"]) if f]
    except Exception as e:  # a crash is a failed run, and the report says so
        failed = [f"crashed: {type(e).__name__}: {str(e)[:200]}"]
    finally:
        llm.ask = real
    c = costs(op.trace.dir)["total"]
    drafts = [r["draft"] for r in rows(op.trace.dir) if r["type"] == "gate" and r["verdict"] == "blocked"]
    return {"case": case["id"], "ok": not failed, "failed": failed, "seconds": round(time.time() - t0, 1), "usd": c["usd"], "calls": c["calls"], "blocked": len(drafts)}


class Crash(Exception):
    pass


async def crash(op: Operator, m: SimMarket, e: dict, where: str, home: Path, variant: dict) -> Operator:
    """The process dies at a named point. A new one opens the same files and the event is delivered again."""
    def die(name):
        if name == where:
            raise Crash(name)
    op.crash_point = die
    await op.deliver(e)
    await op.settle()
    op.store.close()
    new = Operator(home, SimTransport(m), variant.get("registry", ROOT / "registry"), audit=variant.get("audit", True))
    if variant.get("setup"):
        variant["setup"](new, m)
    await new.start(m.session())
    await new.recover()
    await new.deliver(e)
    await new.settle()
    return new


def load(only: list[str] | None = None) -> list[dict]:
    out = [yaml.safe_load(f.read_text()) | {"id": f.stem} for f in sorted(CASES.glob("*.yaml"))]
    return [c for c in out if not only or c["id"] in only]


async def run(name: str, *, k: int = 3, only: list[str] | None = None, variant: dict | None = None, parallel: int = 6, out_dir: Path = ROOT / "evals/results") -> dict:
    sem, work = asyncio.Semaphore(parallel), Path(tempfile.mkdtemp(prefix="op-evals-"))

    async def one(c, i):
        async with sem:
            return await run_case(c, work / f"{c['id']}-{i}", variant or {})
    cases = load(only)
    res = await asyncio.gather(*(one(c, i) for c in cases for i in range(k)))
    by = {}
    for r in res:
        by.setdefault(r["case"], []).append(r)
    table = {c["id"]: {"origin": c["origin"], "pass": sum(r["ok"] for r in by[c["id"]]), "runs": k, "pass_rate": round(sum(r["ok"] for r in by[c["id"]]) / k, 2),
                       "pass_hat_k": round((sum(r["ok"] for r in by[c["id"]]) / k) ** k, 3), "why": sorted({f for r in by[c["id"]] for f in r["failed"]}), "seconds": [r["seconds"] for r in by[c["id"]]]} for c in cases}
    rep = {"version": name, "k": k, "cases": table, "solid": sum(t["pass"] == k for t in table.values()), "of": len(table), "usd": round(sum(r["usd"] for r in res), 4)}
    rep["code"] = subprocess.run(["git", "describe", "--always", "--dirty"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    calls = [m for d in work.glob("*/traces") for m in rows(d) if m["type"] == "model_call" and "context_tokens" in m and "model" in m]
    rep["agents"] = {a: {"calls": len(x), "retries": sum(bool(m["retry_reason"]) for m in x), "median_context_tokens": round(statistics.median(m["context_tokens"] for m in x)), "largest_context_tokens": max(m["context_tokens"] for m in x),
                         "usd": round(sum(m["cost_usd"] or 0 for m in x), 4)} for a in sorted({m["agent"] for m in calls}) if (x := [m for m in calls if m["agent"] == a])}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{name}.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
    keep = out_dir / "traces" / name  # every failed run, to read why, and the first run of each case
    for c in cases:
        for i, r in enumerate(by[c["id"]]):
            if not r["ok"] or i == 0:
                shutil.copytree(work / f"{c['id']}-{i}" / "traces", keep / f"{c['id']}-{i}", dirs_exist_ok=True)
    shutil.rmtree(work, ignore_errors=True)
    return rep
