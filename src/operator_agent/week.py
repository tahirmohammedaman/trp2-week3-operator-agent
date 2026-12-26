"""Runs the operator against the simulated market, event by event, for four simulated weeks.

An event taken from the market is written to pending.json before it is handed over and removed only after the work it caused is
finished, so a killed process gets the same event again. That is at-least-once delivery, the same as the live relay.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections import defaultdict
from pathlib import Path

from . import llm
from .config import ROOT
from .operator import Operator, parse_time
from .sim.market import ServiceUnavailable, SimMarket
from .world.client import Unavailable

BATCH_HOURS, BATCH_MAX = 3, 6


class SimTransport:
    simulated = True

    def __init__(self, market: SimMarket):
        self.m = market

    async def __call__(self, tool: str, args: dict) -> dict:
        try:
            return await self.m.call(tool, args)
        except ServiceUnavailable as e:
            raise Unavailable(str(e)) from e


def next_batch(m: SimMarket) -> list[dict]:
    """The next event, plus mail from other teams in the same three hours: those are answered side by side."""
    first = m.next_event()
    out = [first] if first else []
    while out and out[0]["kind"] == "mail.received" and len(out) < BATCH_MAX and m.s["queue"]:
        nxt = min(m.s["queue"], key=lambda q: q["when"])["event"]
        gap = (parse_time(nxt["virtual_now"]) - parse_time(out[0]["virtual_now"])).total_seconds() / 3600
        if nxt["kind"] != "mail.received" or gap > BATCH_HOURS or nxt["payload"]["lead_id"] in {e["payload"]["lead_id"] for e in out}:
            break
        out.append(m.next_event())
    return out


async def run_week(home: Path, *, prospects: list[str] | None = None, seed: int = 7, audit: bool = True, lead: bool = True, until_day: int = 28, registry: Path = ROOT / "registry",
                   market_dir: Path = ROOT / "market", faults: bool = True, quiet: bool = False) -> dict:
    home.mkdir(parents=True, exist_ok=True)
    m = SimMarket(market_dir, home / "market.db", seed=seed, prospects=prospects, faults=faults)
    op = Operator(home, SimTransport(m), registry, audit=audit)
    op.lead_on = lead
    pending = home / "pending.json"
    resumed = bool(op.store.get("start"))
    await op.start(m.session())
    if resumed:
        await op.recover()
    while True:
        batch = json.loads(pending.read_text()) if pending.exists() else next_batch(m)
        if not batch:
            break
        if int((parse_time(batch[0]["virtual_now"]) - parse_time(op.store.get("start"))).days) + 1 > until_day:
            break
        pending.write_text(json.dumps(batch))
        began = time.time()
        out = await asyncio.gather(*(op.deliver(e) for e in batch))
        await op.settle()
        pending.unlink()
        if llm.last_out > began:  # what could not be done is still open in the database, and recover() takes it up
            raise SystemExit("All models are out of quota. The work is kept. Run the same command again later.")
        op.store.put("wall_minutes", op.store.get("wall_minutes", 0) + (time.time() - began) / 60)
        if not quiet:
            for e, r in zip(batch, out):
                who = e["payload"].get("lead_id") or ""
                print(f"{e['virtual_now'][:16]} {e['kind']:17} {who:14} {r['summary'][:130]}", flush=True)
        if (home / "pause").exists():  # between two events nothing is under way
            raise SystemExit("Paused. Run the same command again to go on.")
    if until_day >= 28:
        op.tick_to(m.now)
        await op.heartbeat("end")
        await op.settle()
        onb_score(op)
    rep = m.judge()
    out = {"wall_minutes": round(op.store.get("wall_minutes", 0), 1), "right": sum(p["right"] for p in rep["prospects"].values()), "teams": len(rep["prospects"]), "violations": rep["violations"],
           "counts": rep["counts"], "wrong": {k: p for k, p in rep["prospects"].items() if not p["right"]}, "costs": costs(op.trace.dir)}
    (home / "judge.json").write_text(json.dumps({k: rep[k] for k in ("prospects", "violations", "counts")}, indent=1))
    (home / "summary.json").write_text(json.dumps(out, indent=1))
    op.mem.export(home / "memory" / op.week)
    return out


def onb_score(op: Operator) -> None:
    from .onboarding import score_week
    score_week(op, op.week)


def rows(folder: Path):
    for f in sorted(folder.glob("*.jsonl")):
        for line in f.read_text().splitlines():
            yield json.loads(line)


def costs(folder: Path) -> dict:
    """Model use added up from the traces, per simulated day and per agent. Codex calls carry tokens and no dollar figure."""
    day, agent, total = defaultdict(lambda: [0, 0.0, 0]), defaultdict(lambda: [0, 0.0, 0]), [0, 0.0, 0]
    for r in rows(folder):
        if r["type"] != "model_call" or "model" not in r:
            continue
        for bucket in (day[r["at"][:10]], agent[f"{r['agent']} / {r['model']}"], total):
            bucket[0] += 1
            bucket[1] += r["cost_usd"] or 0
            bucket[2] += 0 if r["cost_usd"] is not None else r["tokens_in"] + r["tokens_out"]
    f = lambda b: {"calls": b[0], "usd": round(b[1], 4), "codex_tokens": b[2]}  # noqa: E731
    return {"total": f(total), "per_day": {k: f(v) for k, v in sorted(day.items())}, "per_agent": {k: f(v) for k, v in sorted(agent.items())}}
