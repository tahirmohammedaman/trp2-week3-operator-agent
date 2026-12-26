"""operator-agent serve | week | evals | show"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
from pathlib import Path

from .config import RELAY_KEY, VAR


def main() -> None:
    ap = argparse.ArgumentParser(prog="operator-agent")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("serve", help="connect to Sim Hours and take live runs")
    w = sub.add_parser("week", help="run the simulated sales weeks. The same --home continues where it stopped")
    w.add_argument("--home", default="var/week")
    w.add_argument("--prospects", help="comma-separated lead ids, all when left out")
    w.add_argument("--until-day", type=int, default=28)
    w.add_argument("--seed", type=int, default=7)
    w.add_argument("--no-audit", action="store_true")
    w.add_argument("--no-lead", action="store_true", help="a comparison: code gives every team that is due to outreach, without a task")
    e = sub.add_parser("evals", help="run the eval cases and save the table under evals/results")
    e.add_argument("--name", required=True, help="version name for the result file")
    e.add_argument("-k", type=int, default=3)
    e.add_argument("--only", help="comma-separated case ids")
    e.add_argument("--variant", help="a variant from evals/variants.py, such as before-old-price")
    e.add_argument("--parallel", type=int, default=6)
    s = sub.add_parser("show", help="print one run's steps from its traces")
    s.add_argument("home")
    s.add_argument("--lead")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO if a.cmd == "serve" else logging.WARNING, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if a.cmd == "serve":
        if not RELAY_KEY:
            raise SystemExit("SIMHOURS_RELAY_KEY is missing. Copy .env.example to .env and fill it in.")
        asyncio.run(serve())
    elif a.cmd == "week":
        from .week import run_week
        out = asyncio.run(run_week(Path(a.home), prospects=a.prospects.split(",") if a.prospects else None, seed=a.seed, audit=not a.no_audit, lead=not a.no_lead, until_day=a.until_day))
        print(json.dumps({k: out[k] for k in ("right", "teams", "violations", "wrong", "counts", "wall_minutes")}, indent=1))
        print(json.dumps(out["costs"]["total"]), json.dumps(out["costs"]["per_agent"], indent=1))
    elif a.cmd == "evals":
        from .evals import run
        from .variants import VARIANTS
        rep = asyncio.run(run(a.name, k=a.k, only=a.only.split(",") if a.only else None, variant=VARIANTS[a.variant]() if a.variant else None, parallel=a.parallel))
        for k, t in rep["cases"].items():
            print(f"{t['pass']}/{t['runs']}  {k:28} {'; '.join(t['why'])[:220]}")
        print(f"solid {rep['solid']}/{rep['of']}  ${rep['usd']}")
    else:
        show(Path(a.home), a.lead)


async def serve() -> None:
    from .frontdoor.door import Door
    from .frontdoor.relay import RelayTransport
    door = Door()
    door.reopen()
    print(f"listening, runs in {VAR / 'runs'}", flush=True)
    await RelayTransport(door.handle).run()


def show(home: Path, lead: str | None) -> None:
    from .week import rows
    for r in rows(home / "traces"):
        if lead and r.get("lead_id") != lead and (r.get("payload") or {}).get("lead_id") != lead:
            continue
        t, head = r["type"], f"{r['at'][:16]} {r['type']:11}"
        if t == "event":
            print(head, r["kind"], json.dumps(r["payload"], ensure_ascii=False)[:600])
        elif t == "model_call":
            print(head, r["agent"], r.get("model", "FAILED " + r.get("error", "")[:200]), f"{r.get('seconds')}s ${r.get('cost_usd')}", (r.get("retry_reason") or "")[:300], "\n   ", json.dumps(r.get("answer"), ensure_ascii=False)[:1500])
        elif t == "gate":
            print(head, r["verdict"], r["action"], r.get("check") or "", r.get("reason") or "")
        elif t == "world_call" and not lead:
            print(head, r["tool"], r["status"], json.dumps(r["args"])[:200])
        elif t in ("owner_answer", "stop", "recovered"):
            print(head, json.dumps({k: v for k, v in r.items() if k not in ("at", "wall", "type")}, ensure_ascii=False)[:500])


if __name__ == "__main__":
    main()
